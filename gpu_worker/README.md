# DKVideo — independent GPU video engine

This is the private, opt-in self-hosted worker for the DKVideo text-to-video page. It uses **Wan-AI/Wan2.1-T2V-1.3B-Diffusers** inference, not Magic Hour or another paid video API. The existing downloader, public editor and previous owner-only Magic Hour pilot are separate.

## Requirements

- A Linux host with an NVIDIA CUDA GPU supporting BF16, working NVIDIA drivers, and a CUDA-enabled PyTorch build. Start with at least 12 GB VRAM (more is preferable), adequate system RAM and disk for model files, as the Diffusers CPU-offload example needs roughly 11 GB VRAM. These are recommendations, not measured performance guarantees.
- Python 3.10–3.12, FFmpeg (with libx264) and FFprobe, installed on the worker.
- HTTPS endpoint for the backend (TLS reverse proxy or authenticated private tunnel), not direct unauthenticated public access. Use a strong random token (32+ characters) in both environments.
- Durable private storage mounted at `DKVIDEO_GPU_DATA`. One GPU worker process only. Model weights are downloaded on first use, with subsequent generations reusing the loaded model.

Reference: https://huggingface.co/docs/diffusers/v0.33.1/api/pipelines/wan  
Model: https://huggingface.co/Wan-AI/Wan2.1-T2V-1.3B-Diffusers

## Start the worker

From the repository root, install a **CUDA-enabled PyTorch build** appropriate to the host driver using the official PyTorch installation selector, then:

```bash
python -m pip install -r gpu_worker/requirements.txt
# Set DKVIDEO_GPU_TOKEN through the host's secret manager (do not commit secrets).
# Set DKVIDEO_GPU_DATA to a private persistent directory.
uvicorn gpu_worker.worker:create_app --factory --host 127.0.0.1 --port 8080 --workers 1
```

Expose only the authenticated endpoints through TLS. Configure the DKVideo web backend environment:

- `DKVIDEO_GPU_ENABLED=1`
- `DKVIDEO_GPU_URL=https://your-gpu-endpoint`
- `DKVIDEO_GPU_TOKEN` — identical secret to the worker, stored securely

Do not activate the flag before the GPU worker is accessible. The website is CPU-only and does not download model weights itself. No GPU service is provisioned by this code; GPU rental, if chosen, is a separate cost decision.

## Behavior

- Owner-only UI: `/studio-beta/story`. The old opt-in credit pilot is still at `/studio-beta/story?motor=magic`.
- 5 seconds is one native 81-frame shot, trimmed to 80 frames and encoded at 16 FPS. 10, 15 and 30 seconds concatenate independently generated 5-second shots. Cuts, subject inconsistency, and non-continuous motion are possible; this is not a seamless long-video model. MP4 uses exact selected aspect ratio near 480p, no audio.
- Turkish and English text can be entered; no external translation is invoked. Turkish prompt adherence and generated motion quality require GPU tests.
- Job submission is idempotent by UUID and one job can run at a time. Cancellation is cooperative; GPU release can take until the next denoising step or packaging finishes. Jobs are not re-run automatically after restart.
- The worker verifies frame rate, frame count, duration and dimensions before marking a video ready. Preview/download uses the site's same-origin authenticated streaming bridge (with Range support). Terminal jobs become eligible for cleanup after 24 hours; cleanup runs on subsequent submissions.

## Offline tests

```bash
python -m unittest gpu_worker.test_worker gpu_worker.test_bridge -v
node gpu_worker/test_ui.mjs
```

Tests inject a synthetic engine and use FFmpeg-generated clips. They do not download Wan weights, charge a provider, or establish that actual AI generation works on a GPU. The first real acceptance test after provisioning must confirm text adherence, generation speed, motion, preview and 5/10/15/30-second output. Do not present mock results as AI-generated video.
