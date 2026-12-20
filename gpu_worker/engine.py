"""Self-hosted Wan inference. The model is loaded only on the GPU worker."""
from __future__ import annotations
import json
import os
import random
import shutil
import subprocess
import tempfile
from pathlib import Path

MODEL_ID = "Wan-AI/Wan2.1-T2V-1.3B-Diffusers"
FPS = 16
SCENE_SECONDS = 5
MODEL_FRAMES = 81
FRAMES_PER_SCENE = FPS * SCENE_SECONDS
# Native generation dimensions are divisible by 16. A small centre crop produces the exact display ratio.
DIMENSIONS = {"9:16": (480, 832, 468, 832), "16:9": (832, 480, 832, 468),
              "1:1": (480, 480, 480, 480), "4:5": (480, 608, 480, 600)}
STYLES = {"Gerçekçi": "photorealistic", "Sinematik": "cinematic",
          "Anime": "anime", "3D": "3D animation", "Çizgi film": "cartoon"}
MOTIONS = {"normal": "Natural real-time movement at ordinary speed.",
           "slow": "Intentional smooth slow motion.",
           "fast": "Brisk, physically plausible motion."}
NEGATIVE = "low quality, blurred motion, distorted anatomy, text, watermarks, flickering, frozen frames"

class Cancelled(Exception):
    """An owner requested cancellation."""

def run_ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *args],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=180)

def verify_video(path: Path, seconds: int, width: int, height: int) -> dict:
    """Reject files whose actual dimensions, playback speed, or duration are incorrect."""
    raw = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                          "-count_frames", "-show_entries",
                          "stream=width,height,avg_frame_rate,nb_read_frames:format=duration",
                          "-of", "json", str(path)], check=True, capture_output=True, timeout=180)
    data = json.loads(raw.stdout)
    stream = data["streams"][0]
    numerator, denominator = map(int, stream["avg_frame_rate"].split("/"))
    duration = float(data["format"]["duration"])
    if (stream["width"], stream["height"]) != (width, height):
        raise RuntimeError("Unexpected video dimensions")
    if denominator <= 0 or numerator / denominator != FPS:
        raise RuntimeError("Unexpected video playback rate")
    if int(stream["nb_read_frames"]) != seconds * FPS or abs(duration - seconds) > 0.1:
        raise RuntimeError("Unexpected video duration")
    return {"duration": duration, "width": width, "height": height, "fps": FPS,
            "scenes": seconds // SCENE_SECONDS, "bytes": path.stat().st_size}

def assemble_segments(segments: list[Path], output: Path, ratio: str) -> dict:
    """Encode exact-ratio 5-second shots, concatenate at the model's native FPS, verify."""
    _, _, width, height = DIMENSIONS[ratio]
    seconds = len(segments) * SCENE_SECONDS
    with tempfile.TemporaryDirectory(prefix="assemble-", dir=output.parent) as tmp:
        folder = Path(tmp)
        for index, source in enumerate(segments):
            target = folder / f"shot-{index}.mp4"
            run_ffmpeg("-i", str(source), "-vf", f"crop={width}:{height},fps={FPS}",
                       "-frames:v", str(FRAMES_PER_SCENE), "-an", "-c:v", "libx264",
                       "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
                       "-movflags", "+faststart", str(target))
            verify_video(target, SCENE_SECONDS, width, height)
        listing = folder / "segments.txt"
        listing.write_text("".join(f"file 'shot-{i}.mp4'\n" for i in range(len(segments))), encoding="ascii")
        joined = folder / "output.mp4"
        run_ffmpeg("-f", "concat", "-safe", "1", "-i", str(listing), "-c", "copy",
                   "-movflags", "+faststart", str(joined))
        metadata = verify_video(joined, seconds, width, height)
        os.replace(joined, output)
        return metadata

class WanEngine:
    def __init__(self):
        self.pipe = None
        self.torch = None

    def readiness(self) -> tuple[bool, str]:
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            return False, "FFmpeg ve FFprobe gerekli."
        try:
            import torch
            if not torch.cuda.is_available():
                return False, "CUDA destekli NVIDIA GPU bağlı değil."
            if not torch.cuda.is_bf16_supported():
                return False, "BF16 destekleyen NVIDIA GPU gerekli."
            from diffusers import WanPipeline  # noqa: F401
            return True, "GPU bağlantısı hazır; model ilk üretimde yüklenir."
        except (ImportError, RuntimeError, OSError):
            return False, "GPU modeli için gerekli yazılım yüklenmemiş."

    def _load(self):
        if self.pipe is not None:
            return
        import torch
        from diffusers import AutoencoderKLWan, WanPipeline
        vae = AutoencoderKLWan.from_pretrained(MODEL_ID, subfolder="vae", torch_dtype=torch.float32)
        pipe = WanPipeline.from_pretrained(MODEL_ID, vae=vae, torch_dtype=torch.bfloat16)
        pipe.enable_model_cpu_offload()
        self.torch, self.pipe = torch, pipe

    def generate(self, config: dict, output: Path, report, is_cancelled) -> dict:
        """Run native 81-frame shots; long videos use independently generated scenes."""
        from diffusers.utils import export_to_video
        if is_cancelled():
            raise Cancelled()
        report(1, "Model hazırlanıyor")
        self._load()
        width, height, _, _ = DIMENSIONS[config["ratio"]]
        scene_count = config["duration"] // SCENE_SECONDS
        prompt = f'{config["prompt"]}. {STYLES[config["style"]]}. {MOTIONS[config["motion"]]}'
        steps = 50
        seed = random.SystemRandom().randrange(2**31)
        with tempfile.TemporaryDirectory(prefix="wan-", dir=output.parent) as tmp:
            segments = []
            for index in range(scene_count):
                if is_cancelled():
                    raise Cancelled()
                def step_callback(pipe, step, timestep, tensors):
                    if is_cancelled():
                        raise Cancelled()
                    progress = 5 + int(84 * (index + (step + 1) / steps) / scene_count)
                    report(progress, f"Sahne {index + 1}/{scene_count} oluşturuluyor")
                    return tensors
                shot_prompt = prompt
                if scene_count > 1:
                    shot_prompt += f" Separate cinematic shot {index + 1} of {scene_count}, same scenario where possible."
                try:
                    frames = self.pipe(prompt=shot_prompt, negative_prompt=NEGATIVE,
                                       width=width, height=height, num_frames=MODEL_FRAMES,
                                       num_inference_steps=steps, guidance_scale=5.0,
                                       generator=self.torch.Generator(device="cpu").manual_seed(seed + index),
                                       callback_on_step_end=step_callback).frames[0]
                except Exception:
                    # Failed/cancelled inference may leave partially offloaded state. Reload next time.
                    self.pipe = None
                    self.torch.cuda.empty_cache()
                    raise
                if is_cancelled():
                    raise Cancelled()
                if len(frames) < FRAMES_PER_SCENE:
                    raise RuntimeError("Not enough generated frames")
                target = Path(tmp) / f"raw-{index}.mp4"
                export_to_video(frames[:FRAMES_PER_SCENE], str(target), fps=FPS)
                segments.append(target)
                del frames
            if is_cancelled():
                raise Cancelled()
            report(93, "Sahneler birleştiriliyor")
            metadata = assemble_segments(segments, output, config["ratio"])
            if is_cancelled():
                output.unlink(missing_ok=True)
                raise Cancelled()
            return metadata
