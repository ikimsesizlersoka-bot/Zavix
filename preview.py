"""ZAVIX public-video metadata preview; existing download and admin remain unchanged."""
from stats import app
from server import ROUTES, slot, lock, recent
from flask import request, jsonify, Response
from urllib.parse import urlsplit
import json
import math
import re
import subprocess
import sys
import tempfile
import time

X_LINK = re.compile(r'^https://(?:www\.|mobile\.)?(?:x\.com|twitter\.com)(/[A-Za-z0-9_]+/status/[0-9]+)(?:/video/[0-9]+)?/?(?:[?#].*)?$', re.I)
CDNS = ('cdninstagram.com', 'fbcdn.net', 'tiktokcdn.com', 'tiktokcdn-us.com', 'tiktokcdn-eu.com', 'tiktokcdn-eu.net', 'tiktokcdn.net', 'tiktokv.com', 'twimg.com', 'ytimg.com', 'tiktokcdn.com.cn', 'byteoversea.com')


def valid_link(url):
    if not isinstance(url, str) or not url or len(url) > 4000:
        return None
    url = X_LINK.sub(r'https://x.com\1', url.strip())
    try:
        p = urlsplit(url)
        host = (p.hostname or '').lower()
        if (p.scheme == 'https' and not p.username and not p.password
                and p.port in (None, 443) and host in ROUTES
                and re.fullmatch(ROUTES[host], p.path)):
            return url, host
    except ValueError:
        pass
    return None


def thumbnail_url(value):
    if not isinstance(value, str) or len(value) > 4000:
        return None
    try:
        p = urlsplit(value)
        host = (p.hostname or '').lower()
        if (p.scheme == 'https' and not p.username and not p.password
                and p.port in (None, 443) and any(host == x or host.endswith('.' + x) for x in CDNS)):
            return value
    except ValueError:
        pass
    return None


def error(code, status):
    return jsonify(error=code), status


@app.post('/preview')
def video_preview():
    if request.headers.get('Sec-Fetch-Site') == 'cross-site':
        return error('invalid', 403)
    data = request.get_json(silent=True)
    link = valid_link(data.get('url')) if isinstance(data, dict) else None
    if not link:
        return error('invalid', 400)
    url, host = link
    if host.endswith('youtube.com') or host == 'youtu.be':
        return error('youtube', 422)
    if not slot.acquire(blocking=False):
        return error('busy', 429)
    try:
        # Same global request budget as the downloader; no extra worker or queue.
        with lock:
            now = time.monotonic()
            while recent and recent[0] < now - 60:
                recent.popleft()
            if len(recent) >= 5:
                return error('busy', 429)
            recent.append(now)
        cmd = [sys.executable, '-m', 'yt_dlp', '--ignore-config', '--no-playlist',
               '--playlist-items', '1', '--skip-download', '--dump-single-json',
               '--use-extractors', 'default,-generic', '--socket-timeout', '12',
               '--retries', '0', '--extractor-retries', '0', '--no-warnings', '--', url]
        try:
            with tempfile.TemporaryFile() as output:
                with tempfile.TemporaryFile() as errors:
                    result = subprocess.run(cmd, stdout=output, stderr=errors, timeout=30, check=False)
                    errors.seek(max(0,errors.seek(0,2)-65536))
                    diagnostic=errors.read().decode('utf-8','replace').lower()
                if result.returncode or output.tell() > 4 * 1024 * 1024:
                    if any(x in diagnostic for x in ('sign in','login required','private video','http error 403','http error 429','age-restricted','not available in your country')):
                        return error('restricted',422)
                    if host.endswith('tiktok.com') and (result.returncode or output.tell() > 4 * 1024 * 1024):
                        import media_provider as provider
                        if provider.enabled():
                            app.logger.warning('DKVideo authorized provider invoked for preview')
                            try:
                                info=provider.video_metadata(url)
                                return jsonify({k:info[k] for k in ('title','platform','thumbnail','duration','resolutions','kind')})
                            except provider.ProviderError as exc:
                                app.logger.warning('DKVideo preview provider result: %s',str(exc))
                                if str(exc)=='restricted':return error('restricted',422)
                                if str(exc) in ('api_auth','api_subscription','api_endpoint','quota'):return error(str(exc),422)
                    if host in ('instagram.com','www.instagram.com'):
                        # Categorize Instagram errors without exposing URLs or upstream response bodies.
                        category = ('login_required' if any(s in diagnostic for s in ('login','log in','sign in','cookies')) else
                                    'rate_limit' if any(s in diagnostic for s in ('rate limit','429','too many requests')) else
                                    'metadata_missing' if any(s in diagnostic for s in ('metadata','extract','json')) else 'unavailable')
                        app.logger.warning('DKVideo Instagram preview category=%s',category)
                        if category in ('login_required','rate_limit'):
                            return error('restricted',422)
                    return error('unavailable', 422)
                output.seek(0)
                info = json.load(output)
        except subprocess.TimeoutExpired:
            return error('timeout', 504)
        except (OSError, ValueError):
            return error('unavailable', 422)
        if not isinstance(info, dict):
            return error('unavailable', 422)
        if info.get('_type') in ('playlist', 'multi_video'):
            entries = info.get('entries') or []
            info = next((v for v in entries if isinstance(v, dict)), None)
        if not isinstance(info, dict) or info.get('is_live'):
            return error('unavailable', 422)
        sizes = set()
        for f in info.get('formats') or []:
            if not isinstance(f, dict) or f.get('vcodec') == 'none':
                continue
            w, h = f.get('width'), f.get('height')
            if isinstance(w, int) and isinstance(h, int) and 0 < min(w, h) <= 10000:
                sizes.add(min(w, h))
        duration = info.get('duration')
        duration = int(duration) if isinstance(duration, (int, float)) and math.isfinite(duration) and 0 <= duration <= 864000 else None
        platform = 'TikTok' if host.endswith('tiktok.com') else 'Instagram' if host.endswith('instagram.com') else 'X'
        title = info.get('title')
        return jsonify(title=title[:240] if isinstance(title, str) else '',
                       duration=duration, platform=platform,
                       thumbnail=thumbnail_url(info.get('thumbnail')),
                       resolutions=sorted(sizes, reverse=True)[:12])
    finally:
        slot.release()


STYLE = '''<style>
.preview-button{display:none;width:100%;margin:12px 0 0;border:1px solid #8062b1;background:#29213f;color:#eadbff;padding:12px;border-radius:12px;font:inherit;font-weight:700}.preview-button:disabled{opacity:.55}.preview-card{margin-top:12px;padding:12px;border:1px solid #35465e;border-radius:15px;background:#142238;display:grid;grid-template-columns:minmax(0,100px) minmax(0,1fr);gap:12px;align-items:center}.preview-card[hidden]{display:none}.preview-cover{width:100%;aspect-ratio:4/5;object-fit:contain;border-radius:9px;background:#17263c}.preview-cover[hidden]{display:none}.preview-card.no-cover{grid-template-columns:1fr}.preview-title{font-size:14px;line-height:1.4;overflow-wrap:anywhere;margin:5px 0;color:#f1f5f9}.preview-meta,.preview-message{font-size:12px;line-height:1.5;color:#aabbd0;overflow-wrap:anywhere}.preview-message:empty{display:none}.preview-message{margin-top:8px}
</style>'''
HTML = '''<button type="button" class="preview-button" id="preview-button" hidden>Video önizle</button>
<div id="preview-message" class="preview-message" role="status" aria-live="polite"></div>
<section id="preview-card" class="preview-card" hidden aria-label="Video preview"><img id="preview-cover" class="preview-cover" referrerpolicy="no-referrer" alt="" hidden><div><div id="preview-platform" class="preview-meta"></div><strong id="preview-title" class="preview-title"></strong><div id="preview-duration" class="preview-meta"></div><div id="preview-quality" class="preview-meta"></div></div></section>'''
SCRIPT = '''<script>
(()=>{
const get=id=>document.getElementById(id), input=get('url'), btn=get('preview-button'), card=get('preview-card'), cover=get('preview-cover'), msg=get('preview-message');
if(!input||!btn||!card)return;
const words={tr:{button:'Video önizle',loading:'Video bilgileri alınıyor…',invalid:'Geçerli bir video bağlantısı gir.',busy:'Sunucu yoğun. Biraz sonra tekrar dene.',unavailable:'Önizleme alınamadı. İndirmeyi ayrıca deneyebilirsin.',timeout:'Önizleme zaman aşımına uğradı.',youtube:'YouTube önizlemesi şu anda kısıtlı.',title:'Başlık bilgisi yok',duration:'Süre',quality:'Bildirilen çözünürlükler',unknown:'Bilinmiyor'},en:{button:'Preview video',loading:'Fetching video details…',invalid:'Enter a valid video link.',busy:'Server busy. Try again shortly.',unavailable:'Preview unavailable. You can still try downloading.',timeout:'Preview timed out.',youtube:'YouTube preview is currently limited.',title:'Title unavailable',duration:'Duration',quality:'Reported resolutions',unknown:'Unknown'}};
const t=k=>(words[document.documentElement.lang]||words.tr)[k]||k;
let state='',info=null,pending=false,version=0,source='';
function render(){btn.textContent=t(pending?'loading':'button');btn.disabled=pending||input.disabled;msg.textContent=state?t(state):'';card.hidden=!info;if(!info)return;get('preview-platform').textContent=info.platform;get('preview-title').textContent=info.title||t('title');const d=info.duration;get('preview-duration').textContent=t('duration')+': '+(Number.isFinite(d)?Math.floor(d/60)+':'+String(d%60).padStart(2,'0'):t('unknown'));get('preview-quality').textContent=t('quality')+': '+(info.resolutions.length?info.resolutions.map(n=>n+'p').join(' · '):t('unknown'));}
function clear(){version++;info=null;state='';pending=false;cover.hidden=true;cover.removeAttribute('src');render();}
let debounce; function schedule(){clearTimeout(debounce);clear();const u=input.value.trim();if(!/^https:\/\//i.test(u))return;try{const p=new URL(u);if(!['www.tiktok.com','vm.tiktok.com','vt.tiktok.com','www.instagram.com','instagram.com','x.com','twitter.com','www.x.com','www.twitter.com','mobile.x.com','mobile.twitter.com','www.youtube.com','youtube.com','m.youtube.com','youtu.be'].includes(p.hostname)||p.pathname==='/')return;}catch{return;}debounce=setTimeout(()=>btn.click(),650);} input.addEventListener('input',schedule);get('paste')?.addEventListener('click',()=>{setTimeout(()=>{if(input.value.trim()!==source&&!pending)schedule()},500)});
cover.addEventListener('error',()=>{cover.hidden=true;card.classList.add('no-cover')});
btn.addEventListener('click',async()=>{
 if(pending||input.disabled)return;const url=input.value.trim();if(!url){state='invalid';render();return;}
 clear();const current=version;source=url;pending=true;render();const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),38000);
 try{const res=await fetch('/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url}),signal:controller.signal});const data=await res.json();if(current!==version||input.value.trim()!==source)return;if(!res.ok){state=Object.hasOwn(words.tr,data.error)?data.error:'unavailable';return;}info=data;card.classList.toggle('no-cover',!data.thumbnail);if(data.thumbnail){cover.src=data.thumbnail;cover.hidden=false;}}
 catch(e){if(current===version)state=e.name==='AbortError'?'timeout':'unavailable';}
 finally{clearTimeout(timer);if(current===version){pending=false;render();}}
});
new MutationObserver(render).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
new MutationObserver(render).observe(input,{attributes:true,attributeFilter:['disabled']});
render();
})();
</script>'''

_original_home = app.view_functions['home']

def preview_home():
    response = _original_home()
    html = response.get_data(as_text=True)
    marker = '<div class="choices">'
    if marker not in html or 'id="preview-button"' in html:
        return response
    html = html.replace('</head>', STYLE + '</head>', 1).replace(marker, HTML + marker, 1).replace('</body>', SCRIPT + '</body>', 1)
    response.set_data(html)
    return response

app.view_functions['home'] = preview_home
