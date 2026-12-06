"""ZAVIX V9: bounded disk streaming and actionable download errors.
Import after security; preserve the existing routes, counters and PWA.
Designed for the current Linux Render container, one worker.
"""
from security import app
import server
import progress
from preview import valid_link
from flask import request, jsonify, send_file
from pathlib import Path
import os
import re
import signal
import subprocess
import sys
import tempfile
import time

LIMIT = 60 * 1024 * 1024
MESSAGES = {
    'invalid': ('Geçerli bir HTTPS video bağlantısı gir.','Enter a valid HTTPS video link.'),
    'options': ('Geçersiz format veya kalite.','Invalid format or quality.'),
    'size': ('Dosya 60 MB sınırını aşıyor. Daha düşük kaliteyi dene.','File exceeds 60 MB. Try a lower quality.'),
    'duration': ('Video 5 dakikadan uzun veya canlı yayın.','Video exceeds five minutes or is a live stream.'),
    'format': ('Seçilen format mevcut değil. En iyi mevcut veya başka bir kaliteyi dene.','Format unavailable. Try Best available or another quality.'),
    'restricted': ('Platform erişimi kısıtlıyor. Herkese açık, izinli başka bir video dene.','Platform restricts access. Try another public, authorized video.'),
    'tiktok': ('TikTok video bilgilerini vermedi. Tam www.tiktok.com video bağlantısını veya başka bir video dene.','TikTok did not provide video details. Try the full www.tiktok.com video link or another video.'),
    'timeout': ('İşlem zaman aşımına uğradı. Daha kısa bir video veya düşük kalite dene.','Request timed out. Try a shorter video or lower quality.'),
    'busy': ('Sunucu yoğun. Bir dakika sonra yeniden dene.','Server busy. Retry in one minute.'),
    'unavailable': ('Video alınamadı. Bağlantıyı ve erişim iznini kontrol et.','Video unavailable. Check the link and your permission.'),
    'service': ('İndirme sistemi geçici olarak kullanılamıyor. Daha sonra dene.','Download service temporarily unavailable. Try again later.'),
    'rejected': ('İstek güvenlik nedeniyle reddedildi.','Request rejected for security reasons.'),
    'youtube': ('YouTube indirme şu anda erişim kısıtlaması nedeniyle kullanılamıyor.','YouTube downloading is currently unavailable due to access restrictions.'),
}


def classify(log):
    s = log.lower()
    if any(x in s for x in ('max-filesize','larger than max','file is larger','exceeds max','filesize is larger')):
        return 'size', 413
    if 'does not pass filter' in s or 'live stream' in s:
        return 'duration', 422
    if 'requested format is not available' in s or 'no video formats' in s:
        return 'format', 422
    if any(x in s for x in ('sign in','login required','private video','http error 403','http error 429','not a bot','age-restricted','not available in your country')):
        return 'restricted', 422
    if '10231' in s:
        return 'tiktok', 422
    if 'timed out' in s or 'timeout' in s:
        return 'timeout', 504
    return 'unavailable', 422


def failure(code, status):
    tr, en = MESSAGES[code]
    # Browser language is the fallback; the existing progress UI sends its selected language.
    lang = request.headers.get('X-Zavix-Lang','')
    if lang not in ('tr','en'):
        lang = request.accept_languages.best_match(['tr','en']) or 'tr'
    return jsonify(error=en if lang == 'en' else tr, code=code), status


def download_one():
    data = request.get_json(silent=True)
    link = valid_link(data.get('url')) if isinstance(data, dict) else None
    if not link:
        return failure('invalid',400)
    url, host = link
    fmt, quality = data.get('format'), data.get('quality')
    if fmt not in ('mp4','mp3') or quality not in ('best','1080','720','480'):
        return failure('options',400)
    with tempfile.TemporaryDirectory(prefix='zavix-') as tmp:
        output = str(Path(tmp)/'video.%(ext)s')
        cmd = [sys.executable,'-m','yt_dlp','--ignore-config','--no-playlist','--playlist-items','1',
               '--max-filesize','60M','--match-filter','duration <=? 300 & !is_live',
               '--use-extractors','default,-generic','--socket-timeout','20','--retries','1',
               '--no-progress','-o',output]
        if fmt == 'mp3':
            cmd += ['-x','--audio-format','mp3','--audio-quality','0']
        else:
            if quality != 'best':
                cmd += ['-S','res:'+quality]
            cmd += ['-f','bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]','--merge-output-format','mp4']
        try:
            with tempfile.TemporaryFile() as errors:
                # Keep the existing source-progress reporting. No raw extractor error is sent to clients.
                with progress.tracked_popen(cmd+['--',url],stdout=subprocess.DEVNULL,stderr=errors,start_new_session=True) as proc:
                    try:
                        proc.wait(timeout=100)
                    except subprocess.TimeoutExpired:
                        try: os.killpg(proc.pid,signal.SIGKILL)
                        except ProcessLookupError: pass
                        proc.wait()
                        return failure('timeout',504)
                    rc = proc.returncode
                errors.seek(max(0,errors.seek(0,2)-65536))
                log = errors.read().decode('utf-8','replace')
            f = Path(tmp)/('video.'+fmt)
            if rc or not f.is_file():
                code, status = classify(log)
                # yt-dlp may report skipped filters on stdout, so use the generic error if unavailable.
                app.logger.info('ZAVIX download result: %s',code)
                if code == 'tiktok':
                    import media_provider as provider
                    if provider.enabled() and host.endswith('tiktok.com'):
                        app.logger.warning('DKVideo authorized provider invoked for download')
                        try:
                            info=provider.video_metadata(url)
                            f=provider.download_media(info,tmp,fmt,quality)
                        except provider.ProviderError as exc:
                            category=str(exc)
                            app.logger.warning('DKVideo provider result: %s',category)
                            if category in ('size','duration','format','timeout','restricted'):
                                return failure(category,413 if category=='size' else 504 if category=='timeout' else 422)
                            return failure(code,status)
                    else:
                        return failure(code,status)
                else:
                    return failure(code,status)
            size = f.stat().st_size
            if size > LIMIT:
                return failure('size',413)
            if size == 0:
                return failure('unavailable',422)
            # Linux keeps an opened file accessible after unlink. TemporaryDirectory removes
            # the path; Werkzeug closes the file when its response iterable is closed.
            handle = f.open('rb')
            try:
                response = send_file(handle,mimetype='video/mp4' if fmt=='mp4' else 'audio/mpeg',
                                     as_attachment=True,download_name='zavix.'+fmt,conditional=False)
                response.content_length = size
                return response
            except BaseException:
                handle.close()
                raise
        except OSError:
            return failure('service',503)


# The existing /download route continues to enforce its semaphore and rate budget.
server.download_one = download_one

# Preserve the UI and send selected language with each download request.
progress.SCRIPT = progress.SCRIPT.replace("xhr.setRequestHeader('X-Zavix-Progress',key);", "xhr.setRequestHeader('X-Zavix-Progress',key);xhr.setRequestHeader('X-Zavix-Lang',document.documentElement.lang==='en'?'en':'tr');")

@app.after_request
def download_error_labels(response):
    if request.path == '/download' and request.method == 'POST' and response.status_code >= 400:
        try:
            data = response.get_json(silent=True)
            if isinstance(data,dict) and data.get('code') in MESSAGES:
                return response
            code = {400:'invalid',403:'rejected',413:'size',415:'invalid',429:'busy',503:'service',504:'timeout'}.get(response.status_code)
            if code:
                replacement,status = failure(code,response.status_code)
                response.set_data(replacement.get_data())
                response.mimetype = 'application/json'
        except Exception:
            pass
    return response
