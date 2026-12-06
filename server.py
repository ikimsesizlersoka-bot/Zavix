from flask import Flask, request, jsonify, send_file
from pathlib import Path
from urllib.parse import urlsplit
import subprocess, tempfile, sys, io, os, re, threading, time, signal
from collections import deque

ROOT = Path(__file__).resolve().parent
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 8192
# Small, deliberately limited trial service; no accounts or private media.
ROUTES = {
    'www.youtube.com': r'/(?:watch|shorts/[A-Za-z0-9_-]+)',
    'youtube.com': r'/(?:watch|shorts/[A-Za-z0-9_-]+)',
    'm.youtube.com': r'/(?:watch|shorts/[A-Za-z0-9_-]+)',
    'youtu.be': r'/[A-Za-z0-9_-]+',
    'www.tiktok.com': r'/@[A-Za-z0-9_.-]+/(?:video|photo)/[0-9]+',
    'vm.tiktok.com': r'/[A-Za-z0-9]+/?',
    'vt.tiktok.com': r'/[A-Za-z0-9]+/?',
    'www.instagram.com': r'/(?:reel|p)/[A-Za-z0-9_-]+/?',
    'instagram.com': r'/(?:reel|p)/[A-Za-z0-9_-]+/?',
    'x.com': r'/[A-Za-z0-9_]+/status/[0-9]+',
    'twitter.com': r'/[A-Za-z0-9_]+/status/[0-9]+',
}
slot = threading.BoundedSemaphore(1)
lock = threading.Lock()
recent = deque()

@app.get('/health')
def health():
    return jsonify(status='ok')

@app.get('/')
def home():
    return send_file(ROOT / 'index.html')

@app.post('/download')
def download():
    # Reject cross-origin browser requests; not a substitute for authentication.
    if request.headers.get('Sec-Fetch-Site') == 'cross-site':
        return jsonify(error='İstek reddedildi.'), 403
    with lock:
        now = time.monotonic()
        while recent and recent[0] < now - 60:
            recent.popleft()
        if len(recent) >= 5:
            return jsonify(error='Deneme sunucusu yoğun. Biraz sonra tekrar dene.'), 429
        recent.append(now)
    if not slot.acquire(blocking=False):
        return jsonify(error='Başka bir video işleniyor. Biraz sonra tekrar dene.'), 429
    try:
        return download_one()
    finally:
        slot.release()

def download_one():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify(error='Geçersiz istek.'), 400
    url = data.get('url', '')
    if not isinstance(url, str) or len(url) > 4000:
        return jsonify(error='Geçersiz bağlantı.'), 400
    try:
        url = re.sub(r'^https://(?:www\.|mobile\.)?(?:x\.com|twitter\.com)(/[A-Za-z0-9_]+/status/[0-9]+)(?:/video/[0-9]+)?/?(?:[?#].*)?$', r'https://x.com\1', url.strip(), flags=re.I); p = urlsplit(url.strip())
        host = (p.hostname or '').lower()
        valid = p.scheme == 'https' and not p.username and not p.password and p.port in (None,443) and host in ROUTES and re.fullmatch(ROUTES[host], p.path) is not None
    except ValueError:
        valid = False
    if not valid:
        return jsonify(error='Desteklenen bir platformun HTTPS video bağlantısını gir.'), 400
    fmt = data.get('format')
    quality = data.get('quality')
    if fmt not in ('mp4','mp3') or quality not in ('best','1080','720','480'):
        return jsonify(error='Geçersiz format veya kalite.'), 400
    with tempfile.TemporaryDirectory(prefix='zavix-') as tmp:
        output = str(Path(tmp)/'video.%(ext)s')
        cmd = [sys.executable,'-m','yt_dlp','--ignore-config','--no-playlist','--playlist-items','1','--max-filesize','60M','--match-filter','duration <=? 300 & !is_live','--use-extractors','default,-generic','--socket-timeout','20','--retries','1','--no-progress','-o',output]
        if fmt == 'mp3':
            cmd += ['-x','--audio-format','mp3','--audio-quality','0']
        else:
            lim = ''; cmd.extend(['-S', 'res:'+quality] if quality != 'best' else [])
            cmd += ['-f',f'bv*{lim}[ext=mp4]+ba[ext=m4a]/b{lim}[ext=mp4]','--merge-output-format','mp4']
        try:
            with subprocess.Popen(cmd+['--',url.strip()], stdout=None, stderr=None, start_new_session=True) as proc:
                try:
                    proc.wait(timeout=100)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
                    return jsonify(error='İndirme zaman aşımına uğradı.'), 504
                result_code = proc.returncode
        except OSError:
            return jsonify(error='İndirme sistemi başlatılamadı.'), 503
        f = Path(tmp)/('video.'+fmt)
        if result_code or not f.is_file():
            return jsonify(error='Video alınamadı. Bağlantıyı, erişim iznini, FFmpeg ve yt-dlp kurulumunu kontrol et.'), 422
        if f.stat().st_size > 60*1024*1024:
            return jsonify(error='Dosya 60 MB sınırını aşıyor.'), 413
        return send_file(io.BytesIO(f.read_bytes()),mimetype='video/mp4' if fmt=='mp4' else 'audio/mpeg',as_attachment=True,download_name='zavix.'+fmt)

if __name__ == '__main__':
    app.run(host='0.0.0.0',port=int(os.environ.get('PORT','10000')),debug=False,threaded=False)
