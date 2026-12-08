# DKVideo AI Engine — GPU pilot

Use an NVIDIA CUDA Linux host with a 24 GB class GPU (e.g. RTX 4090), compatible PyTorch >=2.4 and CUDA toolkit, Python, Git, ffmpeg/ffprobe, sufficient disk for model weights and RAM for CPU offload. Use a single worker process. No GPU is provisioned by this repository.

From the repo checkout run `bash dkai/install_gpu.sh` on the GPU host. If FlashAttention installation fails, follow upstream instructions to install it last. Record the upstream Git revision and dependency versions before production use.

Set DKAI_WORKER_TOKEN to a secret of at least 32 random characters, never commit it. Set DKAI_WAN_DIR and DKAI_MODEL_DIR consistently with installation. Start privately with `gunicorn --workers 1 --threads 4 --bind 127.0.0.1:8000 dkai.worker:app`. Use authenticated TLS reverse proxy or private tunnel for remote access. Do not expose an unauthenticated port. Jobs are in-memory pilot only; restart loses job tracking.

Check authenticated /health then POST /jobs with JSON prompt and ratio (9:16 or 16:9), poll /jobs/<id> and GET /jobs/<id>/video. Verify actual duration, FPS, resolution, motion and prompt fidelity. Do not mark production ready until this passes. No paid GPU or API fallback automatically enabled.

Upstream: https://github.com/Wan-Video/Wan2.2
Weights: https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B
