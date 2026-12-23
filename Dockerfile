FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PORT=10000
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir 'Flask>=3.1,<4' 'gunicorn>=23,<26' curl_cffi
# Use upstream yt-dlp nightly channel for current extractor fixes.
RUN pip install --no-cache-dir --upgrade --pre 'yt-dlp[default]' && python -m yt_dlp --version
RUN pip install --no-cache-dir gallery-dl==1.32.22
WORKDIR /app
RUN pip install --no-cache-dir huggingface_hub

RUN pip install --no-cache-dir piper-tts https://github.com/ozguradmin/ahenk-turkish-tts/archive/refs/heads/main.zip

RUN mkdir -p /app/voices
ADD https://huggingface.co/ozgurguler/piper-tr-antalia-medium/resolve/main/tr_TR-antalia-medium.onnx /app/voices/tr_TR-antalia-medium.onnx
ADD https://huggingface.co/ozgurguler/piper-tr-antalia-medium/resolve/main/tr_TR-antalia-medium.onnx.json /app/voices/tr_TR-antalia-medium.onnx.json

RUN chmod 644 /app/voices/*

RUN pip install --no-cache-dir vosk==0.3.45
ADD https://alphacephei.com/vosk/models/vosk-model-small-tr-0.3.zip /tmp/vosk.zip
RUN python -m zipfile -e /tmp/vosk.zip /app/voices && rm /tmp/vosk.zip

ADD https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ljspeech/medium/en_US-ljspeech-medium.onnx /app/voices/en_US-ljspeech-medium.onnx
ADD https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ljspeech/medium/en_US-ljspeech-medium.onnx.json /app/voices/en_US-ljspeech-medium.onnx.json
RUN chmod 644 /app/voices/en_US-ljspeech-medium.onnx*

COPY server.py index.html pwa.py stats.py preview.py progress.py analytics.py seo.py legal.py security.py optimize.py monitor.py studio.py media_provider.py instagram_media.py dkvideo_local_video.py ./

# Verify the studio GPU bridge is packaged before deploying.
RUN python -c "from dkvideo_local_video import register_local_video, LOCAL_HTML, LOCAL_JS, LOCAL_CSS"

COPY interapi_diagnostic.py interapi_adapter.py tiktok_alternative.py engine_router.py test_engine_router.py ./
RUN python -m unittest test_engine_router
COPY engine_policy.cjs test_engine_policy.cjs ./
RUN apt-get update && apt-get install -y --no-install-recommends nodejs && node test_engine_policy.cjs && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir quickjs==1.19.4
COPY quickjs_policy.py test_quickjs_policy.py ./
RUN python -m unittest test_quickjs_policy
RUN useradd --create-home zavix
USER zavix
EXPOSE 10000

CMD ["sh", "-c", "printf 'DKVideo yt-dlp version: ' && python -m yt_dlp --version && node test_engine_policy.cjs && python -m unittest test_quickjs_policy; exec gunicorn --workers 1 --threads 4 --timeout 150 --bind 0.0.0.0:${PORT:-10000} studio:app"]
