"""ZAVIX V10: private, sampled Linux container metrics, no extra packages."""
from optimize import app
import server
import stats
from flask import request, jsonify, make_response
from pathlib import Path
from collections import deque
from threading import Lock
import hmac
import os
import secrets
import time

START = time.monotonic()
LOCK = Lock()
SAMPLES = deque(maxlen=30)
DENIED = deque(maxlen=10)
POLLS = deque(maxlen=60)
ACTIVE = 0
LAST_CPU = None


def text(path):
    try:
        return Path(path).read_text().strip()
    except (OSError, UnicodeError):
        return ''


def number(path):
    try:
        return int(text(path))
    except ValueError:
        return None


def group_paths():
    groups = {}
    for line in text('/proc/self/cgroup').splitlines():
        parts = line.split(':', 2)
        if len(parts) == 3:
            for controller in parts[1].split(','):
                groups[controller] = parts[2].lstrip('/')
    return groups


def container_usage():
    groups = group_paths()
    root = Path('/sys/fs/cgroup')
    mem = limit = cpu_us = cores = None
    if '' in groups:
        path = root / groups['']
        mem = number(path / 'memory.current')
        limit = number(path / 'memory.max')
        try:
            cpu_us = int(dict(line.split() for line in text(path/'cpu.stat').splitlines())['usage_usec'])
        except (ValueError, KeyError):
            pass
        try:
            quota, period = text(path/'cpu.max').split()
            cores = int(quota)/int(period) if int(period)>0 else None
        except (ValueError, ZeroDivisionError):
            pass
    else:
        if 'memory' in groups:
            path = root/'memory'/groups['memory']
            mem = number(path/'memory.usage_in_bytes')
            limit = number(path/'memory.limit_in_bytes')
        if 'cpu' in groups:
            for name in ('cpu,cpuacct','cpuacct,cpu','cpu'):
                path = root/name/groups['cpu']
                q, p = number(path/'cpu.cfs_quota_us'), number(path/'cpu.cfs_period_us')
                if q is not None and q>0 and p and p>0:
                    cores=q/p
                    break
        if 'cpuacct' in groups:
            for name in ('cpu,cpuacct','cpuacct,cpu','cpuacct'):
                value = number(root/name/groups['cpuacct']/'cpuacct.usage')
                if value is not None:
                    cpu_us=value/1000
                    break
    # Do not substitute physical host RAM or CPU limits for container limits.
    if limit is None or not 0 < limit < 2**60:
        mem = limit = None
    if cores is not None and cores <= 0:
        cores = None
    return mem, limit, cpu_us, cores


def snapshot():
    global LAST_CPU
    with LOCK:
        mem, limit, cpu_us, cores = container_usage()
        now = time.monotonic()
        cpu = None
        if cpu_us is not None and cores:
            if LAST_CPU is not None:
                old_time, old_usage, old_cores = LAST_CPU
                if cores != old_cores or cpu_us < old_usage:
                    LAST_CPU = (now,cpu_us,cores)
                elif now-old_time >= 1:
                    cpu = round((cpu_us-old_usage)/1e6/(now-old_time)/cores*100, 1)
                    LAST_CPU = (now,cpu_us,cores)
            else:
                LAST_CPU = (now,cpu_us,cores)
        else:
            LAST_CPU = None
        durations = list(SAMPLES)
        return {'ram_mib':round(mem/1048576,1) if mem is not None else None,
                'ram_limit_mib':round(limit/1048576,1) if limit else None,
                'ram_percent':round(mem/limit*100,1) if mem is not None and limit else None,
                'cpu_percent':cpu, 'cpu_cores':cores,
                'uptime_seconds':int(now-START), 'active_preparations':ACTIVE,
                'last_preparation_seconds':durations[-1] if durations else None,
                'mean_preparation_seconds':round(sum(durations)/len(durations),1) if durations else None,
                'sample_count':len(durations)}


# Track actual server preparation, not device transfer. Existing limiter and
# statistics hooks remain in control. Only successful file preparations count.
_original_download_one = server.download_one

def measured_download_one():
    global ACTIVE
    started=time.monotonic()
    with LOCK:
        ACTIVE+=1
    try:
        result=_original_download_one()
        if getattr(result,'status_code',None)==200 and result.headers.get('Content-Disposition','').lower().startswith('attachment'):
            with LOCK:
                SAMPLES.append(round(time.monotonic()-started,2))
        return result
    finally:
        with LOCK:
            ACTIVE-=1

server.download_one=measured_download_one


def private_response(body, status=200, challenge=False):
    return stats.protected_response(body,status,challenge)


def allowed(bucket, count):
    now=time.monotonic()
    with LOCK:
        while bucket and bucket[0]<=now-60:
            bucket.popleft()
        if len(bucket)>=count:
            return False
        bucket.append(now)
        return True


def authorize():
    password=os.environ.get('ZAVIX_ADMIN_PASSWORD','')
    if len(password)<16:
        return private_response('Not found',404)
    auth=request.authorization
    if not (auth and auth.type=='basic' and hmac.compare_digest((auth.username or '').encode(),b'admin') and hmac.compare_digest((auth.password or '').encode(),password.encode())):
        if not allowed(DENIED,10):
            return private_response('Çok fazla giriş denemesi.',429)
        return private_response('Yetkili giriş gerekli.',401,True)
    if not allowed(POLLS,60):
        response=private_response('Çok fazla ölçüm isteği.',429)
        response.headers['Retry-After']='60'
        return response
    return None


@app.get('/admin/monitor/data')
def monitor_data():
    denied=authorize()
    if denied is not None:
        return denied
    response=jsonify(snapshot())
    response.headers['Cache-Control']='no-store, private'
    response.headers['X-Robots-Tag']='noindex, nofollow'
    return response


CSS='''*{box-sizing:border-box}body{margin:0;background:#100d20;color:#f2edff;font:15px system-ui}main{max-width:760px;margin:auto;padding:20px 14px}a{color:#d9c4ff}h1{color:#c4adff;font-size:28px;margin:14px 0}h2{font-size:16px;margin:0 0 10px}p,small{color:#c8bce4;line-height:1.5}.panel,.tile{background:#201832;border:1px solid #554479;border-radius:16px;padding:15px;margin:12px 0}.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}.tile{margin:0;overflow-wrap:anywhere}.value{display:block;color:#cfb6ff;font-size:24px;font-weight:700;margin:6px 0}progress{width:100%;height:12px;accent-color:#ae83ff}progress[hidden]{display:none}.status{font-weight:700;color:#a4e4c7}button{background:#36264e;color:#eee5ff;border:1px solid #8467ad;border-radius:9px;padding:10px;font:inherit} @media(max-width:330px){.grid{grid-template-columns:1fr}}'''

SCRIPT=r'''(()=>{const e=id=>document.getElementById(id);const known=n=>typeof n==='number'&&Number.isFinite(n);const n=(v,s='')=>known(v)?v.toLocaleString('tr-TR',{maximumFractionDigits:1})+s:'Ölçülemiyor';let timer, busy=false;function bar(id,p){const x=e(id);x.hidden=!known(p);if(known(p))x.value=Math.max(0,Math.min(100,p));}function uptime(v){return known(v)?Math.floor(v/3600)+' sa '+Math.floor(v%3600/60)+' dk '+v%60+' sn':'—';}function schedule(ms){clearTimeout(timer);if(!document.hidden)timer=setTimeout(poll,ms);}async function poll(){if(busy||document.hidden)return;busy=true;let delay=5000;const ac=new AbortController();const timeout=setTimeout(()=>ac.abort(),6000);try{const start=performance.now();const r=await fetch('/admin/monitor/data',{credentials:'same-origin',cache:'no-store',signal:ac.signal});if(r.status===429){delay=60000;throw Error('İstek sınırı; 60 sn sonra tekrar.');}if(r.status===401||r.status===404){delay=60000;throw Error('Yetkili giriş gerekli.');}if(!r.ok)throw Error('Ölçüm alınamadı.');const d=await r.json();const latency=Math.round(performance.now()-start);e('ram').textContent=n(d.ram_mib,' MiB')+(known(d.ram_limit_mib)?' / '+n(d.ram_limit_mib,' MiB'):'');e('ram-pct').textContent=n(d.ram_percent,'%');bar('ram-bar',d.ram_percent);e('cpu').textContent=n(d.cpu_percent,'%');e('quota').textContent=known(d.cpu_cores)?n(d.cpu_cores,' CPU kota'):'CPU kotası ölçülemiyor';bar('cpu-bar',d.cpu_percent);e('active').textContent=n(d.active_preparations);e('latency').textContent=n(latency,' ms');e('uptime').textContent=uptime(d.uptime_seconds);e('last').textContent=known(d.last_preparation_seconds)?n(d.last_preparation_seconds,' sn'):'Henüz kayıt yok';e('mean').textContent=known(d.mean_preparation_seconds)?n(d.mean_preparation_seconds,' sn')+' ('+d.sample_count+' işlem)':'Henüz kayıt yok';const high=(known(d.ram_percent)&&d.ram_percent>=85)||(known(d.cpu_percent)&&d.cpu_percent>=90);e('status').textContent=high?'Çevrimiçi · Kaynak kullanımı yüksek':(!known(d.ram_percent)||!known(d.cpu_percent)?'Çevrimiçi · Bazı ölçümler bekleniyor':'Çevrimiçi');e('updated').textContent='Son ölçüm: '+new Date().toLocaleTimeString('tr-TR');}catch(err){e('status').textContent=err.message==='Failed to fetch'||err.name==='AbortError'?'Ölçüm alınamadı':err.message;e('updated').textContent='Veriler güncel değil; son değerler gösteriliyor.';}finally{clearTimeout(timeout);busy=false;schedule(delay);}}document.addEventListener('visibilitychange',()=>{clearTimeout(timer);if(!document.hidden)poll();});e('refresh').addEventListener('click',()=>{clearTimeout(timer);poll();});poll();})();'''


@app.get('/admin/monitor')
def monitor_page():
    denied=authorize()
    if denied is not None:
        return denied
    nonce=secrets.token_urlsafe(24)
    body='''<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZAVIX Live Monitor</title><style>'''+CSS+'''</style></head><body><main><a href="/admin">← Yönetim paneli</a><h1>ZAVIX LIVE MONITOR</h1><p id="status" class="status">Ölçüm bekleniyor…</p><small id="updated">Yaklaşık 5 saniyede bir güncellenir.</small><div class="panel"><h2>RAM · Container</h2><span class="value" id="ram">—</span><small id="ram-pct">—</small><progress id="ram-bar" max="100" hidden></progress></div><div class="panel"><h2>CPU · Kotaya göre</h2><span class="value" id="cpu">—</span><small id="quota">—</small><progress id="cpu-bar" max="100" hidden></progress></div><div class="grid"><div class="tile">Aktif dosya hazırlama<span class="value" id="active">—</span></div><div class="tile">Ölçüm isteği gidiş-dönüş<span class="value" id="latency">—</span></div><div class="tile">Worker çalışma süresi<span class="value" id="uptime">—</span></div><div class="tile">Son başarılı hazırlama<span class="value" id="last">—</span></div></div><div class="panel"><h2>Son 30 başarılı hazırlama ortalaması</h2><span class="value" id="mean">—</span></div><button id="refresh" type="button">Şimdi ölç</button><p>CPU, ardışık örneklerin farkından ölçülür; ilk ölçümde boş kalabilir. Kısa süreli CPU kullanımı kotanın %100'ünü aşabilir. RAM cgroup toplamını, yanıt süresi tarayıcıdan bu ölçüm isteğinin gidiş-dönüşünü gösterir. Dosya hazırlama süreleri cihaz aktarımını kapsamaz; worker yeniden başladığında sıfırlanır. Geçmiş toplam sayaçlar etkilenmez. Sekme gizlendiğinde sorgulama durur. Ücretsiz sunucu uyuyken sürekli ölçüm yoktur.</p></main><script nonce="'''+nonce+'">'+SCRIPT+'</script></body></html>'
    response=private_response(body)
    response.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-"+nonce+"'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    return response


_original_admin=app.view_functions['admin']

def admin_with_monitor():
    response=make_response(_original_admin())
    if response.status_code==200 and response.mimetype=='text/html':
        html=response.get_data(as_text=True)
        link='<p><a href="/admin/monitor">● Canlı sunucu performansı →</a></p>'
        if '</main>' in html:
            html=html.replace('</main>',link+'</main>',1)
            response.set_data(html)
    return response

app.view_functions['admin']=admin_with_monitor
