"""Private DKVideo bridge to our independently hosted GPU; no paid fallback."""
from __future__ import annotations
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from uuid import UUID

BASE = "/studio-beta/story/local"
MAX_JSON = 65536

class WorkerError(Exception):
    def __init__(self, message, code=502):
        self.message, self.code = message, code
        super().__init__(message)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class WorkerClient:
    def __init__(self, base_url: str, token: str):
        url = urllib.parse.urlsplit(base_url.strip().rstrip("/"))
        if (url.scheme != "https" and not (url.scheme == "http" and url.hostname in ("127.0.0.1", "::1", "localhost"))) or (
                not url.hostname or url.username or url.password or url.query or url.fragment):
            raise WorkerError("GPU adresi HTTPS olmalı.", 503)
        if len(token) < 32:
            raise WorkerError("GPU bağlantı anahtarı ayarlanmadı.", 503)
        self.base_url = url.geturl()
        self.token = token
        self.opener = urllib.request.build_opener(NoRedirect)

    @classmethod
    def configured(cls):
        if os.getenv("DKVIDEO_GPU_ENABLED", "0") != "1":
            raise WorkerError("Kendi GPU sunucumuz henüz etkin değil.", 503)
        return cls(os.getenv("DKVIDEO_GPU_URL", ""), os.getenv("DKVIDEO_GPU_TOKEN", ""))

    def open(self, path, payload=None, extra_headers=None):
        headers = {"Authorization": "Bearer " + self.token, "Accept": "application/json"}
        if extra_headers:
            headers.update(extra_headers)
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        try:
            return self.opener.open(urllib.request.Request(self.base_url + path, data=data, headers=headers), timeout=15)
        except urllib.error.HTTPError as exc:
            code = exc.code
            detail = ""
            try:
                value = json.loads(exc.read(MAX_JSON))
                if isinstance(value.get("detail"), str):
                    detail = value["detail"][:200]
            except Exception:
                pass
            finally:
                exc.close()
            if code == 401:
                raise WorkerError("GPU bağlantı anahtarları uyuşmuyor.", 503)
            if code in (400, 404, 409, 416, 422, 429, 503):
                raise WorkerError(detail or "GPU isteği tamamlanamadı.", code)
            raise WorkerError("GPU sunucusu isteği tamamlayamadı.", 502)
        except (OSError, ValueError, urllib.error.URLError):
            raise WorkerError("GPU sunucusuna bağlanılamadı.", 503) from None

    def json(self, path, payload=None):
        with self.open(path, payload) as response:
            try:
                raw = response.read(MAX_JSON + 1)
                if len(raw) > MAX_JSON:
                    raise ValueError()
                obj = json.loads(raw)
                if not isinstance(obj, dict):
                    raise ValueError()
                return obj
            except (ValueError, OSError):
                raise WorkerError("GPU yanıtı okunamadı.", 502) from None

def safe_id(value):
    try:
        job = UUID(str(value))
        if job.version != 4 or str(job) != str(value):
            raise ValueError()
        return str(job)
    except (ValueError, TypeError, AttributeError):
        raise WorkerError("Geçersiz üretim kimliği.", 400) from None

def register_local_video(app, owner_check, csrf_ok, terms_check):
    from flask import request, Response, make_response

    def answer(data, status=200):
        r = make_response(data, status)
        r.headers["Cache-Control"] = "private, no-store, max-age=0"
        r.headers["Vary"] = "Cookie"
        return r

    def failed(exc):
        return answer({"error": exc.message}, exc.code)

    def owner():
        if not owner_check():
            raise WorkerError("Yalnızca proje sahibi.", 403)

    def post_data():
        owner()
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not csrf_ok(data.get("csrf", "")):
            raise WorkerError("Oturum doğrulaması başarısız. Sayfayı yenileyin.", 403)
        return data

    @app.get(BASE + "/health")
    def local_gpu_health():
        try:
            owner()
            return answer(WorkerClient.configured().json("/health"))
        except WorkerError as exc:
            if exc.code == 403:
                return failed(exc)
            return answer({"ready": False, "message": exc.message, "durations": [5,10,15,30], "fps":16})

    @app.post(BASE + "/jobs")
    def local_gpu_submit():
        try:
            data = post_data()
            try:
                accepted = terms_check()
            except Exception:
                raise WorkerError("Onay sistemi şu an kullanılamıyor.", 503) from None
            if not accepted or data.get("consent") is not True:
                raise WorkerError("Kullanım koşulları ve GPU üretim onayı gerekli.", 400)
            job = safe_id(data.get("request_id"))
            # Validate all settings locally before anything reaches the GPU.
            prompt = data.get("prompt")
            if not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= 2000:
                raise WorkerError("Geçerli bir video tarifi yazın.", 400)
            choices = {"language": ("tr","en"), "style": ("Gerçekçi","Sinematik","Anime","3D","Çizgi film"),
                       "motion": ("normal","slow","fast"), "ratio": ("9:16","16:9","1:1","4:5"),
                       "duration": (5,10,15,30)}
            payload = {"request_id": job, "prompt": prompt.strip()}
            for key, options in choices.items():
                value = data.get(key)
                if value not in options or (key == "duration" and (type(value) is not int)):
                    raise WorkerError("Geçersiz video ayarı.", 400)
                payload[key] = value
            return answer(WorkerClient.configured().json("/jobs", payload), 202)
        except WorkerError as exc:
            return failed(exc)

    @app.get(BASE + "/jobs/<job_id>")
    def local_gpu_status(job_id):
        try:
            owner()
            return answer(WorkerClient.configured().json("/jobs/" + safe_id(job_id)))
        except WorkerError as exc:
            return failed(exc)

    @app.post(BASE + "/jobs/<job_id>/cancel")
    def local_gpu_cancel(job_id):
        try:
            post_data()
            return answer(WorkerClient.configured().json("/jobs/" + safe_id(job_id) + "/cancel", {}))
        except WorkerError as exc:
            return failed(exc)

    @app.get(BASE + "/jobs/<job_id>/video")
    def local_gpu_video(job_id):
        try:
            owner()
            job = safe_id(job_id)
            extra = {"Accept": "video/mp4"}
            requested = request.headers.get("Range")
            if requested:
                if not re.fullmatch(r"bytes=(?:[0-9]+-[0-9]*|-[0-9]+)", requested):
                    raise WorkerError("Geçersiz video aralığı.", 416)
                extra["Range"] = requested
            upstream = WorkerClient.configured().open("/jobs/" + job + "/video", extra_headers=extra)
            if upstream.headers.get_content_type() != "video/mp4":
                upstream.close()
                raise WorkerError("Geçerli video alınamadı.")
            def stream():
                try:
                    while chunk := upstream.read(65536):
                        yield chunk
                finally:
                    upstream.close()
            response = Response(stream(), status=upstream.status, mimetype="video/mp4")
            for field in ("Content-Length", "Content-Range", "Accept-Ranges"):
                if field in upstream.headers:
                    response.headers[field] = upstream.headers[field]
            response.headers["Cache-Control"] = "private, no-store"
            response.headers["Content-Disposition"] = 'inline; filename="dkvideo-' + job + '.mp4"'
            response.call_on_close(upstream.close)
            return response
        except WorkerError as exc:
            return failed(exc)

LOCAL_CSS = """
#dktv .local-status{border:1px solid var(--dk-line);border-radius:10px;background:var(--dk-card);padding:10px;display:grid;gap:6px}
#dktv .local-status progress{width:100%;height:8px;accent-color:#aaa}
#dktv .local-status progress[hidden],#dktv [hidden]{display:none!important}
#dktv .local-actions{display:flex;gap:8px;align-items:center}
#dktv .local-actions button{flex:1;min-width:0}
#dktv .tv-preview video{display:block;max-height:430px;background:#111}
#dktv .local-download{display:block;text-align:center;padding:9px;border:1px solid var(--dk-line);border-radius:8px}
#dktv .local-legacy{font-size:12px;text-align:center;color:var(--dk-sub)}
"""
LOCAL_HTML = '''
<main id="dktv"><header><a href="/studio-beta/create" aria-label="Geri dön">‹</a><h1>Metinden video</h1></header>
<div class="tv-preview">
  <div id="tv-placeholder" style="display:grid;justify-items:center;gap:8px">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M3 8h18v13H3zM3 8l2-5 16 2-2 3M8 4l3 4m3-3 3 3M10 12l5 3-5 3z"/></svg>
    <span>Video önizleme alanı</span></div>
  <video id="tv-result" controls playsinline preload="metadata" hidden></video>
</div>
<a id="tv-save" class="local-download" download hidden>Videoyu indir</a>
<div class="local-status">
  <strong>DKVideo · Yerel Wan 2.1 motoru</strong>
  <small id="tv-health" role="status">GPU bağlantısı kontrol ediliyor…</small>
  <button id="tv-check" type="button">GPU bağlantısını kontrol et</button>
  <progress id="tv-progress" value="0" max="100" hidden></progress>
  <small id="tv-status" role="status" aria-live="polite"></small>
</div>
<div><label for="tv-prompt">Video açıklaması</label>
<textarea id="tv-prompt" maxlength="2000" placeholder="Oluşturmak istediğiniz videoyu tarif edin…"></textarea>
<small id="tv-count">0 / 2000</small></div>
<div class="tv-pair">
  <div><label for="tv-language">Komut dili</label><select id="tv-language"><option value="tr">Türkçe</option><option value="en">İngilizce</option></select></div>
  <div><label for="tv-style">Video tarzı</label><select id="tv-style"><option>Gerçekçi</option><option>Sinematik</option><option>Anime</option><option>3D</option><option>Çizgi film</option></select></div>
</div>
<div><label for="tv-motion">Hareket hızı</label><select id="tv-motion"><option value="normal">Normal</option><option value="slow">Ağır çekim</option><option value="fast">Hızlı</option></select></div>
<fieldset><legend>Görüntü oranı</legend><div class="tv-ratios">''' + "".join(
    f'<label><input type="radio" name="tv-ratio" value="{r}"{" checked" if r=="9:16" else ""}><svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><rect x="{(32-w)/2}" y="{(32-h)/2}" width="{w}" height="{h}" rx="2"/></svg>{r}</label>'
    for r,w,h in [("9:16",14,25),("16:9",25,14),("1:1",21,21),("4:5",19,24)]
) + '''</div></fieldset>
<div class="tv-pair">
  <div><label for="tv-duration">Süre</label><select id="tv-duration"><option value="5">5 sn</option><option value="10">10 sn</option><option value="15">15 sn</option><option value="30">30 sn</option></select></div>
  <div><label for="tv-quality">Kalite</label><select id="tv-quality" disabled><option>480p sınıfı</option></select></div>
</div>
<small id="tv-duration-note">Tek sahne · 5 saniye</small>
<small>Komut kendi GPU sunucumuza gönderilir. Otomatik harici ücretli API kullanılmaz. Uzun videolarda sahneler arasında kesme olabilir.</small>
<label class="tv-consent-row"><input id="tv-consent" type="checkbox">Bu video için kendi GPU altyapımızın kullanılmasını onaylıyorum.</label>
<div class="local-actions"><button id="tv-go" type="button" disabled>Video oluştur</button><button id="tv-cancel" type="button" hidden>İptal et</button></div>
<a class="local-legacy" href="/studio-beta/story?motor=magic">Önceki Magic Hour kredi testi</a>
<input type="hidden" id="tv-csrf" value="__LOCAL_CSRF__">
</main>'''

LOCAL_JS = r"""
(()=>{
const e=id=>document.getElementById(id),prompt=e('tv-prompt'),go=e('tv-go'),cancel=e('tv-cancel'),check=e('tv-check'),
health=e('tv-health'),status=e('tv-status'),bar=e('tv-progress'),consent=e('tv-consent'),video=e('tv-result'),save=e('tv-save');
const api='/studio-beta/story/local',key='dkvideo_local_job_v1';
let ready=false,busy=false,job=null,timer=null,polling=false;
const csrf=()=>e('tv-csrf').value;
function persist(id){try{id?sessionStorage.setItem(key,id):sessionStorage.removeItem(key)}catch{}}
function remembered(){try{return sessionStorage.getItem(key)}catch{return null}}
function update(){
 e('tv-count').textContent=prompt.value.length+' / 2000';
 const seconds=Number(e('tv-duration').value);
 e('tv-duration-note').textContent=seconds===5?'Tek sahne · 5 saniye':seconds/5+' ayrı sahne · toplam '+seconds+' saniye';
 go.disabled=busy||!ready||!prompt.value.trim()||!consent.checked;
 cancel.hidden=!busy||!job;
 for(const id of ['tv-prompt','tv-language','tv-style','tv-motion','tv-duration','tv-consent'])e(id).disabled=busy;
 for(const radio of document.querySelectorAll('input[name="tv-ratio"]'))radio.disabled=busy;
}
async function request(path,body){
 const options={credentials:'same-origin',cache:'no-store',signal:AbortSignal.timeout(25000)};
 if(body!==undefined){options.method='POST';options.headers={'Content-Type':'application/json'};options.body=JSON.stringify(body)}
 const r=await fetch(api+path,options);let d;try{d=await r.json()}catch{d={error:'Sunucu yanıtı okunamadı.'}};
 if(!r.ok){const err=Error(d.error||'İşlem tamamlanamadı.');err.code=r.status;throw err}return d
}
async function inspect(){
 check.disabled=true;
 try{const d=await request('/health');ready=d.ready===true;health.textContent=d.message||'GPU durumu alınamadı.'}
 catch(x){ready=false;health.textContent=x.message}
 finally{check.disabled=false;update()}
}
function next(ms=3000){clearTimeout(timer);timer=setTimeout(poll,ms)}
function end(message,keepId=null){clearTimeout(timer);busy=false;job=null;persist(keepId);status.textContent=message;update()}
function showVideo(id,d){
 const url=api+'/jobs/'+encodeURIComponent(id)+'/video';
 save.href=url;save.download='dkvideo-'+id+'.mp4';save.hidden=false;
 const meta=d.video||{};
 const label='Video hazır · '+(meta.duration??d.duration_requested)+' sn · '+(meta.width??'')+' × '+(meta.height??'')+' · '+(meta.fps??16)+' FPS';
 end(label,id);bar.hidden=false;bar.value=100;video.hidden=false;e('tv-placeholder').hidden=true;
 video.onloadedmetadata=()=>{video.defaultPlaybackRate=1;video.playbackRate=1;status.textContent=label};
 video.onerror=()=>{status.textContent=label+' · Önizleme açılamadı; indirme bağlantısını kullanın.'};
 try{video.src=url;video.load()}catch{status.textContent=label+' · Önizleme açılamadı.'}
}
async function poll(){
 if(polling||!job)return;polling=true;const id=job;
 try{
 const d=await request('/jobs/'+encodeURIComponent(id));if(id!==job)return;
 if(d.status==='succeeded'){showVideo(id,d);return}
 if(['failed','canceled'].includes(d.status)){bar.hidden=true;end(d.phase||'Üretim sonlandı.');return}
 bar.hidden=false;bar.value=Math.max(0,Math.min(99,Number(d.progress)||0));status.textContent=(d.phase||'Hazırlanıyor')+' · %'+bar.value;next()
 }catch(x){
 if(x.code===404){bar.hidden=true;end('Üretim bulunamadı. Yeni video oluşturabilirsiniz.');return}
 if(x.code===403){status.textContent='Oturum doğrulaması gerekiyor. Sayfayı yenileyin.';return}
 status.textContent='Bağlantı bekleniyor. Yeni üretim başlatılmadı.';next(5000)
 }finally{polling=false}
}
go.onclick=async()=>{
 if(busy||go.disabled)return;
 const id=crypto.randomUUID?crypto.randomUUID():Array.from(crypto.getRandomValues(new Uint8Array(16)),(x,i)=>(i===6?(x&15)|64:i===8?(x&63)|128:x).toString(16).padStart(2,'0')).join('').replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/,'$1-$2-$3-$4-$5');job=id;busy=true;persist(id);bar.hidden=false;bar.value=0;save.hidden=true;video.hidden=true;
 video.pause();video.removeAttribute('src');video.load();e('tv-placeholder').hidden=false;update();
 const data={request_id:id,csrf:csrf(),consent:true,prompt:prompt.value.trim(),language:e('tv-language').value,
 style:e('tv-style').value,motion:e('tv-motion').value,duration:Number(e('tv-duration').value),
 ratio:document.querySelector('input[name="tv-ratio"]:checked').value};
 try{status.textContent='Üretim isteği gönderiliyor…';await request('/jobs',data);next(0)}
 catch(x){
   if(x.code&&x.code<500){bar.hidden=true;end(x.message)}
   else{status.textContent='İstek sonucu kontrol ediliyor. Tekrar üretim gönderilmeyecek.';next(1000)}
 }
};
cancel.onclick=async()=>{if(!job)return;cancel.disabled=true;try{await request('/jobs/'+encodeURIComponent(job)+'/cancel',{csrf:csrf()});status.textContent='İptal isteği gönderildi.';next(0)}catch(x){status.textContent=x.message||'İptal isteği gönderilemedi.'}finally{cancel.disabled=false}};
prompt.addEventListener('input',update);consent.addEventListener('change',update);e('tv-duration').addEventListener('change',update);check.onclick=inspect;
const id=remembered();if(id&&/^[0-9a-f-]{36}$/.test(id)){job=id;busy=true;next(0)}
update();inspect()
})();
"""
