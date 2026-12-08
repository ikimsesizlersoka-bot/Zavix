#!/usr/bin/env bash
set -euo pipefail
export DKAI_WAN_DIR="${DKAI_WAN_DIR:-/opt/Wan2.2}"
export DKAI_MODEL_DIR="${DKAI_MODEL_DIR:-/models/Wan2.2-TI2V-5B}"
nvidia-smi
python -c 'import torch; assert torch.cuda.is_available(), "CUDA unavailable"; assert torch.cuda.get_device_properties(0).total_memory >= 23*1024**3, "24 GB class GPU required"'
command -v ffprobe
mkdir -p "$(dirname "$DKAI_WAN_DIR")" "$DKAI_MODEL_DIR"
if [ ! -d "$DKAI_WAN_DIR/.git" ]; then git clone https://github.com/Wan-Video/Wan2.2.git "$DKAI_WAN_DIR"; fi
python -m pip install -r "$DKAI_WAN_DIR/requirements.txt"
python -m pip install 'huggingface_hub[cli]' 'Flask>=3.1,<4' 'gunicorn>=23,<26'
hf download Wan-AI/Wan2.2-TI2V-5B --local-dir "$DKAI_MODEL_DIR"
python -c 'import torch; assert torch.cuda.is_available(); print(torch.cuda.get_device_name(0))'
echo "Model downloaded; real inference still needs verification."
