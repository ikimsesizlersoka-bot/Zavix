"""Authenticated, single-GPU job server. Run uvicorn in one process only."""
from __future__ import annotations
import hashlib
import hmac
import json
import logging
import os
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, UUID4, field_validator
from gpu_worker.engine import Cancelled, MODEL_ID, WanEngine

log = logging.getLogger("dkvideo-gpu")
ACTIVE = {"queued", "running"}
TTL_SECONDS = 24 * 60 * 60

class JobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID4
    prompt: str = Field(min_length=1, max_length=2000)
    language: Literal["tr", "en"] = "tr"
    style: Literal["Gerçekçi", "Sinematik", "Anime", "3D", "Çizgi film"] = "Gerçekçi"
    motion: Literal["normal", "slow", "fast"] = "normal"
    ratio: Literal["9:16", "16:9", "1:1", "4:5"]
    duration: Literal[5, 10, 15, 30]

    @field_validator("prompt")
    @classmethod
    def nonblank(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Prompt required")
        return value

class JobStore:
    def __init__(self, directory: Path, engine):
        self.directory = directory.resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.engine = engine
        self.lock = threading.RLock()
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="dkvideo-wan")
        # One worker process. A restart never silently re-runs a GPU job.
        for folder in self.directory.iterdir():
            if not folder.is_dir():
                continue
            try:
                record = self.read(UUID(folder.name))
            except (ValueError, HTTPException):
                continue
            if record["status"] in ACTIVE:
                record.update(status="failed", phase="Sunucu yeniden başlatıldı.",
                              progress=0, updated_at=time.time())
                self.save(record)

    def folder(self, job_id: UUID | str) -> Path:
        return self.directory / str(UUID(str(job_id)))

    def read(self, job_id: UUID | str) -> dict:
        try:
            return json.loads((self.folder(job_id) / "job.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise HTTPException(404, "Üretim bulunamadı veya saklama süresi doldu.") from None

    def save(self, record: dict) -> None:
        folder = self.folder(record["id"])
        folder.mkdir(parents=True, exist_ok=True)
        temp = folder / "job.tmp"
        temp.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
        os.replace(temp, folder / "job.json")

    def public(self, record: dict) -> dict:
        return {key: val for key, val in record.items() if key != "fingerprint"}

    def sweep(self):
        now = time.time()
        for folder in self.directory.iterdir():
            if not folder.is_dir():
                continue
            try:
                record = self.read(UUID(folder.name))
            except (ValueError, HTTPException):
                continue
            if record["status"] not in ACTIVE and now - record["updated_at"] > TTL_SECONDS:
                shutil.rmtree(folder)

    def submit(self, req: JobRequest) -> dict:
        config = req.model_dump(mode="json", exclude={"request_id"})
        fingerprint = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
        job_id = str(req.request_id)
        with self.lock:
            self.sweep()
            if (self.folder(job_id) / "job.json").exists():
                record = self.read(job_id)
                if not hmac.compare_digest(record["fingerprint"], fingerprint):
                    raise HTTPException(409, "Bu istek kimliği farklı ayarlarla kullanılmış.")
                return self.public(record)
            ready, reason = self.engine.readiness()
            if not ready:
                raise HTTPException(503, reason)
            for folder in self.directory.iterdir():
                try:
                    record = self.read(UUID(folder.name))
                except (ValueError, HTTPException):
                    continue
                if record["status"] in ACTIVE:
                    raise HTTPException(409, "GPU başka bir video oluşturuyor. Önce o işlemi tamamlayın.")
            now = time.time()
            record = {"id": job_id, "fingerprint": fingerprint, "status": "queued", "progress": 0,
                      "phase": "Sırada", "duration_requested": req.duration, "ratio": req.ratio,
                      "cancel_requested": False, "created_at": now, "updated_at": now}
            self.save(record)
            self.executor.submit(self.run, job_id, config)
            return self.public(record)

    def update(self, job_id, **changes):
        with self.lock:
            record = self.read(job_id)
            record.update(changes, updated_at=time.time())
            self.save(record)

    def cancel(self, job_id):
        with self.lock:
            record = self.read(job_id)
            if record["status"] in ACTIVE:
                record.update(cancel_requested=True, phase="İptal ediliyor", updated_at=time.time())
                self.save(record)
            return self.public(record)

    def cancelled(self, job_id):
        with self.lock:
            return self.read(job_id)["cancel_requested"]

    def report(self, job_id, progress, phase):
        with self.lock:
            record = self.read(job_id)
            record["progress"] = min(99, max(record["progress"], int(progress)))
            if not record["cancel_requested"]:
                record["phase"] = phase
            record["updated_at"] = time.time()
            self.save(record)

    def run(self, job_id, config):
        output = self.folder(job_id) / "video.mp4"
        try:
            if self.cancelled(job_id):
                raise Cancelled()
            self.update(job_id, status="running", phase="Üretim başlıyor")
            metadata = self.engine.generate(config, output,
                                            lambda p, s: self.report(job_id, p, s),
                                            lambda: self.cancelled(job_id))
            with self.lock:
                if self.cancelled(job_id):
                    raise Cancelled()
                if not output.is_file():
                    raise RuntimeError("Missing video")
                self.update(job_id, status="succeeded", progress=100,
                            phase="Video hazır", video=metadata)
        except Cancelled:
            output.unlink(missing_ok=True)
            self.update(job_id, status="canceled", phase="İşlem iptal edildi.")
        except Exception as exc:
            output.unlink(missing_ok=True)
            # Do not expose credentials or user prompts in errors or logs.
            log.error("Job %s failed: %s", job_id, type(exc).__name__)
            self.update(job_id, status="failed", phase="Video üretilemedi. GPU kayıtlarını kontrol edin.")

def create_app(*, token: str | None = None, directory: Path | None = None, engine=None):
    """App factory; the injected engine is for automated tests only."""
    secret = token if token is not None else os.getenv("DKVIDEO_GPU_TOKEN", "")
    if len(secret) < 32:
        raise RuntimeError("Set DKVIDEO_GPU_TOKEN to a strong secret (at least 32 characters).")
    store = JobStore(directory or Path(os.getenv("DKVIDEO_GPU_DATA", str(Path.home() / ".local" / "share" / "dkvideo-gpu"))),
                     engine if engine is not None else WanEngine())
    app = FastAPI(title="DKVideo GPU worker", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store = store

    def authenticate(authorization: str = Header(default="")):
        if not hmac.compare_digest(authorization.encode(), ("Bearer " + secret).encode()):
            raise HTTPException(401, "Unauthorized")

    auth = [Depends(authenticate)]

    @app.get("/health", dependencies=auth)
    def health():
        ready, message = store.engine.readiness()
        return {"ready": ready, "message": message, "model": MODEL_ID,
                "durations": [5, 10, 15, 30], "fps": 16, "long_videos": "multi_scene"}

    @app.post("/jobs", dependencies=auth, status_code=202)
    def create_job(req: JobRequest):
        return store.submit(req)

    @app.get("/jobs/{job_id}", dependencies=auth)
    def status(job_id: UUID):
        with store.lock:
            return store.public(store.read(job_id))

    @app.post("/jobs/{job_id}/cancel", dependencies=auth)
    def cancel(job_id: UUID):
        return store.cancel(job_id)

    @app.get("/jobs/{job_id}/video", dependencies=auth)
    def video(job_id: UUID):
        with store.lock:
            record = store.read(job_id)
            path = store.folder(job_id) / "video.mp4"
            if record["status"] != "succeeded" or not path.is_file():
                raise HTTPException(404, "Video hazır değil.")
        return FileResponse(path, media_type="video/mp4",
                            filename=f"dkvideo-{job_id}.mp4", content_disposition_type="inline",
                            headers={"Cache-Control": "private, no-store"})

    return app
