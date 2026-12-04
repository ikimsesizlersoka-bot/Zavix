"""ZAVIX real download progress; keeps preview, PWA and statistics layers."""
from preview import app
from flask import request, jsonify
from contextlib import contextmanager
import math
import re
import subprocess
import threading
import time

_states = {}
_lock = threading.Lock()
_token = re.compile(r'^[a-f0-9]{32}$')


def update(key, **values):
    with _lock:
        now = time.monotonic()
        for k in list(_states):
            if now - _states[k]['updated'] > 180:
                del _states[k]
        if key not in _states and len(_states) >= 128:
            del _states[min(_states, key=lambda k: _states[k]['updated'])]
        _states[key] = dict(values, updated=now)


def number(s):
    try:
        n = float(s)
        return n if math.isfinite(n) and 0 <= n <= 10**12 else None
    except (TypeError, ValueError):
        return None


def read_progress(pipe, key):
    for line in pipe:
        line = line.strip()
        if line.startswith('ZAVIX_POST'):
            update(key, phase='processing')
        elif line.startswith('ZAVIX_DL|'):
            fields = line.split('|')
            if len(fields) != 7:
                continue
            done, total, estimated, speed, eta = map(number, fields[1:6])
            if fields[6] == 'finished':
                update(key, phase='processing')
            else:
                update(key, phase='source', done=done, total=total or estimated,
                       estimated=not bool(total) and bool(estimated), speed=speed, eta=eta)


@contextmanager
def tracked_popen(cmd, **kwargs):
    """Drop-in context manager for the existing downloader subprocess."""
    key = request.headers.get('X-Zavix-Progress', '')
    if not _token.fullmatch(key):
        with subprocess.Popen(cmd, **kwargs) as proc:
            yield proc
        return
    update(key, phase='preparing')
    cmd = [v for v in cmd if v != '--no-progress']
    # All options go before the end-of-options marker; preserve URL validation.
    at = cmd.index('--')
    cmd[at:at] = ['--progress', '--newline', '--progress-template',
                  'download:ZAVIX_DL|%(progress.downloaded_bytes)s|%(progress.total_bytes)s|%(progress.total_bytes_estimate)s|%(progress.speed)s|%(progress.eta)s|%(progress.status)s',
                  '--progress-template', 'postprocess:ZAVIX_POST']
    kwargs.update(stdout=subprocess.PIPE, text=True, encoding='utf-8', errors='replace', bufsize=1)
    with subprocess.Popen(cmd, **kwargs) as proc:
        reader = threading.Thread(target=read_progress, args=(proc.stdout, key), daemon=True)
        reader.start()
        try:
            yield proc
        finally:
            reader.join(timeout=2)
            update(key, phase='processing')


@app.get('/download-progress/<key>')
def get_download_progress(key):
    if not _token.fullmatch(key) or request.headers.get('Sec-Fetch-Site') == 'cross-site':
        return jsonify(error='invalid'), 400
    with _lock:
        state = _states.get(key)
        data = {k:v for k,v in state.items() if k != 'updated'} if state and time.monotonic()-state['updated'] <= 180 else {'phase':'preparing'}
    response = jsonify(data)
    response.headers['Cache-Control'] = 'no-store, private'
    return response


STYLE = '''<style>
#real-progress{margin:14px 0 4px;padding:12px;background:#221a35;border:1px solid #614b8a;border-radius:12px;color:#eee5ff;font-size:13px}#real-progress[hidden]{display:none}#real-progress-label{display:flex;justify-content:space-between;gap:10px;font-weight:700}#real-progress-bar{width:100%;height:10px;accent-color:#ad83ff;margin:9px 0}#real-progress-meta{color:#c9b8e7;line-height:1.5;overflow-wrap:anywhere}
</style>'''
HTML = '''<div id="real-progress" hidden><div id="real-progress-label"><span id="real-phase"></span><span id="real-percent"></span></div><progress id="real-progress-bar" max="100" aria-label="Download progress"></progress><div id="real-progress-meta"></div></div>'''
SCRIPT = r'''<script>
(()=>{
const el=id=>document.getElementById(id), form=el('form'), box=el('real-progress'), bar=el('real-progress-bar');
if(!form||!box||typeof say!=='function'||typeof translate!=='function')return;
const words={tr:{preparing:'Video bilgileri alınıyor…',source:'Sunucuya indiriliyor (mevcut parça)',processing:'Dosya hazırlanıyor / birleştiriliyor…',transfer:'Telefona aktarılıyor…',received:'Dosya alındı',unknown:'Toplam boyut henüz bilinmiyor',estimate:'Tahmini',left:'kaldı',seconds:'sn'},en:{preparing:'Fetching video details…',source:'Downloading to server (current track)',processing:'Preparing / merging file…',transfer:'Transferring to device…',received:'File received',unknown:'Total size not known yet',estimate:'Estimated',left:'remaining',seconds:'s'}};
let display={phase:'preparing'};
const finite=x=>typeof x==='number'&&Number.isFinite(x)&&x>=0;
const mb=x=>(x/1048576).toFixed(1)+' MiB';
function render(){const w=words[document.documentElement.lang]||words.tr,d=display;el('real-phase').textContent=w[d.phase]||w.preparing;const known=finite(d.done)&&finite(d.total)&&d.total>0;let p=known?Math.min(d.phase==='received'?100:99,Math.floor(d.done/d.total*100)):null;if(d.phase==='received')p=100;if(p===null)bar.removeAttribute('value');else bar.value=p;el('real-percent').textContent=p===null?'':(d.estimated?'≈ ':'')+p+'%';const parts=[];if(finite(d.done))parts.push(mb(d.done)+(known?' / '+mb(d.total):' · '+w.unknown));if(d.estimated)parts.push(w.estimate);if(finite(d.speed)&&d.speed>0)parts.push(mb(d.speed)+'/s');if(finite(d.eta))parts.push(Math.ceil(d.eta)+' '+w.seconds+' '+w.left);el('real-progress-meta').textContent=parts.join(' · ');}
function show(d){display=d;box.hidden=false;render();}
new MutationObserver(render).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
form.onsubmit=async e=>{
 e.preventDefault();if(busy)return;
 if(location.protocol==='file:'||location.hostname.endsWith('.github.io')){say('Bu sayfa tasarım önizlemesidir. İndirme için zavix.onrender.com adresini aç.');return;}
 const fmt=el('format').value,quality=el('quality').value,btn=el('go');
 const key=Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('');
 busy=true;[btn,el('format'),el('quality'),el('url'),el('paste')].forEach(x=>x.disabled=true);el('progress').hidden=true;btn.textContent=translate('Hazırlanıyor…');say('Video işleniyor. Bu işlem bağlantıya göre değişebilir.');show({phase:'preparing'});
 let active=true,transfer=false,timer,started=0,success=false;
 async function poll(){if(!active||transfer)return;try{const r=await fetch('/download-progress/'+key,{cache:'no-store',signal:AbortSignal.timeout?AbortSignal.timeout(3500):undefined});if(r.ok){const d=await r.json();if(active&&!transfer)show(d);}}catch{}finally{if(active&&!transfer)timer=setTimeout(poll,1500);}}
 timer=setTimeout(poll,1000);
 try{
   const xhr=new XMLHttpRequest();xhr.open('POST','/download');xhr.responseType='blob';xhr.timeout=145000;xhr.setRequestHeader('Content-Type','application/json');xhr.setRequestHeader('X-Zavix-Progress',key);
   const blob=await new Promise((resolve,reject)=>{
     xhr.onprogress=ev=>{if(xhr.status!==200)return;transfer=true;clearTimeout(timer);if(!started)started=performance.now();const total=ev.lengthComputable?ev.total:null;const speed=ev.loaded/Math.max(.25,(performance.now()-started)/1000);show({phase:'transfer',done:ev.loaded,total,speed,eta:total&&speed>0?Math.max(0,(total-ev.loaded)/speed):null});};
     xhr.onload=async()=>{if(xhr.status>=200&&xhr.status<300&&xhr.response&&xhr.response.size){resolve(xhr.response);return;}let msg;try{msg=JSON.parse(await xhr.response.text()).error}catch{}reject(Error(msg||'Video indirilemedi.'));};
     xhr.onerror=()=>reject(Error('Sunucuya bağlanılamadı.'));xhr.ontimeout=()=>reject(Error('İndirme zaman aşımına uğradı.'));xhr.onabort=()=>reject(Error('Video indirilemedi.'));
     xhr.send(JSON.stringify({url:el('url').value,format:fmt,quality}));
   });
   transfer=true;const href=URL.createObjectURL(blob),a=document.createElement('a');a.href=href;a.download='zavix.'+fmt;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(href),60000);show({phase:'received',done:blob.size,total:blob.size});success=true;say('Dosya tarayıcının indirme yöneticisine gönderildi.');
 }catch(err){say(err.message||'Sunucuya bağlanılamadı.');}
 finally{active=false;clearTimeout(timer);if(!success)box.hidden=true;el('format').disabled=false;el('quality').disabled=el('format').value==='mp3';el('url').disabled=false;el('paste').disabled=false;busy=false;btn.disabled=false;btn.textContent=translate('↓  İndir');}
};
})();
</script>'''

_original_home = app.view_functions['home']


def progress_home():
    response = _original_home()
    html = response.get_data(as_text=True)
    marker = '<div class="status" id="status"'
    if marker in html and 'id="real-progress"' not in html:
        html = html.replace('</head>', STYLE + '</head>', 1).replace(marker, HTML + marker, 1).replace('</body>', SCRIPT + '</body>', 1)
        response.set_data(html)
    return response


app.view_functions['home'] = progress_home
