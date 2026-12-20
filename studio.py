"""ZAVIX Studio alpha: administrator-only browser-based slideshow with local audio and voice preview."""
from monitor import app, authorize, private_response
from flask import make_response, request, Response
import os, subprocess, tempfile, threading, time, sys
from pathlib import Path
import secrets

CSS = '''*{box-sizing:border-box}body{margin:0;background:#100d20;color:#f2edff;font:15px system-ui;line-height:1.5}main{max-width:760px;margin:auto;padding:20px 14px 50px}a{color:#d7c3ff}h1{font-size:32px;line-height:1.15;color:#c4adff;margin:12px 0}h2{font-size:19px;margin:0 0 12px}p{margin:8px 0 16px}small,.muted{color:#bfb5d2}.panel{background:#201831;border:1px solid #51416d;border-radius:16px;padding:16px;margin:16px 0}.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}label{display:block;margin:10px 0 5px;font-weight:600}input,select,textarea,button,.download{font:inherit;border-radius:10px;padding:10px;max-width:100%}input,select,textarea{width:100%;color:#f2edff;background:#141022;border:1px solid #67558b}textarea{resize:vertical}button,.download{background:#b69af9;color:#1b1034;border:0;font-weight:750;cursor:pointer;display:inline-block;text-decoration:none;margin:10px 6px 4px 0;min-height:44px}button.secondary{background:#35274c;color:#eee3ff}button:disabled{opacity:.45;cursor:not-allowed}canvas,video{display:block;max-width:100%;max-height:330px;width:auto;margin:12px auto;border-radius:10px;background:#100d20}progress{width:100%;accent-color:#b69af9}.tag{font-size:12px;color:#c4adff;letter-spacing:.08em}.future{padding:12px;border:1px solid #493a64;border-radius:12px;color:#c1b7d5}.future b{display:block;color:#f2edff}.status{overflow-wrap:anywhere} [hidden]{display:none!important}'''

BODY = '''<main><a href="/admin">← Yönetim paneli</a><div class="tag">ZAVIX / STUDIO · V14 ALFA</div><h1>Yaratıcılığını videoya dönüştür.</h1><p class="muted">Yöneticiye özel test sürümü. Fotoğrafların ve seçtiğin ses dosyaları cihazında işlenir. AI seslendirme metni ZAVIX sunucusuna gönderilir. Genel kullanıma henüz açılmadı.</p>
<section class="panel"><h2>Fotoğraflardan video oluştur</h2><label for="photos">1–5 fotoğraf seç</label><input id="photos" type="file" accept="image/jpeg,image/png,image/webp" multiple><div class="grid"><div><label for="ratio">Video boyutu</label><select id="ratio"><option value="portrait">9:16 · Reels / TikTok</option><option value="landscape">16:9 · Yatay</option><option value="square">1:1 · Kare</option></select></div><div><label for="duration">Fotoğraf başına</label><select id="duration"><option value="2">2 saniye</option><option value="3" selected>3 saniye</option><option value="5">5 saniye</option></select></div></div><label for="quality">Video kalitesi</label><select id="quality"><option value="1080" selected>1080p · Full HD</option><option value="720">720p · HD (daha hafif)</option></select><label for="caption">Video yazısı (isteğe bağlı)</label><input id="caption" maxlength="65" placeholder="Kısa bir başlık yaz"><label for="music">Müzik veya ses kaydı (isteğe bağlı)</label><input id="music" type="file" accept="audio/*,.mp3,.m4a,.wav,.ogg,.aac,.webm"><label for="volume">Ses seviyesi: <span id="volumevalue">80%</span></label><input id="volume" type="range" min="0" max="100" value="80"><label style="display:flex;align-items:center;gap:8px"><input id="repeat" type="checkbox" style="width:auto" checked> Ses kısa kalırsa tekrarla</label><p class="muted">HD / Full HD · MP4 veya WebM · İsteğe bağlı ses, en fazla 12 MB ve 3 dakika. Kullanım hakkın olan müzikleri seç.</p><button id="create">Video oluştur</button><button id="cancel" class="secondary" disabled>İptal</button><p id="status" class="status" role="status" aria-live="polite">Fotoğraflarını seçerek başla.</p><progress id="progress" max="1" value="0" hidden></progress><canvas id="canvas" hidden></canvas><video id="result" controls playsinline hidden></video><a id="save" class="download" hidden>Videoyu kaydet</a></section>
<section class="panel"><h2>AI seslendirme · Piper</h2><p class="muted">Türkçe kadın sesi (Antalia) · Yapay ses · Yönetici testi</p><label for="aitext">Seslendirilecek metin (en fazla 250 karakter)</label><textarea id="aitext" rows="3" maxlength="250" placeholder="Merhaba, ZAVIX Studio’ya hoş geldin."></textarea><label for="airate">Okuma hızı</label><select id="airate"><option value="0.85">Yavaş</option><option value="1" selected>Normal</option><option value="1.15">Hızlı</option></select><button id="aigen">Ses oluştur</button><p id="aistatus" class="muted" role="status">Metin sunucuda işlenir. Ses yapaydır; gerçek kişileri taklit etmek için kullanma.</p><audio id="aiaudio" controls hidden style="width:100%"></audio><a id="aisave" class="download" hidden>MP3 indir</a><button id="aiuse" class="secondary" hidden>Videoda kullan</button><p class="muted">Ses modeli: Antalia (Patientdesk.ai) / Özgür Güler, <a href="https://huggingface.co/ozgurguler/piper-tr-antalia-medium" target="_blank" rel="noopener noreferrer">model ve atıflar</a> · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener noreferrer">CC BY 4.0</a>. Motor: <a href="https://github.com/OHF-Voice/piper1-gpl" target="_blank" rel="noopener noreferrer">Piper (GPL-3.0)</a>. Hız ayarı ve MP3 dönüşümü ZAVIX tarafından uygulanır. Yanıltıcı olabilecek videolarda sesin yapay olduğunu belirt.</p></section><section class="panel"><h2>Seslendirme ön izlemesi</h2><label for="speech">Seslendirilecek metin</label><textarea id="speech" rows="3" maxlength="500" placeholder="Metnini yaz..."></textarea><label for="voice">Cihazdaki sesler</label><select id="voice"><option value="">Varsayılan Türkçe ses</option></select><label for="rate">Okuma hızı</label><select id="rate"><option value="0.85">Yavaş</option><option value="1" selected>Normal</option><option value="1.15">Hızlı</option></select><button id="speak">Dinle</button><button id="stopvoice" class="secondary">Durdur</button><p id="speechstatus" class="muted" role="status">Tarayıcının ses motorunu kullanır. Bu cihaz ön izlemesi kaydedilemez. MP3 için AI seslendirme bölümünü kullan. Bazı cihaz sesleri çevrim içi çalışabilir.</p></section>
<section class="panel"><h2>Video düzenleyici</h2><p class="muted">Videoları kes, birleştir ve kadrajla. Dosyalar cihazında kalır.</p><a class="download" href="/admin/studio/edit">Video düzenleyiciyi aç →</a></section><section class="panel"><h2>Sonraki geliştirmeler</h2><div class="grid"><div class="future"><b>Üyelik ve haftalık kota</b>5 ücretsiz video / hafta</div><div class="future"><b>ZAVIX PRO</b>Ücretli ek üretim</div><div class="future"><b>Ses ve müzik</b>Gelişmiş ses miksajı</div><div class="future"><b>Altyazı ve dublaj</b>Konuşmayı metne dönüştürme</div><div class="future"><b>AI video</b>Metinden ve görselden üretim</div></div><p class="muted">Bu özellikler henüz etkin değil. Ödeme alınmıyor.</p></section><a href="/">← Video indiriciye dön</a></main>'''

JS = r'''(()=>{
const $=id=>document.getElementById(id), canvas=$('canvas'), ctx=canvas.getContext('2d');
let job=null, resultURL=null, aiURL=null, aiBlob=null;
$('volume').oninput=()=>$('volumevalue').textContent=$('volume').value+'%';
const audioControls=disabled=>['music','volume','repeat','aiuse'].forEach(id=>$(id).disabled=disabled);
const status=text=>$('status').textContent=text;
const clearResult=()=>{if(resultURL)URL.revokeObjectURL(resultURL);resultURL=null;$('result').removeAttribute('src');$('result').load();$('result').hidden=true;$('save').hidden=true;};
function loadPhoto(file,w,h){return new Promise((resolve,reject)=>{const url=URL.createObjectURL(file),im=new Image();im.onload=()=>{try{if(im.naturalWidth*im.naturalHeight>24000000)throw Error('Fotoğraf çözünürlüğü çok yüksek. Daha küçük bir fotoğraf seç.');const out=document.createElement('canvas'),scale=Math.min(1,w/im.naturalWidth,h/im.naturalHeight);out.width=Math.max(1,Math.round(im.naturalWidth*scale));out.height=Math.max(1,Math.round(im.naturalHeight*scale));const oc=out.getContext('2d');oc.imageSmoothingEnabled=true;oc.imageSmoothingQuality='high';oc.drawImage(im,0,0,out.width,out.height);resolve(out);}catch(e){reject(e);}finally{URL.revokeObjectURL(url);im.src='';}};im.onerror=()=>{URL.revokeObjectURL(url);reject(Error('Fotoğraf açılamadı. JPG, PNG veya WebP dene.'));};im.src=url;});}
function draw(im,caption){const w=canvas.width,h=canvas.height;ctx.fillStyle='#100d20';ctx.fillRect(0,0,w,h);const s=Math.min(w/im.width,h/im.height),iw=im.width*s,ih=im.height*s;ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';ctx.drawImage(im,(w-iw)/2,(h-ih)/2,iw,ih);if(caption){ctx.font='bold '+Math.round(w*.045)+'px system-ui';ctx.textAlign='center';ctx.textBaseline='middle';const y=h*.88;ctx.fillStyle='rgba(0,0,0,.65)';ctx.fillRect(0,y-32,w,64);ctx.fillStyle='white';ctx.fillText(caption,w/2,y,w*.9);}}
function audioDuration(file){return new Promise((resolve,reject)=>{const el=new Audio(),url=URL.createObjectURL(file);const done=(err,d)=>{clearTimeout(timer);el.onloadedmetadata=el.onerror=null;el.removeAttribute('src');el.load();URL.revokeObjectURL(url);err?reject(err):resolve(d);};const timer=setTimeout(()=>done(Error('Ses dosyası okunamadı.')),8000);el.preload='metadata';el.onloadedmetadata=()=>done(null,el.duration);el.onerror=()=>done(Error('Ses dosyası desteklenmiyor. MP3 veya WAV dene.'));el.src=url;});}
function finish(j,message,blob){if(job!==j)return;job=null;clearInterval(j.timer);if(j.stream)j.stream.getTracks().forEach(t=>t.stop());if(j.source){try{j.source.stop();}catch{}}if(j.ac){j.ac.close().catch(()=>{});}audioControls(false);j.photos.forEach(c=>{c.width=c.height=1;});$('create').disabled=false;$('cancel').disabled=true;$('photos').disabled=false;$('quality').disabled=false;$('ratio').disabled=false;$('duration').disabled=false;$('caption').disabled=false;$('progress').hidden=true;canvas.hidden=true;status(message);if(blob&&blob.size){resultURL=URL.createObjectURL(blob);$('result').src=resultURL;$('result').hidden=false;$('save').href=resultURL;$('save').download='zavix-studio.'+(blob.type.includes('mp4')?'mp4':'webm');$('save').hidden=false;}}
function abort(message){const j=job;if(!j)return;j.cancelled=true;clearInterval(j.timer);try{if(j.rec&&j.rec.state!=='inactive')j.rec.stop();}catch{}finish(j,message);}
$('cancel').onclick=()=>abort('İşlem iptal edildi.');document.addEventListener('visibilitychange',()=>{if(document.hidden&&job)abort('Video oluştururken ekranı açık tut. İşlem iptal edildi.');});
$('create').onclick=async()=>{if(job)return;const files=Array.from($('photos').files);if(!files.length||files.length>5)return status('1 ile 5 arasında fotoğraf seç.');if(files.some(f=>!['image/jpeg','image/png','image/webp'].includes(f.type)||f.size>8*1024*1024))return status('Her fotoğraf JPG, PNG veya WebP ve en fazla 8 MB olmalı.');if(!ctx||!canvas.captureStream||!window.MediaRecorder)return status('Bu tarayıcı video kaydını desteklemiyor. Güncel Chrome ile dene.');const music=$('music').files[0];if(music&&music.size>12*1024*1024)return status('Ses dosyası en fazla 12 MB olmalı.');const AC=window.AudioContext||window.webkitAudioContext;if(music&&!AC)return status('Tarayıcı ses işlemeyi desteklemiyor.');const formats=music?['video/mp4;codecs=avc1,mp4a.40.2','video/mp4','video/webm;codecs=vp8,opus','video/webm']:['video/mp4','video/webm;codecs=vp8','video/webm'];const mime=formats.find(t=>MediaRecorder.isTypeSupported(t));if(!mime)return status('Tarayıcı uyumlu video formatı sunmuyor.');clearResult();const j={photos:[],cancelled:false};job=j;$('create').disabled=true;$('cancel').disabled=false;$('photos').disabled=true;$('quality').disabled=true;$('ratio').disabled=true;$('duration').disabled=true;$('caption').disabled=true;audioControls(true);status('Fotoğraflar hazırlanıyor…');try{if(music){j.ac=new AC();await j.ac.resume();if(job!==j)return;status('Ses hazırlanıyor…');const d=await audioDuration(music);if(job!==j)return;if(!Number.isFinite(d)||d<=0||d>180)throw Error('Ses kaydı en fazla 3 dakika olmalı.');const bytes=await music.arrayBuffer();if(job!==j)return;const audio=await j.ac.decodeAudioData(bytes);if(job!==j)return;if(audio.duration>180.1)throw Error('Ses kaydı en fazla 3 dakika olmalı.');j.source=j.ac.createBufferSource();j.source.buffer=audio;j.source.loop=$('repeat').checked;const gain=j.ac.createGain();gain.gain.value=Number($('volume').value)/100;j.dest=j.ac.createMediaStreamDestination();j.source.connect(gain);gain.connect(j.dest);}const q=$('quality').value==='1080'?1080:720,long=q===1080?1920:1280;const dimensions={portrait:[q,long],landscape:[long,q],square:[q,q]};const [w,h]=dimensions[$('ratio').value];for(const file of files){const photo=await loadPhoto(file,w,h);if(job!==j){photo.width=photo.height=1;return;}j.photos.push(photo);}canvas.width=w;canvas.height=h;const seconds=Number($('duration').value),total=seconds*j.photos.length,caption=$('caption').value.trim();draw(j.photos[0],caption);canvas.hidden=false;$('progress').hidden=false;$('progress').value=0;j.stream=canvas.captureStream(24);if(j.dest)j.dest.stream.getAudioTracks().forEach(t=>j.stream.addTrack(t));j.rec=new MediaRecorder(j.stream,{mimeType:mime,videoBitsPerSecond:q===1080?10000000:5000000,...(music?{audioBitsPerSecond:128000}:{})});const chunks=[];j.rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};j.rec.onerror=()=>abort('Video kaydı başarısız. Daha az fotoğrafla tekrar dene.');j.rec.onstop=()=>{if(job!==j||j.cancelled)return;const blob=new Blob(chunks,{type:j.rec.mimeType||mime});finish(j,blob.size?'Video hazır. Ön izle veya kaydet.':'Video oluşturulamadı.',blob);};j.rec.start(250);if(j.source)j.source.start();const start=performance.now();status('Video oluşturuluyor. Ekranı açık tut.');j.timer=setInterval(()=>{try{const elapsed=(performance.now()-start)/1000;$('progress').value=Math.min(1,elapsed/total);if(elapsed>=total){clearInterval(j.timer);if(j.rec.state!=='inactive')j.rec.stop();return;}draw(j.photos[Math.min(j.photos.length-1,Math.floor(elapsed/seconds))],caption);}catch{abort('Video işlenemedi.');}},1000/24);}catch(e){if(job===j)abort(e.message||'Video veya ses hazırlanamadı.');}};
$('aigen').onclick=async()=>{const text=$('aitext').value.trim();if(!text)return $('aistatus').textContent='Önce bir metin yaz.';if(job)return $('aistatus').textContent='Önce video işlemini tamamla.';$('aigen').disabled=true;$('aiuse').hidden=$('aisave').hidden=$('aiaudio').hidden=true;$('aiaudio').pause();$('aiaudio').removeAttribute('src');$('aiaudio').load();if(aiURL)URL.revokeObjectURL(aiURL);aiURL=null;aiBlob=null;$('aistatus').textContent='Yapay ses hazırlanıyor…';try{const r=await fetch('/admin/studio/voice',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-Zavix-Studio':'1'},body:JSON.stringify({text,rate:Number($('airate').value)})});if(!r.ok){const e=await r.json().catch(()=>({}));throw Error(e.error||'Ses üretilemedi (HTTP '+r.status+').');}aiBlob=await r.blob();if(!aiBlob.size||!aiBlob.type.startsWith('audio/'))throw Error('Geçersiz ses dosyası.');aiURL=URL.createObjectURL(aiBlob);$('aiaudio').src=aiURL;$('aisave').href=aiURL;$('aisave').download='zavix-ai-ses.mp3';$('aiaudio').hidden=$('aisave').hidden=$('aiuse').hidden=false;$('aistatus').textContent='Yapay ses hazır. Dinle, indir veya videoda kullan.';}catch(e){$('aistatus').textContent=e.message||'Ses üretilemedi.';}finally{$('aigen').disabled=false;}};
$('aiuse').onclick=()=>{if(job||!aiBlob)return;try{const dt=new DataTransfer();dt.items.add(new File([aiBlob],'zavix-ai-ses.mp3',{type:'audio/mpeg'}));$('music').files=dt.files;$('repeat').checked=false;$('aistatus').textContent='Ses, müzik alanına eklendi. Video süresini sesine göre seç.';$('music').scrollIntoView({block:'center',behavior:'smooth'});}catch{$('aistatus').textContent='MP3 dosyasını indir ve müzik alanından seç.';}};
const synth=window.speechSynthesis;let voices=[];if(synth&&window.SpeechSynthesisUtterance){const refresh=()=>{const v=$('voice'),selected=v.value;voices=synth.getVoices();v.replaceChildren(new Option('Varsayılan Türkçe ses',''));voices.forEach((voice,i)=>v.add(new Option(voice.name+' · '+voice.lang+(voice.localService?' · cihaz':' · çevrim içi'),String(i))));if(selected&&v.querySelector('option[value="'+selected+'"]'))v.value=selected;};refresh();synth.addEventListener('voiceschanged',refresh);$('speak').onclick=()=>{const text=$('speech').value.trim();if(!text)return $('speechstatus').textContent='Önce bir metin yaz.';synth.cancel();const u=new SpeechSynthesisUtterance(text);const v=$('voice').value;u.lang='tr-TR';if(v!==''&&voices[Number(v)]){u.voice=voices[Number(v)];u.lang=u.voice.lang;}u.rate=Number($('rate').value);u.onend=()=>$('speechstatus').textContent='Seslendirme tamamlandı.';u.onerror=()=>$('speechstatus').textContent='Ses okunamadı veya durduruldu. Cihaz ses ayarlarını kontrol et.';$('speechstatus').textContent='Seslendirme oynatılıyor…';synth.speak(u);};$('stopvoice').onclick=()=>{synth.cancel();$('speechstatus').textContent='Seslendirme durduruldu.';};}else{$('speak').disabled=$('stopvoice').disabled=true;$('speechstatus').textContent='Bu tarayıcıda seslendirme desteklenmiyor.';}
window.addEventListener('pagehide',()=>{abort('İşlem iptal edildi.');if(resultURL)URL.revokeObjectURL(resultURL);if(synth)synth.cancel();if(aiURL)URL.revokeObjectURL(aiURL);});
})();'''

@app.get('/admin/studio')
def studio_page():
    denied = authorize()
    if denied is not None:
        return denied
    nonce = secrets.token_urlsafe(24)
    html = '<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZAVIX Studio Alfa</title><style>'+CSS+'</style></head><body>'+BODY+'<script nonce="'+nonce+'">'+JS+'</script></body></html>'
    response = private_response(html)
    response.headers['Content-Security-Policy'] = "default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-"+nonce+"'; img-src blob:; media-src blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    return response

_original_admin = app.view_functions['admin']

def admin_with_studio():
    response = make_response(_original_admin())
    if response.status_code == 200 and response.mimetype == 'text/html':
        html = response.get_data(as_text=True)
        if '</main>' in html:
            response.set_data(html.replace('</main>', '<p><a href="/admin/studio">✦ ZAVIX Studio · Alfa test →</a></p><p><a href="/admin/studio/account-test">Üyelik testine doğrudan gir →</a></p></main>', 1))
    return response

app.view_functions['admin'] = admin_with_studio

# One bounded synthesis subprocess at a time; no model loaded at startup.
_voice_lock = threading.Lock()
_voice_last = 0.0
_voice_model = Path('/app/voices/tr_TR-antalia-medium.onnx')

def voice_error(message, status):
    r = app.json.response({'error': message})
    r.status_code = status
    r.headers['Cache-Control'] = 'no-store, private'
    return r

@app.post('/admin/studio/voice')
def studio_voice():
    global _voice_last
    denied = authorize()
    if denied is not None:
        return denied
    return _studio_voice_impl()

def _studio_voice_impl(beta=False):
    global _voice_last
    if (request.headers.get('X-Zavix-Studio') != '1' or
        request.headers.get('Sec-Fetch-Site') == 'cross-site' or
        request.headers.get('Origin') not in ((None,'null',_dk408_origin()) if beta else (None,_dk408_origin()))):
        return voice_error('İstek reddedildi.', 403)
    if not request.is_json or request.content_length is None or request.content_length > 4096:
        return voice_error('Geçersiz metin isteği.', 400)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return voice_error('Geçersiz metin isteği.', 400)
    text, rate = data.get('text'), data.get('rate', 1)
    language = data.get('language', 'tr')
    if language not in ('tr', 'en'): return voice_error('Geçersiz dil.', 400)
    model = _voice_model if language == 'tr' else Path('/app/voices/en_US-ljspeech-medium.onnx')
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 250 or not any(c.isalpha() for c in text):
        return voice_error('1–250 karakterlik okunabilir metin yaz.', 400)
    if not isinstance(rate, (int, float)) or isinstance(rate, bool) or rate not in (0.85, 1, 1.15):
        return voice_error('Geçersiz okuma hızı.', 400)
    if not model.is_file():
        return voice_error('Piper modeli henüz kurulmadı.', 503)
    if not _voice_lock.acquire(blocking=False):
        return voice_error('Başka bir ses hazırlanıyor.', 429)
    try:
        now = time.monotonic()
        if _voice_last and now - _voice_last < 10:
            return voice_error('Bir sonraki üretim için 10 saniye bekle.', 429)
        _voice_last = now
        with tempfile.TemporaryDirectory(prefix='zavix-voice-') as tmp:
            wav, mp3 = Path(tmp)/'voice.wav', Path(tmp)/'voice.mp3'
            env = dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
            # Keep Piper and the normalizer outside the web worker. No shell or user-controlled filenames.
            child = "from trnorm import normalize; import sys; print(normalize(sys.stdin.read()))"
            normalized = subprocess.run([sys.executable, '-c', child], input=text.strip(), text=True, encoding='utf-8', stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=8, check=True, env=env).stdout.strip() if language == 'tr' else ' '.join(text.split())
            if not normalized or len(normalized) > 1500:
                return voice_error('Metin seslendirme için uygun değil.', 400)
            subprocess.run([sys.executable, '-m', 'piper', '--model', str(model), '--output_file', str(wav), '--length_scale', str(1/rate)], input=normalized+'\n', text=True, encoding='utf-8', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=75, check=True, env=env)
            subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-i',str(wav),'-t','90','-codec:a','libmp3lame','-b:a','96k',str(mp3)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=12, check=True)
            audio = mp3.read_bytes()
            if not audio or len(audio) > 2*1024*1024:
                return voice_error('Ses çıktısı geçersiz.', 500)
            return Response(audio, mimetype='audio/mpeg', headers={'Cache-Control':'no-store, private','X-Content-Type-Options':'nosniff','Content-Disposition':'inline; filename="zavix-ai-ses.mp3"','X-Robots-Tag':'noindex, nofollow'})
    except subprocess.TimeoutExpired:
        return voice_error('Ses üretimi zaman aşımına uğradı.', 504)
    except (OSError, subprocess.CalledProcessError):
        app.logger.warning('ZAVIX Piper synthesis failed (text omitted)')
        return voice_error('Ses motoru çalıştırılamadı. Render kayıtlarını kontrol et.', 503)
    finally:
        _voice_lock.release()


EDIT_BODY = """<main><a href="/admin/studio">← Studio</a><div class="tag">ZAVIX / STUDIO · V14 ALFA</div><h1>Video düzenleyici</h1><p class="muted">Yönetici testi. Videolar cihazında işlenir; sunucuya yüklenmez. En fazla 3 video, toplam 60 MB dosya ve 30 saniye çıktı. İşlem sırasında ekranı açık tut.</p><section class="panel"><h2>1. Videoları seç</h2><label for="clips">MP4 veya WebM</label><input id="clips" type="file" accept="video/mp4,video/webm" multiple><div id="cliplist"></div><h2 style="margin-top:20px">2. Çıktı ayarları</h2><div class="grid"><div><label for="eratio">Video boyutu</label><select id="eratio"><option value="portrait">9:16 · Dikey</option><option value="landscape">16:9 · Yatay</option><option value="square">1:1 · Kare</option></select></div><div><label for="eq">Kalite</label><select id="eq"><option value="720">720p · HD</option><option value="1080">1080p · Full HD</option></select></div></div><label for="fit">Kadraj</label><select id="fit"><option value="contain">Tam görüntü (boşluk olabilir)</option><option value="cover">Ekranı doldur (ortadan kırp)</option></select><label style="display:flex;align-items:center;gap:8px"><input id="keepaudio" style="width:auto" type="checkbox" checked> Orijinal sesi koru</label><p class="muted">24 FPS · MP4 veya WebM (tarayıcıya göre) · Seçilen sıra ile birleştirme. Kısa geçişlerde küçük zaman farkları olabilir.</p><button id="export" disabled>Videoyu oluştur</button><button id="ecancel" class="secondary" disabled>İptal</button><p id="estatus" role="status">Önce video seç.</p><progress id="eprogress" max="1" value="0" hidden></progress><canvas id="ecanvas" hidden></canvas><video id="eout" controls playsinline hidden></video><a id="esave" class="download" hidden>Videoyu kaydet</a></section></main>"""

EDIT_JS = r'''(()=>{
const $=id=>document.getElementById(id),cv=$('ecanvas'),cx=cv.getContext('2d');
let clips=[],busy=false,loading=false,controller=null,outURL=null,selection=0;
const say=t=>$('estatus').textContent=t;
const controls=()=>{ $('export').disabled=busy||loading||!clips.length; $('ecancel').disabled=!busy; ['clips','eratio','eq','fit','keepaudio'].forEach(id=>$(id).disabled=busy||loading); $('cliplist').querySelectorAll('input,button').forEach(e=>e.disabled=busy||loading); };
function clearClips(){for(const c of clips){c.v.pause();c.v.removeAttribute('src');c.v.load();URL.revokeObjectURL(c.url);}clips=[];$('cliplist').replaceChildren();}
function clearOutput(){if(outURL)URL.revokeObjectURL(outURL);outURL=null;$('eout').pause();$('eout').removeAttribute('src');$('eout').load();$('eout').hidden=$('esave').hidden=true;}
function event(el,name,ms,signal){return new Promise((resolve,reject)=>{let timer;const clean=()=>{clearTimeout(timer);el.removeEventListener(name,ok);el.removeEventListener('error',bad);signal?.removeEventListener('abort',cancel);};const ok=()=>{clean();resolve();},bad=()=>{clean();reject(Error('Video açılamadı veya işlenemedi.'));},cancel=()=>{clean();reject(Error('İşlem iptal edildi.'));};if(signal?.aborted)return cancel();el.addEventListener(name,ok,{once:true});el.addEventListener('error',bad,{once:true});signal?.addEventListener('abort',cancel,{once:true});timer=setTimeout(()=>{clean();reject(Error('Video işlemi zaman aşımına uğradı.'));},ms);});}
function render(){const list=$('cliplist');list.replaceChildren();clips.forEach((c,i)=>{const card=document.createElement('div');card.className='future';card.style.marginTop='10px';const title=document.createElement('b');title.textContent=(i+1)+'. '+c.name+' · '+c.v.duration.toFixed(1)+' sn';card.append(title);const row=document.createElement('div');row.className='grid';for(const [key,label] of [['start','Başlangıç (sn)'],['end','Bitiş (sn)']]){const box=document.createElement('div'),lab=document.createElement('label'),input=document.createElement('input');input.type='number';input.min='0';input.max=String(c.v.duration);input.step='any';input.value=String(c[key]);input.id='edit-'+i+'-'+key;lab.htmlFor=input.id;lab.textContent=label;input.oninput=()=>{c[key]=input.valueAsNumber;};box.append(lab,input);row.append(box);}card.append(row);for(const [delta,label] of [[-1,'↑ Yukarı'],[1,'↓ Aşağı']]){const b=document.createElement('button');b.type='button';b.className='secondary';b.textContent=label;b.onclick=()=>{const j=i+delta;if(j<0||j>=clips.length)return;[clips[i],clips[j]]=[clips[j],clips[i]];render();};card.append(b);}list.append(card);});controls();}
$('clips').onchange=async()=>{if(busy||loading)return;const files=[...$('clips').files],id=++selection;clearClips();clearOutput();if(!files.length)return say('Önce video seç.');if(files.length>3||files.reduce((a,f)=>a+f.size,0)>60*1024*1024||files.some(f=>!(/^(video\/(mp4|webm))$/.test(f.type)||(!f.type&&/\.(mp4|webm)$/i.test(f.name))))){$('clips').value='';controls();return say('En fazla 3 MP4/WebM ve toplam 60 MB seç.');}loading=true;controls();say('Videolar okunuyor…');try{for(const f of files){const v=document.createElement('video'),url=URL.createObjectURL(f);v.playsInline=true;v.preload='metadata';const c={v,url,name:f.name,start:0,end:0};clips.push(c);const ready=event(v,'loadedmetadata',10000);v.src=url;await ready;if(id!==selection)return;if(!Number.isFinite(v.duration)||v.duration<=0||!v.videoWidth||v.videoWidth*v.videoHeight>9000000)throw Error('Geçersiz video veya çok yüksek çözünürlük.');c.end=Math.min(v.duration,10);}say('Kesilecek saniyeleri ve çıktı ayarlarını seç.');}catch(e){clearClips();$('clips').value='';say(e.message);}finally{loading=false;render();}};
function draw(v){const w=cv.width,h=cv.height;cx.fillStyle='#100d20';cx.fillRect(0,0,w,h);const scale=$('fit').value==='cover'?Math.max(w/v.videoWidth,h/v.videoHeight):Math.min(w/v.videoWidth,h/v.videoHeight);const iw=v.videoWidth*scale,ih=v.videoHeight*scale;cx.imageSmoothingEnabled=true;cx.imageSmoothingQuality='high';cx.drawImage(v,(w-iw)/2,(h-ih)/2,iw,ih);}
async function seek(v,t,signal){v.pause();if(Math.abs(v.currentTime-t)>0.005||v.seeking){const done=event(v,'seeked',8000,signal);v.currentTime=t;await done;}if(v.readyState<2)await event(v,'loadeddata',8000,signal);}
function playPart(c,prior,total,signal){return new Promise((resolve,reject)=>{let frame,timer,finished=false;const done=(err)=>{if(finished)return;finished=true;clearTimeout(timer);cancelAnimationFrame(frame);signal.removeEventListener('abort',cancel);c.v.pause();err?reject(err):resolve();};const cancel=()=>done(Error('İşlem iptal edildi.'));signal.addEventListener('abort',cancel,{once:true});if(signal.aborted)return cancel();timer=setTimeout(()=>done(Error('Video oynatma zaman aşımına uğradı.')),Math.ceil((c.end-c.start+10)*1000));const tick=()=>{if(finished)return;try{if(c.v.currentTime>=c.end-0.015||c.v.ended)return done();draw(c.v);$('eprogress').value=Math.min(1,(prior+Math.max(0,c.v.currentTime-c.start))/total);frame=requestAnimationFrame(tick);}catch(e){done(e);}};c.v.play().then(()=>{if(finished){c.v.pause();return;}tick();},done);});}
$('export').onclick=async()=>{if(busy||loading||!clips.length)return;const total=clips.reduce((a,c)=>a+c.end-c.start,0);if(clips.some(c=>!Number.isFinite(c.start)||!Number.isFinite(c.end)||c.start<0||c.end>c.v.duration+0.001||c.end-c.start<0.25)||total>30.001)return say('Her bölüm en az 0,25 saniye; toplam en fazla 30 saniye olmalı.');if(!cx||!cv.captureStream||!window.MediaRecorder)return say('Güncel Chrome kullan.');const keep=$('keepaudio').checked;const mime=['video/mp4;codecs=avc1.42001f'+(keep?',mp4a.40.2':''),'video/mp4','video/webm;codecs=vp8'+(keep?',opus':''),'video/webm'].find(m=>MediaRecorder.isTypeSupported(m));if(!mime)return say('Bu cihazda desteklenen video kaydı yok.');busy=true;controller=new AbortController();const signal=controller.signal;controls();clearOutput();let ac=null,stream=null,rec=null,stopPromise=null,sources=[],chunks=[],saved=false;try{if(keep){const AC=window.AudioContext||window.webkitAudioContext;if(!AC)throw Error('Bu tarayıcı ses işlemini desteklemiyor.');ac=new AC();await ac.resume();}const q=Number($('eq').value),long=q===1080?1920:1280;[cv.width,cv.height]=({portrait:[q,long],landscape:[long,q],square:[q,q]})[$('eratio').value];const dest=ac?.createMediaStreamDestination();if(ac){for(const c of clips){if(!c.node){c.node=ac.createMediaElementSource(c.v);c.node.connect(dest);}sources.push(c.node);}}else for(const c of clips)c.v.muted=true;await seek(clips[0].v,clips[0].start,signal);draw(clips[0].v);cv.hidden=false;$('eprogress').hidden=false;$('eprogress').value=0;stream=cv.captureStream(24);if(dest)for(const t of dest.stream.getAudioTracks())stream.addTrack(t);rec=new MediaRecorder(stream,{mimeType:mime,videoBitsPerSecond:q===1080?10000000:5000000,...(keep?{audioBitsPerSecond:128000}:{})});rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};stopPromise=new Promise(resolve=>{rec.onstop=()=>resolve();});rec.onerror=()=>controller?.abort();rec.start(250);say('Video hazırlanıyor. Ekranı açık tut.');let prior=0;for(let i=0;i<clips.length;i++){const c=clips[i];if(signal.aborted)throw Error('İşlem iptal edildi.');if(i){await seek(c.v,c.start,signal);draw(c.v);}await playPart(c,prior,total,signal);prior+=c.end-c.start;}if(signal.aborted)throw Error('İşlem iptal edildi.');rec.stop();await stopPromise;const blob=new Blob(chunks,{type:rec.mimeType||mime});if(!blob.size)throw Error('Video kaydı boş.');outURL=URL.createObjectURL(blob);$('eout').src=outURL;$('eout').hidden=false;$('esave').href=outURL;$('esave').download='zavix-duzenleme.'+(blob.type.includes('mp4')?'mp4':'webm');$('esave').hidden=false;saved=true;say('Video hazır. Ön izle veya kaydet.');}catch(e){say(e.message||'Video oluşturulamadı.');}finally{if(rec&&rec.state!=='inactive'){try{rec.stop();}catch{}}if(stream)stream.getTracks().forEach(t=>t.stop());for(const c of clips){c.v.pause();c.v.muted=false;}for(const n of sources){try{n.disconnect();}catch{}}if(ac)await ac.close().catch(()=>{});/* A media element can only be attached to one audio context: recreate after exporting. */if(keep){for(const c of clips){const v=document.createElement('video');v.playsInline=true;v.preload='metadata';c.v.removeAttribute('src');c.v.load();c.v=v;c.node=null;v.src=c.url;}/* Wait for metadata before allowing another export. */await Promise.all(clips.map(c=>c.v.readyState>=1?Promise.resolve():event(c.v,'loadedmetadata',8000).catch(()=>{})));}cv.hidden=true;$('eprogress').hidden=true;controller=null;busy=false;controls();}};
$('ecancel').onclick=()=>controller?.abort();document.addEventListener('visibilitychange',()=>{if(document.hidden&&busy)controller?.abort();});window.addEventListener('pagehide',()=>{controller?.abort();if(outURL)URL.revokeObjectURL(outURL);for(const c of clips)URL.revokeObjectURL(c.url);});controls();
})();'''

@app.get('/admin/studio/edit')
def studio_edit_page():
    denied = authorize()
    if denied is not None:
        return denied
    nonce = secrets.token_urlsafe(24)
    html = '<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZAVIX Video Düzenleyici</title><style>'+CSS+'</style></head><body>'+EDIT_BODY+'<script nonce="'+nonce+'">'+EDIT_JS+'</script></body></html>'
    response = private_response(html)
    response.headers['Content-Security-Policy'] = "default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-"+nonce+"'; img-src blob:; media-src blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    return response

# V15: administrator-only, bounded speech recognition; shared lock with Piper.
import json
_asr_model = Path('/app/voices/vosk-model-small-tr-0.3')
_asr_last = 0.0
_ASR_CHILD = r'''
import sys,json
from vosk import Model,KaldiRecognizer,SetLogLevel
SetLogLevel(-1)
r=KaldiRecognizer(Model(sys.argv[1]),16000)
r.SetWords(True)
words=[]
while True:
    b=sys.stdin.buffer.read(8000)
    if not b: break
    if r.AcceptWaveform(b): words.extend(json.loads(r.Result()).get('result',[]))
words.extend(json.loads(r.FinalResult()).get('result',[]))
print(json.dumps(words,ensure_ascii=False))
'''

def caption_groups(words, duration):
    groups=[]
    pending=[]
    def flush():
        if pending:
            groups.append({'start':round(pending[0][0],3),'end':round(pending[-1][1],3),'text':' '.join(w[2] for w in pending),'words':[{'start':round(w[0],3),'end':round(w[1],3),'text':w[2]} for w in pending]})
            pending.clear()
    for w in words:
        start=max(0,min(duration,float(w['start'])))
        end=max(start,min(duration,float(w['end'])))
        text=str(w['word']).strip()[:100]
        if not text or end<=start: continue
        if pending and (len(pending)>=6 or end-pending[0][0]>3.5 or start-pending[-1][1]>.7): flush()
        pending.append((start,end,text))
    flush()
    return groups[:150]

@app.post('/admin/studio/transcribe')
def studio_transcribe():
    global _asr_last
    denied=authorize()
    if denied is not None: return denied
    return _studio_transcribe_impl()

def _studio_transcribe_impl(beta=False):
    global _asr_last
    if (request.headers.get('X-Zavix-Studio')!='1' or request.headers.get('Sec-Fetch-Site')=='cross-site' or request.headers.get('Origin') not in ((None,'null',_dk408_origin()) if beta else (None,_dk408_origin()))):
        return voice_error('İstek reddedildi.',403)
    length=request.content_length
    if request.mimetype!='application/octet-stream' or length is None or not 3200<=length<=960000 or length%2:
        return voice_error('En fazla 30 saniye PCM ses gönderilebilir.',400)
    if not _asr_model.is_dir(): return voice_error('Vosk Türkçe modeli henüz kurulmadı.',503)
    if not _voice_lock.acquire(blocking=False): return voice_error('Başka bir ses işlemi sürüyor.',429)
    try:
        now=time.monotonic()
        if _asr_last and now-_asr_last<15: return voice_error('15 saniye sonra tekrar dene.',429)
        _asr_last=now
        request.max_content_length=960000
        pcm=request.get_data(cache=False)
        if len(pcm)!=length: return voice_error('Ses verisi eksik.',400)
        env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
        proc=subprocess.run([sys.executable,'-c',_ASR_CHILD,str(_asr_model)],input=pcm,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=95,check=True,env=env)
        words=json.loads(proc.stdout)
        result=app.json.response({'captions':caption_groups(words,len(pcm)/32000)})
        result.headers['Cache-Control']='no-store, private'
        return result
    except subprocess.TimeoutExpired:
        return voice_error('Altyazı işlemi zaman aşımına uğradı.',504)
    except (OSError,subprocess.CalledProcessError,ValueError,TypeError,KeyError):
        app.logger.warning('ZAVIX Vosk recognition failed (audio omitted)')
        return voice_error('Altyazı motoru çalıştırılamadı.',503)
    finally:
        _voice_lock.release()

BODY=BODY.replace('V14 ALFA','V15.1 ALFA').replace('<section class="panel"><h2>Sonraki geliştirmeler', '<section class="panel"><h2>Otomatik Türkçe altyazı</h2><p class="muted">Vosk ile konuşmaları yazıya dönüştür, düzelt ve videona ekle.</p><a class="download" href="/admin/studio/captions">Altyazı aracını aç →</a></section><section class="panel"><h2>Sonraki geliştirmeler',1)

CAP_BODY=EDIT_BODY.replace('V14 ALFA','V15.1 ALFA').replace('Video düzenleyici</h1>','Otomatik altyazı</h1>').replace('Videolar cihazında işlenir; sunucuya yüklenmez. En fazla 3 video, toplam 60 MB dosya ve 30 saniye çıktı.','Tek video, en fazla 30 saniye ve 30 MB. Görüntü cihazında kalır; yalnızca altyazı için çıkarılan ses ZAVIX sunucusuna gönderilir ve kalıcı dosya olarak saklanmaz.').replace('1. Videoları seç','1. Video seç').replace('accept="video/mp4,video/webm" multiple','accept="video/mp4,video/webm"').replace('<h2 style="margin-top:20px">2. Çıktı ayarları</h2>', '''<h2 style="margin-top:20px">2. Türkçe altyazı oluştur</h2><p class="muted">Vosk yapay zekâ tahminleri hatalı olabilir. Yalnızca kullanma hakkın olan sesleri gönder.</p><button id="transcribe" disabled>Otomatik altyazı oluştur</button><p id="capstatus" role="status" class="muted"></p><div id="caplist"></div><button id="addcap" class="secondary" disabled>Elle altyazı ekle</button><button id="srt" class="secondary" disabled>SRT indir</button><label for="capstyle">Altyazı stili</label><select id="capstyle"><option value="karaoke" selected>Renkli vurgu · Kelime takibi</option><option value="pop">Pop · Tek kelime animasyonu</option><option value="shadow">Modern · Gölgeli yazı</option><option value="classic">Klasik · Siyah şerit</option></select><label for="capaccent">Vurgu rengi</label><input id="capaccent" type="color" value="#ffe600"><p class="muted">Otomatik kelime zamanları Vosk'tan gelir. Metni veya süreyi değiştirirsen kelime zamanları yaklaşık olarak yeniden dağıtılır. SRT dosyası hareketli biçimleri içermez.</p><label for="capfont">Yazı tipi</label><select id="capfont"><option value="system-ui">Modern</option><option value="Arial, sans-serif">Sade</option><option value="serif">Klasik</option><option value="monospace">Daktilo</option></select><div class="grid"><div><label for="capcolor">Yazı rengi</label><input id="capcolor" type="color" value="#ffffff"></div><div><label for="capsize">Boyut</label><select id="capsize"><option value="0.035">Küçük</option><option value="0.05" selected>Normal</option><option value="0.065">Büyük</option></select></div></div><label for="cappos">Konum</label><select id="cappos"><option value="0.88">Alt</option><option value="0.5">Orta</option><option value="0.15">Üst</option></select><h2 style="margin-top:20px">3. Çıktı ayarları</h2>''').replace('Seçilen sıra ile birleştirme. Kısa geçişlerde küçük zaman farkları olabilir.','Altyazı görüntüye kalıcı olarak yazılır. SRT seçili kesime göre zamanlanır.')
CAP_JS=EDIT_JS.replace('let clips=[],busy=false,loading=false,controller=null,outURL=null,selection=0;', 'let clips=[],busy=false,loading=false,controller=null,outURL=null,selection=0; let caps=[],asrBusy=false;')
CAP_JS=CAP_JS.replace("$('export').disabled=busy||loading||!clips.length;", "$('export').disabled=busy||loading||asrBusy||!clips.length; $('transcribe').disabled=busy||loading||asrBusy||!clips.length; $('addcap').disabled=busy||loading||asrBusy||!clips.length; $('srt').disabled=busy||loading||asrBusy||!caps.length; ['capfont','capcolor','capsize','cappos','capstyle','capaccent'].forEach(id=>$(id).disabled=busy||loading||asrBusy); $('caplist').querySelectorAll('input,textarea,button').forEach(e=>e.disabled=busy||loading||asrBusy);")
CAP_JS=CAP_JS.replace('=busy||loading);','=busy||loading||asrBusy);').replace('if(busy||loading)return;','if(busy||loading||asrBusy)return;').replace('if(busy||loading||!clips.length)return;','if(busy||loading||asrBusy||!clips.length)return;')
CAP_JS=CAP_JS.replace('function clearClips(){','function clearClips(){caps=[];').replace('const files=[...$(\'clips\').files],id=++selection;',"const files=[...$('clips').files],id=++selection;")
CAP_JS=CAP_JS.replace("clips=[];$('cliplist').replaceChildren();}","clips=[];$('cliplist').replaceChildren();renderCaps();}")
CAP_JS=CAP_JS.replace('files.length>3||files.reduce((a,f)=>a+f.size,0)>60*1024*1024','files.length>1||files.reduce((a,f)=>a+f.size,0)>30*1024*1024').replace('En fazla 3 MP4/WebM ve toplam 60 MB seç.','Tek MP4/WebM, en fazla 30 MB seç.').replace('c.end=Math.min(v.duration,10);',"if(v.duration>30.05)throw Error('En fazla 30 saniyelik video seç. Gerekirse önce Video düzenleyicide kes.');c.end=Math.min(v.duration,30);for(const b of $('cliplist').querySelectorAll('button'))b.hidden=true;")
CAP_JS=CAP_JS.replace('cx.drawImage(v,(w-iw)/2,(h-ih)/2,iw,ih);}', r'''cx.drawImage(v,(w-iw)/2,(h-ih)/2,iw,ih);paintCaption(cx,w,h,v.currentTime);}
function paintCaption(cx,w,h,t){
 const c=caps.find(c=>t>=c.start&&t<c.end);if(!c||!c.text.trim())return;
 const mode=$('capstyle').value,base=$('capcolor').value,accent=$('capaccent').value;
 const tokens=c.text.trim().split(/\s+/);const n=tokens.length;
 const timed=Array.isArray(c.words)&&c.words.length===n&&c.words.every((x,i)=>x.text===tokens[i]&&Number.isFinite(x.start)&&Number.isFinite(x.end)&&x.end>x.start)&&Math.abs(c.words[0].start-c.start)<.0011&&Math.abs(c.words[n-1].end-c.end)<.0011;
 const words=timed?c.words:tokens.map((text,i)=>({text,start:c.start+(c.end-c.start)*i/n,end:c.start+(c.end-c.start)*(i+1)/n}));
 const current=words.findIndex(x=>t>=x.start&&t<x.end);
 const show=mode==='pop'?(current<0?[]:[current]):tokens.map((_,i)=>i);if(!show.length)return;
 cx.save();
 try{
 let size=Math.round(Math.min(w,h)*Number($('capsize').value));
 const max=w*.88;const font=()=>{cx.font='bold '+size+'px '+$('capfont').value;};font();
 while(size>10&&show.some(i=>cx.measureText(tokens[i]).width>max)){size--;font();}
 const space=cx.measureText(' ').width;const widths=tokens.map(x=>cx.measureText(x).width);const lines=[];let line=[],lw=0;
 for(const i of show){const next=lw+(line.length?space:0)+widths[i];if(line.length&&next>max){lines.push({ids:line,width:lw});line=[];lw=0;}lw+=(line.length?space:0)+widths[i];line.push(i);}
 if(line.length)lines.push({ids:line,width:lw});
 const lh=size*1.32;const total=lh*lines.length;const y=Math.max(total/2+size*.2,Math.min(h-total/2-size*.2,h*Number($('cappos').value)));
 cx.textAlign='left';cx.textBaseline='middle';cx.lineJoin='round';cx.lineWidth=Math.max(2,size*.12);cx.strokeStyle='#111111';
 for(let k=0;k<lines.length;k++){const l=lines[k],yy=y+(k-(lines.length-1)/2)*lh;let x=(w-l.width)/2;
 if(mode==='classic'){cx.fillStyle='rgba(0,0,0,.75)';cx.fillRect(w*.04,yy-lh/2,w*.92,lh);}
 for(const i of l.ids){const hot=i===current&&(mode==='karaoke'||mode==='pop');cx.save();
 if(hot){const elapsed=Math.max(0,t-words[i].start);const scale=1+.12*Math.max(0,1-elapsed/.17);cx.translate(x+widths[i]/2,yy);cx.scale(scale,scale);cx.translate(-x-widths[i]/2,-yy);}
 if(mode!=='classic'){cx.shadowColor='rgba(0,0,0,.8)';cx.shadowBlur=size*.15;cx.shadowOffsetY=size*.07;cx.strokeText(tokens[i],x,yy,max);cx.shadowBlur=0;cx.shadowOffsetY=0;}
 cx.fillStyle=hot?accent:base;cx.fillText(tokens[i],x,yy,max);cx.restore();x+=widths[i]+space;}
 }
 }finally{cx.restore();}
}''')
CAP_JS=CAP_JS.replace("$('ecancel').onclick=", r'''
function renderCaps(){const el=$('caplist');el.replaceChildren();caps.forEach((c,i)=>{const box=document.createElement('div');box.className='future';box.style.marginTop='8px';const row=document.createElement('div');row.className='grid';for(const [key,label] of [['start','Başlangıç (sn)'],['end','Bitiş (sn)']]){const wrap=document.createElement('div'),l=document.createElement('label'),input=document.createElement('input');input.type='number';input.min=0;input.max=30;input.step='0.01';input.value=c[key];l.textContent=label;l.htmlFor='cap-'+i+'-'+key;input.id=l.htmlFor;input.onchange=()=>{c[key]=input.valueAsNumber;};wrap.append(l,input);row.append(wrap);}const t=document.createElement('textarea');t.rows=2;t.maxLength=120;t.value=c.text;t.setAttribute('aria-label','Altyazı '+(i+1));t.oninput=()=>c.text=t.value;const del=document.createElement('button');del.textContent='Sil';del.className='secondary';del.onclick=()=>{caps.splice(i,1);renderCaps();};box.append(row,t,del);el.append(box);});controls();}
const cs=t=>$('capstatus').textContent=t;
$('addcap').onclick=()=>{if(caps.length>=150)return;const start=Math.min(29,Math.max(0,caps.at(-1)?.end||0));caps.push({start,end:Math.min(30,start+2),text:''});renderCaps();};
function validCaps(){return caps.every(c=>Number.isFinite(c.start)&&Number.isFinite(c.end)&&c.start>=0&&c.end>c.start&&c.end<=30.05&&c.text.length<=120);}
$('transcribe').onclick=async()=>{if(asrBusy||busy||loading||!clips.length)return;const file=$('clips').files[0];asrBusy=true;controls();cs('Ses çıkarılıyor…');try{const OC=window.OfflineAudioContext||window.webkitOfflineAudioContext;if(!OC)throw Error('Güncel Chrome kullan.');const oc=new OC(1,1,16000);let audio;try{audio=await oc.decodeAudioData(await file.arrayBuffer());}catch{throw Error('Bu video ses biçimi tarayıcıda çözülemedi. Farklı bir MP4 dene.');}const n=Math.min(480000,audio.length),pcm=new ArrayBuffer(n*2),view=new DataView(pcm);for(let i=0;i<n;i++){let s=0;for(let ch=0;ch<audio.numberOfChannels;ch++)s+=audio.getChannelData(ch)[i];s=Math.max(-1,Math.min(1,s/audio.numberOfChannels));view.setInt16(i*2,s<0?s*32768:s*32767,true);}cs('Konuşma yazıya dönüştürülüyor…');const res=await fetch('/admin/studio/transcribe',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Zavix-Studio':'1'},body:pcm,cache:'no-store',signal:AbortSignal.timeout(110000)});const data=await res.json();if(!res.ok)throw Error(data.error||'Altyazı oluşturulamadı.');caps=data.captions||[];cs(caps.length?'Altyazı hazır. Metinleri kontrol et ve gerekirse düzelt.':'Konuşma algılanamadı. Elle altyazı ekleyebilirsin.');}catch(e){cs(e.message||'Altyazı işlemi başarısız.');}finally{asrBusy=false;renderCaps();}};
function stamp(t){const ms=Math.max(0,Math.round(t*1000));return [Math.floor(ms/3600000),Math.floor(ms/60000)%60,Math.floor(ms/1000)%60].map(x=>String(x).padStart(2,'0')).join(':')+','+String(ms%1000).padStart(3,'0');}
$('srt').onclick=()=>{if(!validCaps()||!clips.length)return cs('Altyazı zamanlarını düzelt.');const {start,end}=clips[0];if(!Number.isFinite(start)||!Number.isFinite(end)||end<=start)return cs('Kesim zamanlarını düzelt.');const entries=caps.filter(c=>c.text.trim()&&c.end>start&&c.start<end).sort((a,b)=>a.start-b.start);if(!entries.length)return cs('Seçili kesimde altyazı yok.');const content=entries.map((c,i)=>(i+1)+'\n'+stamp(Math.max(start,c.start)-start)+' --> '+stamp(Math.min(end,c.end)-start)+'\n'+c.text.trim()).join('\n\n')+'\n';const url=URL.createObjectURL(new Blob([content],{type:'text/plain;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download='zavix-altyazi.srt';a.click();setTimeout(()=>URL.revokeObjectURL(url),10000);};
$('ecancel').onclick=''')
CAP_JS=CAP_JS.replace('const total=clips.reduce((a,c)=>a+c.end-c.start,0);','if(!validCaps())return say(\'Altyazı zamanlarını düzelt.\');const total=clips.reduce((a,c)=>a+c.end-c.start,0);')

@app.get('/admin/studio/captions')
def studio_captions_page():
    denied=authorize()
    if denied is not None: return denied
    nonce=secrets.token_urlsafe(24)
    html='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZAVIX Altyazı</title><style>'+CSS+'</style></head><body>'+CAP_BODY+'<script nonce="'+nonce+'">'+CAP_JS+'</script></body></html>'
    response=private_response(html)
    response.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-"+nonce+"'; img-src blob:; media-src blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    return response

# V16: client-side visual effects, without additional server dependencies.
_EFFECT_CONTROLS = '''<div class="grid"><div><label for="fxfilter">Renk filtresi</label><select id="fxfilter"><option value="none">Orijinal</option><option value="mono">Siyah beyaz</option><option value="warm">Sıcak</option><option value="cool">Soğuk</option><option value="cinema">Sinematik</option><option value="vivid">Canlı renkler</option><option value="retro">Retro</option></select></div><div><label for="fxlook">Görsel efekt</label><select id="fxlook"><option value="none">Yok</option><option value="vignette">Kenar karartma</option><option value="zoom">Yumuşak yakınlaşma</option></select></div></div><label for="fxtransition">Geçiş</label><select id="fxtransition"><option value="none">Normal kesim</option><option value="black">Siyaha yumuşak geçiş</option><option value="white">Beyaza yumuşak geçiş</option></select><p class="muted">Efektler çıktı videosuna uygulanır. Geçişler görüntüyü etkiler; ses ve seçilen süre korunur. Yavaş cihazlarda 720p seç.</p>'''
_EFFECT_JS = r'''
const fxIds=['fxfilter','fxlook','fxtransition'];
const fxFilters={none:'none',mono:'grayscale(1)',warm:'sepia(.24) saturate(1.18)',cool:'sepia(.13) hue-rotate(165deg) saturate(.85)',cinema:'contrast(1.18) saturate(.78) brightness(.95)',vivid:'saturate(1.5) contrast(1.08)',retro:'sepia(.65) contrast(.92)'};
function fxReady(context){return $('fxfilter').value==='none'||(context&&'filter' in context);}
function fxImage(context,source,w,h,iw,ih,t,d){
 const p=Math.max(0,Math.min(1,t/Math.max(.001,d)));
 const zoom=$('fxlook').value==='zoom'?1+.14*p:1;
 iw*=zoom;ih*=zoom;
 context.save();try{
 if('filter' in context)context.filter=fxFilters[$('fxfilter').value]||'none';
 context.drawImage(source,(w-iw)/2,(h-ih)/2,iw,ih);
 }finally{context.restore();}
 if($('fxlook').value==='vignette'){
 const r=Math.hypot(w,h)/2,g=context.createRadialGradient(w/2,h/2,Math.min(w,h)*.27,w/2,h/2,r);
 g.addColorStop(0,'rgba(0,0,0,0)');g.addColorStop(1,'rgba(0,0,0,.7)');context.fillStyle=g;context.fillRect(0,0,w,h);
 }
 const mode=$('fxtransition').value;if(mode!=='none'){
 const edge=Math.min(.35,d/3),a=edge>0?Math.max(0,1-Math.min(t,d-t)/edge):0;
 if(a>0){context.save();context.globalAlpha=Math.min(1,a);context.fillStyle=mode==='white'?'#fff':'#000';context.fillRect(0,0,w,h);context.restore();}
 }
}
'''

def _replace_once(s,old,new):
    if s.count(old)!=1: raise RuntimeError('V16 patch anchor mismatch: '+old[:100])
    return s.replace(old,new,1)

BODY=BODY.replace('V15.1 ALFA','V16 ALFA')
BODY=_replace_once(BODY,'<label for="caption">',_EFFECT_CONTROLS+'<label for="caption">')
JS=_replace_once(JS,'let job=null, resultURL=null, aiURL=null, aiBlob=null;', 'let job=null, resultURL=null, aiURL=null, aiBlob=null;'+_EFFECT_JS)
JS=_replace_once(JS,"['music','volume','repeat','aiuse']", "['music','volume','repeat','aiuse',...fxIds]")
JS=_replace_once(JS,'function draw(im,caption){','function draw(im,caption,t=0,d=3){')
JS=_replace_once(JS,'ctx.drawImage(im,(w-iw)/2,(h-ih)/2,iw,ih);','fxImage(ctx,im,w,h,iw,ih,t,d);')
JS=_replace_once(JS,"if(job)return;const files=Array.from($('photos').files);", "if(job)return;if(!fxReady(ctx))return status('Bu tarayıcı renk filtrelerini desteklemiyor. Orijinal filtresini seç.');const files=Array.from($('photos').files);")
JS=_replace_once(JS,'draw(j.photos[0],caption);','draw(j.photos[0],caption,0,seconds);')
JS=_replace_once(JS,'draw(j.photos[Math.min(j.photos.length-1,Math.floor(elapsed/seconds))],caption);','draw(j.photos[Math.min(j.photos.length-1,Math.floor(elapsed/seconds))],caption,elapsed%seconds,seconds);')

# Both editors share the same rendering function, with captions drawn after effects.
def _fx_editor(body,js):
    body=body.replace('V14 ALFA','V16 ALFA').replace('V15.1 ALFA','V16 ALFA')
    body=_replace_once(body,'<label for="fit">',_EFFECT_CONTROLS+'<label for="fit">')
    js=_replace_once(js,"const $=id=>document.getElementById(id),cv=$('ecanvas'),cx=cv.getContext('2d');", "const $=id=>document.getElementById(id),cv=$('ecanvas'),cx=cv.getContext('2d');"+_EFFECT_JS)
    js=_replace_once(js,"['clips','eratio','eq','fit','keepaudio']", "['clips','eratio','eq','fit','keepaudio',...fxIds]")
    js=_replace_once(js,'cx.drawImage(v,(w-iw)/2,(h-ih)/2,iw,ih);',"const c=clips.find(x=>x.v===v);fxImage(cx,v,w,h,iw,ih,c?Math.max(0,v.currentTime-c.start):0,c?c.end-c.start:1);")
    js=_replace_once(js,"if(!cx||!cv.captureStream||!window.MediaRecorder)return say('Güncel Chrome kullan.');", "if(!cx||!cv.captureStream||!window.MediaRecorder)return say('Güncel Chrome kullan.');if(!fxReady(cx))return say('Bu tarayıcı renk filtrelerini desteklemiyor. Orijinal filtresini seç.');")
    return body,js
EDIT_BODY,EDIT_JS=_fx_editor(EDIT_BODY,EDIT_JS)
CAP_BODY,CAP_JS=_fx_editor(CAP_BODY,CAP_JS)

# V17: admin-only Turkish to English translation and synthetic narration.
# Translation is explicitly opt-in; never send raw audio to the translation provider.
from urllib.parse import urlencode
from urllib.request import urlopen, Request
from html import unescape
_translate_lock=threading.Lock()
_translate_last=0.0

@app.post('/admin/studio/translate')
def studio_translate():
    global _translate_last
    denied=authorize()
    if denied is not None: return denied
    if (request.headers.get('X-Zavix-Studio')!='1' or request.headers.get('Sec-Fetch-Site')=='cross-site' or request.headers.get('Origin') not in (None,_dk408_origin())):
        return voice_error('İstek reddedildi.',403)
    if not request.is_json or request.content_length is None or request.content_length>4096:
        return voice_error('Geçersiz istek.',400)
    data=request.get_json(silent=True)
    if not isinstance(data,dict) or data.get('consent') is not True: return voice_error('Çeviri servisine metin gönderimi için onay gerekiyor.',400)
    text=data.get('text')
    if not isinstance(text,str) or not text.strip() or len(text.encode('utf-8'))>500: return voice_error('Metin 500 UTF-8 baytını geçemez. Kısaltıp tekrar dene.',400)
    if not _translate_lock.acquire(blocking=False): return voice_error('Başka bir çeviri sürüyor.',429)
    try:
        now=time.monotonic()
        if _translate_last and now-_translate_last<5: return voice_error('5 saniye sonra tekrar dene.',429)
        _translate_last=now
        url='https://api.mymemory.translated.net/get?'+urlencode({'q':text.strip(),'langpair':'tr|en'})
        with urlopen(Request(url,headers={'Accept':'application/json','User-Agent':'ZAVIX-Studio-Alpha/1.0'}),timeout=15) as r:
            raw=r.read(65537)
        if len(raw)>65536: raise ValueError('response too large')
        payload=json.loads(raw)
        if str(payload.get('responseStatus'))!='200' or payload.get('quotaFinished'):
            return voice_error('Çeviri servisi kullanılamıyor veya ücretsiz kota doldu. Elle İngilizce metin girebilirsin.',503)
        translated=unescape(payload['responseData']['translatedText']).strip()
        if not translated or len(translated)>2000: raise ValueError('invalid translation')
        result=app.json.response({'text':translated})
        result.headers['Cache-Control']='no-store, private'
        return result
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
        app.logger.warning('ZAVIX translation failed: %s (text omitted)', type(exc).__name__)
        return voice_error('Çeviri servisine ulaşılamadı. Elle İngilizce metin girebilirsin.',503)
    finally: _translate_lock.release()

BODY=BODY.replace('V16 ALFA','V17 ALFA')
BODY=_replace_once(BODY,'<section class="panel"><h2>Sonraki geliştirmeler','<section class="panel"><h2>Türkçeden İngilizceye dublaj</h2><p class="muted">Konuşmayı yazıya çevir, İngilizce metni düzenle ve yapay sesle videoyu yeniden oluştur.</p><a class="download" href="/admin/studio/dub">Dublaj aracını aç →</a></section><section class="panel"><h2>Sonraki geliştirmeler')
_DUB_CONTROLS='''<h2>3. İngilizce çeviri ve dublaj</h2><p class="muted">Önce Türkçe altyazıyı oluştur ve hataları düzelt. Bu araç tüm videoyu tek bir İngilizce kadın anlatımıyla yeniden seslendirir. Dudak veya cümle eşlemesi yoktur. Orijinal ses kaldırılır.</p><label for="dubsource">Türkçe kaynak metin (düzenlenebilir)</label><textarea id="dubsource" rows="3" maxlength="500"></textarea><button id="dubcopy" class="secondary">Altyazı metnini al</button><label style="display:flex;gap:8px;align-items:center"><input id="dubconsent" type="checkbox" style="width:auto"> Metnin MyMemory dış çeviri servisine gönderilmesini kabul ediyorum. Özel veya kişisel bilgi gönderme.</label><button id="dubtranslate">İngilizceye çevir</button><label for="dubtext">İngilizce seslendirme (en fazla 250 karakter; elle de yazabilirsin)</label><textarea id="dubtext" rows="3" maxlength="250"></textarea><button id="dubvoice">İngilizce ses oluştur</button><p id="dubstatus" role="status" class="muted"></p><audio id="dubaudio" controls hidden></audio><a id="dubsave" class="download" hidden>MP3 indir</a><label style="display:flex;gap:8px;align-items:center"><input id="dubcaps" type="checkbox" style="width:auto"> Türkçe altyazıyı da göster</label><h2 style="margin-top:20px">4. Çıktı ayarları</h2>'''
DUB_BODY=CAP_BODY.replace('V16 ALFA','V17 ALFA').replace('Otomatik altyazı</h1>','İngilizce dublaj</h1>').replace('<h2 style="margin-top:20px">3. Çıktı ayarları</h2>',_DUB_CONTROLS).replace('<input id="keepaudio" style="width:auto" type="checkbox" checked> Orijinal sesi koru','<input id="keepaudio" style="width:auto" type="checkbox" hidden> İngilizce yapay ses kullanılacak').replace('Videoyu oluştur</button>','Dublajlı videoyu oluştur</button>')
DUB_JS=CAP_JS
DUB_JS=DUB_JS.replace('busy||loading||asrBusy','busy||loading||asrBusy||dubBusy')
DUB_JS=_replace_once(DUB_JS,'let caps=[],asrBusy=false;', 'let caps=[],asrBusy=false; let dubBusy=false,dubBlob=null,dubURL=null;')
DUB_JS=_replace_once(DUB_JS,"$('export').disabled=busy||loading||asrBusy||dubBusy||!clips.length;", "$('export').disabled=busy||loading||asrBusy||dubBusy||!clips.length||!dubBlob; ['dubsource','dubcopy','dubconsent','dubtranslate','dubtext','dubvoice','dubcaps'].forEach(id=>$(id).disabled=busy||loading||asrBusy||dubBusy); if(dubBusy){$('clips').disabled=true;$('transcribe').disabled=true;}")
# Clear a stale voice when the input video or target text changes.
DUB_JS=_replace_once(DUB_JS,'function clearClips(){caps=[];',"function clearClips(){clearDub();$('dubsource').value='';$('dubtext').value='';caps=[];")
DUB_JS=_replace_once(DUB_JS,'paintCaption(cx,w,h,v.currentTime);',"if($('dubcaps').checked)paintCaption(cx,w,h,v.currentTime);")
DUB_JS=_replace_once(DUB_JS,"const keep=$('keepaudio').checked;", "if(dubBusy||!dubBlob)return say('Önce İngilizce sesi oluştur.');if(clips.length!==1||Math.abs(clips[0].start)>.01||Math.abs(clips[0].end-clips[0].v.duration)>.06)return say('Bu dublaj testinde tüm videoyu seç; önce düzenleyicide kesebilirsin.');const keep=true;")
DUB_JS=_replace_once(DUB_JS,"const dest=ac?.createMediaStreamDestination();if(ac){for(const c of clips){if(!c.node){c.node=ac.createMediaElementSource(c.v);c.node.connect(dest);}sources.push(c.node);}}else for(const c of clips)c.v.muted=true;", "const dest=ac.createMediaStreamDestination();const dub=ac.createBufferSource();dub.buffer=await ac.decodeAudioData(await dubBlob.arrayBuffer());const rate=Math.max(1,dub.buffer.duration/Math.max(.1,total-.15));if(rate>1.35)throw Error('İngilizce ses videodan çok uzun. Metni kısalt ve yeniden ses oluştur.');dub.playbackRate.value=rate;dub.connect(dest);sources.push(dub);for(const c of clips)c.v.muted=true;")
DUB_JS=_replace_once(DUB_JS,'rec.start(250);say(', 'rec.start(250);dub.start();say(')
DUB_JS=_replace_once(DUB_JS,"if(keep){for(const c of clips){const v=document.createElement('video');", "if(false){for(const c of clips){const v=document.createElement('video');")
# Insert handlers before the final controls() invocation.
_DUB_JS=r'''
const ds=t=>$('dubstatus').textContent=t;
function clearDub(){dubBlob=null;if(dubURL)URL.revokeObjectURL(dubURL);dubURL=null;$('dubaudio').pause();$('dubaudio').removeAttribute('src');$('dubaudio').load();$('dubaudio').hidden=$('dubsave').hidden=true;}
$('dubtext').oninput=()=>{clearDub();controls();};
$('dubcopy').onclick=()=>{$('dubsource').value=caps.map(c=>c.text.trim()).filter(Boolean).join(' ');ds('Türkçe metin hazır. Kontrol et.');};
async function dubRequest(url,body){const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json','X-Zavix-Studio':'1'},body:JSON.stringify(body),cache:'no-store',signal:AbortSignal.timeout(110000)});if(!r.ok){let data;try{data=await r.json();}catch{}throw Error(data?.error||'İşlem başarısız.');}return r;}
$('dubtranslate').onclick=async()=>{if(dubBusy||busy||asrBusy||loading)return;const text=$('dubsource').value.trim();if(!text||new TextEncoder().encode(text).length>500)return ds('Türkçe metni 500 bayttan kısa tut.');if(!$('dubconsent').checked)return ds('Önce dış servis onayını işaretle.');dubBusy=true;controls();ds('Çeviri hazırlanıyor…');try{const data=await (await dubRequest('/admin/studio/translate',{text,consent:true})).json();clearDub();$('dubtext').value=data.text;ds(data.text.length>250?'Çeviri hazır. Ses için İngilizce metni 250 karaktere kısalt.':'Çeviri hazır. Kontrol et ve sesi oluştur.');}catch(e){ds(e.message);}finally{dubBusy=false;controls();}};
$('dubvoice').onclick=async()=>{if(dubBusy||busy||asrBusy||loading)return;const text=$('dubtext').value.trim();if(!text||text.length>250)return ds('1–250 karakter İngilizce metin yaz.');dubBusy=true;clearDub();controls();ds('İngilizce ses hazırlanıyor…');try{const r=await dubRequest('/admin/studio/voice',{text,rate:1,language:'en'});if(!r.headers.get('Content-Type')?.includes('audio/mpeg'))throw Error('Geçersiz ses yanıtı.');dubBlob=await r.blob();if(!dubBlob.size)throw Error('Ses boş.');dubURL=URL.createObjectURL(dubBlob);$('dubaudio').src=dubURL;$('dubaudio').hidden=false;$('dubsave').href=dubURL;$('dubsave').download='zavix-english.mp3';$('dubsave').hidden=false;ds('Ses hazır. Ön izle, indir veya videoyu oluştur.');}catch(e){clearDub();ds(e.message);}finally{dubBusy=false;controls();}};
window.addEventListener('pagehide',()=>{if(dubURL)URL.revokeObjectURL(dubURL);});
'''
assert DUB_JS.endswith('controls();\n})();')
DUB_JS=DUB_JS[:-len('controls();\n})();')]+_DUB_JS+'controls();\n})();'

# V17.1: explicit browser translation and visible mobile file-selection feedback.
BODY=BODY.replace('V17 ALFA','V17.1 ALFA')
DUB_BODY=DUB_BODY.replace('V17 ALFA','V17.1 ALFA')
DUB_BODY=_replace_once(DUB_BODY,'accept="video/mp4,video/webm"','accept="video/*,.mp4,.webm"')
DUB_BODY=_replace_once(DUB_BODY,'<div id="cliplist"></div>','<p id="pickstatus" role="status" class="muted">Tek MP4 veya WebM seç: en fazla 30 saniye ve 30 MB.</p><div id="cliplist"></div>')
DUB_BODY=DUB_BODY.replace('Metnin MyMemory dış çeviri servisine gönderilmesini kabul ediyorum.','Metnin telefonumdan doğrudan MyMemory dış çeviri servisine gönderilmesini kabul ediyorum.')
DUB_JS=_replace_once(DUB_JS,"const say=t=>$('estatus').textContent=t;", "const say=t=>{$('estatus').textContent=t;};const pick=t=>{$('pickstatus').textContent=t;say(t);};")
start=DUB_JS.index("$('clips').onchange=async()=>")
end=DUB_JS.index('function draw(v)',start)
handler=DUB_JS[start:end]
handler=handler.replace('say(', 'pick(').replace("(!f.type&&/\\.(mp4|webm)$/i.test(f.name))", "(/\\.(mp4|webm)$/i.test(f.name))")
handler=handler.replace("event(v,'loadedmetadata',10000)","event(v,'loadedmetadata',25000)")
handler=handler.replace("v.playsInline=true;v.preload='metadata';", "v.playsInline=true;v.muted=true;v.preload='metadata';")
handler=handler.replace("pick('Kesilecek saniyeleri ve çıktı ayarlarını seç.');", "pick('Video seçildi: '+clips[0].name+' · '+clips[0].v.duration.toFixed(1)+' sn. Şimdi altyazı oluşturabilirsin.');")
handler=handler.replace("if(!files.length)return pick('Önce video seç.');", "if(!files.length){controls();return pick('Video seçilmedi.');}")
DUB_JS=DUB_JS[:start]+handler+DUB_JS[end:]
_DUB_TRANSLATE_BROWSER=r"""async function translateInBrowser(text){
 const url=new URL('https://api.mymemory.translated.net/get');url.searchParams.set('q',text);url.searchParams.set('langpair','tr|en');
 let r;try{r=await fetch(url.toString(),{method:'GET',credentials:'omit',referrerPolicy:'no-referrer',cache:'no-store',signal:AbortSignal.timeout(20000)});}catch{throw Error('Chrome çeviri bağlantısı başarısız. İnternet bağlantısını kontrol et veya elle İngilizce metin gir.');}
 if(!r.ok)throw Error('Çeviri servisi HTTP '+r.status+' yanıtı verdi. Elle İngilizce metin girebilirsin.');
 let data;try{data=await r.json();}catch{throw Error('Çeviri servisinin yanıtı okunamadı.');}
 if(data.quotaFinished||String(data.responseStatus)!=='200')throw Error('Çeviri servisi isteği reddetti veya kota doldu. Elle İngilizce metin girebilirsin.');
 if(typeof data.responseData?.translatedText!=='string'||!data.responseData.translatedText.trim()||data.responseData.translatedText.length>2000)throw Error('Geçerli çeviri alınamadı.');
 return {text:data.responseData.translatedText.trim()};
}
"""
DUB_JS=_replace_once(DUB_JS,"$('dubtranslate').onclick=",_DUB_TRANSLATE_BROWSER+"$('dubtranslate').onclick=")
DUB_JS=_replace_once(DUB_JS,"const data=await (await dubRequest('/admin/studio/translate',{text,consent:true})).json();","const data=await translateInBrowser(text);")

@app.get('/admin/studio/dub')
def studio_dub_page():
    denied=authorize()
    if denied is not None: return denied
    nonce=secrets.token_urlsafe(24)
    html='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZAVIX Dublaj</title><style>'+CSS+'</style></head><body>'+DUB_BODY+'<script nonce="'+nonce+'">'+DUB_JS+'</script></body></html>'
    response=private_response(html)
    response.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-"+nonce+"'; img-src blob:; media-src blob:; connect-src 'self' https://api.mymemory.translated.net; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    return response

# V18: opt-in high resolution export, retaining V17.1 behavior and admin access.
_4K_NOTE = '<p class="muted">4K deneysel: en fazla 15 saniye; fotoğraf aracında en fazla 3 fotoğraf. Dikey/yatay 2160 × 3840 / 3840 × 2160; kare 2160 × 2160. Cihaz desteklemiyorsa 1080p seç. Düşük çözünürlüklü kaynakta yeni detay üretmez.</p>'
_4K_OPTION = '<option value="2160">4K · Deneysel (2160p)</option>'
_4K_CHECK = r'''async function verify4k(blob,w,h){
 const v=document.createElement('video'),u=URL.createObjectURL(blob);
 try{await new Promise((resolve,reject)=>{const t=setTimeout(()=>done(Error('4K çıktı doğrulanamadı. 1080p ile tekrar dene.')),10000);function done(e){clearTimeout(t);v.onloadedmetadata=v.onerror=null;e?reject(e):resolve();}v.onloadedmetadata=()=>done();v.onerror=()=>done(Error('4K çıktı açılamadı. 1080p ile tekrar dene.'));v.preload='metadata';v.src=u;});
 if(v.videoWidth!==w||v.videoHeight!==h)throw Error('Cihaz seçilen 4K boyutunu üretmedi ('+v.videoWidth+' × '+v.videoHeight+'). 1080p ile tekrar dene.');
 }finally{v.removeAttribute('src');v.load();URL.revokeObjectURL(u);}
}'''

def _quality_body(body,photo=False):
    import re
    body=re.sub(r'V\d+(?:\.\d+)? ALFA','V18 ALFA',body)
    marker='<option value="720">720p · HD (daha hafif)</option></select>' if photo else '<option value="1080">1080p · Full HD</option></select>'
    return _replace_once(body,marker,marker[:-len('</select>')]+_4K_OPTION+'</select>'+_4K_NOTE)

BODY=_quality_body(BODY,True)
JS=_replace_once(JS,"const $=id=>document.getElementById(id), canvas=$('canvas'), ctx=canvas.getContext('2d');","const $=id=>document.getElementById(id), canvas=$('canvas'), ctx=canvas.getContext('2d');\n"+_4K_CHECK)
JS=_replace_once(JS,"const music=$('music').files[0];", "const high=$('quality').value==='2160';if(high&&(files.length>3||files.length*Number($('duration').value)>15))return status('4K için en fazla 3 fotoğraf ve toplam 15 saniye seç.');const music=$('music').files[0];")
JS=_replace_once(JS,"const q=$('quality').value==='1080'?1080:720,long=q===1080?1920:1280;","const q=Number($('quality').value),long=q===2160?3840:q===1080?1920:1280;")
JS=_replace_once(JS,'videoBitsPerSecond:q===1080?10000000:5000000','videoBitsPerSecond:q===2160?25000000:q===1080?10000000:5000000')
JS=_replace_once(JS,'j.rec.onstop=()=>{','j.rec.onstop=async()=>{')
JS=_replace_once(JS,"finish(j,blob.size?'Video hazır. Ön izle veya kaydet.':'Video oluşturulamadı.',blob);", "if(high){try{await verify4k(blob,w,h);}catch(e){if(job===j)abort(e.message);return;}}finish(j,blob.size?'Video hazır. '+w+' × '+h+' · Ön izle veya kaydet.':'Video oluşturulamadı.',blob);")
# Use generic container negotiation for UHD rather than an explicitly low H.264 level.
JS=_replace_once(JS,"const mime=formats.find(t=>MediaRecorder.isTypeSupported(t));", "const mime=(high?(music?['video/mp4','video/webm;codecs=vp9,opus','video/webm;codecs=vp8,opus','video/webm']:['video/mp4','video/webm;codecs=vp9','video/webm;codecs=vp8','video/webm']):formats).find(t=>MediaRecorder.isTypeSupported(t));")
JS=_replace_once(JS,"j.rec.onerror=()=>abort('Video kaydı başarısız. Daha az fotoğrafla tekrar dene.');", "j.rec.onerror=()=>abort(high?'4K video kaydı başarısız. 1080p ile tekrar dene.':'Video kaydı başarısız. Daha az fotoğrafla tekrar dene.');")

def _quality_editor(body,js):
    body=_quality_body(body)
    js=_replace_once(js,"const $=id=>document.getElementById(id),cv=$('ecanvas'),cx=cv.getContext('2d');", "const $=id=>document.getElementById(id),cv=$('ecanvas'),cx=cv.getContext('2d');\n"+_4K_CHECK)
    js=_replace_once(js,'const total=clips.reduce((a,c)=>a+c.end-c.start,0);',"const total=clips.reduce((a,c)=>a+c.end-c.start,0);const high=$('eq').value==='2160';if(high&&total>15.001)return say('4K için toplam çıktı süresi en fazla 15 saniye.');")
    old="const mime=['video/mp4;codecs=avc1.42001f'+(keep?',mp4a.40.2':''),'video/mp4','video/webm;codecs=vp8'+(keep?',opus':''),'video/webm'].find(m=>MediaRecorder.isTypeSupported(m));"
    new="const mime=(high?['video/mp4','video/webm;codecs=vp9'+(keep?',opus':''),'video/webm;codecs=vp8'+(keep?',opus':''),'video/webm']:['video/mp4;codecs=avc1.42001f'+(keep?',mp4a.40.2':''),'video/mp4','video/webm;codecs=vp8'+(keep?',opus':''),'video/webm']).find(m=>MediaRecorder.isTypeSupported(m));"
    js=_replace_once(js,old,new)
    js=_replace_once(js,"const q=Number($('eq').value),long=q===1080?1920:1280;", "const q=Number($('eq').value),long=q===2160?3840:q===1080?1920:1280;")
    js=_replace_once(js,'videoBitsPerSecond:q===1080?10000000:5000000','videoBitsPerSecond:q===2160?25000000:q===1080?10000000:5000000')
    js=_replace_once(js,"if(!blob.size)throw Error('Video kaydı boş.');", "if(!blob.size)throw Error('Video kaydı boş.');if(high)await verify4k(blob,cv.width,cv.height);if(signal.aborted)throw Error('İşlem iptal edildi.');")
    js=_replace_once(js,"saved=true;say('Video hazır. Ön izle veya kaydet.');", "saved=true;say('Video hazır. '+cv.width+' × '+cv.height+' · Ön izle veya kaydet.');")
    js=_replace_once(js,"catch(e){say(e.message||'Video oluşturulamadı.');}","catch(e){say((e.message||'Video oluşturulamadı.')+(high?' Gerekirse 1080p ile tekrar dene.':''));}")
    return body,js

EDIT_BODY,EDIT_JS=_quality_editor(EDIT_BODY,EDIT_JS)
CAP_BODY,CAP_JS=_quality_editor(CAP_BODY,CAP_JS)
DUB_BODY,DUB_JS=_quality_editor(DUB_BODY,DUB_JS)

# V19: isolated administrator-only membership/quota test. Existing production
# tools remain unchanged; simulated credits are not linked to exports or billing.
import hashlib as _acct_hash
import re
import hmac as _acct_hmac
from datetime import datetime as _acct_dt, timezone as _acct_tz, timedelta as _acct_delta
from html import escape as _acct_escape
from flask import redirect as _acct_redirect
from stats import redis as _acct_redis, persistent as _acct_persistent

_ACCT_PATH = '/admin/studio/account-test'
_ACCT_PREFIX = 'zavix:studio:alpha19:'
_ACCT_COOKIE = 'zavix_studio_v20_session'
_ACCT_CSRF_COOKIE = '__Host-zavix_studio_test_csrf'

def _acct_csrf_valid(value):
    return isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_-]{43}', value) is not None

_ACCT_LIMIT = 5
_ACCT_LUA = """local n=tonumber(redis.call('GET',KEYS[1]) or '0'); if n>=5 then return -1 end; n=redis.call('INCR',KEYS[1]); redis.call('EXPIRE',KEYS[1],777600); return n"""


def _acct_password(password, salt):
    return _acct_hash.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt), 600000).hex()


def _studio_week(now=None):
    # Calendar week starts Monday 00:00 in Turkey (UTC+3 year-round).
    day = (now or _acct_dt.now(_acct_tz.utc)).astimezone(_acct_tz(_acct_delta(hours=3))).date()
    return day - _acct_delta(days=day.weekday())


def _acct_week_key(user, now=None):
    return _ACCT_PREFIX+'quota-week:'+user+':'+_studio_week(now).isoformat()


def _acct_session_key(token):
    return _ACCT_PREFIX+'session:'+_acct_hash.sha256(token.encode('ascii')).hexdigest()


def _acct_user(token):
    if not token or not re.fullmatch(r'[A-Za-z0-9_-]{43}', token):
        return None
    user = _acct_redis('GET', _acct_session_key(token))
    if not isinstance(user,str) or not re.fullmatch(r'[a-z0-9_]{3,24}',user):
        return None
    return user if _acct_redis('EXISTS',_ACCT_PREFIX+'user:'+user) else None


def _acct_render(user=None, used=0, msg='', status=200):
    esc=_acct_escape
    csrf=request.cookies.get(_ACCT_CSRF_COOKIE,'')
    if not _acct_csrf_valid(csrf):
        csrf=secrets.token_urlsafe(32)
    if user:
        panel=f'''<h2>Test hesabı: {esc(user)}</h2><p>Kalan haftalık deneme hakkı: <strong>{max(0,5-used)} / 5</strong></p><progress max="5" value="{min(5,used)}"></progress><p>Her pazartesi 00.00 (Türkiye saati) yenilenir. Kullanılmayan haklar devretmez.</p><form method="post"><button name="action" value="consume">Bir video hakkını test et</button><button class="secondary" name="action" value="logout">Çıkış yap</button></form>'''
    else:
        panel='''<h2>Test hesabı oluştur veya giriş yap</h2><form method="post"><label for="username">Kullanıcı adı (3–24, a-z / 0-9 / _)</label><input id="username" name="username" minlength="3" maxlength="24" autocomplete="username" required><label for="password">Test şifresi (12–128 karakter)</label><input id="password" name="password" type="password" minlength="12" maxlength="128" autocomplete="off" required><button name="action" value="register">Test hesabı oluştur</button><button class="secondary" name="action" value="login">Giriş yap</button></form>'''
    panel=panel.replace('<form method="post">', '<form method="post"><input type="hidden" name="csrf" value="'+csrf+'">')
    body='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZAVIX V20.2 Üyelik testi</title><style>'+CSS+'</style></head><body><main><a href="/admin/studio">← Studio</a><h1>V20.2 · Üyelik ve kota</h1><p class="muted">Yalnızca yöneticiye açık test. Gerçek e-posta veya kullandığın şifreyi girme. Test hesabı 7 gün sonra silinir. Kota düğmesi gerçek video üretmez veya ücret almaz. Gerçek video araçlarının kotası ayrıdır; aşağıdaki düğme yalnızca simülasyonu test eder.</p><section class="panel">'+panel+'<p role="status">'+esc(msg)+'</p></section></main></body></html>'
    r=private_response(body,status)
    r.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    r.headers['Referrer-Policy']='same-origin'
    r.set_cookie(_ACCT_CSRF_COOKIE,csrf,max_age=3600,path='/',secure=True,httponly=True,samesite='Strict')
    return r


@app.route(_ACCT_PATH, methods=['GET','POST'])
def studio_account_test():
    denied=authorize()
    if denied is not None:
        return denied
    if request.method=='POST':
        origin=request.headers.get('Origin')
        if origin not in (None,'null',_dk408_origin()) or request.headers.get('Sec-Fetch-Site') in ('cross-site','same-site'):
            return _acct_render(msg='İstek kaynağı doğrulanamadı.',status=403)
        if not request.content_length or request.content_length>4096 or request.mimetype!='application/x-www-form-urlencoded':
            return _acct_render(msg='Geçersiz istek.',status=400)
        csrf_cookie=request.cookies.get(_ACCT_CSRF_COOKIE,'')
        csrf_form=request.form.get('csrf','')
        if not (_acct_csrf_valid(csrf_cookie) and _acct_csrf_valid(csrf_form) and _acct_hmac.compare_digest(csrf_cookie,csrf_form)):
            return _acct_render(msg='Güvenlik doğrulaması yenilendi. Bilgilerini tekrar gir ve dene.',status=403)
    if not _acct_persistent():
        return _acct_render(msg='Kalıcı Redis bağlantısı gerekli.',status=503)
    try:
        token=request.cookies.get(_ACCT_COOKIE,'')
        user=_acct_user(token)
        if request.method=='POST':
            action=request.form.get('action','')
            if action=='logout':
                if user: _acct_redis('DEL',_acct_session_key(token))
                r=_acct_redirect(_ACCT_PATH,303)
                r.delete_cookie(_ACCT_COOKIE,path='/admin/studio',secure=True,httponly=True,samesite='Strict')
                r.headers['Cache-Control']='no-store, private'
                return r
            if action in ('register','login'):
                if user: return _acct_render(user,int(_acct_redis('GET',_acct_week_key(user)) or 0),'Önce çıkış yap.',409)
                name=request.form.get('username','').strip().lower()
                password=request.form.get('password','')
                if not re.fullmatch(r'[a-z0-9_]{3,24}',name) or not 12<=len(password)<=128:
                    return _acct_render(msg='Kullanıcı adı veya test şifresi geçersiz.',status=400)
                key=_ACCT_PREFIX+'user:'+name
                if action=='register':
                    salt=secrets.token_hex(16)
                    record=json.dumps({'salt':salt,'hash':_acct_password(password,salt)})
                    if _acct_redis('SET',key,record,'NX','EX',604800)!='OK':
                        return _acct_render(msg='Bu test kullanıcı adı kullanılıyor.',status=409)
                else:
                    raw=_acct_redis('GET',key)
                    record=json.loads(raw) if raw else {'salt':'0'*32,'hash':'0'*64}
                    valid=_acct_hmac.compare_digest(_acct_password(password,record['salt']),record['hash'])
                    if not raw or not valid:
                        return _acct_render(msg='Kullanıcı adı veya test şifresi yanlış. Yönetici şifresini burada kullanma.',status=403)
                if _v26_blocked(name,_v25_account(name)):
                    return _acct_render(msg='Bu test hesabı yönetici tarafından engellendi.',status=403)
                newtoken=secrets.token_urlsafe(32)
                if _acct_redis('SET',_acct_session_key(newtoken),name,'EX',3600)!='OK':
                    raise RuntimeError('session creation failed')
                r=_acct_redirect(_ACCT_PATH,303)
                r.set_cookie(_ACCT_COOKIE,newtoken,max_age=3600,secure=True,httponly=True,samesite='Strict',path='/admin/studio')
                r.headers['Cache-Control']='no-store, private'
                return r
            if action=='consume':
                if not user: return _acct_render(msg='Önce test hesabına giriş yap.',status=403)
                n=int(_acct_redis('EVAL',_ACCT_LUA,1,_acct_week_key(user)))
                if n<0: return _acct_render(user,5,'Haftalık 5 hak doldu. PRO / ek kredi daha sonra eklenecek. Ücret alınmadı.',429)
                return _acct_render(user,n,'Deneme hakkı kullanıldı. Gerçek video üretilmedi.')
            return _acct_render(msg='Geçersiz işlem.',status=400)
        return _acct_render(user,int(_acct_redis('GET',_acct_week_key(user)) or 0) if user else 0)
    except Exception:
        app.logger.warning('Studio account test: storage or processing unavailable')
        return _acct_render(msg='Üyelik test hizmeti şu an kullanılamıyor. Tekrar dene.',status=503)

BODY=BODY.replace('V18 ALFA','V19.1 ALFA',1).replace('<section class="panel"><h2>Sonraki geliştirmeler','<section class="panel"><h2>Üyelik ve kota testi · V19.1</h2><p class="muted">Yöneticiye özel deneme. Gerçek video üretimi henüz kotaya bağlı değil.</p><a class="download" href="/admin/studio/account-test">Üyelik testini aç →</a></section><section class="panel"><h2>Sonraki geliştirmeler',1)


# V20: administrator-only trial for real browser exports. The client is not a
# trusted enforcement boundary for a paid product; no billing is connected.
_EXPORT_PATH='/admin/studio/export-quota'
_EXPORT_LUA='''
local action=ARGV[1]; local ticket=ARGV[2]; local now=tonumber(ARGV[3]);
local entries=redis.call('HGETALL',KEYS[1]); local done=0; local pending=0;
for i=1,#entries,2 do
  if entries[i+1]=='done' then done=done+1
  elseif tonumber(entries[i+1])<=now then redis.call('HDEL',KEYS[1],entries[i])
  else pending=pending+1 end
end
local state=redis.call('HGET',KEYS[1],ticket)
if action=='reserve' then
  if done+pending>=5 then return {-1,done,pending} end
  redis.call('HSET',KEYS[1],ticket,now+300); pending=pending+1
elseif action=='commit' then
  if state=='done' then return {1,done,pending} end
  if not state or done>=5 then return {-2,done,pending} end
  redis.call('HSET',KEYS[1],ticket,'done'); done=done+1; pending=pending-1
elseif action=='release' then
  if state and state~='done' then redis.call('HDEL',KEYS[1],ticket); pending=pending-1 end
end
redis.call('EXPIRE',KEYS[1],777600)
return {1,done,pending}
'''

def _export_week():
    return _studio_week()

def _export_response(data,status=200):
    r=app.json.response(data); r.status_code=status
    r.headers['Cache-Control']='no-store, private'
    return r

@app.route(_EXPORT_PATH,methods=['GET','POST'])
def studio_export_quota():
    denied=authorize()
    if denied is not None: return denied
    if not _acct_persistent(): return _export_response({'error':'Kota veritabanı kullanılamıyor.'},503)
    try:
        user=_acct_user(request.cookies.get(_ACCT_COOKIE,''))
        if not user: return _export_response({'error':'Önce üyelik test ekranından giriş yap.'},403)
        current_week=_export_week(); day=current_week; action='status'; ticket=''; csrf=request.cookies.get(_ACCT_CSRF_COOKIE,'')
        if request.method=='POST':
            if (request.headers.get('Origin') not in (None,'null',_dk408_origin()) or request.headers.get('Sec-Fetch-Site') in ('cross-site','same-site') or request.headers.get('X-Zavix-Studio')!='1' or not _acct_csrf_valid(csrf) or not _acct_hmac.compare_digest(csrf,request.headers.get('X-Zavix-CSRF',''))):
                return _export_response({'error':'Güvenlik doğrulaması başarısız. Sayfayı yenile.'},403)
            if not request.content_length or request.content_length>2048 or not request.is_json: return _export_response({'error':'Geçersiz istek.'},400)
            data=request.get_json(silent=True)
            if not isinstance(data,dict): return _export_response({'error':'Geçersiz istek.'},400)
            action=data.get('action')
            if action=='reserve': ticket=secrets.token_urlsafe(24)
            elif action in ('commit','release'):
                full=data.get('ticket','')
                if not isinstance(full,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}:[A-Za-z0-9_-]{32}',full): return _export_response({'error':'Geçersiz video işlemi.'},400)
                datepart,ticket=full.split(':',1)
                if datepart not in (day.isoformat(),(day-_acct_delta(days=7)).isoformat()): return _export_response({'error':'Video işleminin süresi doldu.'},409)
                day=_acct_dt.fromisoformat(datepart).date()
            else: return _export_response({'error':'Geçersiz işlem.'},400)
        key=_ACCT_PREFIX+'exports-week:'+user+':'+day.isoformat()
        code,done,pending=map(int,_acct_redis('EVAL',_EXPORT_LUA,1,key,action,ticket,int(time.time())))
        result={'remaining':max(0,5-done),'available':max(0,5-done-pending),'used':done}
        if code==-1: return _export_response({**result,'error':'Haftalık hak doldu veya diğer işlemlerde ayrıldı. PRO henüz açık değil.'},429)
        if code==-2: return _export_response({**result,'error':'Video işleminin süresi doldu. Yeniden dene.'},409)
        if action=='reserve': result['ticket']=day.isoformat()+':'+ticket
        if day!=current_week:
            current_key=_ACCT_PREFIX+'exports-week:'+user+':'+current_week.isoformat()
            _,current_done,current_pending=map(int,_acct_redis('EVAL',_EXPORT_LUA,1,current_key,'status','',int(time.time())))
            result.update(remaining=max(0,5-current_done),available=max(0,5-current_done-current_pending),used=current_done)
        if request.method=='GET':
            if not _acct_csrf_valid(csrf): csrf=secrets.token_urlsafe(32)
            result['csrf']=csrf
            r=_export_response(result)
            r.set_cookie(_ACCT_CSRF_COOKIE,csrf,max_age=3600,path='/',secure=True,httponly=True,samesite='Strict')
            return r
        return _export_response(result)
    except Exception:
        app.logger.warning('Studio export quota unavailable')
        return _export_response({'error':'Kota bağlantısı başarısız. Tekrar dene.'},503)

_EXPORT_PANEL='''<section class="panel"><h2>V20.2 · Video kullanım hakkı</h2><p id="exportQuotaStatus" role="status">Kota kontrol ediliyor…</p><a href="/admin/studio/account-test">Test hesabına giriş / hesap yönetimi</a><p class="muted">Her pazartesi 00.00 (Türkiye saati) 5 hak yenilenir; kullanılmayan haklar devretmez. Gerçek çıktı kotası, deneme düğmesinden ayrıdır. Başarılı tarayıcı çıktıları sayılır. Ücret alınmaz.</p></section>'''
_EXPORT_JS=r'''
let exportCSRF=null, exportStatePending=null;
function exportShow(data){const el=$('exportQuotaStatus');if(el)el.textContent=data.error||('Kalan haftalık video hakkı: '+data.remaining+' / 5'+(data.available<data.remaining?' · Ayrılmış hak: '+(data.remaining-data.available):''));}
async function exportRequest(options){let r;try{r=await fetch('/admin/studio/export-quota',{credentials:'same-origin',cache:'no-store',signal:AbortSignal.timeout(40000),...options});}catch(e){throw Error('Kota bağlantısı zamanında yanıt vermedi. Sayfayı yenileyip yeniden dene.');}if(r.status===401)throw Error('Yönetici oturumu gerekli. Yönetim panelinden tekrar giriş yap.');if(!r.headers.get('content-type')?.includes('application/json'))throw Error('Sunucudan beklenmeyen yanıt geldi. Yönetim panelini kontrol et.');return r;}
async function exportState(){if(exportStatePending)return exportStatePending;exportStatePending=(async()=>{const r=await exportRequest({});const data=await r.json();exportShow(data);if(!r.ok)throw Error(data.error||'Kota kontrol edilemedi.');exportCSRF=data.csrf;return data;})();try{return await exportStatePending;}finally{exportStatePending=null;}}
async function exportAction(action,ticket){if(!exportCSRF)await exportState();const r=await exportRequest({method:'POST',headers:{'Content-Type':'application/json','X-Zavix-Studio':'1','X-Zavix-CSRF':exportCSRF},body:JSON.stringify({action,ticket}),keepalive:action==='release'});const data=await r.json();exportShow(data);if(!r.ok)throw Error(data.error||'Kota işlemi başarısız.');return data;}
async function exportReserve(){return (await exportAction('reserve')).ticket;}
async function exportCommit(ticket){await exportAction('commit',ticket);}
function exportRelease(ticket){if(ticket)exportAction('release',ticket).catch(()=>{});}
exportState().catch(e=>exportShow({error:e.message||'Kota kontrol edilemedi.'}));
'''

def _v20_body(body):
    return _replace_once(body,'<main>','<main>'+_EXPORT_PANEL)

def _v20_js(js,photo=False):
    # The scripts define $ on the first line, so insert immediately after that declaration.
    marker="const $=id=>document.getElementById(id), canvas=$('canvas'), ctx=canvas.getContext('2d');" if photo else "const $=id=>document.getElementById(id),cv=$('ecanvas'),cx=cv.getContext('2d');"
    js=_replace_once(js,marker,marker+'\n'+_EXPORT_JS)
    if photo:
        js=_replace_once(js,"function finish(j,message,blob){if(job!==j)return;job=null;", "function finish(j,message,blob){if(job!==j)return;if(!j.committed)exportRelease(j.ticket);job=null;")
        js=_replace_once(js,'j.stream=canvas.captureStream(24);',"j.ticket=await exportReserve();if(job!==j){exportRelease(j.ticket);return;}j.stream=canvas.captureStream(24);")
        js=_replace_once(js,"finish(j,blob.size?'Video hazır. '+w+' × '+h+' · Ön izle veya kaydet.':'Video oluşturulamadı.',blob);", "if(!blob.size)return abort('Video oluşturulamadı.');if(job!==j||j.cancelled)return;j.finalizing=true;$('cancel').disabled=true;try{await exportCommit(j.ticket);j.committed=true;}catch(e){if(job===j)abort(e.message);return;}finish(j,'Video hazır. '+w+' × '+h+' · Ön izle veya kaydet.',blob);")
        js=_replace_once(js,"if(document.hidden&&job)abort(","if(document.hidden&&job&&!job.finalizing)abort(")
    else:
        js=_replace_once(js,'chunks=[],saved=false;','chunks=[],saved=false,ticket=null,committed=false;')
        js=_replace_once(js,'stream=cv.captureStream(24);',"ticket=await exportReserve();if(signal.aborted)throw Error('İşlem iptal edildi.');stream=cv.captureStream(24);")
        js=_replace_once(js,'outURL=URL.createObjectURL(blob);',"$('ecancel').disabled=true;await exportCommit(ticket);committed=true;outURL=URL.createObjectURL(blob);")
        js=_replace_once(js,"finally{if(rec&&rec.state!=='inactive')", "finally{if(!committed)exportRelease(ticket);if(rec&&rec.state!=='inactive')")
    return js

BODY=_v20_body(BODY.replace('V19.1 ALFA','V20.2 ALFA').replace('Gerçek video üretimi henüz kotaya bağlı değil.','Deneme hesabı ve ayrı gerçek video kotası.'))
JS=_v20_js(JS,True)
EDIT_BODY,EDIT_JS=_v20_body(EDIT_BODY),_v20_js(EDIT_JS)
CAP_BODY,CAP_JS=_v20_body(CAP_BODY),_v20_js(CAP_JS)
DUB_BODY,DUB_JS=_v20_body(DUB_BODY),_v20_js(DUB_JS)

# V21: isolated, administrator-only plan and credit simulation. No payment,
# production quota changes, public entitlement, or actual video export.
_PLAN_PATH='/admin/studio/plan-test'
_PLAN_LUA='''
local action,week,month=ARGV[1],ARGV[2],ARGV[3]
local function read(k,d) return tonumber(redis.call('HGET',KEYS[1],k) or tostring(d)) end
local free=read('free',0); local pro=read('pro',0); local credits=read('credits',0)
local active=read('active',0); local limit=read('limit',100); local price=read('price',14990)
if redis.call('HGET',KEYS[1],'week')~=week then free=0 end
if redis.call('HGET',KEYS[1],'month')~=month then pro=0; active=0 end
local code=1; local source=0
if action=='activate' then active=1
elseif action=='cancel' then active=0
elseif action=='credit' then
  local n=tonumber(ARGV[4]); if n~=5 and n~=10 and n~=25 and n~=50 then return {-9} end
  if credits+n>1000 then code=-2 else credits=credits+n end
elseif action=='consume' then
  if active==1 and pro<limit then pro=pro+1; source=2
  elseif active==0 and free<5 then free=free+1; source=1
  elseif credits>0 then credits=credits-1; source=3
  else code=-1 end
elseif action=='settings' then
  local p=tonumber(ARGV[4]); local l=tonumber(ARGV[5]);
  if not p or p<100 or p>1000000 or p%1~=0 or not l or l<1 or l>1000 or l%1~=0 then return {-9} end
  price=p; limit=l
elseif action=='reset' then free=0; pro=0; credits=0; active=0; limit=100; price=14990
elseif action~='status' then return {-9} end
redis.call('HSET',KEYS[1],'week',week,'month',month,'free',free,'pro',pro,'credits',credits,'active',active,'limit',limit,'price',price)
redis.call('EXPIRE',KEYS[1],604800)
return {code,free,pro,credits,active,limit,price,source}
'''


def _plan_periods(now=None):
    local=(now or _acct_dt.now(_acct_tz.utc)).astimezone(_acct_tz(_acct_delta(hours=3)))
    return _studio_week(local).isoformat(), local.strftime('%Y-%m')


def _plan_money(cents):
    return f'{cents//100},{cents%100:02d} TL'


def _plan_page(user=None,state=None,msg='',status=200):
    csrf=request.cookies.get(_ACCT_CSRF_COOKIE,'')
    if not _acct_csrf_valid(csrf): csrf=secrets.token_urlsafe(32)
    esc=_acct_escape
    hidden='<input type="hidden" name="csrf" value="'+csrf+'">'
    if state is None:
        content='<section class="panel"><p>'+esc(msg)+'</p><a class="download" href="/admin/studio/account-test">Test hesabına giriş</a></section>'
    else:
        _,free,pro,credits,active,limit,price,_=state
        plan='PRO TEST' if active else 'FREE TEST'
        content=f'''<section class="panel"><div class="tag">{esc(user)} · {plan}</div><h2>Deneme bakiyesi</h2><p>Haftalık FREE: <strong>{max(0,5-free)} / 5</strong></p><p>Aylık PRO: <strong>{max(0,limit-pro)} / {limit}</strong> {'· aktif' if active else '· aktif değil'}</p><p>Ek kredi: <strong>{credits}</strong></p><form method="post">{hidden}<button name="action" value="consume">Bir video hakkını simüle et</button></form><p role="status">{esc(msg)}</p></section>
        <section class="panel"><h2>ZAVIX PRO</h2><p><strong>{_plan_money(price)} / ay</strong> · Taslak fiyat</p><p>Aylık {limit} video. Bu simülasyonda PRO aktifken önce PRO kotası, sonra ek kredi kullanılır. FREE ve PRO hakları toplanmaz. PRO denemesi takvim ayı sonunda kapanır; otomatik tahsilat yoktur.</p><form method="post">{hidden}<button name="action" value="activate">PRO denemesini etkinleştir</button><button class="secondary" name="action" value="cancel">PRO denemesini kapat</button></form></section>
        <section class="panel"><h2>Ek video kredileri</h2><p class="muted">Test kredileri haftalık yenilenmede silinmez. Bunlar gerçek satın alma değildir.</p><form method="post">{hidden}<button name="action" value="credit5">+5 · 19,90 TL</button><button name="action" value="credit10">+10 · 34,90 TL</button><button name="action" value="credit25">+25 · 69,90 TL</button><button name="action" value="credit50">+50 · 119,90 TL</button></form></section>
        <section class="panel"><h2>Yönetici · paket ayarı (test)</h2><p class="muted">Yalnızca bu test hesabına uygulanır; gerçek fiyat değildir.</p><form method="post">{hidden}<label>PRO fiyatı (kuruş; 14990 = 149,90 TL)</label><input name="price" type="number" min="100" max="1000000" value="{price}" required><label>Aylık PRO video hakkı</label><input name="limit" type="number" min="1" max="1000" value="{limit}" required><button name="action" value="settings">Test ayarını kaydet</button></form><form method="post">{hidden}<button class="secondary" name="action" value="reset">Yalnızca paket denemesini sıfırla</button></form></section>'''
    body='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZAVIX V21 Paket testi</title><style>'+CSS+'</style></head><body><main><a href="/admin/studio">← Studio</a><h1>V21 · PRO ve ek kredi</h1><p class="muted">Yöneticiye özel simülasyon. Para alınmaz, gerçek video hakkı değişmez. Test hesabı ve verileri geçicidir.</p>'+content+'</main></body></html>'
    r=private_response(body,status)
    r.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    r.headers['Referrer-Policy']='same-origin'
    r.set_cookie(_ACCT_CSRF_COOKIE,csrf,max_age=3600,path='/',secure=True,httponly=True,samesite='Strict')
    return r


@app.route(_PLAN_PATH,methods=['GET','POST'])
def studio_plan_test():
    denied=authorize()
    if denied is not None: return denied
    if request.method=='POST':
        if (request.headers.get('Origin') not in (None,'null',_dk408_origin()) or request.headers.get('Sec-Fetch-Site') in ('cross-site','same-site') or not request.content_length or request.content_length>4096 or request.mimetype!='application/x-www-form-urlencoded'):
            return _plan_page(msg='Geçersiz istek.',status=403)
        cookie=request.cookies.get(_ACCT_CSRF_COOKIE,''); supplied=request.form.get('csrf','')
        if not (_acct_csrf_valid(cookie) and _acct_csrf_valid(supplied) and _acct_hmac.compare_digest(cookie,supplied)):
            return _plan_page(msg='Güvenlik doğrulaması başarısız. Sayfayı yeniden aç.',status=403)
    if not _acct_persistent(): return _plan_page(msg='Kalıcı Redis bağlantısı gerekli.',status=503)
    try:
        user=_acct_user(request.cookies.get(_ACCT_COOKIE,''))
        if not user: return _plan_page(msg='Önce test hesabına giriş yap.',status=403)
        action='status'; a='0'; b='0'
        if request.method=='POST':
            action=request.form.get('action','')
            if action in ('credit5','credit10','credit25','credit50'): a=action[6:]; action='credit'
            elif action=='settings':
                a=request.form.get('price',''); b=request.form.get('limit','')
                if not re.fullmatch(r'[0-9]{1,7}',a) or not re.fullmatch(r'[0-9]{1,4}',b) or not 100<=int(a)<=1000000 or not 1<=int(b)<=1000:
                    return _plan_page(msg='Fiyat veya kota geçersiz. Studio üzerinden yeniden aç.',status=400)
            elif action not in ('activate','cancel','consume','reset'): return _plan_page(msg='Geçersiz işlem.',status=400)
        week,month=_plan_periods()
        state=list(map(int,_acct_redis('EVAL',_PLAN_LUA,1,_ACCT_PREFIX+'plan-test:'+user,action,week,month,a,b)))
        code=state[0]
        msg={'activate':'PRO denemesi açıldı. Ücret alınmadı.','cancel':'PRO denemesi kapandı.','credit':'Deneme kredisi eklendi. Ücret alınmadı.','settings':'Test fiyatı ve kotası kaydedildi.','reset':'Paket denemesi sıfırlandı.'}.get(action,'')
        if code==-1: msg='Deneme hakkın doldu. PRO veya ek kredi seç.'
        elif code==-2: msg='Deneme kredisi üst sınırı 1000.'
        elif code!=1: return _plan_page(msg='Geçersiz paket işlemi.',status=400)
        elif action=='consume': msg={1:'FREE',2:'PRO',3:'Ek kredi'}[state[7]]+' hakkından 1 düşüldü. Gerçek video üretilmedi.'
        # POST-redirect-GET avoids re-submitting simulated grants on refresh.
        if request.method=='POST':
            r=_acct_redirect(_PLAN_PATH+'?result='+urlencode({'m':msg})[2:],303); r.headers['Cache-Control']='no-store, private'; return r
        # Only show a fixed set of local status messages, not arbitrary user text.
        msg=request.args.get('result','')
        allowed={'PRO denemesi açıldı. Ücret alınmadı.','PRO denemesi kapandı.','Deneme kredisi eklendi. Ücret alınmadı.','Test fiyatı ve kotası kaydedildi.','Paket denemesi sıfırlandı.','Deneme hakkın doldu. PRO veya ek kredi seç.','Deneme kredisi üst sınırı 1000.'}|{x+' hakkından 1 düşüldü. Gerçek video üretilmedi.' for x in ('FREE','PRO','Ek kredi')}
        return _plan_page(user,state,msg if msg in allowed else '')
    except Exception:
        app.logger.warning('Studio plan test unavailable')
        return _plan_page(msg='Paket testine ulaşılamıyor. Tekrar dene.',status=503)

_PLAN_LINK='<p><a href="/admin/studio/plan-test">PRO ve ek kredi denemesini aç →</a></p>'
for _plan_body_name in ('BODY','EDIT_BODY','CAP_BODY','DUB_BODY'):
    globals()[_plan_body_name]=globals()[_plan_body_name].replace('Test hesabına giriş / hesap yönetimi</a>', 'Test hesabına giriş / hesap yönetimi</a>'+_PLAN_LINK,1).replace('V20.2 · Video kullanım hakkı','V21 · Video kullanım hakkı',1).replace('V20.2 ALFA','V21 ALFA',1)

# V22: actual browser-export entitlement test, separate from V21 simulation.
# Admin-only test grants; never accept payments or expose this as a public gate.
_LIVE_PLAN_PATH='/admin/studio/plan-live-test'
_LIVE_LUA=r'''
local k=KEYS[1]; local old=KEYS[2]
local action,week,month,ticket=ARGV[1],ARGV[2],ARGV[3],ARGV[4]
local now=tonumber(ARGV[5]); local amount=tonumber(ARGV[6]) or 0
local function num(field,default) return tonumber(redis.call('HGET',k,field) or tostring(default)) end
local free=num('free',0); local pro=num('pro',0); local credit=num('credit',0)
local active=num('active',0); local limit=num('limit',100)
if redis.call('HGET',k,'week')~=week then
  free=0
  local previous=redis.call('HGETALL',old)
  for i=1,#previous,2 do if previous[i+1]=='done' then free=free+1 end end
  free=math.min(5,free)
end
if redis.call('HGET',k,'month')~=month then pro=0; active=0 end
local pf,pp,pc=0,0,0
local all=redis.call('HGETALL',k)
for i=1,#all,2 do
  local field,value=all[i],all[i+1]
  if string.sub(field,1,2)=='r:' then
    local s,p,expiry=string.match(value,'^(%d):([^:]+):(%d+)$')
    s=tonumber(s); expiry=tonumber(expiry)
    if not expiry or expiry<=now or (s==1 and p~=week) or (s==2 and p~=month) or (s~=1 and s~=2 and s~=3) then
      redis.call('HDEL',k,field)
    elseif s==1 then pf=pf+1 elseif s==2 then pp=pp+1 else pc=pc+1 end
  elseif string.sub(field,1,2)=='d:' then
    if (tonumber(value) or 0)<=now then redis.call('HDEL',k,field) end
  end
end
local code,source=1,0
local field='r:'..ticket; local donefield='d:'..ticket
local function unreserve(s)
  redis.call('HDEL',k,field)
  if s==1 then pf=pf-1 elseif s==2 then pp=pp-1 else pc=pc-1 end
end
if action=='reserve' then
  if redis.call('HGET',k,field) or redis.call('HGET',k,donefield) then code=-2
  else
    local period='credit'
    if active==1 and pro+pp<limit then source=2; period=month; pp=pp+1
    elseif active==0 and free+pf<5 then source=1; period=week; pf=pf+1
    elseif credit>pc then source=3; pc=pc+1
    else code=-1 end
    if code==1 then redis.call('HSET',k,field,source..':'..period..':'..(now+300)) end
  end
elseif action=='commit' or action=='release' then
  local value=redis.call('HGET',k,field)
  if value then
    local s=tonumber(string.match(value,'^(%d):'))
    if action=='commit' then
      if s==1 then free=free+1 elseif s==2 then pro=pro+1 else credit=credit-1 end
      redis.call('HSET',k,donefield,now+86400); source=s
    end
    unreserve(s)
  elseif action=='commit' and not redis.call('HGET',k,donefield) then code=-2 end
elseif action=='activate' or action=='cancel' then
  if pf+pp+pc>0 then code=-3
  elseif action=='activate' then
    if amount<1 or amount>1000 or amount%1~=0 then code=-9
    else active=1; limit=amount end
  else active=0 end
elseif action=='credit' then
  if amount~=5 and amount~=10 and amount~=25 and amount~=50 then code=-9
  elseif credit+amount>1000 then code=-4
  else credit=credit+amount end
elseif action~='status' then code=-9 end
redis.call('HSET',k,'week',week,'month',month,'free',free,'pro',pro,'credit',credit,'active',active,'limit',limit)
redis.call('EXPIRE',k,691200)
return {code,free,pro,credit,active,limit,pf,pp,pc,source}
'''


def _live_state(user,action='status',ticket='',amount=0):
    week,month=_plan_periods()
    key=_ACCT_PREFIX+'exports-v22:'+user
    old=_ACCT_PREFIX+'exports-week:'+user+':'+week
    return list(map(int,_acct_redis('EVAL',_LIVE_LUA,2,key,old,action,week,month,ticket,int(time.time()),amount)))


def _live_payload(state):
    code,free,pro,credit,active,limit,pf,pp,pc,source=state
    base=max(0,limit-pro) if active else max(0,5-free)
    pending=pp if active else pf
    return {'remaining':base,'available':max(0,base-pending)+max(0,credit-pc),
            'free':max(0,5-free),'pro':max(0,limit-pro),'limit':limit,'credits':credit,
            'active':bool(active),'pending':pf+pp+pc,'source':source}


def studio_export_quota_v22():
    denied=authorize()
    if denied is not None: return denied
    if not _acct_persistent(): return _export_response({'error':'Kota veritabanı kullanılamıyor.'},503)
    try:
        user=_acct_user(request.cookies.get(_ACCT_COOKIE,''))
        if not user: return _export_response({'error':'Önce üyelik test ekranından giriş yap.'},403)
        action='status'; ticket=''; csrf=request.cookies.get(_ACCT_CSRF_COOKIE,'')
        if request.method=='POST':
            if (request.headers.get('Origin') not in (None,'null',_dk408_origin()) or request.headers.get('Sec-Fetch-Site') in ('cross-site','same-site') or request.headers.get('X-Zavix-Studio')!='1' or not _acct_csrf_valid(csrf) or not _acct_hmac.compare_digest(csrf,request.headers.get('X-Zavix-CSRF',''))):
                return _export_response({'error':'Güvenlik doğrulaması başarısız. Sayfayı yenile.'},403)
            if not request.content_length or request.content_length>2048 or not request.is_json: return _export_response({'error':'Geçersiz istek.'},400)
            data=request.get_json(silent=True)
            if not isinstance(data,dict): return _export_response({'error':'Geçersiz istek.'},400)
            action=data.get('action')
            if action=='reserve': ticket=secrets.token_urlsafe(24)
            elif action in ('commit','release'):
                ticket=data.get('ticket','')
                if not isinstance(ticket,str) or not re.fullmatch(r'[A-Za-z0-9_-]{32}',ticket): return _export_response({'error':'Eski veya geçersiz video işlemi. Sayfayı yenile.'},400)
            else: return _export_response({'error':'Geçersiz işlem.'},400)
        state=_live_state(user,action,ticket); result=_live_payload(state)
        if state[0]==-1: return _export_response({**result,'error':'Kullanılabilir hak kalmadı veya başka işlemde ayrıldı. PRO / ek kredi paketlerine bak.'},429)
        if state[0]!=1: return _export_response({**result,'error':'Video işleminin süresi doldu. Yeniden dene.'},409)
        if action=='reserve': result['ticket']=ticket
        if request.method=='GET':
            if not _acct_csrf_valid(csrf): csrf=secrets.token_urlsafe(32)
            result['csrf']=csrf; r=_export_response(result)
            r.set_cookie(_ACCT_CSRF_COOKIE,csrf,max_age=3600,path='/',secure=True,httponly=True,samesite='Strict')
            return r
        return _export_response(result)
    except Exception:
        app.logger.warning('Studio V22 export quota unavailable')
        return _export_response({'error':'Kota bağlantısı başarısız. Tekrar dene.'},503)

app.view_functions['studio_export_quota']=studio_export_quota_v22


def _live_plan_page(user=None,state=None,msg='',status=200):
    csrf=request.cookies.get(_ACCT_CSRF_COOKIE,'')
    if not _acct_csrf_valid(csrf): csrf=secrets.token_urlsafe(32)
    hidden='<input type="hidden" name="csrf" value="'+csrf+'">'
    if state is None:
        panel='<section class="panel"><p>'+_acct_escape(msg)+'</p><a href="/admin/studio/account-test">Test hesabına giriş</a></section>'
    else:
        s=_live_payload(state); plan='PRO TEST' if s['active'] else 'FREE TEST'
        panel=f'''<section class="panel"><div class="tag">{_acct_escape(user)} · {plan}</div><h2>Gerçek video test bakiyesi</h2><p>Haftalık FREE: <strong>{s['free']} / 5</strong></p><p>Aylık PRO: <strong>{s['pro']} / {s['limit']}</strong> · {'aktif' if s['active'] else 'kapalı'}</p><p>Ek kredi: <strong>{s['credits']}</strong></p><p>Ayrılmış hak: {s['pending']}</p><p role="status">{_acct_escape(msg)}</p><a class="download" href="/admin/studio">Video oluştur →</a></section>
<section class="panel"><h2>ZAVIX PRO · test yetkisi</h2><p>149,90 TL / ay · Taslak fiyat. Gerçek tahsilat yok. PRO açıkken önce PRO, sonra ek kredi kullanılır. FREE ve PRO toplanmaz. Takvim ayı sonunda test üyeliği kapanır.</p><form method="post">{hidden}<label for="limit">Test PRO hakkı (normalde 100; kredi geçişini test etmek için 1 seçebilirsin)</label><input id="limit" name="limit" type="number" min="1" max="1000" value="{s['limit']}" required><button name="action" value="activate">Gerçek video PRO testini aç</button><button class="secondary" name="action" value="cancel">PRO testini kapat</button></form><p class="muted">Açma/kapatma mevcut ayda harcanan PRO hakkını sıfırlamaz.</p></section>
<section class="panel"><h2>Ek video kredileri · test</h2><p>Test kredileri haftalık yenilenmede silinmez. Satın alma değildir.</p><form method="post">{hidden}<button name="action" value="credit5">+5 · 19,90 TL</button><button name="action" value="credit10">+10 · 34,90 TL</button><button name="action" value="credit25">+25 · 69,90 TL</button><button name="action" value="credit50">+50 · 119,90 TL</button></form></section>'''
    body='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZAVIX V22 Paket testi</title><style>'+CSS+'</style></head><body><main><a href="/admin/studio">← Studio</a><h1>V22 · Gerçek video paket testi</h1><p class="muted">Yalnız yöneticiye açık. Buradaki haklar gerçek tarayıcı video çıktılarını sayar, ancak para alınmaz. V21 simülasyon bakiyesi ayrıdır. Test hesabı ve hakları geçicidir.</p>'+panel+'</main></body></html>'
    r=private_response(body,status)
    r.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    r.headers['Referrer-Policy']='same-origin'
    r.set_cookie(_ACCT_CSRF_COOKIE,csrf,max_age=3600,path='/',secure=True,httponly=True,samesite='Strict')
    return r


@app.route(_LIVE_PLAN_PATH,methods=['GET','POST'])
def studio_live_plan_test():
    denied=authorize()
    if denied is not None: return denied
    if request.method=='POST':
        if (request.headers.get('Origin') not in (None,'null',_dk408_origin()) or request.headers.get('Sec-Fetch-Site') in ('cross-site','same-site') or not request.content_length or request.content_length>4096 or request.mimetype!='application/x-www-form-urlencoded'):
            return _live_plan_page(msg='Geçersiz istek.',status=403)
        cookie=request.cookies.get(_ACCT_CSRF_COOKIE,''); supplied=request.form.get('csrf','')
        if not (_acct_csrf_valid(cookie) and _acct_csrf_valid(supplied) and _acct_hmac.compare_digest(cookie,supplied)):
            return _live_plan_page(msg='Güvenlik doğrulaması başarısız. Sayfayı yeniden aç.',status=403)
    if not _acct_persistent(): return _live_plan_page(msg='Kalıcı Redis bağlantısı gerekli.',status=503)
    messages={'activated':'PRO video test yetkisi açıldı.','cancelled':'PRO test yetkisi kapandı.','credited':'Gerçek video test kredisi eklendi. Ücret alınmadı.','busy':'Önce aktif video işlemini bitir veya iptal et.','limit':'Test kredisi üst sınırı 1000.','invalid':'Geçersiz test işlemi.'}
    try:
        user=_acct_user(request.cookies.get(_ACCT_COOKIE,''))
        if not user: return _live_plan_page(msg='Önce test hesabına giriş yap.',status=403)
        if request.method=='POST':
            action=request.form.get('action',''); amount=0
            if action in ('credit5','credit10','credit25','credit50'): amount=int(action[6:]); action='credit'
            elif action=='activate':
                raw=request.form.get('limit','')
                if not re.fullmatch(r'[0-9]{1,4}',raw) or not 1<=int(raw)<=1000: return _live_plan_page(user,_live_state(user),messages['invalid'],400)
                amount=int(raw)
            elif action!='cancel': return _live_plan_page(user,_live_state(user),messages['invalid'],400)
            state=_live_state(user,action,amount=amount)
            result={-3:'busy',-4:'limit',-9:'invalid'}.get(state[0],{'activate':'activated','cancel':'cancelled','credit':'credited'}[action] if state[0]==1 else 'invalid')
            r=_acct_redirect(_LIVE_PLAN_PATH+'?result='+result,303); r.headers['Cache-Control']='no-store, private'; return r
        return _live_plan_page(user,_live_state(user),messages.get(request.args.get('result',''),''))
    except Exception:
        app.logger.warning('Studio V22 test plan unavailable')
        return _live_plan_page(msg='Paket testine ulaşılamıyor. Tekrar dene.',status=503)

_old_show="function exportShow(data){const el=$('exportQuotaStatus');if(el)el.textContent=data.error||('Kalan haftalık video hakkı: '+data.remaining+' / 5'+(data.available<data.remaining?' · Ayrılmış hak: '+(data.remaining-data.available):''));}"
_new_show="function exportShow(data){const el=$('exportQuotaStatus');if(!el)return;const balance=typeof data.free==='number'?((data.active?'Aylık PRO: '+data.pro+' / '+data.limit:'Kalan haftalık video hakkı: '+data.free+' / 5')+' · Ek kredi: '+data.credits+(data.pending?' · Ayrılmış: '+data.pending:'')):'';el.textContent=[balance,data.error||''].filter(Boolean).join(' — '); }"
for _name in ('JS','EDIT_JS','CAP_JS','DUB_JS'):
    globals()[_name]=_replace_once(globals()[_name],_old_show,_new_show)
for _name in ('BODY','EDIT_BODY','CAP_BODY','DUB_BODY'):
    globals()[_name]=globals()[_name].replace('V21 · Video kullanım hakkı','V22 · Video kullanım hakkı',1).replace('V21 ALFA','V22 ALFA',1).replace(_PLAN_LINK,'<p><a href="/admin/studio/plan-live-test">PRO / ek kredi · gerçek video testi →</a></p>'+_PLAN_LINK,1).replace('Gerçek çıktı kotası, deneme düğmesinden ayrıdır. Başarılı tarayıcı çıktıları sayılır. Ücret alınmaz.','PRO aktifken önce PRO, sonra ek kredi kullanılır; FREE ile PRO toplanmaz. Başarılı tarayıcı çıktıları sayılır. Ücret alınmaz.',1)

# V23: internal order lifecycle rehearsal only. No payment provider or entitlement writes.
_ORDER_PATH='/admin/studio/payment-test'
_ORDER_PRODUCTS={'pro':('ZAVIX PRO · aylık 100 video',14990),'credit5':('5 ek video',1990),'credit10':('10 ek video',3490),'credit25':('25 ek video',6990),'credit50':('50 ek video',11990)}
_ORDER_LUA=r'''
local k=KEYS[1]
local action,id,sku,price,now=ARGV[1],ARGV[2],ARGV[3],ARGV[4],tonumber(ARGV[5])
local state=redis.call('HGET',k,'state') or ''
local current=redis.call('HGET',k,'id') or ''
local created=tonumber(redis.call('HGET',k,'created') or '0')
if state=='pending' and now-created>=1800 then
  state='expired'; redis.call('HSET',k,'state',state)
end
local code=1
if action=='create' then
  if state=='pending' then code=-1
  else
    redis.call('HSET',k,'id',id,'sku',sku,'price',price,'state','pending','created',now)
    redis.call('EXPIRE',k,604800)
  end
elseif action=='success' or action=='failure' or action=='cancel' then
  local target=({success='test_success',failure='test_failed',cancel='cancelled'})[action]
  if current~=id or current=='' then code=-2
  elseif state==target then code=2
  elseif state~='pending' then code=-3
  else redis.call('HSET',k,'state',target) end
elseif action~='status' then code=-9 end
return {code,redis.call('HGET',k,'id') or '',redis.call('HGET',k,'sku') or '',redis.call('HGET',k,'price') or '0',redis.call('HGET',k,'state') or '',redis.call('HGET',k,'created') or '0'}
'''


def _order_state(user,action='status',order_id='',sku=''):
    price=_ORDER_PRODUCTS[sku][1] if sku in _ORDER_PRODUCTS else 0
    return _acct_redis('EVAL',_ORDER_LUA,1,_ACCT_PREFIX+'order-test-v23:'+user,action,order_id,sku,price,int(time.time()))


def _order_page(user=None,order=None,msg='',status=200):
    csrf=request.cookies.get(_ACCT_CSRF_COOKIE,'')
    if not _acct_csrf_valid(csrf): csrf=secrets.token_urlsafe(32)
    hidden='<input type="hidden" name="csrf" value="'+csrf+'">'
    esc=_acct_escape
    panel='<section class="panel"><p role="status">'+esc(msg)+'</p>'
    if user is None:
        panel+='<a href="/admin/studio/account-test">Test hesabına giriş</a></section>'
    else:
        panel+='<p>Test hesabı: <strong>'+esc(user)+'</strong></p></section>'
        if order and order[1]:
            _,oid,sku,price,state,created=order
            labels={'pending':'Ödeme bekleniyor (test)','test_success':'Başarılı (simülasyon)','test_failed':'Başarısız (simülasyon)','cancelled':'İptal edildi','expired':'Süresi doldu'}
            panel+='<section class="panel"><h2>Son test siparişi</h2><p>Sipariş: <strong>'+esc(str(oid))+'</strong></p><p>'+esc(_ORDER_PRODUCTS.get(sku,('Bilinmeyen paket',0))[0])+'</p><p>Taslak tutar: <strong>'+_plan_money(int(price))+'</strong></p><p>Durum: <strong>'+esc(labels.get(state,'Bilinmiyor'))+'</strong></p>'
            if state=='pending':
                panel+='<form method="post">'+hidden+'<input type="hidden" name="order_id" value="'+esc(str(oid),quote=True)+'"><button name="action" value="success">Başarılı ödemeyi simüle et</button><button class="secondary" name="action" value="failure">Başarısız ödemeyi simüle et</button><button class="secondary" name="action" value="cancel">Siparişi iptal et</button></form>'
            panel+='</section>'
        if not order or order[4]!='pending':
            panel+='<section class="panel"><h2>Test paketi seç</h2><form method="post">'+hidden+'<input type="hidden" name="action" value="create">'
            for sku,(label,price) in _ORDER_PRODUCTS.items():
                panel+='<button name="sku" value="'+sku+'">'+esc(label)+' · '+_plan_money(price)+'</button><br>'
            panel+='</form></section>'
    body='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZAVIX V23 Ödeme testi</title><style>'+CSS+'</style></head><body><main><a href="/admin/studio">← Studio</a><h1>V23 · Sipariş ve ödeme testi</h1><p class="muted">Yalnızca yöneticiye açık simülasyon. Ödeme sağlayıcısı bağlı değildir. Kart veya banka bilgisi girilmez, ücret alınmaz, gerçek video hakkı değişmez. Son test siparişi en fazla 7 gün saklanır; bekleyen sipariş 30 dakikada sona erer.</p>'+panel+'</main></body></html>'
    r=private_response(body,status)
    r.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    r.headers['Referrer-Policy']='same-origin'
    r.set_cookie(_ACCT_CSRF_COOKIE,csrf,max_age=3600,path='/',secure=True,httponly=True,samesite='Strict')
    return r


@app.route(_ORDER_PATH,methods=['GET','POST'])
def studio_payment_test():
    denied=authorize()
    if denied is not None: return denied
    if request.method=='POST':
        if (request.headers.get('Origin') not in (None,'null',_dk408_origin()) or request.headers.get('Sec-Fetch-Site') in ('cross-site','same-site') or not request.content_length or request.content_length>4096 or request.mimetype!='application/x-www-form-urlencoded'):
            return _order_page(msg='Geçersiz istek.',status=403)
        cookie=request.cookies.get(_ACCT_CSRF_COOKIE,''); supplied=request.form.get('csrf','')
        if not (_acct_csrf_valid(cookie) and _acct_csrf_valid(supplied) and _acct_hmac.compare_digest(cookie,supplied)):
            return _order_page(msg='Güvenlik doğrulaması başarısız. Sayfayı yeniden aç.',status=403)
    if not _acct_persistent(): return _order_page(msg='Kalıcı Redis bağlantısı gerekli.',status=503)
    try:
        user=_acct_user(request.cookies.get(_ACCT_COOKIE,''))
        if not user: return _order_page(msg='Önce test hesabına giriş yap.',status=403)
        if request.method=='POST':
            action=request.form.get('action',''); sku=request.form.get('sku',''); oid=request.form.get('order_id','')
            if action=='create' and sku in _ORDER_PRODUCTS: oid=secrets.token_hex(12)
            elif action in ('success','failure','cancel') and re.fullmatch(r'[0-9a-f]{24}',oid): sku=''
            else: return _order_page(user,_order_state(user),'Geçersiz test işlemi.',400)
            state=_order_state(user,action,oid,sku)
            result={1:'ok',2:'duplicate',-1:'pending',-2:'old',-3:'closed'}.get(int(state[0]),'invalid')
            r=_acct_redirect(_ORDER_PATH+'?result='+result,303); r.headers['Cache-Control']='no-store, private'; return r
        messages={'ok':'Test işlemi kaydedildi. Ücret alınmadı.','duplicate':'Bu sonuç zaten kaydedilmiş.','pending':'Önce bekleyen test siparişini sonuçlandır.','old':'Sipariş artık geçerli değil.','closed':'Sonuçlandırılmış sipariş değiştirilemez.','invalid':'Geçersiz işlem.'}
        return _order_page(user,_order_state(user),messages.get(request.args.get('result',''),''))
    except Exception:
        app.logger.warning('Studio V23 order test unavailable')
        return _order_page(msg='Sipariş testine ulaşılamıyor. Tekrar dene.',status=503)


for _name in ('BODY','EDIT_BODY','CAP_BODY','DUB_BODY'):
    globals()[_name]=globals()[_name].replace('V22 · Video kullanım hakkı','V23 · Video kullanım hakkı',1).replace('V22 ALFA','V23 ALFA',1).replace(_PLAN_LINK,'<p><a href="/admin/studio/payment-test">Sipariş / ödeme testi →</a></p>'+_PLAN_LINK,1)

# V24: administrator-only, sandbox checkout connectivity test. Never grants entitlements.
from decimal import Decimal as _iyz_decimal
from base64 import b64encode as _iyz_b64
from urllib.parse import urlsplit as _iyz_urlsplit
from urllib.request import build_opener as _iyz_opener, HTTPRedirectHandler as _IyzRedirect
from urllib.error import HTTPError as _IyzHTTPError

_IYZ_PATH='/admin/studio/iyzico-test'
_IYZ_RETURN='/studio/iyzico-sandbox-return'
_IYZ_BASE='https://sandbox-api.iyzipay.com'
_IYZ_INIT='/payment/iyzipos/checkoutform/initialize/auth/ecom'
_IYZ_DETAIL='/payment/iyzipos/checkoutform/auth/ecom/detail'

class _IyzNoRedirect(_IyzRedirect):
    def redirect_request(self,*args,**kwargs):
        return None

def _iyz_credentials():
    key=os.environ.get('IYZICO_API_KEY','').strip()
    secret=os.environ.get('IYZICO_SECRET_KEY','').strip()
    if not (key.startswith('sandbox-') and secret.startswith('sandbox-')):
        raise ValueError('Sandbox anahtarları eksik veya yanlış ortamda.')
    return key,secret

def _iyz_request(path,payload):
    if path not in (_IYZ_INIT,_IYZ_DETAIL): raise ValueError('invalid path')
    key,secret=_iyz_credentials()
    body=json.dumps(payload,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    rnd=str(int(time.time()*1000))+str(secrets.randbelow(10**12)).zfill(12)
    sig=_acct_hmac.new(secret.encode(),rnd.encode()+path.encode()+body,_acct_hash.sha256).hexdigest()
    auth=_iyz_b64(('apiKey:'+key+'&randomKey:'+rnd+'&signature:'+sig).encode()).decode('ascii')
    req=Request(_IYZ_BASE+path,data=body,headers={'Authorization':'IYZWSv2 '+auth,'x-iyzi-rnd':rnd,'Content-Type':'application/json','Accept':'application/json'},method='POST')
    try:
        res=_iyz_opener(_IyzNoRedirect()).open(req,timeout=15)
    except _IyzHTTPError as e:
        if e.code not in (400,401,403,422): raise
        res=e
    with res:
        raw=res.read(512001)
    if len(raw)>512000: raise ValueError('response too large')
    data=json.loads(raw,parse_float=_iyz_decimal)
    if not isinstance(data,dict): raise ValueError('invalid response')
    return data

def _iyz_amount(value):
    d=_iyz_decimal(str(value))
    if not d.is_finite() or d<0 or d>100000: raise ValueError('invalid amount')
    s=format(d,'f')
    return s.rstrip('0').rstrip('.') if '.' in s else s

def _iyz_signature(data,fields):
    _,secret=_iyz_credentials()
    try:
        vals=[_iyz_amount(data[f]) if f in ('paidPrice','price') else str(data[f]) for f in fields]
        sig=data.get('signature','')
        if not isinstance(sig,str) or not re.fullmatch(r'[a-fA-F0-9]{64}',sig): return False
        expected=_acct_hmac.new(secret.encode(),':'.join(vals).encode(),_acct_hash.sha256).hexdigest()
        return _acct_hmac.compare_digest(expected,sig.lower())
    except (ValueError,KeyError,ArithmeticError,TypeError): return False

def _iyz_safe_url(url):
    if not isinstance(url,str) or len(url)>4096 or any(ord(c)<33 for c in url): return False
    try:
        p=_iyz_urlsplit(url)
        return p.scheme=='https' and p.hostname in ('sandbox-cpp.iyzipay.com','sandbox-api.iyzipay.com') and not p.username and not p.password and p.port in (None,443)
    except ValueError: return False

def _iyz_payload(oid,sku):
    label,cents=_ORDER_PRODUCTS[sku]
    price=f'{cents//100}.{cents%100:02d}'
    # Fixed fictional sandbox sample, never the user's real identity/contact details.
    address={'contactName':'John Doe','city':'Istanbul','country':'Turkey','address':'Sandbox Test Address','zipCode':'34732'}
    buyer={'id':'zavix-sandbox-test','name':'John','surname':'Doe','identityNumber':'11111111111','email':'sandbox-test@example.com','gsmNumber':'+905350000000','registrationAddress':'Sandbox Test Address','city':'Istanbul','country':'Turkey','zipCode':'34732','ip':'85.34.78.112'}
    return {'locale':'tr','conversationId':oid,'basketId':oid,'price':price,'paidPrice':price,'currency':'TRY','paymentGroup':'PRODUCT','callbackUrl':'https://zavix.onrender.com'+_IYZ_RETURN,'enabledInstallments':[1],'buyer':buyer,'billingAddress':address,'shippingAddress':address,'basketItems':[{'id':sku,'name':label,'category1':'Digital services','itemType':'VIRTUAL','price':price}]}

def _iyz_verify(data,order):
    if data.get('status')!='success': return 'unconfirmed'
    fields=('paymentStatus','paymentId','currency','basketId','conversationId','paidPrice','price','token')
    if not _iyz_signature(data,fields): return 'signature_error'
    try:
        amount=_iyz_decimal(order['price'])
        if (data['token']!=order['token'] or data['conversationId']!=order['id'] or data['basketId']!=order['id'] or data['currency']!='TRY' or _iyz_decimal(str(data['paidPrice']))!=amount or _iyz_decimal(str(data['price']))!=amount): return 'mismatch'
        if data['paymentStatus']!='SUCCESS': return 'not_success'
        if str(data.get('fraudStatus'))=='0': return 'review'
        if str(data.get('fraudStatus'))!='1' or not data.get('paymentId'): return 'unconfirmed'
        return 'verified'
    except (KeyError,ValueError,ArithmeticError,TypeError): return 'mismatch'

_IYZ_LABELS={'pending':'Ödeme sonucu bekleniyor','verified':'Başarılı · Sandbox sonucu doğrulandı','unconfirmed':'Henüz doğrulanmadı; tekrar sorgula','signature_error':'Yanıt imzası doğrulanamadı','mismatch':'Sipariş bilgileri eşleşmedi','not_success':'Ödeme başarılı değil','review':'Risk incelemesi bekleniyor','init_error':'Ödeme formu açılamadı','cancelled':'Yerel test kapatıldı; banka iptali değildir'}

def _iyz_page(user=None,order=None,msg='',status=200):
    csrf=request.cookies.get(_ACCT_CSRF_COOKIE,'')
    if not _acct_csrf_valid(csrf): csrf=secrets.token_urlsafe(32)
    esc=_acct_escape
    hidden='<input type="hidden" name="csrf" value="'+csrf+'">'
    panel='<section class="panel"><p role="status">'+esc(msg)+'</p>'
    if user is None:
        panel+='<a href="/admin/studio/account-test">Test hesabına giriş</a></section>'
    else:
        panel+='<p>Test hesabı: '+esc(user)+'</p>'
        try: _iyz_credentials(); panel+='<p>Sandbox anahtarları tanımlı (bağlantı henüz doğrulanmış olmayabilir).</p>'
        except ValueError: panel+='<p>Render Sandbox anahtarlarını kontrol et.</p>'
        panel+='</section>'
        if order:
            panel+='<section class="panel"><h2>Son Sandbox siparişi</h2><p>'+esc(_ORDER_PRODUCTS.get(order.get('sku'),('Test',0))[0])+'</p><p>Sipariş: '+esc(order.get('id',''))+'</p><p>Tutar: '+esc(order.get('price',''))+' TL (test)</p><p><strong>'+esc(_IYZ_LABELS.get(order.get('state'),'Bilinmiyor'))+'</strong></p>'
            if order.get('state') not in ('verified','cancelled','init_error') and order.get('token'):
                if _iyz_safe_url(order.get('url')):
                    panel+='<a class="download" rel="noreferrer" href="'+esc(order['url'],quote=True)+'">iyzico test ödeme ekranını aç →</a>'
                panel+='<form method="post">'+hidden+'<button name="action" value="retrieve">Ödeme sonucunu doğrula</button><button class="secondary" name="action" value="cancel">Yerel testi kapat</button></form>'
            panel+='</section>'
        if not order or order.get('state') in ('verified','cancelled','init_error'):
            panel+='<section class="panel"><h2>Sandbox test paketi seç</h2><form method="post">'+hidden+'<input type="hidden" name="action" value="create">'
            for sku,(label,price) in _ORDER_PRODUCTS.items():
                panel+='<button name="sku" value="'+sku+'">'+esc(label)+' · '+_plan_money(price)+'</button><br>'
            panel+='</form></section>'
    body='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZAVIX V24 Sandbox</title><style>'+CSS+'</style></head><body><main><a href="/admin/studio?v=24">← Studio</a><h1>V24 · iyzico Sandbox</h1><p class="muted">Yalnızca yönetici testi. Gerçek kart veya kişisel bilgi girme. Sadece iyzico test kartlarını kullan. Ödeme formunda örnek test müşteri verileri kullanılır. Gerçek bakiye veya PRO üyeliği değişmez; otomatik abonelik yoktur.</p><p><a href="https://docs.iyzico.com/ek-bilgiler/test-kartlari" rel="noreferrer">Resmî iyzico test kartları</a></p>'+panel+'</main></body></html>'
    r=private_response(body,status)
    r.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    r.headers['Referrer-Policy']='no-referrer'
    r.set_cookie(_ACCT_CSRF_COOKIE,csrf,max_age=3600,path='/',secure=True,httponly=True,samesite='Strict')
    return r

@app.route(_IYZ_PATH,methods=['GET','POST'])
def studio_iyzico_test():
    denied=authorize()
    if denied is not None: return denied
    if not _acct_persistent(): return _iyz_page(msg='Redis bağlantısı gerekli.',status=503)
    try:
        user=_acct_user(request.cookies.get(_ACCT_COOKIE,''))
        if not user: return _iyz_page(msg='Önce test hesabına giriş yap.',status=403)
        key=_ACCT_PREFIX+'iyz-sandbox-v24:'+user
        if request.method=='GET':
            raw=_acct_redis('GET',key)
            return _iyz_page(user,json.loads(raw) if raw else None)
        if (request.headers.get('Origin') not in (None,'null',_dk408_origin()) or request.headers.get('Sec-Fetch-Site') in ('cross-site','same-site') or not request.content_length or request.content_length>4096 or request.mimetype!='application/x-www-form-urlencoded'):
            return _iyz_page(user,msg='Geçersiz istek.',status=403)
        cookie=request.cookies.get(_ACCT_CSRF_COOKIE,''); supplied=request.form.get('csrf','')
        if not (_acct_csrf_valid(cookie) and _acct_csrf_valid(supplied) and _acct_hmac.compare_digest(cookie,supplied)):
            return _iyz_page(user,msg='Güvenlik doğrulaması başarısız. Sayfayı yeniden aç.',status=403)
        lock=key+':lock'; owner=secrets.token_hex(16)
        if _acct_redis('SET',lock,owner,'NX','EX',90)!='OK': return _iyz_page(user,msg='Başka bir test işlemi devam ediyor.',status=409)
        try:
            raw=_acct_redis('GET',key); order=json.loads(raw) if raw else None
            action=request.form.get('action','')
            if action=='create':
                sku=request.form.get('sku','')
                if sku not in _ORDER_PRODUCTS or (order and order.get('state') not in ('verified','cancelled','init_error')): return _iyz_page(user,order,'Önce mevcut testi sonuçlandır.',400)
                _iyz_credentials()
                oid=secrets.token_hex(16); payload=_iyz_payload(oid,sku)
                order={'id':oid,'sku':sku,'price':payload['price'],'state':'init_error'}
                _acct_redis('SET',key,json.dumps(order),'EX',604800)
                data=_iyz_request(_IYZ_INIT,payload)
                token=data.get('token',''); url=data.get('paymentPageUrl','')
                if (data.get('status')=='success' and data.get('conversationId')==oid and isinstance(token,str) and 1<=len(token)<=256 and _iyz_safe_url(url) and (not data.get('signature') or _iyz_signature(data,('conversationId','token')))):
                    order.update(state='pending',token=token,url=url)
                else:
                    code=str(data.get('errorCode',''))
                    msg='iyzico formu açılamadı.'+(' Hata kodu: '+code if re.fullmatch(r'[0-9]{1,8}',code) else '')
                    return _iyz_page(user,order,msg,502)
            elif action=='retrieve' and order and order.get('token') and order.get('state') not in ('verified','cancelled','init_error'):
                data=_iyz_request(_IYZ_DETAIL,{'locale':'tr','conversationId':order['id'],'token':order['token']})
                order['state']=_iyz_verify(data,order)
                if order['state']=='verified': order.pop('url',None); order.pop('token',None)
            elif action=='cancel' and order and order.get('state') not in ('verified','cancelled','init_error'):
                order['state']='cancelled'; order.pop('url',None); order.pop('token',None)
            else: return _iyz_page(user,order,'Geçersiz test işlemi.',400)
            _acct_redis('SET',key,json.dumps(order),'EX',604800)
            r=_acct_redirect(_IYZ_PATH,303);r.headers['Cache-Control']='no-store, private';return r
        finally:
            try: _acct_redis('EVAL',"if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) end return 0",1,lock,owner)
            except Exception: pass
    except Exception:
        app.logger.warning('Studio V24 sandbox operation failed')
        return _iyz_page(msg='Sandbox bağlantısı veya ayarları doğrulanamadı. Studio üzerinden tekrar aç.',status=503)

@app.route(_IYZ_RETURN,methods=['GET','POST'])
def studio_iyzico_sandbox_return():
    # Callback is deliberately non-authoritative. No token parsing, API call or state mutation.
    # User returns to the protected page and manually retrieves the stored order token.
    r=private_response('<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>'+CSS+'</style></head><body><main><h1>Sandbox ödeme dönüşü</h1><p>Bu ekran ödeme onayı değildir. Yönetici test sayfasına dönüp Ödeme sonucunu doğrula düğmesine bas.</p><a class="download" href="'+_IYZ_PATH+'">ZAVIX test ekranına dön</a></main></body></html>')
    r.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
    r.headers['Referrer-Policy']='no-referrer'
    return r

for _name in ('BODY','EDIT_BODY','CAP_BODY','DUB_BODY'):
    globals()[_name]=globals()[_name].replace('V23 · Video kullanım hakkı','V24 · Video kullanım hakkı',1).replace('V23 ALFA','V24 ALFA',1).replace(_PLAN_LINK,'<p><a href="/admin/studio/iyzico-test">iyzico Sandbox ödeme testi →</a></p>'+_PLAN_LINK,1)

# V25: sandbox-only automatic fulfillment. V24 transactions are not migrated.
_V25_PATH='/admin/studio/iyzico-auto-test'
_V25_RETURN='/studio/iyzico-v25-return'
_V25_PREFIX=_ACCT_PREFIX+'iyz-sandbox-v25:'
_V25_TTL=604800
_V25_GRANT_LUA=r'''
local k,u,o=KEYS[1],KEYS[2],KEYS[3]
local account,raw,oid,pid,sku,month,stamp,cents,final=unpack(ARGV)
if redis.call('GET',u)~=account or redis.call('GET',o)~=raw then return -1 end
local mark='pay25:'..oid; local pmark='pid25:'..pid
local prior=redis.call('HGET',k,mark)
if prior then
  if redis.call('HGET',k,pmark)~=oid then return -2 end
  redis.call('SET',o,final,'EX',604800); return 2
end
if redis.call('HEXISTS',k,pmark)==1 then return -2 end
local credit=tonumber(redis.call('HGET',k,'credit') or '0')
if not credit or credit<0 then return -3 end
local record=sku..':'..cents..':'..stamp
if sku=='pro' then
  local used=0
  if redis.call('HGET',k,'month')==month then used=tonumber(redis.call('HGET',k,'pro') or '0') end
  if not used or used<0 then return -3 end
  redis.call('HSET',k,'month',month,'pro',used,'active',1,'limit',100,mark,record,pmark,oid)
else
  local add=tonumber(string.match(sku,'^credit(%d+)$'))
  if add~=5 and add~=10 and add~=25 and add~=50 then return -3 end
  if credit+add>1000 then return -4 end
  redis.call('HSET',k,'credit',credit+add,mark,record,pmark,oid)
end
redis.call('EXPIRE',k,691200)
redis.call('SET',o,final,'EX',604800)
return 1
'''


def _v25_digest(text):
    return _acct_hash.sha256(text.encode('utf-8')).hexdigest()


def _v25_order_key(oid):
    return _V25_PREFIX+'order:'+oid


def _v25_token_key(token):
    return _V25_PREFIX+'token:'+_v25_digest(token)


def _v25_load(oid):
    if not isinstance(oid,str) or not re.fullmatch(r'[a-f0-9]{32}',oid): return None,None
    raw=_acct_redis('GET',_v25_order_key(oid))
    return (json.loads(raw),raw) if raw else (None,None)


def _v25_account(user):
    return _acct_redis('GET',_ACCT_PREFIX+'user:'+user)


def _v25_unlock(key,owner):
    try: _acct_redis('EVAL',"if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) end return 0",1,key,owner)
    except Exception: pass


def _v25_reconcile(oid,token=None,user=None):
    # Callback token only locates an already-created order. The signed retrieve
    # response is the authority; neither callback nor browser can grant credits.
    key=_v25_order_key(oid); lock=key+':lock'; owner=secrets.token_hex(16)
    if _acct_redis('SET',lock,owner,'NX','EX',60)!='OK': return 'busy'
    try:
        order,raw=_v25_load(oid)
        if not order or (user is not None and order['user']!=user): return 'invalid'
        if token is not None and not _acct_hmac.compare_digest(order.get('token_hash',''),_v25_digest(token)): return 'invalid'
        account=_v25_account(order['user'])
        if not account or not _acct_hmac.compare_digest(order['account'],_v25_digest(account)): return 'invalid'
        if order['state']=='applied': return 'applied'
        if not order.get('token'): return 'invalid'
        if _acct_redis('SET',key+':check',1,'NX','EX',8)!='OK': return 'busy'
        data=_iyz_request(_IYZ_DETAIL,{'locale':'tr','conversationId':oid,'token':order['token']})
        state=_iyz_verify(data,order)
        if state!='verified':
            order['state']=state
            _acct_redis('SET',key,json.dumps(order),'EX',_V25_TTL)
            return state
        sku=order['sku']; cents=_ORDER_PRODUCTS[sku][1]
        if _iyz_decimal(order['price'])!=_iyz_decimal(cents)/100: return 'mismatch'
        pid=str(data['paymentId'])
        if not 1<=len(pid)<=128: return 'mismatch'
        final=dict(order,state='applied',applied_at=int(time.time()))
        final.pop('url',None); final.pop('token',None)
        _,month=_plan_periods()
        result=int(_acct_redis('EVAL',_V25_GRANT_LUA,3,_ACCT_PREFIX+'exports-v22:'+order['user'],_ACCT_PREFIX+'user:'+order['user'],key,account,raw,oid,_v25_digest(pid),sku,month,final['applied_at'],cents,json.dumps(final)))
        return {1:'applied',2:'applied',-4:'credit_limit'}.get(result,'unconfirmed')
    finally: _v25_unlock(lock,owner)


_V25_MESSAGES={**_IYZ_LABELS,'applied':'Başarılı · Sandbox ödemesi doğrulandı ve test hakkı yüklendi.','busy':'Doğrulama devam ediyor veya yeni yapıldı. Biraz sonra tekrar sorgula.','invalid':'Test siparişi bulunamadı veya hesap süresi doldu.','credit_limit':'Test kredi sınırı dolu. Kredi kullandıktan sonra aynı siparişi tekrar doğrula.','closed':'Yeni siparişe geçildi. Önceki ödeme dönüşü yine doğrulanabilir.'}


def _v25_history(user):
    raw=_acct_redis('HGETALL',_ACCT_PREFIX+'exports-v22:'+user) or []
    pairs=raw.items() if isinstance(raw,dict) else zip(raw[::2],raw[1::2])
    records=[]
    for key,value in pairs:
        if not str(key).startswith('pay25:'): continue
        try:
            sku,cents,stamp=str(value).split(':'); cents=int(cents); stamp=int(stamp)
            if sku in _ORDER_PRODUCTS and cents==_ORDER_PRODUCTS[sku][1]: records.append((stamp,str(key)[6:],sku,cents))
        except (ValueError,TypeError): continue
    return sorted(records,reverse=True)


def _v25_page(user=None,order=None,msg='',status=200):
    esc=_acct_escape; csrf=request.cookies.get(_ACCT_CSRF_COOKIE,'')
    if not _acct_csrf_valid(csrf): csrf=secrets.token_urlsafe(32)
    hidden='<input type="hidden" name="csrf" value="'+csrf+'">'
    panel='<section class="panel"><p role="status">'+esc(msg)+'</p>'
    if not user:
        panel+='<a href="'+_ACCT_PATH+'">Test hesabına giriş →</a></section>'
    else:
        panel+='<p>Test hesabı: '+esc(user)+'</p>'
        try: _iyz_credentials(); panel+='<p>Sandbox anahtarları tanımlı.</p>'
        except ValueError: panel+='<p>Sandbox anahtarları eksik.</p>'
        balance=_live_payload(_live_state(user)); history=_v25_history(user)
        panel+=f'<p>Haftalık FREE: {balance["free"]}/5 · PRO: {balance["pro"]}/{balance["limit"]} ({"aktif" if balance["active"] else "kapalı"}) · Ek kredi: <strong>{balance["credits"]}</strong></p></section>'
        if order:
            panel+='<section class="panel"><h2>Son V25 Sandbox siparişi</h2><p>'+esc(_ORDER_PRODUCTS[order['sku']][0])+'</p><p class="status">Sipariş: '+esc(order['id'])+'</p><p>Tutar: '+esc(order['price'])+' TL (test)</p><p><strong>'+esc(_V25_MESSAGES.get(order['state'],'Bilinmiyor'))+'</strong></p>'
            if order.get('token') and order['state']!='applied':
                if _iyz_safe_url(order.get('url')): panel+='<a class="download" rel="noreferrer" href="'+esc(order['url'],quote=True)+'">iyzico test ödeme ekranını aç →</a>'
                panel+='<form method="post">'+hidden+'<button name="action" value="retrieve">Sonucu tekrar doğrula</button><button class="secondary" name="action" value="close">Yerel ekranı kapat</button></form><p class="muted">Yerel kapatma banka iptali değildir; önceki doğrulanmış ödeme dönüşü yine test hakkı yükleyebilir.</p>'
            panel+='</section>'
        if not order or order['state'] in ('applied','init_error','closed'):
            panel+='<section class="panel"><h2>Yeni Sandbox test paketi</h2><form method="post">'+hidden+'<input type="hidden" name="action" value="create">'
            for sku,(label,cents) in _ORDER_PRODUCTS.items(): panel+='<button name="sku" value="'+sku+'">'+esc(label)+' · '+_plan_money(cents)+'</button><br>'
            panel+='</form></section>'
        panel+='<section class="panel"><h2>Test satış geçmişi · bu hesap</h2><p>Doğrulanmış ve hak yüklenmiş işlem: <strong>'+str(len(history))+'</strong></p><p>Toplam Sandbox tutarı: <strong>'+_plan_money(sum(row[3] for row in history))+'</strong></p><p>Gerçek tahsilat: 0 TL</p>'
        for stamp,oid,sku,cents in history[:20]:
            when=_acct_dt.fromtimestamp(stamp,_acct_tz(_acct_delta(hours=3))).strftime('%d.%m.%Y %H:%M')
            panel+='<p class="status">'+esc(when+' · '+_ORDER_PRODUCTS[sku][0]+' · '+_plan_money(cents))+'<br><small>'+esc(oid)+'</small></p>'
        panel+='<p class="muted">Son 20 işlem gösterilir. Geçici test verileri; muhasebe veya canlı satış kaydı değildir.</p><a href="'+_LIVE_PLAN_PATH+'">Video test bakiyesine git →</a></section>'
    body='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZAVIX V25 Sandbox</title><style>'+CSS+'</style></head><body><main><a href="/admin/studio?v=25">← Studio</a><h1>V25 · Otomatik Sandbox ödeme</h1><p class="muted">Yalnızca yönetici testi. Gerçek kart veya kişisel bilgi girme. Yalnız Sandbox ödemeleri geçici video test bakiyesini etkiler. PRO takvim ayı sonuna kadar test yetkisidir; otomatik abonelik ve gerçek tahsilat yoktur. V24 siparişleri aktarılmaz.</p><p><a href="https://docs.iyzico.com/ek-bilgiler/test-kartlari" rel="noreferrer">Resmî iyzico test kartları</a></p>'+panel+'</main></body></html>'
    r=private_response(body,status); r.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"; r.headers['Referrer-Policy']='no-referrer'
    r.set_cookie(_ACCT_CSRF_COOKIE,csrf,max_age=3600,path='/',secure=True,httponly=True,samesite='Strict');return r


@app.route(_V25_PATH,methods=['GET','POST'])
def studio_iyzico_auto_test():
    denied=authorize()
    if denied is not None: return denied
    if not _acct_persistent(): return _v25_page(msg='Redis bağlantısı gerekli.',status=503)
    try:
        user=_acct_user(request.cookies.get(_ACCT_COOKIE,''))
        if not user: return _v25_page(msg='Önce test hesabına giriş yap.',status=403)
        account=_v25_account(user); last=_V25_PREFIX+'last:'+user
        oid=_acct_redis('GET',last); order,_=_v25_load(oid)
        if order and order.get('account')!=_v25_digest(account): order=None; oid=None
        if request.method=='GET': return _v25_page(user,order)
        if (request.headers.get('Origin') not in (None,'null',_dk408_origin()) or request.headers.get('Sec-Fetch-Site') in ('cross-site','same-site') or not request.content_length or request.content_length>4096 or request.mimetype!='application/x-www-form-urlencoded'):
            return _v25_page(user,order,'Geçersiz istek.',403)
        c=request.cookies.get(_ACCT_CSRF_COOKIE,''); f=request.form.get('csrf','')
        if not (_acct_csrf_valid(c) and _acct_csrf_valid(f) and _acct_hmac.compare_digest(c,f)): return _v25_page(user,order,'Güvenlik doğrulaması başarısız. Sayfayı yenile.',403)
        action=request.form.get('action','')
        if action=='retrieve' and order:
            result=_v25_reconcile(oid,user=user); order,_=_v25_load(oid)
            return _v25_page(user,order,_V25_MESSAGES.get(result,'Sonuç doğrulanamadı.'))
        lock=last+':lock'; owner=secrets.token_hex(16)
        if _acct_redis('SET',lock,owner,'NX','EX',60)!='OK': return _v25_page(user,order,'Başka bir işlem sürüyor.',409)
        try:
            oid=_acct_redis('GET',last); order,_=_v25_load(oid)
            if order and order.get('account')!=_v25_digest(account): order=None; oid=None
            if action=='close' and order:
                # Do not modify the order itself; a late legitimate callback remains valid.
                _acct_redis('DEL',last)
            elif action=='create':
                sku=request.form.get('sku','')
                if sku not in _ORDER_PRODUCTS or (order and order['state'] not in ('applied','init_error')): return _v25_page(user,order,'Önce mevcut testi sonuçlandır.',400)
                if len(_v25_history(user))>=100: return _v25_page(user,order,'Test siparişi sınırı doldu.',429)
                _iyz_credentials(); oid=secrets.token_hex(16); payload=_iyz_payload(oid,sku)
                payload['callbackUrl']='https://zavix.onrender.com'+_V25_RETURN
                order={'id':oid,'sku':sku,'price':payload['price'],'state':'init_error','user':user,'account':_v25_digest(account)}
                data=_iyz_request(_IYZ_INIT,payload); token=data.get('token',''); url=data.get('paymentPageUrl','')
                if (data.get('status')=='success' and data.get('conversationId')==oid and isinstance(token,str) and re.fullmatch(r'[A-Za-z0-9_-]{1,256}',token) and _iyz_safe_url(url) and (not data.get('signature') or _iyz_signature(data,('conversationId','token')))):
                    order.update(state='pending',token=token,token_hash=_v25_digest(token),url=url)
                _acct_redis('SET',_v25_order_key(oid),json.dumps(order),'EX',_V25_TTL)
                if order['state']=='pending' and _acct_redis('SET',_v25_token_key(token),oid,'NX','EX',_V25_TTL)!='OK': raise RuntimeError('duplicate token')
                _acct_redis('SET',last,oid,'EX',_V25_TTL)
            else: return _v25_page(user,order,'Geçersiz işlem.',400)
            r=_acct_redirect(_V25_PATH,303);r.headers['Cache-Control']='no-store, private';return r
        finally: _v25_unlock(lock,owner)
    except Exception:
        app.logger.warning('Studio V25 sandbox operation failed')
        return _v25_page(msg='Sandbox işlemi tamamlanamadı. Tekrar giriş yapıp siparişi kontrol et.',status=503)


@app.post(_V25_RETURN)
def studio_iyzico_auto_return():
    result='invalid'
    try:
        if _acct_persistent() and request.content_length and request.content_length<=4096 and request.mimetype=='application/x-www-form-urlencoded':
            token=request.form.get('token','')
            if re.fullmatch(r'[A-Za-z0-9_-]{1,256}',token):
                oid=_acct_redis('GET',_v25_token_key(token))
                if isinstance(oid,str) and re.fullmatch(r'[a-f0-9]{32}',oid): result=_v25_reconcile(oid,token=token)
    except Exception:
        app.logger.warning('Studio V25 sandbox callback deferred');result='unconfirmed'
    msg='Sandbox sonucu doğrulandı. Test hakkı işlendi.' if result=='applied' else 'Otomatik sonuç henüz tamamlanmadı. Yönetici test ekranından tekrar doğrulayabilirsin.'
    body='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>'+CSS+'</style></head><body><main><h1>V25 · Sandbox ödeme dönüşü</h1><p>'+msg+'</p><p>Gerçek para alınmadı.</p><a class="download" href="'+_V25_PATH+'">ZAVIX test ekranına dön</a></main></body></html>'
    r=private_response(body);r.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'";r.headers['Referrer-Policy']='no-referrer';return r


for _name in ('BODY','EDIT_BODY','CAP_BODY','DUB_BODY'):
    globals()[_name]=globals()[_name].replace('V24 · Video kullanım hakkı','V25 · Video kullanım hakkı',1).replace('V24 ALFA','V25 ALFA',1).replace('<p><a href="/admin/studio/iyzico-test">iyzico Sandbox ödeme testi →</a></p>','<p><a href="'+_V25_PATH+'">V25 · Otomatik iyzico ödeme testi →</a></p><p><a href="/admin/studio/iyzico-test">V24 · Eski Sandbox bağlantı testi →</a></p>',1)

# V26: bounded, administrator-only management of temporary TEST accounts.
# No live payment, permanent customer registry, or production billing.
_V26_PATH='/admin/studio/manage-test'
_V26_BLOCK_PREFIX=_ACCT_PREFIX+'blocked-v26:'
_V26_ACTION_PREFIX=_ACCT_PREFIX+'admin-action-v26:'
_V26_USER_RE=re.compile(r'[a-z0-9_]{3,24}')


def _v26_blocked(name, account):
    return bool(account and _acct_redis('GET',_V26_BLOCK_PREFIX+name)==_v25_digest(account))


def _acct_user(token):
    # Existing membership routes resolve this function at request time.
    if not token or not re.fullmatch(r'[A-Za-z0-9_-]{43}',token): return None
    user=_acct_redis('GET',_acct_session_key(token))
    if not isinstance(user,str) or not _V26_USER_RE.fullmatch(user): return None
    account=_v25_account(user)
    return user if account and not _v26_blocked(user,account) else None


def _v26_pairs(raw):
    if isinstance(raw,dict): return raw
    return dict(zip(raw[::2],raw[1::2])) if isinstance(raw,list) else {}


# A bounded read-only batch avoids refreshing or creating account balances merely
# by viewing the management page. Never return hashes, salts, tokens or secrets
# in the HTML response.
_V26_READ_LUA=r'''
local result={}
for i=1,#KEYS,4 do
  local account=redis.call('GET',KEYS[i])
  if account then
    result[#result+1]={ARGV[(i+3)/4],account,redis.call('GET',KEYS[i+1]) or '',redis.call('HGETALL',KEYS[i+2]),redis.call('HGETALL',KEYS[i+3])}
  end
end
return result
'''


def _v26_read_accounts():
    prefix=_ACCT_PREFIX+'user:'; names=set(); cursor='0'; complete=False
    for _ in range(8):
        result=_acct_redis('SCAN',cursor,'MATCH',prefix+'*','COUNT',100)
        cursor=str(result[0]); names.update(k[len(prefix):] for k in result[1] if isinstance(k,str) and k.startswith(prefix) and _V26_USER_RE.fullmatch(k[len(prefix):]))
        if cursor=='0': complete=True; break
        if len(names)>=100: break
    if len(names)>100: complete=False
    names=sorted(names)[:100]; week,month=_plan_periods(); rows=[]; sales=[]
    for start in range(0,len(names),10):
        batch=names[start:start+10]; keys=[]
        for user in batch:
            keys.extend([prefix+user,_V26_BLOCK_PREFIX+user,_ACCT_PREFIX+'exports-v22:'+user,_ACCT_PREFIX+'exports-week:'+user+':'+week])
        for name,account,blocked,raw,old in _acct_redis('EVAL',_V26_READ_LUA,len(keys),*keys,*batch):
            data=_v26_pairs(raw); legacy=_v26_pairs(old)
            def n(key,default=0): return int(data.get(key,default))
            used=n('free') if data.get('week')==week else min(5,sum(v=='done' for v in legacy.values()))
            active=data.get('month')==month and n('active')==1
            limit=n('limit',100); pro=n('pro') if data.get('month')==month else 0
            rows.append(dict(name=name,blocked=blocked==_v25_digest(account),active=active,free=max(0,5-used),pro=max(0,limit-pro),limit=limit,credits=n('credit')))
            for k,v in data.items():
                if not isinstance(k,str) or not re.fullmatch(r'pay25:[a-f0-9]{32}',k): continue
                try:
                    sku,cents,stamp=str(v).split(':'); cents=int(cents); stamp=int(stamp)
                    if sku in _ORDER_PRODUCTS and cents==_ORDER_PRODUCTS[sku][1] and 0<stamp<=int(time.time())+60:
                        sales.append((stamp,k[6:],name,sku,cents))
                except (ValueError,TypeError): continue
    # SCAN is not a transactional snapshot. Counts apply only to returned rows.
    return sorted(rows,key=lambda x:x['name']), sorted(sales,reverse=True), complete


_V26_MUTATE_LUA=r'''
local account=redis.call('GET',KEYS[3])
if not account or account~=ARGV[7] then return -10 end
if redis.call('EXISTS',KEYS[4])==1 then return -11 end
local action=ARGV[1]
if action=='block' or action=='unblock' then
  if action=='block' then
    local ttl=redis.call('TTL',KEYS[3]); if ttl<=0 then return -10 end
    redis.call('SET',KEYS[5],ARGV[8],'EX',ttl)
  else
    if redis.call('GET',KEYS[5])==ARGV[8] then redis.call('DEL',KEYS[5]) end
  end
  redis.call('SET',KEYS[4],'1','EX',3600); return 1
end
if redis.call('GET',KEYS[5])==ARGV[8] and action=='credit' then return -12 end
local function change()
'''+_LIVE_LUA+r'''
end
local result=change()
if result[1]==1 then redis.call('SET',KEYS[4],'1','EX',3600) end
return result[1]
'''


def _v26_change(user,action,nonce):
    if not _V26_USER_RE.fullmatch(user) or not re.fullmatch(r'[a-f0-9]{32}',nonce): return -9
    account=_v25_account(user)
    if not account: return -10
    amount=0
    if action in ('credit5','credit10','credit25','credit50'):
        amount=int(action[6:]); action='credit'
    elif action not in ('cancel','block','unblock'): return -9
    week,month=_plan_periods()
    return int(_acct_redis('EVAL',_V26_MUTATE_LUA,5,_ACCT_PREFIX+'exports-v22:'+user,_ACCT_PREFIX+'exports-week:'+user+':'+week,_ACCT_PREFIX+'user:'+user,_V26_ACTION_PREFIX+nonce,_V26_BLOCK_PREFIX+user,action,week,month,'',int(time.time()),amount,account,_v25_digest(account)))


_V26_MSG={'1':'Test hesabı güncellendi.','-3':'Aktif video işlemi var. Önce tamamlanmasını bekle.','-4':'Test kredi sınırı 1000.','-9':'Geçersiz işlem.','-10':'Test hesabı bulunamadı veya süresi doldu.','-11':'Bu yönetici işlemi zaten işlendi.','-12':'Engelli hesaba kredi eklenmedi.'}


def _v26_page(rows=None,sales=None,complete=False,message='',status=200):
    esc=_acct_escape; csrf=request.cookies.get(_ACCT_CSRF_COOKIE,'')
    if not _acct_csrf_valid(csrf): csrf=secrets.token_urlsafe(32)
    panel='<p role="status">'+esc(message)+'</p>'
    if rows is not None:
        zone=_acct_tz(_acct_delta(hours=3)); now=_acct_dt.now(zone); day=now.date(); month=now.strftime('%Y-%m')
        pro=sum(r['active'] and not r['blocked'] for r in rows); blocked=sum(r['blocked'] for r in rows); free=len(rows)-pro-blocked
        today=sum(s[4] for s in sales if _acct_dt.fromtimestamp(s[0],zone).date()==day)
        monthly=sum(s[4] for s in sales if _acct_dt.fromtimestamp(s[0],zone).strftime('%Y-%m')==month)
        scope='Taranan mevcut test hesapları' if complete else 'Kısmi tarama · en fazla 100 hesap, 8 tarama adımı'
        panel+=f'<section class="panel"><h2>Üye özeti</h2><p class="muted">{scope}. Anlık, yaklaşık görünüm.</p><div class="grid"><div class="future"><b>Toplam</b>{len(rows)}</div><div class="future"><b>FREE</b>{free}</div><div class="future"><b>PRO</b>{pro}</div><div class="future"><b>Engelli</b>{blocked}</div></div></section>'
        panel+=f'<section class="panel"><h2>Sandbox satış özeti</h2><p>Bugün: <strong>{_plan_money(today)}</strong></p><p>Bu takvim ayı: <strong>{_plan_money(monthly)}</strong></p><p>Mevcut kayıtlarda toplam: <strong>{_plan_money(sum(s[4] for s in sales))}</strong> · {len(sales)} işlem</p><p>Gerçek tahsilat: <strong>0 TL</strong> (bu test sistemi)</p><p class="muted">Türkiye saati. Yalnızca V25 doğrulanmış ve hak yüklenmiş Sandbox kayıtları. V23 simülasyonu, V24 ve süresi dolmuş hesaplar dahil değildir. Geçici kayıtlar nedeniyle günlük/aylık toplamlar geçmişin tamamı değildir.</p></section>'
        panel+='<section class="panel"><h2>Test kullanıcıları</h2><p class="muted">Hesap engelleme üyelik ve video kotası oturumunu durdurur; yönetici erişimini veya bekleyen Sandbox ödemesini iptal etmez. PRO kapatma iade değildir.</p>'
        for r in rows:
            user=esc(r['name']); label='Engelli' if r['blocked'] else ('PRO TEST' if r['active'] else 'FREE TEST')
            nonce=secrets.token_hex(16)
            panel+=f'<div class="future" style="margin:10px 0"><h2>{user} · {label}</h2><p>FREE: {r["free"]}/5 · PRO: {r["pro"]}/{r["limit"]} ({"aktif" if r["active"] else "kapalı"}) · Ek kredi: <strong>{r["credits"]}</strong></p><form method="post"><input type="hidden" name="csrf" value="{csrf}"><input type="hidden" name="user" value="{user}"><input type="hidden" name="nonce" value="{nonce}">'
            if not r['blocked']:
                for amount in (5,10,25,50): panel+=f'<button name="action" value="credit{amount}">+{amount} test kredi</button>'
            if r['active']: panel+='<button class="secondary" name="action" value="cancel">PRO testini kapat</button>'
            panel+=('<button class="secondary" name="action" value="unblock">Engeli kaldır</button>' if r['blocked'] else '<button class="secondary" name="action" value="block">Test hesabını engelle</button>')+'</form></div>'
        if not rows: panel+='<p>Aktif test hesabı bulunamadı.</p>'
        panel+='</section><section class="panel"><h2>Son doğrulanmış test satışları</h2>'
        for stamp,oid,name,sku,cents in sales[:30]:
            when=_acct_dt.fromtimestamp(stamp,zone).strftime('%d.%m.%Y %H:%M')
            panel+='<p class="status">'+esc(when+' · '+name+' · '+_ORDER_PRODUCTS[sku][0]+' · '+_plan_money(cents))+'<br><small>'+esc(oid)+'</small></p>'
        if not sales: panel+='<p>Doğrulanmış Sandbox kaydı bulunamadı.</p>'
        panel+='<p class="muted">En fazla son 30 kayıt listelenir.</p></section>'
    body='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZAVIX V26 Yönetim</title><style>'+CSS+'</style></head><body><main><a href="/admin">← Yönetim paneli</a> · <a href="/admin/studio?v=26">Studio</a><h1>V26 · Kullanıcı ve satış yönetimi</h1><p class="muted">Yalnız yöneticiye açık. Geçici test üyeleri ve Sandbox satışları; gerçek tahsilat veya kalıcı muhasebe yok.</p><a class="download" href="'+_V26_PATH+'">Verileri yenile</a>'+panel+'</main></body></html>'
    r=private_response(body,status);r.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'";r.headers['Referrer-Policy']='same-origin';r.set_cookie(_ACCT_CSRF_COOKIE,csrf,max_age=3600,path='/',secure=True,httponly=True,samesite='Strict');return r


@app.route(_V26_PATH,methods=['GET','POST'])
def studio_manage_test_v26():
    denied=authorize()
    if denied is not None: return denied
    if not _acct_persistent(): return _v26_page(message='Kalıcı Redis bağlantısı gerekli.',status=503)
    try:
        if request.method=='POST':
            if (request.headers.get('Origin') not in (None,'null',_dk408_origin()) or request.headers.get('Sec-Fetch-Site') in ('cross-site','same-site') or not request.content_length or request.content_length>2048 or request.mimetype!='application/x-www-form-urlencoded'):
                return _v26_page(message='Geçersiz istek.',status=403)
            c=request.cookies.get(_ACCT_CSRF_COOKIE,''); f=request.form.get('csrf','')
            if not (_acct_csrf_valid(c) and _acct_csrf_valid(f) and _acct_hmac.compare_digest(c,f)): return _v26_page(message='Güvenlik doğrulaması başarısız. Sayfayı yenile.',status=403)
            code=_v26_change(request.form.get('user',''),request.form.get('action',''),request.form.get('nonce',''))
            r=_acct_redirect(_V26_PATH+'?result='+str(code),303);r.headers['Cache-Control']='no-store, private';return r
        rows,sales,complete=_v26_read_accounts()
        return _v26_page(rows,sales,complete,_V26_MSG.get(request.args.get('result',''),''))
    except Exception:
        app.logger.warning('Studio V26 test management unavailable')
        return _v26_page(message='Yönetim verileri alınamadı. Redis bağlantısını kontrol et. İşlem tekrarlanacaksa önce bakiyeyi kontrol et.',status=503)


_v26_prev_admin=app.view_functions['admin']
def _v26_admin():
    r=make_response(_v26_prev_admin())
    if r.status_code==200 and r.mimetype=='text/html':
        r.set_data(r.get_data(as_text=True).replace('</main>','<p><a href="'+_V26_PATH+'">V26 · Kullanıcı ve satış yönetimi →</a></p></main>',1))
    return r
app.view_functions['admin']=_v26_admin
for _name in ('BODY','EDIT_BODY','CAP_BODY','DUB_BODY'):
    globals()[_name]=globals()[_name].replace('V25 · Video kullanım hakkı','V26 · Video kullanım hakkı',1).replace('V25 ALFA','V26 ALFA',1).replace('<p><a href="'+_V25_PATH+'">','<p><a href="'+_V26_PATH+'">V26 · Kullanıcı ve satış yönetimi →</a></p><p><a href="'+_V25_PATH+'">',1)

# V27: public free beta, isolated accounts and quotas; no public admin/AI/payment routes.
_BETA='/studio-beta'
_BPRE='zavix:studio:beta27:'
_BSESSION='__Secure-zavix_beta_session'
_BCSRF='__Host-zavix_beta_csrf'
_BMAX=50
_BWEEK=5
_BREGISTER="""if redis.call('EXISTS',KEYS[1])==1 then return -1 end; if tonumber(redis.call('GET',KEYS[2]) or '0')>=tonumber(ARGV[2]) then return -2 end; redis.call('SET',KEYS[1],ARGV[1]); redis.call('INCR',KEYS[2]); return 1"""
_BRESET="""if redis.call('GET',KEYS[1])~=ARGV[1] then return 0 end; redis.call('SET',KEYS[1],ARGV[2]); return 1"""
_BRATE="""local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],ARGV[1]) end; return n"""
_BQUOTA="""
if redis.call('GET',KEYS[2])~=ARGV[4] then return {-3,0,0} end
local action,ticket,now=ARGV[1],ARGV[2],tonumber(ARGV[3]); local done,pending=0,0
local entries=redis.call('HGETALL',KEYS[1]);
for i=1,#entries,2 do
  if entries[i+1]=='done' then done=done+1
  elseif tonumber(entries[i+1])<=now then redis.call('HDEL',KEYS[1],entries[i])
  else pending=pending+1 end
end
local state=redis.call('HGET',KEYS[1],ticket)
if action=='reserve' then
  if done+pending>=5 then return {-1,done,pending} end
  if state then return {-2,done,pending} end
  redis.call('HSET',KEYS[1],ticket,now+300); pending=pending+1
elseif action=='commit' then
  if state=='done' then return {1,done,pending} end
  if not state or done>=5 then return {-2,done,pending} end
  redis.call('HSET',KEYS[1],ticket,'done'); done=done+1; pending=pending-1
elseif action=='release' then
  if state and state~='done' then redis.call('HDEL',KEYS[1],ticket); pending=pending-1 end
end
redis.call('EXPIRE',KEYS[1],1209600); return {1,done,pending}
"""

def _beta_enabled(): return os.getenv('ZAVIX_BETA_ENABLED','1')=='1'
def _beta_userkey(name): return _BPRE+'user:'+name
def _beta_sessionkey(token): return _BPRE+'session:'+_acct_hash.sha256(token.encode('ascii')).hexdigest()
def _beta_csrf():
    c=request.cookies.get(_BCSRF,'')
    return c if _acct_csrf_valid(c) else secrets.token_urlsafe(32)
def _beta_origin():
    return request.headers.get('Origin') in (None,'null',_dk408_origin()) and request.headers.get('Sec-Fetch-Site') not in ('cross-site','same-site')
def _beta_csrf_ok(value):
    c=request.cookies.get(_BCSRF,'')
    return _beta_origin() and _acct_csrf_valid(c) and _acct_csrf_valid(value) and _acct_hmac.compare_digest(c,value)
def _beta_set_csrf(r,c):
    r.set_cookie(_BCSRF,c,max_age=3600,path='/',secure=True,httponly=True,samesite='Strict'); return r

def _beta_current():
    token=request.cookies.get(_BSESSION,'')
    if not _acct_csrf_valid(token): return None
    session=_acct_redis('GET',_beta_sessionkey(token))
    if not session: return None
    name,version=session.split(':',1)
    if not re.fullmatch(r'[a-z0-9_]{3,24}',name): return None
    raw=_acct_redis('GET',_beta_userkey(name))
    if not raw: return None
    data=json.loads(raw)
    if data.get('version')!=version or data.get('blocked'): return None
    return name,raw,data

def _beta_record(password,recovery):
    salt=secrets.token_hex(16)
    return json.dumps({'salt':salt,'hash':_acct_password(password,salt),'recovery':_acct_hash.sha256(recovery.encode('ascii')).hexdigest(),'version':secrets.token_hex(16)},separators=(',',':'))

def _beta_page(panel,status=200,script=None,csrf=None,translate=False):
    nonce=secrets.token_urlsafe(24)
    html='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZAVIX Studio BETA</title><style>'+CSS+globals().get('_B28_CSS','')+'</style></head><body>'+panel
    if script: html+='<script nonce="'+nonce+'">'+script+'</script>'
    r=private_response(html+'</body></html>',status)
    r.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-"+nonce+"'; img-src blob:; media-src blob:; connect-src 'self'"+(" https://api.mymemory.translated.net" if translate else "")+"; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    r.headers['Referrer-Policy']='same-origin'
    if csrf: _beta_set_csrf(r,csrf)
    return r

def _beta_account_page(msg='',status=200,recovery=None):
    csrf=_beta_csrf(); h='<input type="hidden" name="csrf" value="'+csrf+'">'
    esc=_acct_escape
    top='<main><a href="/">← Video indirici</a><h1>ZAVIX Studio · BETA</h1><p class="muted">V28 · Ücretsiz BETA · Haftalık 5 video. E-posta veya gerçek ad gerekmez. Ödeme alınmaz.</p>'
    if recovery:
        return _beta_page(top+'<section class="panel"><h2>Hesabın oluşturuldu</h2><p>Şifreni unutursan bu kurtarma kodu gerekir. Güvenli bir yere kaydet; tekrar gösterilmeyecek.</p><p style="overflow-wrap:anywhere"><strong>'+esc(recovery)+'</strong></p><a class="download" href="'+_BETA+'/create">Studio’ya geç</a></section></main>',csrf=csrf)
    panel=top+'<section class="panel"><p role="status">'+esc(msg)+'</p><h2>Giriş yap veya hesap oluştur</h2><form method="post">'+h+'<label>Kullanıcı adı (3–24, a-z / 0-9 / _)</label><input name="username" autocomplete="username" maxlength="24" required><label>Şifre (12–128 karakter)</label><input type="password" name="password" minlength="12" maxlength="128" autocomplete="current-password" required><button name="action" value="login">Giriş yap</button><button class="secondary" name="action" value="register">Ücretsiz hesap oluştur</button></form></section><section class="panel"><h2>Şifremi unuttum</h2><form method="post">'+h+'<label>Kullanıcı adı</label><input name="username" maxlength="24" autocomplete="username" required><label>Kurtarma kodu</label><input name="recovery" maxlength="43" autocomplete="off" required><label>Yeni şifre (12–128 karakter)</label><input name="password" type="password" minlength="12" maxlength="128" autocomplete="new-password" required><button name="action" value="reset">Şifreyi yenile</button></form><p class="muted">Kurtarma kodu yoksa bu BETA sürümünde otomatik sıfırlama mümkün değil.</p></section><p class="muted">Kullanıcı adı, şifre özeti ve kullanım sayacı saklanır. BETA hesapları test hesaplarından ayrıdır. <a href="/privacy">Gizlilik</a> · <a href="/terms">Kullanım koşulları</a></p></main>'
    return _beta_page(panel,status,csrf=csrf)

def _beta_login_response(name,version,recovery=None):
    token=secrets.token_urlsafe(32)
    if _acct_redis('SET',_beta_sessionkey(token),name+':'+version,'EX',604800)!='OK': raise RuntimeError('session')
    r=_beta_account_page(recovery=recovery) if recovery else _acct_redirect(_BETA+'/account' if request.form.get('action') in ('reset','email_reset_finish') else '/',303)
    r.set_cookie(_BSESSION,token,max_age=604800,path=_BETA,secure=True,httponly=True,samesite='Strict'); r.headers['Cache-Control']='no-store, private'; return r

@app.route(_BETA,methods=['GET','POST'])
def studio_beta_account():
    if not _beta_enabled() or not _acct_persistent(): return _beta_page('<main><h1>BETA şu an kapalı.</h1><a href="/">Ana sayfa</a></main>',503)
    try:
        if request.method=='GET':
            if _beta_current(): return _acct_redirect(_BETA+'/account',303)
            return _beta_account_page()
        if not request.content_length or request.content_length>4096 or request.mimetype!='application/x-www-form-urlencoded': return _beta_account_page('Geçersiz istek.',400)
        if not _beta_csrf_ok(request.form.get('csrf','')): return _beta_account_page('Güvenlik doğrulaması yenilendi. Tekrar dene.',403)
        action=request.form.get('action','')
        if action=='logout':
            token=request.cookies.get(_BSESSION,'')
            if _acct_csrf_valid(token): _acct_redis('DEL',_beta_sessionkey(token))
            r=_acct_redirect(_BETA,303);r.delete_cookie(_BSESSION,path=_BETA,secure=True,httponly=True,samesite='Strict');return r
        if action not in ('register','login','reset'): return _beta_account_page('Geçersiz işlem.',400)
        if _beta_current(): return _acct_redirect(_BETA+'/account',303)
        name=request.form.get('username','').strip().lower(); password=request.form.get('password','')
        if not re.fullmatch(r'[a-z0-9_]{3,24}',name) or not 12<=len(password)<=128: return _beta_account_page('Kullanıcı adı veya şifre geçersiz.',400)
        if int(_acct_redis('EVAL',_BRATE,1,_BPRE+'auth-global',60))>30: return _beta_account_page('Sistem yoğun. Daha sonra tekrar dene.',429)
        if int(_acct_redis('EVAL',_BRATE,1,_BPRE+'auth:'+name,600))>8: return _beta_account_page('Çok fazla deneme. Daha sonra tekrar dene.',429)
        key=_beta_userkey(name)
        if action=='register':
            recovery=secrets.token_urlsafe(32); raw=_beta_record(password,recovery)
            result=int(_acct_redis('EVAL',_BREGISTER,2,key,_BPRE+'count',raw,_BMAX))
            if result!=1: return _beta_account_page('Kullanıcı adı kullanılıyor.' if result==-1 else 'BETA kayıt kapasitesi doldu.',409)
            return _beta_login_response(name,json.loads(raw)['version'],recovery)
        raw=_acct_redis('GET',key)
        data=json.loads(raw) if raw else {'salt':'0'*32,'hash':'0'*64,'recovery':'0'*64}
        if data.get('blocked'): return _beta_account_page('Hesap kullanılamıyor. Destek ile iletişime geç.',403)
        if action=='login':
            valid=_acct_hmac.compare_digest(_acct_password(password,data['salt']),data['hash'])
            if not raw or not valid: return _beta_account_page('Kullanıcı adı veya şifre yanlış.',403)
            return _beta_login_response(name,data['version'])
        recovery=request.form.get('recovery','').strip()
        if not _acct_csrf_valid(recovery) or not raw or not _acct_hmac.compare_digest(_acct_hash.sha256(recovery.encode('ascii')).hexdigest(),data['recovery']): return _beta_account_page('Kullanıcı adı veya kurtarma kodu yanlış.',403)
        new_recovery=secrets.token_urlsafe(32); newraw=_beta_record(password,new_recovery)
        if data.get('email_verified'):
            updated=json.loads(newraw); updated.update({k:data[k] for k in ('email','display_name','email_verified','terms_version','terms_accepted_at') if k in data}); newraw=json.dumps(updated,separators=(',',':'))
        if data.get('google_subject'):
            updated=json.loads(newraw); updated['google_subject']=data['google_subject']; updated['google_profile']=data.get('google_profile',{}); newraw=json.dumps(updated,separators=(',',':'))
        if int(_acct_redis('EVAL',_BRESET,1,key,raw,newraw))!=1: return _beta_account_page('Hesap değişti. Tekrar dene.',409)
        return _beta_login_response(name,json.loads(newraw)['version'],new_recovery)
    except Exception:
        app.logger.warning('Public beta account unavailable');return _beta_account_page('Üyelik bağlantısı şu an kullanılamıyor.',503)

# Reuse only local slideshow and its filters. Never expose admin URLs, AI tools or payments.
_BPHOTO=BODY[BODY.index('<section class="panel"><h2>Fotoğraflardan video oluştur'):BODY.index('<section class="panel"><h2>AI seslendirme')]
_BPHOTO=re.sub(r'<option value="2160"[^>]*>.*?</option>','',_BPHOTO).replace(_4K_NOTE,'')
_BJS=JS[:JS.index("$('aigen').onclick=")]+"window.addEventListener('pagehide',()=>{abort('İşlem iptal edildi.');if(resultURL)URL.revokeObjectURL(resultURL);});\n})();"
_BJS=_BJS.replace("'aiuse',",'').replace(",'aiuse'",'').replace('/admin/studio/export-quota',_BETA+'/quota').replace(_new_show,_old_show).replace('Yönetici oturumu gerekli. Yönetim panelinden tekrar giriş yap.','Önce BETA hesabına giriş yap.')
assert '/admin/' not in _BJS and 'aigen' not in _BJS and 'exportCommit' in _BJS

@app.get(_BETA+'/create')
def studio_beta_create():
    if not _beta_enabled() or not _acct_persistent(): return _beta_account_page('BETA kapalı.',503)
    try:
        current=_beta_current()
        if not current: return _acct_redirect(_BETA,303)
        csrf=_beta_csrf(); name=_acct_escape(current[0]); panel='<main><a href="/">← Video indirici</a><h1>ZAVIX Studio · V27 BETA</h1><p>Merhaba, '+name+'</p><section class="panel"><h2>Haftalık video hakkı</h2><p id="exportQuotaStatus" role="status">Kota kontrol ediliyor…</p><p>Her pazartesi 00.00 (Türkiye saati) yenilenir. Başarısız veya iptal edilen işlemler haktan düşmez.</p><form action="'+_BETA+'" method="post"><input type="hidden" name="csrf" value="'+csrf+'"><button class="secondary" name="action" value="logout">Çıkış yap</button></form></section><p class="muted">Fotoğraflar ve ses dosyaları cihazında işlenir. 720p/1080p. Ödeme ve sunucu tabanlı AI araçları BETA’da kapalıdır.</p>'+_BPHOTO+'<p class="muted">Tarayıcı tabanlı deneme kotasıdır; ticari kullanım için kesin sunucu denetimi henüz yoktur.</p></main>'
        return _beta_page(panel,script=_BJS,csrf=csrf)
    except Exception:
        app.logger.warning('Public beta page unavailable');return _beta_account_page('BETA bağlantısı şu an kullanılamıyor.',503)

@app.route(_BETA+'/quota',methods=['GET','POST'])
def studio_beta_quota():
    if not _beta_enabled() or not _acct_persistent(): return _export_response({'error':'BETA şu an kapalı.'},503)
    try:
        current=_beta_current()
        if not current: return _export_response({'error':'Önce BETA hesabına giriş yap.'},403)
        name,raw,_=current; week=_studio_week(); day=week; action='status'; ticket=''; csrf=_beta_csrf()
        if request.method=='POST':
            if request.headers.get('X-Zavix-Studio')!='1' or not _beta_csrf_ok(request.headers.get('X-Zavix-CSRF','')): return _export_response({'error':'Güvenlik doğrulaması başarısız. Sayfayı yenile.'},403)
            if not request.is_json or not request.content_length or request.content_length>2048: return _export_response({'error':'Geçersiz istek.'},400)
            data=request.get_json(silent=True)
            if not isinstance(data,dict): return _export_response({'error':'Geçersiz istek.'},400)
            action=data.get('action')
            if action=='reserve': ticket=secrets.token_urlsafe(24)
            elif action in ('commit','release'):
                full=data.get('ticket','')
                if not isinstance(full,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}:[A-Za-z0-9_-]{32}',full): return _export_response({'error':'Geçersiz video işlemi.'},400)
                part,ticket=full.split(':',1)
                if part not in (week.isoformat(),(week-_acct_delta(days=7)).isoformat()): return _export_response({'error':'Video işleminin süresi doldu.'},409)
                day=_acct_dt.fromisoformat(part).date()
            else: return _export_response({'error':'Geçersiz işlem.'},400)
        def run(d,a,t): return tuple(map(int,_acct_redis('EVAL',_BQUOTA,2,_BPRE+'quota:'+name+':'+d.isoformat(),_beta_userkey(name),a,t,int(time.time()),raw)))
        code,done,pending=run(day,action,ticket)
        if code==-3: return _export_response({'error':'Oturum değişti. Tekrar giriş yap.'},403)
        result={'remaining':max(0,5-done),'available':max(0,5-done-pending),'used':done}
        if code==-1:return _export_response({**result,'error':'Haftalık 5 hak doldu veya başka işlemde ayrıldı.'},429)
        if code==-2:return _export_response({**result,'error':'Video işleminin süresi doldu.'},409)
        if action=='reserve': result['ticket']=day.isoformat()+':'+ticket
        if day!=week:
            c,d,p=run(week,'status','')
            if c==-3:return _export_response({'error':'Oturum değişti.'},403)
            result.update(remaining=max(0,5-d),available=max(0,5-d-p),used=d)
        if request.method=='GET':result['csrf']=csrf;return _beta_set_csrf(_export_response(result),csrf)
        return _export_response(result)
    except Exception:
        app.logger.warning('Public beta quota unavailable');return _export_response({'error':'Kota bağlantısı başarısız.'},503)

# Homepage only: no change to downloader/PWA or administrator pages.
_beta_old_home=app.view_functions['home']
def _beta_home():
    r=make_response(_beta_old_home())
    if _beta_enabled() and r.status_code==200 and r.mimetype=='text/html':
        html=r.get_data(as_text=True)
        if '</main>' in html:
            pass  # Studio is available in navigation; no promotional card.
    return r
app.view_functions['home']=_beta_home

# V28 public workspace. Reuse renderer code, not administrator access or billing.
# Existing beta27 account, session and quota keys intentionally remain unchanged.
_B28_CSS='''body{background:radial-gradient(ellipse at top,#241b3d 0,#100d20 55%);min-height:100vh}main{max-width:920px;padding:22px 16px 64px}h1{font-size:clamp(28px,5vw,42px);letter-spacing:-.035em}h2{letter-spacing:-.015em}.panel{background:#1c162e;border-color:#4a3b66;box-shadow:0 12px 28px #08051130;padding:18px}.b28brand{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}.b28mark{font-size:20px;font-weight:900;letter-spacing:.13em;color:#c4adff}.b28nav{display:flex;flex-wrap:wrap;gap:8px;margin:18px 0}.b28nav a{font-size:14px;text-decoration:none;padding:9px 12px;border-radius:10px;border:1px solid #594774;background:#191329}.b28nav a[aria-current=page]{background:#b69af9;color:#1b1034;font-weight:800}.b28quota{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}.b28quota p{margin:0}.b28tiles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:18px 0}.b28tile{display:block;border:1px solid #51416d;background:#211932;border-radius:14px;padding:17px;text-decoration:none;color:#f2edff}.b28tile b{display:block;color:#dacaff;font-size:18px;margin-bottom:5px}.b28tile span{font-size:13px;color:#c7badb}.b28note{border-left:3px solid #b69af9;padding-left:12px;font-size:13px;color:#c7badb}.b28tile:focus-visible,button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid #e0cbff;outline-offset:3px}input[type=file]{padding:11px}input[type=checkbox]{accent-color:#b69af9}button:active,.download:active{transform:translateY(1px)}@media(max-width:420px){.b28tiles{grid-template-columns:1fr 1fr}.b28tile{padding:12px}.b28tile b{font-size:16px}.panel{padding:14px}.grid{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}}@media(max-width:330px){.b28tiles,.grid{grid-template-columns:1fr}}'''
_B28_TOOLS=(('create','Fotoğraftan video','Slayt, müzik, filtre ve geçiş'),('edit','Video düzenleyici','Kes, birleştir, kadrajı değiştir'),('captions','Otomatik altyazı','Türkçe tanıma, hareketli yazı, SRT'),('dub','Çeviri ve dublaj','Türkçeden İngilizceye çeviri ve ses'),('plans','Paketler','FREE ve planlanan PRO seçenekleri'))
_B28_AI_LUA='''if redis.call('GET',KEYS[1])~=ARGV[1] then return -1 end
local a=tonumber(redis.call('GET',KEYS[2]) or '0'); local b=tonumber(redis.call('GET',KEYS[3]) or '0'); local c=tonumber(redis.call('GET',KEYS[4]) or '0')
if a>=10 or b>=30 or c>=2 then return 0 end
redis.call('INCR',KEYS[2]); redis.call('EXPIRE',KEYS[2],1209600)
redis.call('INCR',KEYS[3]); redis.call('EXPIRE',KEYS[3],172800)
redis.call('INCR',KEYS[4]); redis.call('EXPIRE',KEYS[4],120)
return 1'''

def _b28_ai_guard():
    # Public authentication is independent of administrator Basic auth.
    if not _beta_enabled() or os.getenv('ZAVIX_BETA_AI_ENABLED','1')!='1' or not _acct_persistent():
        return voice_error('BETA AI araçları şu an kapalı.',503)
    if request.headers.get('X-Zavix-Studio')!='1' or not _beta_csrf_ok(request.headers.get('X-Zavix-CSRF','')):
        return voice_error('Güvenlik doğrulaması başarısız. Sayfayı yenile.',403)
    try:
        current=_beta_current()
        if not current: return voice_error('Önce BETA hesabına giriş yap.',403)
        name,raw,_=current
        week=_studio_week().isoformat(); now=int(time.time()); day=str(now//86400); minute=str(now//60)
        code=int(_acct_redis('EVAL',_B28_AI_LUA,4,_beta_userkey(name),_BPRE+'ai28:user:'+name+':'+week,_BPRE+'ai28:day:'+day,_BPRE+'ai28:minute:'+minute,raw))
        if code==-1: return voice_error('Oturum değişti. Yeniden giriş yap.',403)
        if code!=1: return voice_error('AI deneme sınırı doldu veya sunucu yoğun. Daha sonra tekrar dene.',429)
    except Exception:
        app.logger.warning('BETA AI authorization unavailable'); return voice_error('AI bağlantısı şu an kullanılamıyor.',503)
    return None

@app.post(_BETA+'/voice')
def studio_beta_voice_v28():
    if not request.is_json or not request.content_length or request.content_length>4096: return voice_error('Geçersiz metin isteği.',400)
    denied=_b28_ai_guard()
    if denied is not None: return denied
    return _studio_voice_impl(beta=True)

@app.post(_BETA+'/transcribe')
def studio_beta_transcribe_v28():
    length=request.content_length
    if request.mimetype!='application/octet-stream' or length is None or not 3200<=length<=960000 or length%2: return voice_error('En fazla 30 saniye PCM ses gönderilebilir.',400)
    denied=_b28_ai_guard()
    if denied is not None: return denied
    return _studio_transcribe_impl(beta=True)


def _b28_script(js):
    js=js.replace('/admin/studio/export-quota',_BETA+'/quota').replace(_new_show,_old_show).replace('Yönetici oturumu gerekli. Yönetim panelinden tekrar giriş yap.','Önce BETA hesabına giriş yap.').replace('Yönetim panelini kontrol et.','BETA sayfasını yenile.')
    js=js.replace('/admin/studio/voice',_BETA+'/voice').replace('/admin/studio/transcribe',_BETA+'/transcribe')
    # AI requests use the same CSRF token as quota POSTs. All media export paths already reserve/commit/release.
    js=js.replace("const r=await fetch('/studio-beta/voice',", "await exportState();const r=await fetch('/studio-beta/voice',")
    js=js.replace("const res=await fetch('/studio-beta/transcribe',", "await exportState();const res=await fetch('/studio-beta/transcribe',")
    js=js.replace('async function dubRequest(url,body){const r=', 'async function dubRequest(url,body){await exportState();const r=')
    js=js.replace("'X-Zavix-Studio':'1'},body:","'X-Zavix-Studio':'1','X-Zavix-CSRF':exportCSRF},body:")
    js=js.replace("body:JSON.stringify({text,rate:Number($('airate').value)})", "body:JSON.stringify({text,rate:Number($('airate').value),language:$('ailanguage').value}),signal:AbortSignal.timeout(110000)")
    # explicit opt-in before any server-bound text/audio
    js=js.replace("$('aigen').onclick=async()=>{", "$('aigen').onclick=async()=>{if(!$('aiconsent').checked)return $('aistatus').textContent='Önce sunucu işleme onayını işaretle.';")
    js=js.replace("$('transcribe').onclick=async()=>{", "$('transcribe').onclick=async()=>{if(!$('asrconsent').checked)return cs('Önce ses işleme onayını işaretle.');")
    js=js.replace("$('dubvoice').onclick=async()=>{", "$('dubvoice').onclick=async()=>{if(!$('dubvoiceconsent').checked)return ds('Önce metin işleme onayını işaretle.');")
    assert '/admin/' not in js and 'exportCommit' in js and "'/studio-beta/quota'" in js
    return js

_B28_PHOTO=BODY[BODY.index('<section class="panel"><h2>Fotoğraflardan video oluştur'):BODY.index('<section class="panel"><h2>Video düzenleyici')]
_B28_PHOTO=_B28_PHOTO.replace('Türkçe kadın sesi (Antalia) · Yapay ses · Yönetici testi','Türkçe ve İngilizce yapay kadın sesi · BETA')
_B28_PHOTO=_B28_PHOTO.replace('<label for="airate">', '<label for="ailanguage">Ses dili</label><select id="ailanguage"><option value="tr">Türkçe · Antalia</option><option value="en">İngilizce · LJSpeech</option></select><label><input id="aiconsent" type="checkbox" style="width:auto"> Metnin ses üretimi için ZAVIX sunucusuna gönderilmesini kabul ediyorum. Özel bilgi gönderme.</label><label for="airate">')
_B28_PHOTO=_B28_PHOTO.replace('HD / Full HD · MP4','HD / Full HD / deneysel 4K · MP4').replace('Seslendirme ön izlemesi</h2>','Seslendirme ön izlemesi</h2><p class="muted">Cihazdaki sesler; bazı sesler işletim sisteminin çevrim içi hizmetini kullanabilir.</p>')

def _b28_editor(body):
    body=body[body.index('<section class="panel"><h2>1. '):body.rindex('</main>')]
    body=body.replace('<button id="transcribe"','<label><input id="asrconsent" type="checkbox" style="width:auto"> Altyazı için çıkarılan sesin ZAVIX sunucusunda işlenmesini kabul ediyorum. Özel konuşma gönderme.</label><button id="transcribe"')
    body=body.replace('<button id="dubvoice"','<label><input id="dubvoiceconsent" type="checkbox" style="width:auto"> İngilizce metnin ses üretimi için ZAVIX sunucusuna gönderilmesini kabul ediyorum.</label><button id="dubvoice"')
    assert '/admin/' not in body
    return body

_B28_PAGES={'create':(_B28_PHOTO,_b28_script(JS)), 'edit':(_b28_editor(EDIT_BODY),_b28_script(EDIT_JS)), 'captions':(_b28_editor(CAP_BODY),_b28_script(CAP_JS)), 'dub':(_b28_editor(DUB_BODY),_b28_script(DUB_JS))}
_B28_INTRO={'create':'Fotoğraflarından müzikli videolar hazırla. Seslendirme bölümünden Türkçe veya İngilizce yapay ses ekleyebilirsin.', 'edit':'En fazla 3 video, toplam 60 MB ve 30 saniye çıktı. Kesme, sıralama, birleştirme, filtre ve efektler cihazında çalışır.', 'captions':'En fazla 30 saniye ve 30 MB video. Görüntü cihazında kalır; onay verirsen çıkarılan ses Türkçe altyazı için sunucuda işlenir. Sonucu kontrol et.', 'dub':'En fazla 30 saniye ve 30 MB video. Türkçe konuşmayı yazıya çevir, İngilizceye aktar, sesi değiştir. Dudak senkronizasyonu yoktur.'}

def _b28_header(name,csrf,tool):
    nav=''.join('<a '+('aria-current="page" ' if k==tool else '')+'href="'+_BETA+'/'+k+'">'+_acct_escape(title)+'</a>' for k,title,_ in _B28_TOOLS)
    return '<main><div class="b28brand"><a class="b28mark" href="'+_BETA+'">ZAVIX STUDIO</a><a href="/">Video indirici ↗</a></div><div class="tag">V28 BETA · '+_acct_escape(name)+'</div><nav class="b28nav" aria-label="Studio araçları">'+nav+'</nav><section class="panel"><div class="b28quota"><p id="exportQuotaStatus" role="status">Kota kontrol ediliyor…</p><form action="'+_BETA+'" method="post"><input type="hidden" name="csrf" value="'+csrf+'"><button class="secondary" name="action" value="logout">Çıkış yap</button></form></div><small>5 ortak video hakkı · Pazartesi 00.00 (Türkiye saati). Başarısız veya iptal edilen çıktılar sayılmaz.</small></section>'

def _b28_workspace(tool):
    if not _beta_enabled() or not _acct_persistent(): return _beta_account_page('BETA şu an kapalı.',503)
    try:
        current=_beta_current()
        if not current: return _acct_redirect(_BETA,303)
        csrf=_beta_csrf(); top=_b28_header(current[0],csrf,tool)
        if tool=='plans':
            panel=top+'<h1>Paketler</h1><section class="panel"><h2>FREE · Aktif</h2><p>Haftalık 5 ücretsiz video · HD, Full HD ve cihaz destekliyorsa deneysel 4K.</p></section><section class="panel"><h2>PRO · Planlanıyor</h2><p>Aylık 100 video · 149,90 TL (taslak).</p><h2>Ek kredi · Planlanıyor</h2><p>5 video 19,90 TL · 10 video 34,90 TL · 25 video 69,90 TL · 50 video 119,90 TL (taslak).</p><p>Satın alma henüz kapalı. Kart bilgisi istenmez ve ücret alınmaz.</p></section></main>'
            js="(()=>{const $=id=>document.getElementById(id);"+_EXPORT_JS.replace('/admin/studio/export-quota',_BETA+'/quota').replace('Yönetici oturumu gerekli. Yönetim panelinden tekrar giriş yap.','Önce BETA hesabına giriş yap.').replace('Yönetim panelini kontrol et.','BETA sayfasını yenile.')+"})();"
            return _beta_page(panel,script=js,csrf=csrf)
        title=next(t for k,t,_ in _B28_TOOLS if k==tool)
        tiles=''
        if tool=='create':
            tiles='<div class="b28tiles">'+''.join('<a class="b28tile" href="'+_BETA+'/'+k+'"><b>'+_acct_escape(t)+' →</b><span>'+_acct_escape(d)+'</span></a>' for k,t,d in _B28_TOOLS if k!='create')+'</div>'
        body,js=_B28_PAGES[tool]
        note='<p class="b28note">BETA: sunucu AI istekleri haftalık hesap başına 10 deneme, tüm BETA için UTC günü başına 30 deneme ve dakika başına 2 deneme ile sınırlıdır; başarısız istekler de bu ayrı AI limitine dahil olabilir. Video kotası ayrıdır. MyMemory çevirisi yalnızca açık onayla dış servise gider. Ticari ödeme yoktur.</p>'
        footer='<p class="b28note">Tarayıcıda üretilen videoların kotası deneme amaçlıdır; kötü niyetli istemcilere karşı kesin ticari denetim değildir. Sadece kullanma hakkın olan medyaları işle.</p><p><a href="/">Video indirici</a> · <a href="/studio-beta/plans">Paketler</a></p></main>'
        return _beta_page(top+'<h1>'+title+'</h1><p class="muted">'+_B28_INTRO[tool]+'</p>'+tiles+note+body+footer,script=js,csrf=csrf,translate=(tool=='dub'))
    except Exception:
        app.logger.warning('BETA workspace unavailable'); return _beta_account_page('BETA bağlantısı şu an kullanılamıyor.',503)

# Replace the existing public create endpoint only; all original admin routes stay intact.
def studio_beta_create_v28(): return _b28_workspace('create')
app.view_functions['studio_beta_create']=studio_beta_create_v28
@app.get(_BETA+'/edit')
def studio_beta_edit_v28(): return _b28_workspace('edit')
@app.get(_BETA+'/captions')
def studio_beta_captions_v28(): return _b28_workspace('captions')
@app.get(_BETA+'/dub')
def studio_beta_dub_v28(): return _b28_workspace('dub')
@app.get(_BETA+'/plans')
def studio_beta_plans_v28(): return _b28_workspace('plans')

# Separate public-beta administration. Never displays password/recovery hashes,
# never grants paid entitlements and never touches V26 test accounts or sales.
_B28_ADMIN='/admin/studio/beta-manage'
_B28_ADMIN_READ='''local rows={} for i=1,#KEYS,3 do local raw=redis.call('GET',KEYS[i]); if raw then local used=0; local a=redis.call('HVALS',KEYS[i+1]); for _,v in ipairs(a) do if v=='done' then used=used+1 end end; local ai=tonumber(redis.call('GET',KEYS[i+2]) or '0'); rows[#rows+1]={ARGV[(i+2)/3],raw,used,ai} end end; return rows'''

def _b28_admin_rows():
    prefix=_BPRE+'user:'; names=set(); cursor='0'; complete=False
    for _ in range(8):
        result=_acct_redis('SCAN',cursor,'MATCH',prefix+'*','COUNT',100)
        cursor=str(result[0]); names.update(k[len(prefix):] for k in result[1] if isinstance(k,str) and k.startswith(prefix) and re.fullmatch(r'[a-z0-9_]{3,24}',k[len(prefix):]))
        if cursor=='0': complete=True; break
    week=_studio_week().isoformat(); rows=[]; ordered=sorted(names)[:_BMAX]
    if len(names)>_BMAX: complete=False
    for start in range(0,len(ordered),10):
        batch=ordered[start:start+10];keys=[]
        for name in batch: keys.extend([_beta_userkey(name),_BPRE+'quota:'+name+':'+week,_BPRE+'ai28:user:'+name+':'+week])
        for name,raw,used,ai in _acct_redis('EVAL',_B28_ADMIN_READ,len(keys),*keys,*batch):
            rows.append((name,bool(json.loads(raw).get('blocked')),max(0,5-int(used)),int(ai)))
    return rows,complete

def _b28_admin_page(rows=None,complete=False,msg='',status=200):
    csrf=request.cookies.get(_ACCT_CSRF_COOKIE,'')
    if not _acct_csrf_valid(csrf): csrf=secrets.token_urlsafe(32)
    esc=_acct_escape
    panel='<main><a href="/admin">← Yönetim paneli</a> · <a href="/admin/studio">Studio Alfa</a><h1>V28 · BETA kullanıcı yönetimi</h1><p class="muted">Yalnız yönetici. BETA hesapları, haftalık video ve AI denemeleri. Ödeme ve PRO kapalı; V26 test hesapları ayrıdır.</p><p role="status">'+esc(msg)+'</p><a class="download" href="'+_B28_ADMIN+'">Verileri yenile</a>'
    if rows is not None:
        blocked=sum(1 for row in rows if row[1]);panel+=f'<section class="panel"><h2>{len(rows)} kayıt · {blocked} engelli</h2><p>{"Tam" if complete else "Kısmi"} tarama · anlık yaklaşık görünüm. Kayıt kapasitesi: {_BMAX}.</p><p>AI erişimi: {"açık" if os.getenv("ZAVIX_BETA_AI_ENABLED","1")=="1" else "kapalı"} · gerçek tahsilat 0 TL.</p></section>'
        for name,is_blocked,remaining,ai in rows:
            name=esc(name); action='unblock' if is_blocked else 'block'; label='Engeli kaldır' if is_blocked else 'Hesabı engelle'
            panel+=f'<section class="panel"><h2>{name} · {"Engelli" if is_blocked else "FREE"}</h2><p>Video hakkı: {remaining}/5 · AI denemesi: {ai}/10</p><form method="post"><input type="hidden" name="csrf" value="{csrf}"><input type="hidden" name="user" value="{name}"><button class="secondary" name="action" value="{action}">{label}</button></form></section>'
        if not rows: panel+='<p>Henüz BETA hesabı yok.</p>'
    panel+='<p class="muted">Engelleme yeni işlemleri ve girişleri durdurur; daha önce başlamış işlemler tamamlanabilir. Engel kaldırıldıktan sonra yeniden giriş gerekir.</p></main>'
    r=private_response('<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZAVIX BETA Yönetim</title><style>'+CSS+_B28_CSS+'</style></head><body>'+panel+'</body></html>',status)
    r.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'";r.headers['Referrer-Policy']='same-origin';r.set_cookie(_ACCT_CSRF_COOKIE,csrf,max_age=3600,path='/',secure=True,httponly=True,samesite='Strict');return r

@app.route(_B28_ADMIN,methods=['GET','POST'])
def studio_beta_manage_v28():
    denied=authorize()
    if denied is not None: return denied
    if not _acct_persistent(): return _b28_admin_page(msg='Redis bağlantısı gerekli.',status=503)
    try:
        if request.method=='POST':
            if not _beta_origin() or not request.content_length or request.content_length>2048 or request.mimetype!='application/x-www-form-urlencoded': return _b28_admin_page(msg='Geçersiz istek.',status=403)
            cookie=request.cookies.get(_ACCT_CSRF_COOKIE,''); csrf=request.form.get('csrf','')
            if not (_acct_csrf_valid(cookie) and _acct_csrf_valid(csrf) and _acct_hmac.compare_digest(cookie,csrf)): return _b28_admin_page(msg='Güvenlik doğrulaması başarısız.',status=403)
            name=request.form.get('user','');action=request.form.get('action','')
            if not re.fullmatch(r'[a-z0-9_]{3,24}',name) or action not in ('block','unblock'): return _b28_admin_page(msg='Geçersiz işlem.',status=400)
            key=_beta_userkey(name); raw=_acct_redis('GET',key)
            if not raw: return _b28_admin_page(msg='Hesap bulunamadı.',status=404)
            data=json.loads(raw);desired=action=='block'
            if bool(data.get('blocked'))!=desired:
                data['blocked']=desired;data['version']=secrets.token_hex(16)
                if int(_acct_redis('EVAL',_BRESET,1,key,raw,json.dumps(data,separators=(',',':'))))!=1: return _b28_admin_page(msg='Hesap değişti. Tekrar kontrol et.',status=409)
            r=_acct_redirect(_B28_ADMIN+'?updated=1',303);r.headers['Cache-Control']='no-store, private';return r
        rows,complete=_b28_admin_rows();return _b28_admin_page(rows,complete,'Hesap güncellendi.' if request.args.get('updated')=='1' else '')
    except Exception:
        app.logger.warning('Public beta management unavailable');return _b28_admin_page(msg='BETA yönetim verileri alınamadı.',status=503)

_b28_previous_admin=app.view_functions['admin']
def _b28_admin_link():
    r=make_response(_b28_previous_admin())
    if r.status_code==200 and r.mimetype=='text/html':r.set_data(r.get_data(as_text=True).replace('</main>','<p><a href="'+_B28_ADMIN+'">V28 · BETA kullanıcı yönetimi →</a></p></main>',1))
    return r
app.view_functions['admin']=_b28_admin_link


# V28.1: local media-element audio extraction fallback, plus optional local audio file.
_B281_AUDIO_UI = '<label for="asraudio">Alternatif ses dosyası (isteğe bağlı)</label><input id="asraudio" type="file" accept="audio/*,.mp3,.wav,.m4a,.aac,.ogg,.webm"><p class="muted">Aynı videonun baştan başlayan sesini seç. Boş bırakırsan video sesi kullanılır. Video sunucuya gönderilmez.</p><button id="asrplay" class="secondary" type="button" disabled>Oynatarak sesi çıkar ve altyazı oluştur</button><p class="muted">Doğrudan ses çözme başarısız olursa bu yöntemi dene. Ekranı açık tut; video sessiz olarak cihazında oynatılır.</p>'
_B281_JS = r"""
function b281PCM(audio,limit){
 const n=Math.min(480000,Math.round(limit*16000),audio.length),pcm=new ArrayBuffer(n*2),view=new DataView(pcm);
 const channels=Array.from({length:audio.numberOfChannels},(_,i)=>audio.getChannelData(i));let peak=0;
 for(let i=0;i<n;i++){let sample=0;for(const ch of channels)sample+=ch[i];sample=Math.max(-1,Math.min(1,sample/channels.length));peak=Math.max(peak,Math.abs(sample));view.setInt16(i*2,sample<0?sample*32768:sample*32767,true);}
 if(n<1600||peak<0.0001)throw Error('Ses bulunamadı veya ses çok düşük. Konuşma içeren bir video ya da aynı videonun ses dosyasını seç.');return pcm;
}
async function b281Playback(file,limit){
 const AC=window.AudioContext||window.webkitAudioContext,OC=window.OfflineAudioContext||window.webkitOfflineAudioContext;
 if(!AC||!OC)throw Error('Bu cihazda alternatif ses çıkarma desteklenmiyor. MP3 veya WAV dosyası seç.');
 const ac=new AC(),v=document.createElement('video'),url=URL.createObjectURL(file);let source,processor,mute,timer,frame=0,finish;const chunks=[];
 v.playsInline=true;v.preload='auto';v.volume=1;v.muted=false;v.src=url;
 const maxFrames=Math.ceil((limit+0.3)*ac.sampleRate);
 try{
  source=ac.createMediaElementSource(v);processor=ac.createScriptProcessor(2048,2,1);mute=ac.createGain();mute.gain.value=0;
  source.connect(processor);processor.connect(mute);mute.connect(ac.destination);
  const ended=new Promise((resolve,reject)=>{
   let done=false;finish=(error)=>{if(done)return;done=true;clearTimeout(timer);error?reject(error):resolve();};
   processor.onaudioprocess=e=>{if(v.paused||v.seeking||v.readyState<2||frame>=maxFrames)return;const n=Math.min(e.inputBuffer.length,maxFrames-frame),a=e.inputBuffer.getChannelData(0),b=e.inputBuffer.numberOfChannels>1?e.inputBuffer.getChannelData(1):a,out=new Float32Array(n);for(let i=0;i<n;i++)out[i]=(a[i]+b[i])*0.5;chunks.push(out);frame+=n;};
   v.onended=()=>finish();v.onerror=()=>finish(Error('Video sesi oynatılamadı. Aynı videonun MP3 veya WAV sesini seç.'));
   v.ontimeupdate=()=>{if(v.currentTime>=limit){v.pause();finish();}};
   timer=setTimeout(()=>finish(Error('Ses çıkarma zaman aşımına uğradı. Ekranı açık tut veya ses dosyası seç.')),(limit+15)*1000);
  });
  // Initiate resume and play directly inside the explicit button gesture.
  await Promise.all([ac.resume(),v.play(),ended]);
  if(frame<ac.sampleRate*.1)throw Error('Oynatma sırasında ses alınamadı. MP3 veya WAV ses dosyası seç.');
  const buffer=ac.createBuffer(1,frame,ac.sampleRate),target=buffer.getChannelData(0);let offset=0;for(const chunk of chunks){target.set(chunk,offset);offset+=chunk.length;}
  const oc=new OC(1,Math.max(1,Math.min(480000,Math.round(frame*16000/ac.sampleRate))),16000),node=oc.createBufferSource();node.buffer=buffer;node.connect(oc.destination);node.start();return await oc.startRendering();
 }finally{if(finish)finish();clearTimeout(timer);v.pause();v.removeAttribute('src');v.load();URL.revokeObjectURL(url);if(processor){processor.onaudioprocess=null;processor.disconnect();}if(source)source.disconnect();if(mute)mute.disconnect();await ac.close().catch(()=>{});}
}
async function b281Transcribe(playback){
 if(!$('asrconsent').checked)return cs('Önce ses işleme onayını işaretle.');
 if(asrBusy||busy||loading||!clips.length||('dubvoice' in {}))return;
 const video=$('clips').files[0],audioFile=$('asraudio').files[0],limit=Math.min(30,clips[0].v.duration);
 if(!video)return cs('Önce video seç.');if(audioFile&&audioFile.size>12*1024*1024)return cs('Alternatif ses en fazla 12 MB olabilir.');
 asrBusy=true;controls();cs(playback?'Video sesi cihazda çıkarılıyor. Ekranı açık tut…':'Ses çıkarılıyor…');
 try{
  let audio;const OC=window.OfflineAudioContext||window.webkitOfflineAudioContext;
  if(!OC)throw Error('Güncel Chrome kullan.');
  if(playback&&!audioFile){audio=await b281Playback(video,limit);}else{
   try{audio=await new OC(1,1,16000).decodeAudioData(await (audioFile||video).arrayBuffer());}
   catch{throw Error(audioFile?'Ses dosyası çözülemedi. MP3 veya WAV dene.':'Video sesi doğrudan çözülemedi. Oynatarak sesi çıkar düğmesine bas veya aynı videonun MP3/WAV sesini seç.');}
  }
  const pcm=b281PCM(audio,limit);cs('Konuşma yazıya dönüştürülüyor…');await exportState();
  const res=await fetch('/studio-beta/transcribe',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Zavix-Studio':'1','X-Zavix-CSRF':exportCSRF},body:pcm,cache:'no-store',signal:AbortSignal.timeout(110000)});
  let data;try{data=await res.json();}catch{throw Error('Altyazı sunucusu geçerli yanıt vermedi ('+res.status+').');}if(!res.ok)throw Error(data.error||'Altyazı oluşturulamadı.');
  caps=data.captions||[];cs(caps.length?'Altyazı hazır. Metinleri kontrol et; dublaj için Altyazı metnini al düğmesini kullan.':'Konuşma algılanamadı. Elle altyazı ekleyebilir veya metni dublaj kutusuna yazabilirsin.');
 }catch(e){cs(e.message||'Altyazı işlemi başarısız.');}finally{asrBusy=false;renderCaps();}
}
$('transcribe').onclick=()=>b281Transcribe(false);
$('asrplay').onclick=()=>b281Transcribe(true);
"""
# Modify the already-generated public scripts only; no admin routes or payment changes.
for _b281_tool in ('captions','dub'):
    _body,_js=_B28_PAGES[_b281_tool]
    _body=_replace_once(_body,'<p id="capstatus"',_B281_AUDIO_UI+'<p id="capstatus"')
    _start=_js.index("$('transcribe').onclick=async()=>{")
    _end=_js.index('function stamp(t)',_start)
    _handler=_B281_JS.replace("||('dubvoice' in {})", '||dubBusy' if _b281_tool=='dub' else '')
    _js=_js[:_start]+_handler+_js[_end:]
    _js=_js.replace("$('transcribe').disabled=", "$('asraudio').disabled="+('busy||loading||asrBusy||dubBusy' if _b281_tool=='dub' else 'busy||loading||asrBusy')+"; $('asrplay').disabled="+('busy||loading||asrBusy||dubBusy||!clips.length' if _b281_tool=='dub' else 'busy||loading||asrBusy||!clips.length')+"; $('transcribe').disabled=",1)
    # New video must never silently reuse a previous external audio file.
    _js=_replace_once(_js,'function clearClips(){',"function clearClips(){$('asraudio').value='';")
    _B28_PAGES[_b281_tool]=(_body,_js)
_b281_old_header=_b28_header
def _b28_header(name,csrf,tool):
    return _b281_old_header(name,csrf,tool).replace('V28 BETA','V28.1 BETA',1)

# V29: local, template-based text storyboards; reuse the tested photo renderer,
# voice service and shared beta quota. No external image/video generation API.
_B29_UI = '''<section class="panel"><h2>Metinden video · Şablon stüdyosu</h2><p class="muted">Konunu yaz, sahne taslağını düzenle ve metin kartlarından video hazırla. Taslak ve kartlar cihazında, kurallı şablonlarla üretilir; üretken yapay zekâ görüntüsü değildir.</p><label for="storytopic">Konu (en fazla 90 karakter)</label><input id="storytopic" maxlength="90" placeholder="Örn. Yeni ürün tanıtımı"><label for="storytheme">Hazır şablon</label><select id="storytheme"><option value="social">Reels / TikTok · Modern</option><option value="promo">Ürün tanıtımı · Altın</option><option value="quote">Motivasyon · Gece</option><option value="news">Bilgilendirme · Mavi</option></select><button id="storydraft" type="button" class="secondary">Sahne taslağı hazırla</button><label for="storytext">Sahneler (her satır bir sahne, 1–5 satır)</label><textarea id="storytext" rows="5" maxlength="750" placeholder="Her satıra ayrı bir sahne yaz."></textarea><p class="muted">Her sahne en fazla 150 karakter. Aşağıdaki video boyutu ve kalite ayarlarını seçtikten sonra kartları hazırla. Kartların hazırlanması video hakkı harcamaz.</p><button id="storycards" type="button">Sahne kartlarını hazırla</button><button id="storyvoice" type="button" class="secondary">Metni AI seslendirmeye aktar</button><p id="storystatus" role="status"></p><div id="storypreview" class="b29preview"></div><p class="muted">Hazır kartlar fotoğraf seçimine aktarılır. Ardından efekt, geçiş, müzik ve seslendirme seçerek Video oluştur düğmesine bas. Başarılı çıktı ortak haftalık kotadan 1 hak düşürür.</p></section>'''
_B29_CSS='''.b29preview{display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:8px}.b29preview img{width:100%;height:auto;max-height:240px;object-fit:contain;border-radius:10px;background:#0c0917}.b29preview figure{margin:0}.b29preview figcaption{font-size:12px;color:#bfb5d2}'''
_B29_JS=r'''
const storyThemes={social:['#201545','#5739a3','#e9d9ff','KEŞFET'],promo:['#16151a','#72511f','#ffe2a0','TANITIM'],quote:['#102c2d','#325a50','#d8ffda','İLHAM'],news:['#101f40','#205a86','#d7f4ff','BİLGİ']};
let storyBusy=false,storyFiles=false,storyURLs=[];
function storySay(s){$('storystatus').textContent=s;}
function storyLines(){const a=$('storytext').value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);if(!a.length||a.length>5||a.some(x=>Array.from(x).length>150))throw Error('1–5 sahne yaz; her satır en fazla 150 karakter olsun.');return a;}
function storyClear(){for(const u of storyURLs)URL.revokeObjectURL(u);storyURLs=[];$('storypreview').replaceChildren();if(storyFiles&&!job)$('photos').value='';storyFiles=false;}
function storyInvalidate(){if(storyBusy||job)return;if(storyFiles){storyClear();storySay('Ayarlar değişti. Sahne kartlarını tekrar hazırla.');}}
$('storydraft').onclick=()=>{if(job||storyBusy)return;const topic=$('storytopic').value.trim();if(!topic)return storySay('Önce bir konu yaz.');const mode=$('storytheme').value;const drafts={social:[topic,'Neden önemli?','En dikkat çekici noktayı anlat.','Son mesajını ekle.'],promo:[topic,'Ürün veya hizmetin faydası','Öne çıkan özellik','Çağrını ve sonraki adımı yaz.'],quote:[topic,'Bugün küçük bir adım at.','Kendi hızında ilerle.','Devam etmek de bir başarıdır.'],news:[topic,'Kısa açıklamayı buraya yaz.','Önemli bilgiyi veya örneği ekle.','Sonuç ve kaynak bilgisi.']};storyInvalidate();$('storytext').value=drafts[mode].join('\n');storySay('Şablon taslağı hazır. Yer tutucuları kendi bilgilerinle değiştir.');};
for(const id of ['storytext','storytheme','ratio','quality'])$(id).addEventListener('change',storyInvalidate);
$('storytext').addEventListener('input',storyInvalidate);
$('photos').addEventListener('change',()=>{if(!storyBusy&&storyFiles){storyFiles=false;storyClear();storySay('Kendi fotoğrafların seçildi.');}});
function storyWrap(c,text,maxWidth){const lines=[];let line='';for(const word of text.split(/\s+/)){let w=word;while(c.measureText(w).width>maxWidth){if(line){lines.push(line);line='';}const chars=Array.from(w);let part='';while(chars.length&&c.measureText(part+chars[0]).width<=maxWidth)part+=chars.shift();if(!part)part=chars.shift();lines.push(part);w=chars.join('');}if(!w)continue;if(line&&c.measureText(line+' '+w).width>maxWidth){lines.push(line);line=w;}else line+=(line?' ':'')+w;}if(line)lines.push(line);return lines;}
function storyDraw(text,i,n,w,h,theme){const cv=document.createElement('canvas');cv.width=w;cv.height=h;const c=cv.getContext('2d');if(!c)throw Error('Görsel kart oluşturulamadı.');const [a,b,accent,label]=theme,s=Math.min(w,h),margin=Math.round(s*.12);const g=c.createLinearGradient(0,0,w,h);g.addColorStop(0,a);g.addColorStop(1,b);c.fillStyle=g;c.fillRect(0,0,w,h);c.fillStyle='rgba(255,255,255,.07)';c.beginPath();c.arc(w*.92,h*.13,s*.37,0,Math.PI*2);c.fill();c.beginPath();c.arc(w*.05,h*.94,s*.28,0,Math.PI*2);c.fill();c.strokeStyle=accent;c.lineWidth=Math.max(2,s*.004);c.strokeRect(margin*.55,margin*.55,w-margin*1.1,h-margin*1.1);c.fillStyle=accent;c.textAlign='left';c.textBaseline='middle';c.font='600 '+Math.round(s*.035)+'px system-ui';c.fillText(label,margin,margin);c.textAlign='center';let size=Math.round(s*.083),lines=[];for(;size>=Math.round(s*.022);size-=2){c.font='700 '+size+'px system-ui';lines=storyWrap(c,text,w-2*margin);if(lines.length*size*1.28<=h*.58)break;}if(!lines.length||lines.length*size*1.28>h*.58)throw Error('Sahne metni çok uzun. Kısalt.');c.fillStyle='#ffffff';lines.forEach((line,j)=>c.fillText(line,w/2,h/2+(j-(lines.length-1)/2)*size*1.28));c.fillStyle=accent;c.font='600 '+Math.round(s*.033)+'px system-ui';c.fillText((i+1)+' / '+n,w/2,h-margin);return cv;}
function storyBlob(cv){return new Promise((resolve,reject)=>cv.toBlob(b=>b?resolve(b):reject(Error('Kart kaydedilemedi.')),'image/png'));}
$('storycards').onclick=async()=>{if(job||storyBusy)return;let lines;try{lines=storyLines();}catch(e){return storySay(e.message);}storyBusy=true;$('storycards').disabled=$('create').disabled=true;const locked=['storytopic','storytext','storytheme','storydraft','storyvoice','photos','ratio','quality'];locked.forEach(id=>$(id).disabled=true);storyClear();storySay('Sahne kartları hazırlanıyor…');try{const q=$('quality').value==='720'?720:1080,long=q===720?1280:1920;const [w,h]=({portrait:[q,long],landscape:[long,q],square:[q,q]})[$('ratio').value];const dt=new DataTransfer();for(let i=0;i<lines.length;i++){const cv=storyDraw(lines[i],i,lines.length,w,h,storyThemes[$('storytheme').value]);let blob;try{blob=await storyBlob(cv);}finally{cv.width=cv.height=1;}dt.items.add(new File([blob],'zavix-sahne-'+(i+1)+'.png',{type:'image/png'}));const url=URL.createObjectURL(blob);storyURLs.push(url);const fig=document.createElement('figure'),img=document.createElement('img'),cap=document.createElement('figcaption');img.src=url;img.alt='Sahne '+(i+1);cap.textContent='Sahne '+(i+1);fig.append(img,cap);$('storypreview').append(fig);}$('photos').files=dt.files;storyFiles=true;storySay(lines.length+' kart hazır. Aşağıdaki Video oluştur düğmesini kullan. 4K seçildiyse kartlar Full HD kaynaklardan ölçeklenir.');}catch(e){storyClear();storySay(e.message||'Kartlar hazırlanamadı.');}finally{storyBusy=false;locked.forEach(id=>$(id).disabled=false);$('storycards').disabled=$('create').disabled=false;}};
$('storyvoice').onclick=()=>{if(job||storyBusy)return;try{const text=storyLines().join('. ');if(text.length>250)return storySay('Seslendirme sınırı 250 karakter. Metni kısalt veya seslendirme kutusuna ayrı bir metin yaz.');$('aitext').value=text;$('aitext').scrollIntoView({block:'center',behavior:'smooth'});storySay('Metin aktarıldı. Seslendirme bölümünde dil seç, onay ver ve ses oluştur.');}catch(e){storySay(e.message);}};
window.addEventListener('pagehide',()=>{for(const u of storyURLs)URL.revokeObjectURL(u);});
'''
_B28_CSS+=_B29_CSS
_B29_BODY,_B29_SCRIPT=_B28_PAGES['create']
_B29_BODY=_B29_UI+_B29_BODY
assert _B29_SCRIPT.endswith('})();')
_B29_SCRIPT=_B29_SCRIPT[:-5]+_B29_JS+'})();'
_B28_PAGES['story']=(_B29_BODY,_B29_SCRIPT)
_B28_TOOLS=(('story','Metinden video','Düzenlenebilir sahne taslağı, şablon ve seslendirme'),)+_B28_TOOLS
_B28_INTRO['story']='Metin kartları, hazır sosyal medya şablonları, müzik ve mevcut AI seslendirme motoruyla kısa videolar oluştur. Yeni üretken görsel/video servisi bağlı değildir.'
@app.get(_BETA+'/story')
def studio_beta_story_v29(): return _b28_workspace('story')
_b29_old_header=_b28_header
def _b28_header(name,csrf,tool):
    return _b29_old_header(name,csrf,tool).replace('V28.1 BETA','V29 BETA',1)

# V30: real text-to-image via Cloudflare Workers AI. Administrator-only pilot.
# No dependency, payment, BETA account, or video quota changes.
import base64 as _v30_b64
_V30_IMAGE='/admin/studio/image-test'
_V30_LIMIT_LUA="""local n=tonumber(redis.call('GET',KEYS[1]) or '0'); if n>=5 then return 0 end; if not redis.call('SET',KEYS[2],'1','NX','EX',60) then return 0 end; redis.call('INCR',KEYS[1]); redis.call('EXPIRE',KEYS[1],172800); return 1"""

def _v30_credentials():
    account=os.getenv('CLOUDFLARE_ACCOUNT_ID','').strip()
    token=os.getenv('CLOUDFLARE_API_TOKEN','').strip()
    if not re.fullmatch(r'[a-fA-F0-9]{32}',account) or not token or len(token)>256 or not re.fullmatch(r'[A-Za-z0-9_.-]+',token):
        return None
    return account,token

def _v30_decode(raw):
    if len(raw)>12*1024*1024: raise ValueError('oversized response')
    obj=json.loads(raw)
    if not isinstance(obj,dict) or obj.get('success') is not True or not isinstance(obj.get('result'),dict): raise ValueError('provider response')
    value=obj['result'].get('image')
    if not isinstance(value,str) or not value or len(value)>11*1024*1024: raise ValueError('image missing')
    img=_v30_b64.b64decode(value,validate=True)
    if len(img)>8*1024*1024: raise ValueError('image oversized')
    if img.startswith(b'\xff\xd8\xff') and img.endswith(b'\xff\xd9'): return img,'image/jpeg'
    if img.startswith(b'\x89PNG\r\n\x1a\n') and img.endswith(b'IEND\xaeB`\x82'): return img,'image/png'
    raise ValueError('invalid image format')

_V30_JS=r"""
(()=>{
const $=id=>document.getElementById(id);let current=null;
const say=s=>{$('imstatus').textContent=s;};
$('imgo').onclick=async()=>{
 const prompt=$('imprompt').value.trim();if(!prompt||Array.from(prompt).length>500)return say('1–500 karakterlik bir görsel tarifi yaz.');
 if(!$('imconsent').checked)return say('Önce dış servis işleme onayını işaretle.');
 $('imgo').disabled=true; $('imprompt').disabled=true; $('imdownload').hidden=true;$('impreview').hidden=true;
 if(current){URL.revokeObjectURL(current);current=null;}$('impreview').removeAttribute('src');$('imdownload').removeAttribute('href');
 say('Yapay zekâ görseli oluşturuluyor…');
 try{
  const r=await fetch(location.pathname,{method:'POST',headers:{'Content-Type':'application/json','X-Zavix-Studio':'1','X-Zavix-CSRF':$('imcsrf').value},body:JSON.stringify({prompt,consent:true}),cache:'no-store',signal:AbortSignal.timeout(100000)});
  if(!r.ok){let e;try{e=await r.json();}catch{}throw Error(e?.error||'Görsel oluşturulamadı ('+r.status+').');}
  const b=await r.blob();if(!['image/jpeg','image/png'].includes(b.type)||!b.size||b.size>8*1024*1024)throw Error('Geçersiz görsel yanıtı.');
  current=URL.createObjectURL(b);$('impreview').src=current;$('impreview').hidden=false;$('imdownload').href=current;$('imdownload').download='zavix-ai.'+(b.type==='image/png'?'png':'jpg');$('imdownload').hidden=false;say('Görsel hazır. İndir ve fotoğraftan video aracına ekle.');
 }catch(e){say(e.name==='TimeoutError'?'İstek zaman aşımına uğradı. Deneme hakkı harcanmış olabilir.':e.message||'Görsel oluşturulamadı.');}
 finally{$('imgo').disabled=false;$('imprompt').disabled=false;}
};window.addEventListener('pagehide',()=>{if(current)URL.revokeObjectURL(current);});
})();
"""

def _v301_diagnostics():
    account=os.getenv('CLOUDFLARE_ACCOUNT_ID','').strip()
    token=os.getenv('CLOUDFLARE_API_TOKEN','').strip()
    checks=[('Account ID biçimi',bool(re.fullmatch(r'[a-fA-F0-9]{32}',account))),('API Token biçimi',bool(token and len(token)<=256 and re.fullmatch(r'[A-Za-z0-9_.-]+',token))),('Aktivasyon',os.getenv('ZAVIX_IMAGE_TEST_ENABLED','1')=='1'),('Redis yapılandırması',bool(_acct_persistent()))]
    try:
        ping=checks[-1][1] and _acct_redis('PING')=='PONG'
    except Exception:
        ping=False
    checks.append(('Redis PING',bool(ping)))
    return '<section class="panel"><h2>V30.1 Bağlantı teşhisi</h2>'+'<p>Cloudflare gerçek API yetkisi yalnızca üretim denemesinde doğrulanır.</p></section>'

@app.route(_V30_IMAGE,methods=['GET','POST'])
def studio_image_test_v30():
    denied=authorize()
    if denied is not None:return denied
    credentials=_v30_credentials()
    if request.method=='GET':
        csrf=_beta_csrf(); ready=bool(credentials) and _acct_persistent() and os.getenv('ZAVIX_IMAGE_TEST_ENABLED','1')=='1'
        status='API bilgileri tanımlı; gerçek bağlantı henüz doğrulanmadı.' if ready else 'Görsel üretimi kapalı. Render ortam değişkenleri ve Redis bağlantısı gerekli.'
        panel='<main><a href="/admin/studio">← Studio Alfa</a> · <a href="/admin">Yönetim</a><div class="tag">V30.1 · YÖNETİCİ TESTİ</div><h1>AI görsel oluştur</h1><p class="muted">FLUX.1 Schnell · Cloudflare Workers AI</p><section class="panel"><p>'+_acct_escape(status)+'</p><p>En fazla günde 5 deneme, dakikada 1. Başarısız deneme de limitten düşebilir. Video kotaları ve ödeme sistemi değişmez.</p><input id="imcsrf" type="hidden" value="'+csrf+'"><label for="imprompt">Görsel tarifi (en fazla 500 karakter)</label><textarea id="imprompt" maxlength="500" rows="5" placeholder="A cinematic mountain landscape at sunrise, realistic photography"></textarea><label><input id="imconsent" type="checkbox" style="width:auto"> Tarifimin Cloudflare tarafından işlenmesini kabul ediyorum. Kişisel veya gizli bilgi kullanmayacağım; yasa dışı ya da hak ihlali oluşturan içerik istemeyeceğim.</label><button id="imgo"'+('' if ready else ' disabled')+'>AI görsel oluştur</button><p id="imstatus" role="status" aria-live="polite"></p><img id="impreview" alt="Üretilen yapay zekâ görseli" hidden style="width:100%;max-height:560px;object-fit:contain;border-radius:12px"><p><a id="imdownload" class="download" hidden download>Görseli indir</a></p><p><a href="/admin/studio">İndirdiğin görseli video aracında kullan →</a></p></section><p class="muted">Yalnızca yönetici pilotu. Ücretli plana geçme; Cloudflare ücretsiz kullanım kotası hesaptaki diğer AI işlemleriyle ortaktır.</p></main>'
        return _beta_page(panel.replace('</main>',_v301_diagnostics()+'</main>',1),script=_V30_JS,csrf=csrf)
    if not credentials or not _acct_persistent() or os.getenv('ZAVIX_IMAGE_TEST_ENABLED','1')!='1':return voice_error('Görsel üretimi henüz yapılandırılmadı.',503)
    if request.headers.get('X-Zavix-Studio')!='1' or not _beta_csrf_ok(request.headers.get('X-Zavix-CSRF','')):return voice_error('Güvenlik doğrulaması başarısız. Sayfayı yenile.',403)
    if not request.is_json or not request.content_length or request.content_length>4096:return voice_error('Geçersiz istek.',400)
    data=request.get_json(silent=True)
    if not isinstance(data,dict) or data.get('consent') is not True or not isinstance(data.get('prompt'),str):return voice_error('Tarif ve açık onay gerekli.',400)
    prompt=data['prompt'].strip()
    if not 1<=len(prompt)<=500:return voice_error('Tarif 1–500 karakter olmalı.',400)
    try:
        day=str(int(time.time())//86400)
        if int(_acct_redis('EVAL',_V30_LIMIT_LUA,2,'zavix:studio:image30:day:'+day,'zavix:studio:image30:cooldown'))!=1:return voice_error('Günlük 5 deneme veya dakika sınırına ulaşıldı.',429)
    except Exception:
        return voice_error('Kota doğrulanamadı. Görsel isteği gönderilmedi.',503)
    return _v31_provider(credentials,prompt)

def _v31_provider(credentials,prompt,steps=4):
    account,token=credentials
    url='https://api.cloudflare.com/client/v4/accounts/'+account+'/ai/run/@cf/black-forest-labs/flux-1-schnell'
    req=Request(url,data=json.dumps({'prompt':prompt,'steps':steps},ensure_ascii=False).encode('utf-8'),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json','Accept':'application/json'},method='POST')
    try:
        with _iyz_opener(_IyzNoRedirect()).open(req,timeout=65) as res:
            raw=res.read(12*1024*1024+1)
        img,mime=_v30_decode(raw)
    except _IyzHTTPError as exc:
        code=exc.code;exc.close()
        if code in (401,403):return voice_error('Cloudflare API izni veya hesap bilgileri hatalı.',502)
        if code==429:return voice_error('Cloudflare ücretsiz kota veya hız sınırına ulaşıldı.',429)
        return voice_error('Cloudflare görsel isteğini kabul etmedi ('+str(code)+').',502)
    except Exception:
        app.logger.warning('V30 image provider request failed');return voice_error('Görsel üretim servisi yanıt vermedi veya geçersiz görsel döndürdü.',502)
    r=Response(img,mimetype=mime);r.headers['Cache-Control']='no-store, private';r.headers['X-Content-Type-Options']='nosniff';return r

_v30_old_admin=app.view_functions['admin']
def _v30_admin_link():
    r=make_response(_v30_old_admin())
    if r.status_code==200 and r.mimetype=='text/html':
        r.set_data(r.get_data(as_text=True).replace('</main>','<p><a href="'+_V30_IMAGE+'">V30 · AI görsel üretimi (yönetici testi) →</a></p></main>',1))
    return r
app.view_functions['admin']=_v30_admin_link


# V31: opt-in public pilot, shared global cap with administrator image test.
_V31_STYLES={'natural':'','realistic':'realistic photography','cinematic':'cinematic lighting','anime':'anime illustration','3d':'3D render','portrait':'editorial portrait photography','product':'studio product photography','fantasy':'fantasy concept art','bw':'black and white photography','digital':'digital art','watercolor':'watercolor painting','editorial':'editorial photography'}
_V31_LUA='''if redis.call('GET',KEYS[1])~=ARGV[1] then return -1 end
local u=tonumber(redis.call('GET',KEYS[2]) or '0'); local g=tonumber(redis.call('GET',KEYS[3]) or '0'); if u>=2 or g>=5 then return 0 end
if not redis.call('SET',KEYS[4],'1','NX','EX',60) then return 0 end
redis.call('INCR',KEYS[2]); redis.call('EXPIRE',KEYS[2],172800); redis.call('INCR',KEYS[3]); redis.call('EXPIRE',KEYS[3],172800); return 1'''
_V31_UI='''<section class="panel"><h2>AI görsel oluştur · V35</h2><p id="imquota">Görsel kotası kontrol ediliyor…</p><p id="imhistory"></p><p id="imcost"></p><details><summary>Son üretim işlemleri</summary><p id="imrecent"></p></details><p>Türkçe veya İngilizce tarif yaz. Hesap başına günde 2 deneme; yönetici dahil toplam 5 deneme (UTC). Başarısız istekler de sayılabilir. Video kotası ayrı kalır.</p><input id="imcsrf" type="hidden" value="CSRF_VALUE"><label for="imtemplate">Hazır tarif</label><select id="imtemplate"><option value="">Seçiniz</option><option value="car">Araç</option><option value="land">Manzara</option><option value="person">Portre</option><option value="product">Ürün</option></select><label for="imprompt">Görsel tarifi</label><textarea id="imprompt" maxlength="500" rows="4"></textarea><label for="imnegative">İstenmeyen detaylar (isteğe bağlı)</label><textarea id="imnegative" maxlength="150" rows="2"></textarea><p class="muted">Bu detaylar tarife eklenir; modelin bunları tamamen dışlaması garanti değildir.</p><button type="button" class="secondary" id="imrepeat">Son tarifi geri getir</button><p id="imreset"></p><label for="imsize">Çıktı boyutu (tarayıcıda kırpma)</label><select id="imsize"><option value="original">Orijinal</option><option value="square">Kare · 1024 × 1024</option><option value="portrait">Dikey · 720 × 1280</option><option value="landscape">Yatay · 1280 × 720</option></select><label for="imquality">Üretim kalitesi</label><select id="imquality"><option value="standard">Standart (4 adım)</option><option value="fast">Hızlı (2 adım)</option></select><label for="imstyle">Stil</label><select id="imstyle"><option value="natural">Serbest</option><option value="realistic">Gerçekçi</option><option value="cinematic">Sinematik</option><option value="anime">Anime</option><option value="3d">3D</option><option value="portrait">Portre</option><option value="product">Ürün fotoğrafı</option><option value="fantasy">Fantastik</option><option value="bw">Siyah beyaz</option><option value="digital">Dijital sanat</option><option value="watercolor">Suluboya</option><option value="editorial">Editoryal fotoğraf</option></select><label><input id="imconsent" type="checkbox" style="width:auto"> Tarifimin Cloudflare tarafından işlenmesini kabul ediyorum. Gizli bilgi veya hak ihlali oluşturan içerik göndermeyeceğim.</label><button id="imgo">AI görsel oluştur</button><p id="imstatus" role="status"></p><img id="impreview" hidden alt="AI görsel" style="width:100%;max-height:420px;object-fit:contain"><p><a id="imdownload" class="download" hidden download>Görseli indir</a></p><button id="imuse" hidden>Görseli video aracına ekle</button><p>Boyut seçimi üretilen görseli merkezden kırpar ve ölçekler; modelin gerçek üretim çözünürlüğünü değiştirmez. Video kadrajı ayrıdır.</p></section>'''
_V31_JS=_V30_JS.replace('fetch(location.pathname,','fetch("/studio-beta/image",').replace('JSON.stringify({prompt,consent:true})','JSON.stringify({prompt,consent:true,style:$("imstyle").value,quality:$("imquality").value,negative:$("imnegative").value.trim()})').replace('let current=null;','let current=null, imageBlob=null;').replace("$('imdownload').hidden=true;","$('imdownload').hidden=true;$('imuse').hidden=true;imageBlob=null;").replace('current=URL.createObjectURL(b);','imageBlob=b;$("imuse").hidden=false;current=URL.createObjectURL(b);').replace("say('Görsel hazır. İndir ve fotoğraftan video aracına ekle.');","say('Görsel hazır. Video aracına ekleyebilirsin.');").replace("};window.addEventListener('pagehide'", "};$('imuse').onclick=()=>{if(!imageBlob)return;try{const input=$('photos');if(input.disabled)return say('Video işleminin bitmesini bekle.');const dt=new DataTransfer();const files=Array.from(input.files);if(files.length>=5)return say('En fazla 5 fotoğraf eklenebilir.');for(const f of files)dt.items.add(f);dt.items.add(new File([imageBlob],imageBlob.type==='image/png'?'zavix-ai.png':'zavix-ai.jpg',{type:imageBlob.type}));input.files=dt.files;input.dispatchEvent(new Event('change',{bubbles:true}));say('Görsel video aracına eklendi.');input.scrollIntoView({block:'center'});}catch(e){say('Bu tarayıcı doğrudan aktarımı desteklemiyor. Görseli indirip seç.');}};window.addEventListener('pagehide'")


_V31_JS=_V31_JS.replace("const prompt=$('imprompt').value.trim();", "const size=$('imsize').value;const prompt=$('imprompt').value.trim();").replace('const b=await r.blob();','let b=await r.blob();').replace('imageBlob=b;', """if(size!=='original'){const dims={square:[1024,1024],portrait:[720,1280],landscape:[1280,720]}[size];const bitmap=await createImageBitmap(b);try{const c=document.createElement('canvas');[c.width,c.height]=dims;const scale=Math.max(c.width/bitmap.width,c.height/bitmap.height);const w=bitmap.width*scale,h=bitmap.height*scale;c.getContext('2d').drawImage(bitmap,(c.width-w)/2,(c.height-h)/2,w,h);b=await new Promise((resolve,reject)=>c.toBlob(x=>x?resolve(x):reject(Error('Boyutlandırma başarısız.')),'image/jpeg',0.92));}finally{bitmap.close();}}imageBlob=b;""")

def _v31_enabled():
    return _beta_enabled() and os.getenv('ZAVIX_BETA_IMAGE_ENABLED','0')=='1' and os.getenv('ZAVIX_IMAGE_TEST_ENABLED','1')=='1' and bool(_v30_credentials()) and _acct_persistent()

@app.post(_BETA+'/image')
def studio_beta_image_v31():
    if not _v31_enabled(): return voice_error('AI görsel pilotu kapalı.',503)
    if request.headers.get('X-Zavix-Studio')!='1' or not _beta_csrf_ok(request.headers.get('X-Zavix-CSRF','')): return voice_error('Güvenlik doğrulaması başarısız.',403)
    if not request.is_json or not request.content_length or request.content_length>4096: return voice_error('Geçersiz istek.',400)
    d=request.get_json(silent=True)
    if not isinstance(d,dict) or d.get('consent') is not True or not isinstance(d.get('prompt'),str) or not isinstance(d.get('style'),str) or d['style'] not in _V31_STYLES: return voice_error('Tarif, stil ve onay gerekli.',400)
    prompt=d['prompt'].strip()
    negative=d.get('negative','')
    if not isinstance(negative,str) or len(negative)>150: return voice_error('İstenmeyen detaylar en fazla 150 karakter olmalı.',400)
    if d.get('quality','standard') not in ('standard','fast'): return voice_error('Geçersiz kalite.',400)
    if not 1<=len(prompt)<=500: return voice_error('Tarif 1–500 karakter olmalı.',400)
    try:
        current=_beta_current()
        if not current: return voice_error('Önce giriş yap.',403)
        name,raw,_=current; day=str(int(time.time())//86400)
        code=int(_acct_redis('EVAL',_V31_LUA,4,_beta_userkey(name),_BPRE+'image31:'+name+':'+day,'zavix:studio:image30:day:'+day,'zavix:studio:image30:cooldown',raw))
        if code==-1:return voice_error('Oturum değişti.',403)
        if code!=1:return voice_error('Görsel kotası veya dakika sınırı doldu.',429)
    except Exception: return voice_error('Kota doğrulanamadı.',503)
    style=_V31_STYLES[d['style']]
    steps=2 if d.get('quality')=='fast' else 4
    result=_v31_provider(_v30_credentials(),prompt+(', '+style if style else '')+('. Avoid: '+negative.strip() if negative.strip() else ''),steps)
    try:
        key=_BPRE+'image33:history:'+name
        _acct_redis('LPUSH',key,json.dumps({'time':int(time.time()),'ok':result.status_code==200,'steps':steps}))
        _acct_redis('LTRIM',key,0,19)
        _acct_redis('EXPIRE',key,604800)
    except Exception: app.logger.warning('Image history unavailable')
    return result

# V31.1: render a visible pilot status even when configuration is incomplete.
_v31_old_header=_b28_header
def _b28_header(name,csrf,tool):
    html=_v31_old_header(name,csrf,tool).replace('V29 BETA','V35 BETA',1)
    return html.replace('</nav>','<a href="/studio-beta/create#ai-image">AI görsel oluştur</a></nav>',1)

_v31_old_workspace=_b28_workspace
def _b28_workspace(tool):
    r=make_response(_v31_old_workspace(tool))
    if tool!='create' or r.status_code!=200 or r.mimetype!='text/html': return r
    html=r.get_data(as_text=True)
    match=re.search(r'name="csrf" value="([A-Za-z0-9_-]{43})"',html)
    if not match: return r
    if _v31_enabled() and 'id="photos"' in html and '</script>' in html:
        panel=_V31_UI.replace('CSRF_VALUE',match.group(1))
        html=html.replace('</script>','\n'+_V31_JS+'\n'+_V32_JS+'\n</script>',1)
    else:
        checks=[('BETA',_beta_enabled()),('BETA görsel aktivasyonu',os.getenv('ZAVIX_BETA_IMAGE_ENABLED','0')=='1'),('Yönetici görsel aktivasyonu',os.getenv('ZAVIX_IMAGE_TEST_ENABLED','1')=='1'),('Cloudflare yapılandırması',bool(_v30_credentials())),('Redis yapılandırması',_acct_persistent())]
        panel='<section class="panel"><h2>AI görsel oluştur</h2><p>Görsel üretimi şu an kapalı.</p>'+'</section>'
    html=html.replace('</nav>','</nav><div id="ai-image">'+panel+'</div>',1)
    r.set_data(html); return r


# V32: read-only quota and attempt history; no change to billing or limits.
@app.get(_BETA+'/image-status')
def studio_beta_image_status_v32():
    try:
        current=_beta_current()
        if not current: return voice_error('Önce giriş yap.',403)
        name,_,_=current
        day=int(time.time())//86400
        counts=[int(_acct_redis('GET',_BPRE+'image31:'+name+':'+str(day)) or 0)]
        g=int(_acct_redis('GET','zavix:studio:image30:day:'+str(day)) or 0)
        try: recent=[json.loads(x) for x in (_acct_redis('LRANGE',_BPRE+'image33:history:'+name,0,19) or [])]
        except Exception: recent=[]
        r=make_response(json.dumps({'recent':recent,'remaining':max(0,2-counts[0]),'global_remaining':max(0,5-g),'today':counts[0]},ensure_ascii=False))
        r.mimetype='application/json';r.headers['Cache-Control']='no-store, private';return r
    except Exception: return voice_error('Görsel kotası okunamadı.',503)

_V32_JS=r"""
(()=>{
 const q=document.getElementById('imquota'),h=document.getElementById('imhistory'),b=document.getElementById('imgo');
 if(!q||!h||!b)return;
 const by=id=>document.getElementById(id), fields=['imprompt','imnegative','imstyle','imquality','imsize'];let last=null, busy=false;
 const templates={car:'Gece şehirde siyah spor otomobil, gerçekçi yansımalar, sinematik ışık',land:'Dağlar, çam ormanı, gün doğumu, doğal ışık',person:'Doğal ışıkta gerçekçi portre, sade arka plan',product:'Stüdyo ortamında ürün fotoğrafı, temiz arka plan, yumuşak ışık'};
 by('imtemplate').onchange=e=>{if(templates[e.target.value])by('imprompt').value=templates[e.target.value];};
 by('imrepeat').disabled=true;by('imrepeat').onclick=()=>{if(last)fields.forEach((id,i)=>by(id).value=last[i]);};
 b.disabled=true;
 async function refresh(){try{const r=await fetch('/studio-beta/image-status',{cache:'no-store'});if(!r.ok)throw Error();const d=await r.json();b.disabled=busy||d.remaining<=0||d.global_remaining<=0;by('imreset').textContent='Kota yenilenmesi: Türkiye saatiyle 03.00 (UTC 00.00).';q.textContent='Kalan kişisel görsel hakkı: '+d.remaining+'/2 · Ortak: '+d.global_remaining+'/5';h.textContent='Bugünkü deneme sayın: '+d.today+' (UTC).';const cost=document.getElementById('imcost');if(cost){const rows=d.recent||[];const steps=rows.reduce((a,x)=>a+(Number(x.steps)||0),0);cost.textContent='Kayıtlı son '+rows.length+' işlem: '+steps+' istenen üretim adımı. Bu kullanım göstergesidir; gerçek fatura tutarı değildir.';}const recent=document.getElementById('imrecent');if(recent)recent.textContent=(d.recent||[]).map(x=>new Date(x.time*1000).toLocaleString('tr-TR')+' · '+(x.ok?'Başarılı':'Başarısız')+' · '+x.steps+' adım').join(' | ')||'Henüz kayıt yok.';}catch(e){b.disabled=true;q.textContent='Kota bilgisi alınamadı. Sayfayı yenile.';}}
 const original=b.onclick;b.onclick=async function(e){if(busy||b.disabled)return;busy=true;if(by('imprompt').value.trim()&&by('imconsent').checked){last=fields.map(id=>by(id).value);by('imrepeat').disabled=false;}try{await original.call(this,e);}finally{busy=false;b.disabled=true;await refresh();}};refresh();
})();
"""

# V36: isolated administrator-only Replicate pilot.
import urllib.request as _v36_http
import urllib.error as _v36_err
from urllib.parse import urlsplit as _v36_url
_V36_PATH='/admin/studio-ai-video'
def _v36_call(path, payload=None):
    token=os.getenv('REPLICATE_API_TOKEN','').strip()
    req=_v36_http.Request('https://api.replicate.com/v1/'+path, data=None if payload is None else json.dumps(payload).encode(), headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
    with _v36_http.build_opener(_V36NoRedirect()).open(req,timeout=20) as response:
        return json.loads(response.read(1000000))
class _V36NoRedirect(_v36_http.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
_V36_JS=r'''(()=>{const e=id=>document.getElementById(id),s=e('v36status'),b=e('v36go');let id='';async function call(action){const r=await fetch('/admin/studio-ai-video',{method:'POST',headers:{'Content-Type':'application/json','X-Zavix-CSRF':e('v36csrf').value},body:JSON.stringify({action,id,prompt:e('v36prompt').value,consent:e('v36consent').checked})});const d=await r.json();if(!r.ok)throw Error(d.error||d.message||'İşlem başarısız');return d;}e('v36check').onclick=async()=>{try{await call('check');s.textContent='API kimlik doğrulaması başarılı. Üretim kredisi doğrulanmadı.';}catch(x){s.textContent=x.message;}};b.onclick=async()=>{if(!e('v36consent').checked||!e('v36prompt').value.trim())return;b.disabled=true;try{let d=await call('start');id=d.id;s.textContent='Üretim başlatıldı.';for(let i=0;i<120;i++){await new Promise(r=>setTimeout(r,5000));d=await call('status');s.textContent=d.status;if(d.status==='succeeded'){if(d.url){e('v36video').src=d.url;e('v36video').hidden=false;e('v36download').href=d.url;e('v36download').hidden=false;}break;}if(['failed','canceled'].includes(d.status))break;}}catch(x){s.textContent=x.message;}finally{b.disabled=false;}};})();'''
@app.route(_V36_PATH,methods=['GET','POST'])
def studio_ai_video_v36():
    denied=authorize()
    if denied is not None:return denied
    if request.method=='GET':
        csrf=_beta_csrf();r=_beta_page('<main><a href="/admin">Yönetim</a><h1>V36 · AI video yönetici testi</h1><section class="panel"><p>MiniMax video-01 · 6 saniye · günde 1 deneme (UTC). Replicate ücret alabilir. Başarısız denemeler de kotadan düşer.</p><input type="hidden" id="v36csrf" value="'+csrf+'"><button id="v36check">API bağlantısını test et</button><textarea id="v36prompt" maxlength="500" placeholder="Video tarifi"></textarea><label><input type="checkbox" id="v36consent" style="width:auto"> Tarifin Replicate ile paylaşılmasını ve olası üretim ücretini kabul ediyorum.</label><button id="v36go">Video oluştur</button><p id="v36status" role="status"></p><video id="v36video" controls hidden></video><a id="v36download" hidden target="_blank" rel="noopener noreferrer">Videoyu aç / indir</a></section></main>',script=_V36_JS,csrf=csrf)
        r.headers['Content-Security-Policy']=r.headers['Content-Security-Policy'].replace('media-src blob:','media-src blob: https://replicate.delivery https://*.replicate.delivery');return r
    if not _beta_csrf_ok(request.headers.get('X-Zavix-CSRF','')):return voice_error('Güvenlik doğrulaması başarısız.',403)
    if not request.is_json or not request.content_length or request.content_length>4096:return voice_error('Geçersiz istek.',400)
    d=request.get_json(silent=True)
    if not isinstance(d,dict) or not os.getenv('REPLICATE_API_TOKEN','').strip():return voice_error('API anahtarı eksik veya istek geçersiz.',400)
    try:
        action=d.get('action')
        if action=='check':_v36_call('account');return {'ok':True}
        if not _acct_persistent():return voice_error('Redis gerekli.',503)
        if action=='start':
            if os.getenv('ZAVIX_AI_VIDEO_ENABLED','0')!='1':return voice_error('Üretim kapalı; önce API testi yapılmalı.',503)
            p=d.get('prompt');
            if d.get('consent') is not True or not isinstance(p,str) or not 1<=len(p.strip())<=500:return voice_error('Tarif ve onay gerekli.',400)
            if not _acct_redis('SET','zavix:video36:day:'+str(int(time.time())//86400),'1','NX','EX',172800):return voice_error('Günlük deneme hakkı doldu.',429)
            out=_v36_call('models/minimax/video-01/predictions',{'input':{'prompt':p.strip()}});pid=out['id']
            _acct_redis('SET','zavix:video36:job:'+pid,'1','EX',86400);return {'id':pid}
        if action=='status':
            pid=d.get('id','')
            if not isinstance(pid,str) or not re.fullmatch('[a-zA-Z0-9_-]{1,100}',pid) or not _acct_redis('GET','zavix:video36:job:'+pid):return voice_error('İşlem bulunamadı.',404)
            out=_v36_call('predictions/'+pid);url=out.get('output');url=url if isinstance(url,str) and _v36_url(url).scheme=='https' and ((_v36_url(url).hostname or '')=='replicate.delivery' or (_v36_url(url).hostname or '').endswith('.replicate.delivery')) else None
            return {'status':out.get('status','unknown'),'url':url}
        return voice_error('Geçersiz işlem.',400)
    except _v36_err.HTTPError as exc:return voice_error('Replicate HTTP '+str(exc.code)+'; API yetkisi veya kredi durumunu kontrol et.',502)
    except Exception:return voice_error('Bağlantı veya kota hatası. Tekrar üretim başlatmadan kontrol et.',502)
_v36_admin_old=app.view_functions['admin']
def _v36_admin_link():
    r=make_response(_v36_admin_old())
    if r.status_code==200 and r.mimetype=='text/html':r.set_data(r.get_data(as_text=True).replace('</main>','<p><a href="'+_V36_PATH+'">V36 · AI video yönetici testi</a></p></main>',1))
    return r
app.view_functions['admin']=_v36_admin_link

# V38: administrator-only Hugging Face video pilot; no automatic paid requests.
_V38_PATH='/admin/studio-hf-video'
_V38_MODEL='Wan-AI/Wan2.2-TI2V-5B'
_V38_JS=r'''(()=>{const e=id=>document.getElementById(id),s=e('v38status'),b=e('v38go');let url;async function call(action){const r=await fetch('/admin/studio-hf-video',{method:'POST',headers:{'Content-Type':'application/json','X-Zavix-CSRF':e('v38csrf').value},body:JSON.stringify({action,prompt:e('v38prompt').value,consent:e('v38consent').checked})});if(!r.ok){let d=await r.json();throw Error(d.error||d.message||'İstek başarısız');}return r;}e('v38check').onclick=async()=>{try{const r=await call('check'),d=await r.json();s.textContent=d.message;}catch(x){s.textContent=x.message;}};b.onclick=async()=>{if(!e('v38consent').checked||!e('v38prompt').value.trim())return;b.disabled=true;s.textContent='Üretim bekleniyor; tekrar göndermeyin.';try{const r=await call('start');if(url)URL.revokeObjectURL(url);url=URL.createObjectURL(await r.blob());e('v38video').src=url;e('v38video').hidden=false;e('v38download').href=url;e('v38download').hidden=false;s.textContent='Video hazır.';}catch(x){s.textContent=x.message;}finally{b.disabled=false;}};})();'''
@app.route(_V38_PATH,methods=['GET','POST'])
def studio_hf_video_v38():
    denied=authorize()
    if denied is not None:return denied
    if request.method=='GET':
        csrf=_beta_csrf()
        return _beta_page('<main><a href="/admin">Yönetim</a><h1>V38 · Hugging Face AI video testi</h1><section class="panel"><p>Wan 2.2 · fal-ai · günde 1 deneme (UTC). Üretim ücretli olabilir; başarısız denemeler de sayılır.</p><input type="hidden" id="v38csrf" value="'+csrf+'"><button id="v38check">API bağlantısını test et</button><textarea id="v38prompt" maxlength="500" placeholder="Video tarifi"></textarea><label><input type="checkbox" id="v38consent" style="width:auto"> Tarifin Hugging Face ve fal-ai ile paylaşılmasını ve olası ücreti kabul ediyorum.</label><button id="v38go">Video oluştur</button><p id="v38status" role="status"></p><video id="v38video" controls hidden></video><a id="v38download" download="zavix-video.mp4" hidden>Videoyu indir</a></section></main>',script=_V38_JS,csrf=csrf)
    if not _beta_csrf_ok(request.headers.get('X-Zavix-CSRF','')):return voice_error('Güvenlik doğrulaması başarısız.',403)
    if not request.is_json or not request.content_length or request.content_length>4096:return voice_error('Geçersiz istek.',400)
    d=request.get_json(silent=True);token=os.getenv('HF_TOKEN','').strip()
    if not isinstance(d,dict) or not token:return voice_error('HF_TOKEN eksik veya istek geçersiz.',400)
    try:
        if d.get('action')=='check':
            req=_v36_http.Request('https://huggingface.co/api/whoami-v2',headers={'Authorization':'Bearer '+token})
            with _v36_http.build_opener(_V36NoRedirect()).open(req,timeout=15) as r: json.loads(r.read(1000000))
            enabled=os.getenv('ZAVIX_HF_VIDEO_ENABLED','0')=='1'
            return {'ok':True,'enabled':enabled,'message':'HF kimlik doğrulaması başarılı. '+('Üretim anahtarı açık.' if enabled else 'Üretim anahtarı kapalı: Render Environment bölümünde ZAVIX_HF_VIDEO_ENABLED=1 gerekli.')+' Sağlayıcı üretim yetkisi ve ücret doğrulanmadı.'}
        if d.get('action')!='start':return voice_error('Geçersiz işlem.',400)
        if os.getenv('ZAVIX_HF_VIDEO_ENABLED','0')!='1':return voice_error('Üretim kapalı: Render Environment bölümünde ZAVIX_HF_VIDEO_ENABLED=1 gerekli. Önce harcama limitini kontrol et.',503)
        p=d.get('prompt')
        if d.get('consent') is not True or not isinstance(p,str) or not 1<=len(p.strip())<=500:return voice_error('Tarif ve onay gerekli.',400)
        if not _acct_persistent():return voice_error('Redis gerekli.',503)
        try:from huggingface_hub import InferenceClient
        except ImportError:return voice_error('huggingface_hub paketi eksik.',503)
        if not _acct_redis('SET','zavix:video37:day:'+str(int(time.time())//86400),'1','NX','EX',172800):return voice_error('Günlük deneme hakkı doldu.',429)
        video=InferenceClient(provider='fal-ai',api_key=token,timeout=180).text_to_video(p.strip(),model=_V38_MODEL)
        if not isinstance(video,bytes) or not video or len(video)>40*1024*1024:return voice_error('Video çıktısı geçersiz veya çok büyük.',502)
        return app.response_class(video,mimetype='video/mp4',headers={'Cache-Control':'no-store'})
    except _v36_err.HTTPError as exc:return voice_error('Hugging Face HTTP '+str(exc.code)+'; yetki veya hesap durumunu kontrol et.',502)
    except Exception as exc:
        code=getattr(getattr(exc,'response',None),'status_code',None)
        if code in (402,403):return voice_error('HF HTTP '+str(code)+': kredi, harcama limiti veya sağlayıcı yetkisi yetersiz olabilir.',502)
        if code==429:return voice_error('HF sağlayıcı kota sınırı (HTTP 429).',429)
        return voice_error('HF üretim/bağlantı hatası'+(' HTTP '+str(code) if isinstance(code,int) else '')+'. Yeniden üretim başlatmadan kontrol et.',502)
_v38_admin_old=app.view_functions['admin']
def _v38_admin_link():
    r=make_response(_v38_admin_old())
    if r.status_code==200 and r.mimetype=='text/html':r.set_data(r.get_data(as_text=True).replace('</main>','<p><a href="'+_V38_PATH+'">V38 · Hugging Face AI video testi</a></p></main>',1))
    return r
app.view_functions['admin']=_v38_admin_link

# V40: isolated public tool views; retain shared DOM for existing scripts.
_V40_CSS="""body{background:#0b1426;color:#f1f5f9}a,h1,.b28mark{color:#93c5fd}small,.muted,.tag,.b28note{color:#b7c5d8}.panel,.b28tile{background:#172b46;border-color:#475569;border-radius:10px;box-shadow:none}input,select,textarea{background:#101e32;color:#f1f5f9;border-color:#64748b}button,.download,.b28nav a[aria-current=page]{background:#2563eb;color:white}button.secondary,.b28nav a{background:#243b58;color:#e2e8f0;border-color:#475569}.b28tile b,.b28tile span{color:#dbeafe}.b28note{border-color:#60a5fa}progress,input[type=checkbox]{accent-color:#60a5fa}.v40-off{display:none!important}.v40-menu{margin:16px 0;border:1px solid #475569;border-radius:10px;padding:12px;background:#172b46}.v40-menu a{display:block;padding:10px;border-bottom:1px solid #334155;text-decoration:none}.v40-menu summary{cursor:pointer;font-weight:700}.v40-top{display:flex;justify-content:space-between;align-items:center;gap:12px}.v40-top a{text-decoration:none;font-weight:700} .v40-voice #aiuse{display:none!important}"""
_B28_CSS+=_V40_CSS
_v40_workspace_old=_b28_workspace
_v40_header_old=_b28_header
def _b28_header(name,csrf,tool):
    html=_v40_header_old(name,csrf,tool)
    html=re.sub(r'<nav class="b28nav".*?</nav>', '<nav class="v40-menu"><details><summary>Menü / Menu</summary><a href="/studio-beta">Hesabım</a><a href="/studio-beta/plans">Paketler ve ek kredi</a><a href="/">Anasayfa</a><a href="/studio-beta/create">Fotoğraftan video</a><a href="/studio-beta/story">Metinden video</a><a href="/studio-beta/voice">Seslendirme</a><a href="/studio-beta/captions">Altyazı</a><a href="/studio-beta/edit">Video düzenleme</a><a href="/studio-beta/dub">Çeviri ve dublaj</a><a href="/studio-beta/image">AI görsel oluştur</a></details></nav>',html,count=1,flags=re.S)
    return re.sub(r'V(?:28(?:\.1)?|29|35) BETA','V40 BETA',html)
def _b28_workspace(tool):
    mode=tool
    r=make_response(_v40_workspace_old('create' if tool in ('voice','image') else tool))
    if r.status_code!=200 or r.mimetype!='text/html': return r
    html=r.get_data(as_text=True)
    html=re.sub(r'<div class="b28tiles">.*?</div>','',html,count=1,flags=re.S)
    if mode in ('create','voice','image'):
        # Preserve all IDs and listeners, hiding unrelated panels at the markup level.
        def hide_panel(m):
            part=m.group(0)
            is_voice='id="aitext"' in part or 'id="speech"' in part
            is_image='id="imgo"' in part or '<h2>AI görsel oluştur' in part
            is_photo='id="photos"' in part
            if (is_voice and mode!='voice') or (is_image and mode!='image') or (is_photo and mode!='create'):
                return part.replace('class="panel"','class="panel v40-off"',1)
            return part
        html=re.sub(r'<section class="panel">.*?</section>',hide_panel,html,flags=re.S)
        if mode!='create':
            title='Seslendirme' if mode=='voice' else 'AI görsel oluştur'
            html=re.sub(r'<h1>.*?</h1><p class="muted">.*?</p>','<h1>'+title+'</h1>',html,count=1,flags=re.S)
            html=html.replace('<body>','<body class="v40-'+mode+'">',1)
        else:
            html=html.replace(_B28_INTRO['create'],'Fotoğraflarından müzikli videolar hazırla.')
    r.set_data(html);return r
@app.get(_BETA+'/voice')
def studio_beta_voice_v40(): return _b28_workspace('voice')
@app.get(_BETA+'/image')
def studio_beta_image_v40(): return _b28_workspace('image')


# V40.1: presentation-only public shell. Legacy routes, cookies, Redis and API keys unchanged.
_DK_CSS="""
body{background:#0b1426;color:#e8eef7}main{max-width:760px;padding:14px 16px 90px}h1{font-size:25px;color:#f1f5f9;margin:24px 0 16px}h2{font-size:18px;color:#e8eef7} .panel{background:#121f33;border:1px solid #293b54;border-radius:12px;padding:16px;box-shadow:none}input,select,textarea{background:#17263c;border:1px solid #35465e;border-radius:8px}button,.download{border-radius:8px} .dkhead{display:flex;align-items:center;gap:14px;border-bottom:1px solid #293b54;padding:6px 0 14px}.dklogo{font-size:23px;font-weight:800;letter-spacing:-.5px;text-decoration:none;color:#f1f5f9}.dklogo b{color:#60a5fa}.dkmenu>summary{list-style:none;cursor:pointer;font-size:25px;line-height:40px;width:40px;text-align:center}.dkmenu>summary::-webkit-details-marker{display:none}.dkdrawer{position:fixed;top:0;bottom:0;left:0;width:min(310px,85vw);overflow:auto;background:#101d30;z-index:100;padding:20px;box-shadow:0 0 0 100vmax #0008;box-sizing:border-box}.dkmenu[open]>summary{position:fixed;top:12px;left:min(260px,70vw);z-index:101;background:#20334d;border-radius:8px}.dkmenu[open]>summary span{display:none}.dkmenu[open]>summary:after{content:'×'}.dkdrawer a{display:block;padding:11px 8px;color:#e8eef7;text-decoration:none;border-bottom:1px solid #26364d;font-size:14px}.dkdrawer h3{font-size:11px;text-transform:uppercase;color:#9aacc3;margin:22px 0 5px}.dkbottom{position:fixed;bottom:0;left:0;right:0;background:#101d30;border-top:1px solid #293b54;display:flex;justify-content:space-around;padding:10px 4px max(10px,env(safe-area-inset-bottom));z-index:20}.dkbottom a{font-size:11px;text-decoration:none;color:#b9c8dc;text-align:center}.dkbottom b{display:block;font-size:20px;color:#93c5fd}.dkinfo{font-size:12px;color:#aabbd0;margin:12px 0}.dkinfo summary{cursor:pointer}.dkhidden{display:none!important}.v40-voice #ai-image,.v40-create #ai-image,.v40-story #ai-image{display:none!important}.v40-image #ai-image{display:block}.dkhead .dkaccount{margin-left:auto;text-decoration:none;font-size:22px}
"""
_B28_CSS+=_DK_CSS
_DK_LINKS=[('Hesap',[('/studio-beta/account','♙','Hesabım'),('/studio-beta/plans','◇','Paketler ve ek kredi')]),('İndirme araçları',[('/','⌂','Anasayfa'),('/?view=video','↓','Video indir'),('/?view=mp3','♫','MP3 indir'),('/?view=history','◷','Geçmiş')]),('DKVideo Studio',[('/studio-beta/create','▧','Fotoğraftan video'),('/studio-beta/story','▤','Metinden video'),('/studio-beta/voice','♩','Seslendirme'),('/studio-beta/captions','▣','Altyazı'),('/studio-beta/edit','✂','Video düzenleme'),('/studio-beta/dub','◎','Çeviri ve dublaj'),('/studio-beta/image','✧','AI görsel oluştur')]),('Bilgi',[('/privacy','○','Gizlilik'),('/terms','○','Kullanım koşulları')])]
def _dk_shell():
    links=''.join('<h3>'+group+'</h3>'+''.join('<a href="'+url+'">'+icon+'　'+label+'</a>' for url,icon,label in rows) for group,rows in _DK_LINKS)
    return '<header class="dkhead"><details class="dkmenu"><summary aria-label="Menü"><span>☰</span></summary><div class="dkdrawer"><strong>DKVideo</strong>'+links+'<p class="dkinfo">V40.3 BETA</p></div></details><a class="dklogo" href="/"><b>DK</b>Video</a><a class="dkaccount" href="/studio-beta/account" aria-label="Hesabım">♙</a></header>'
def _dk_bottom():
    return '<nav class="dkbottom" aria-label="Alt navigasyon">'+''.join('<a href="'+u+'"><b>'+i+'</b>'+t+'</a>' for u,i,t in [('/','⌂','Anasayfa'),('/?view=history','◷','Geçmiş'),('/studio-beta/create','✧','Studio'),('/studio-beta/account','♙','Hesabım')])+'</nav>'
_dk_old_workspace=_b28_workspace
def _b28_workspace(tool):
    r=make_response(_dk_old_workspace(tool))
    if r.status_code!=200 or r.mimetype!='text/html':return r
    h=r.get_data(as_text=True)
    h=re.sub(r'<div class="b28brand">.*?</div><div class="tag">.*?</div><nav class="v40-menu">.*?</nav>',_dk_shell(),h,count=1,flags=re.S)
    h=re.sub(r'<form action="/studio-beta" method="post">.*?</form>',lambda m:m.group(0).replace('<form ','<form class="dkhidden" ',1),h,count=1,flags=re.S)
    if tool in ('voice','image'):
        h=re.sub(r'<section class="panel">(?=<div class="b28quota")','<section class="panel dkhidden">',h,count=1)
    h=re.sub(r'<p class="b28note">(.*?)</p>',r'<details class="dkinfo"><summary>Kullanım bilgileri</summary><p>\1</p></details>',h,flags=re.S)
    h=re.sub(r'<p><a href="/">Video indirici</a> · <a href="/studio-beta/plans">Paketler</a></p>','',h)
    if tool=='voice':
        h=re.sub(r'<h2>AI seslendirme[^<]*</h2>','<h2>Metin ve ses</h2>',h,count=1)
        h=re.sub(r'<p class="muted">(Ses modeli:.*?)</p>',r'<details class="dkinfo"><summary>Ses modeli ve lisans</summary><p>\1</p></details>',h,flags=re.S)
    if tool in ('create','story'):
        h=h.replace('<body>','<body class="v40-'+tool+'">',1)
    h=h.replace('</main>',_dk_bottom()+'</main>',1)
    # Replace visible branding only, leaving scripts and security identifiers intact.
    h=re.sub(r'(<script\b[^>]*>.*?</script>)|ZAVIX|V40 BETA',lambda m:m.group(1) if m.group(1) else ('DKVideo' if m.group(0)=='ZAVIX' else 'V40.2 BETA'),h,flags=re.S)
    r.set_data(h);return r
@app.get(_BETA+'/account')
def dk_account_view():
    if not _beta_enabled() or not _acct_persistent():return _acct_redirect(_BETA,303)
    try:
        current=_beta_current()
        if not current:return _acct_redirect(_BETA,303)
        name,raw,data=current; csrf=_beta_csrf(); esc=_acct_escape
        profile=data.get('google_profile') or {}; google=bool(data.get('google_subject'))
        display=profile.get('name') or data.get('display_name') or ('Google hesabı' if google else name)
        initials=''.join(x[0] for x in display.split()[:2]).upper()[:2] or 'DK'
        email=profile.get('email','') or data.get('email',''); photo=profile.get('picture','')
        avatar='<span class="dkavatar">'+esc(initials)+'</span>'
        if photo: avatar='<img class="dkavatar" src="'+esc(photo)+'" alt="Profil fotoğrafı" referrerpolicy="no-referrer">'
        detail='<p class="muted">'+esc(email)+'</p>' if email else ''
        if data.get('email_verified') and not google: detail+='<p class="dkverified">E-posta doğrulandı</p>'
        if google: detail+='<p class="dkverified">Google hesabıyla giriş'+(' · E-posta doğrulandı' if email else '')+'</p>'
        if data.get('email_verified') and data.get('email') and not google: detail+='<p><a class="download" href="/studio-beta/google-link?link=1">Google hesabını bağla</a></p>'
        if google and not email: detail+='<p><a href="/auth/google/start">Profil bilgilerini yenile</a></p>'
        remaining='Kontrol edilemedi'
        try:
            code,done,pending=map(int,_acct_redis('EVAL',_BQUOTA,2,_BPRE+'quota:'+name+':'+_studio_week().isoformat(),_beta_userkey(name),'status','',int(time.time()),raw))
            if code==1: remaining=str(max(0,5-done))+' / 5'
        except Exception: app.logger.warning('DK account quota unavailable')
        panel='<main>'+_dk_shell()+'<h1>Hesabım</h1><section class="panel dkprofile"><div class="dkprofilehead">'+avatar+'<div><h2>'+esc(display)+'</h2>'+detail+'</div></div><div class="dkprofilerow"><span>Mevcut paket</span><strong>FREE</strong></div><div class="dkprofilerow"><span>Haftalık video hakkı</span><strong>'+esc(remaining)+'</strong></div><a class="download" href="/studio-beta/plans">Paketler ve ek kredi</a><form action="/studio-beta" method="post"><input type="hidden" name="csrf" value="'+csrf+'"><button class="secondary" name="action" value="logout">Çıkış yap</button></form></section>'+_dk_bottom()+'</main>'
        r=_beta_page(panel,csrf=csrf)
        r.headers['Content-Security-Policy']=r.headers['Content-Security-Policy'].replace("img-src blob: data: 'self';", "img-src blob: data: 'self' https://*.googleusercontent.com;").replace('img-src blob: data:;', 'img-src blob: data: https://*.googleusercontent.com;').replace('img-src blob:;', 'img-src blob: https://*.googleusercontent.com;')
        return r
    except Exception:
        app.logger.warning('DK account view unavailable');return _beta_account_page('Hesap bilgileri şu an kullanılamıyor.',503)

# V40.2: compact public workspace and independent legacy account screens.
_DK42_CSS = """.panel:has(.b28quota){padding:8px 12px}.b28quota p{font-size:12px;margin:4px 0}.b28quota .muted{display:none}.panel input[type=file]{padding:10px;width:100%;box-sizing:border-box}.panel input[type=file]::file-selector-button{background:#2563eb;color:white;border:0;border-radius:7px;padding:8px 12px;margin-right:8px}.dkinfo{font-size:12px}.dkdrawer a{padding:10px 6px}.dk42price{font-size:25px;font-weight:800}.dk42credit{display:flex;justify-content:space-between;padding:14px 0;border-bottom:1px solid #35465e}.dk42auth{max-width:440px;margin:24px auto}.dk42auth button{width:100%;margin-top:12px}.dk42auth label{display:block;margin-top:12px}.dk42auth input:not([type=hidden]){width:100%;box-sizing:border-box}.dk42auth .dklogo{display:block;text-align:center;font-size:32px;margin:24px 0}.dk42auth a{color:#93c5fd}"""
_B28_CSS += _DK42_CSS
_dk42_old_account = _beta_account_page
def _beta_account_page(msg='',status=200,recovery=None):
    if recovery: return _dk42_old_account(msg,status,recovery)
    csrf=_beta_csrf(); mode=request.args.get('mode','login')
    if request.method=='POST': mode={'register':'register','reset':'reset'}.get(request.form.get('action'),'login')
    h='<input type="hidden" name="csrf" value="'+csrf+'">'
    title={'register':'Hesap oluştur','reset':'Şifreni sıfırla'}.get(mode,'Hoş geldiniz')
    fields='<label>Kullanıcı adı</label><input name="username" autocomplete="username" maxlength="24" required>'
    if mode=='reset': fields+='<label>Kurtarma kodu</label><input name="recovery" maxlength="43" required>'
    fields+='<label>'+('Yeni şifre' if mode=='reset' else 'Şifre')+'</label><input type="password" name="password" minlength="12" maxlength="128" required autocomplete="'+('current-password' if mode=='login' else 'new-password')+'">'
    action=mode if mode in ('register','reset') else 'login'
    label={'register':'Hesap oluştur','reset':'Şifreyi yenile','login':'Giriş yap'}[action]
    panel='<main class="dk42auth"><a href="/">← Anasayfa</a><a class="dklogo" href="/"><b>DK</b>Video</a><section class="panel"><h1>'+title+'</h1><p role="status">'+_acct_escape(msg)+'</p><form method="post" action="'+_BETA+'?mode='+action+'">'+h+fields+'<button name="action" value="'+action+'">'+label+'</button></form><p><a href="'+_BETA+'?mode=reset">Şifremi unuttum</a></p><p><a href="'+_BETA+'?mode=register">Hesap oluştur</a> · <a href="'+_BETA+'">Giriş yap</a></p></section><p class="muted">E-posta ve Google ile giriş henüz etkin değil. Kurtarma kodunu saklayın.</p><p><a href="/privacy">Gizlilik</a> · <a href="/terms">Kullanım koşulları</a></p></main>'
    return _beta_page(panel,status,csrf=csrf)
_dk42_workspace = _b28_workspace
def _b28_workspace(tool):
    r=make_response(_dk42_workspace(tool))
    if r.status_code!=200 or r.mimetype!='text/html':return r
    h=r.get_data(as_text=True)
    if tool=='plans':
        a=h.find('<h1>Paketler</h1>'); b=h.find('<nav class="dkbottom"',a)
        if a>=0 and b>a:
            credits=''.join('<div class="dk42credit"><span>'+str(n)+' video hakkı</span><strong>₺'+v+'</strong></div>' for n,v in [(5,'19,90'),(10,'34,90'),(25,'69,90'),(50,'119,90')])
            h=h[:a]+'<h1>Paketler ve krediler</h1><section class="panel"><h2>DKVideo FREE</h2><p class="dk42price">₺0</p><p>✓ Haftalık 5 video hakkı</p><p>✓ HD / Full HD / deneysel 4K</p></section><section class="panel"><h2>DKVideo PRO · Yakında</h2><p class="dk42price">₺149,90 / ay</p><p>✓ Aylık 100 video hakkı</p></section><section class="panel"><h2>Ek krediler · Yakında</h2>'+credits+'<p class="muted">Taslak fiyatlar. Satın alma kapalı.</p></section>'+h[b:]
    r.set_data(h);return r

# V40.2 public organic growth guides
_DK_GUIDE_PLATFORMS={'tiktok': 'TikTok', 'instagram': 'Instagram', 'x': 'X'}
_DK_GUIDE_TOPICS={'followers': ('Takipçi artırma', 'Belirli bir konu seçin. Profil açıklamanızı netleştirin. Düzenli içerik serileri yayınlayın ve yorumlara yanıt verin.'), 'views': ('İzlenme artırma', 'İlk saniyelerde konuyu gösterin. Gereksiz girişleri kesin. İzlenme süresi ve tamamlanma oranını karşılaştırın.'), 'likes': ('Beğeni artırma', 'İzleyiciye yararlı veya eğlenceli içerik sunun. Açık bir soru sorun. Sahte beğeni satın almayın.'), 'discovery': ('Keşfet ve etkileşim', 'İçeriğe uygun açıklama ve etiket kullanın. Benzer konularda içerik üretenlerle doğal etkileşim kurun.'), 'times': ('Paylaşım saatleri', 'Hesabınızın analizlerinden takipçilerin aktif olduğu saatleri bulun. İki hafta farklı saatleri deneyip sonuçları karşılaştırın.')}
_DK_GUIDE_MENU='<h3 class="drawer-group">SOSYAL MEDYA REHBERİ</h3><details class="dk-guide"><summary>TikTok</summary><a class="drawer-row" href="/studio-beta/guide/tiktok/followers">Takipçi artırma</a><a class="drawer-row" href="/studio-beta/guide/tiktok/views">İzlenme artırma</a><a class="drawer-row" href="/studio-beta/guide/tiktok/likes">Beğeni artırma</a><a class="drawer-row" href="/studio-beta/guide/tiktok/discovery">Keşfet ve etkileşim</a><a class="drawer-row" href="/studio-beta/guide/tiktok/times">Paylaşım saatleri</a></details><details class="dk-guide"><summary>Instagram</summary><a class="drawer-row" href="/studio-beta/guide/instagram/followers">Takipçi artırma</a><a class="drawer-row" href="/studio-beta/guide/instagram/views">İzlenme artırma</a><a class="drawer-row" href="/studio-beta/guide/instagram/likes">Beğeni artırma</a><a class="drawer-row" href="/studio-beta/guide/instagram/discovery">Keşfet ve etkileşim</a><a class="drawer-row" href="/studio-beta/guide/instagram/times">Paylaşım saatleri</a></details><details class="dk-guide"><summary>X</summary><a class="drawer-row" href="/studio-beta/guide/x/followers">Takipçi artırma</a><a class="drawer-row" href="/studio-beta/guide/x/views">İzlenme artırma</a><a class="drawer-row" href="/studio-beta/guide/x/likes">Beğeni artırma</a><a class="drawer-row" href="/studio-beta/guide/x/discovery">Keşfet ve etkileşim</a><a class="drawer-row" href="/studio-beta/guide/x/times">Paylaşım saatleri</a></details>'
_dk42_shell_previous = _dk_shell
def _dk_shell():
    return _dk42_shell_previous().replace('<h3>Bilgi</h3>',_DK_GUIDE_MENU+'<h3>Bilgi ve destek</h3>',1)
@app.get(_BETA+'/guide/<platform>/<topic>')
def dk42_guide(platform,topic):
    if platform not in _DK_GUIDE_PLATFORMS or topic not in _DK_GUIDE_TOPICS:
        return _beta_page('<main><h1>Rehber bulunamadı</h1><a href="/">Anasayfa</a></main>',404)
    title,body=_DK_GUIDE_TOPICS[topic]
    extra={'tiktok':'TikTok analizlerinde video performansını inceleyin.','instagram':'Instagram Insights üzerinden Reels ve erişim verilerini inceleyin.','x':'X gönderilerinde gösterim ve yanıt verilerini karşılaştırın.'}[platform]
    return _beta_page('<main>'+_dk_shell()+'<h1>'+_DK_GUIDE_PLATFORMS[platform]+' · '+title+'</h1><section class="panel dksoon"><h2>Çok yakında</h2><p>Bu özellik üzerinde çalışmalarımız devam ediyor. Geliştirme süreci tamamlandığında kullanıma sunulacaktır.</p></section>'+_dk_bottom()+'</main>')

# Google OIDC beta: separate accounts, existing Redis quota and session machinery.
import urllib.parse as _go_parse
import urllib.request as _go_http
import urllib.error as _go_error
def _go_callback(): return _dk408_origin()+'/auth/google/callback'
_GO_COOKIE='__Host-dk_google_state'

def _go_config():
    return os.getenv('GOOGLE_CLIENT_ID',''),os.getenv('GOOGLE_CLIENT_SECRET','')

def _go_json(url, fields=None, token=None):
    headers={'Accept':'application/json'}
    if token: headers['Authorization']='Bearer '+token
    body=_go_parse.urlencode(fields).encode() if fields is not None else None
    if body is not None: headers['Content-Type']='application/x-www-form-urlencoded'
    with _go_http.urlopen(_go_http.Request(url,data=body,headers=headers),timeout=12) as res:
        return json.loads(res.read(65536))

@app.route('/auth/google/start',methods=['GET','POST'])
@app.get(_BETA+'/google-link')
def dk_google_start():
    cid,secret=_go_config()
    if not cid or not secret or not _beta_enabled() or not _acct_persistent(): return _beta_account_page('Google girişi şu an kullanılamıyor.',503)
    state=secrets.token_urlsafe(32); verifier=secrets.token_urlsafe(48)
    import base64
    challenge=base64.urlsafe_b64encode(_acct_hash.sha256(verifier.encode()).digest()).decode().rstrip('=')
    try:
        if int(_acct_redis('EVAL',_BRATE,1,_BPRE+'google-start',60))>30: return _beta_account_page('Daha sonra tekrar deneyin.',429)
        consent=request.method=='POST' and _beta_csrf_ok(request.form.get('csrf','')) and (request.form.get('terms')=='1' or bool(_dk40101_read()))
        if request.method=='POST' and not consent: return _beta_account_page('Kullanım koşullarını kabul edin.',400)
        _android_challenge=request.form.get('android_challenge','') if request.method=='POST' else request.args.get('challenge','')
        if not _acct_csrf_valid(_android_challenge): _android_challenge=''
        if _android_challenge and request.method=='GET' and request.path!='/auth/android/start': _android_challenge=''
        link=None
        if request.args.get('link')=='1':
            current=_beta_current()
            if not current or current[2].get('email_verified') is not True: return _beta_account_page('Önce mevcut hesabınıza giriş yapın.',403)
            link={'name':current[0],'version':current[2]['version']}
        if _acct_redis('SET',_BPRE+'google-state:'+state,json.dumps({'verifier':verifier,'link':link,'consent':consent,'android_challenge':_android_challenge if not link else ''}),'EX',600)!='OK': raise RuntimeError()
        r=_acct_redirect('https://accounts.google.com/o/oauth2/v2/auth?'+_go_parse.urlencode({'client_id':cid,'redirect_uri':_go_callback(),'response_type':'code','scope':'openid email profile','state':state,'code_challenge':challenge,'code_challenge_method':'S256','prompt':'select_account'}),303)
        r.set_cookie(_GO_COOKIE,state,max_age=600,secure=True,httponly=True,samesite='Lax',path='/');r.headers['Cache-Control']='no-store';return r
    except Exception as exc:
        app.logger.warning("DK_OAUTH stage=start exception=%s", type(exc).__name__)
        return _beta_account_page('Google girişi başlatılamadı.',503)

@app.get('/auth/google/callback')
def dk_google_callback():
    cid,secret=_go_config(); state=request.args.get('state',''); cookie=request.cookies.get(_GO_COOKIE,'')
    def finish(r):
        r=make_response(r);r.delete_cookie(_GO_COOKIE,path='/',secure=True,httponly=True,samesite='Lax');r.headers['Cache-Control']='no-store';return r
    stage="state_validation"
    try:
        if not cid or not secret or not _beta_enabled() or not _acct_persistent() or not _acct_csrf_valid(state) or not _acct_hmac.compare_digest(state,cookie): raise ValueError()
        stage="state_lookup"
        verifier=_acct_redis('EVAL',"local v=redis.call('GET',KEYS[1]); redis.call('DEL',KEYS[1]); return v",1,_BPRE+'google-state:'+state)
        code=request.args.get('code','')
        if not verifier or not code or len(code)>4096: raise ValueError()
        state_data=json.loads(verifier); verifier=state_data['verifier']; link=state_data.get('link')
        stage="token_exchange"
        tokens=_go_json('https://oauth2.googleapis.com/token',{'client_id':cid,'client_secret':secret,'code':code,'code_verifier':verifier,'redirect_uri':_go_callback(),'grant_type':'authorization_code'})
        stage="userinfo"
        profile=_go_json('https://openidconnect.googleapis.com/v1/userinfo',token=tokens['access_token'])
        stage="profile_validation"
        sub=profile.get('sub','')
        if not isinstance(sub,str) or not sub or len(sub)>255 or profile.get('email_verified') is not True: raise ValueError()
        identity=_acct_hash.sha256(sub.encode()).hexdigest(); name='g_'+identity[:22]; key=_beta_userkey(name)
        stage="account_lookup"
        raw=_acct_redis('GET',key)
        recovery=None
        # Verified Gmail plus local verified email; duplicate identities require explicit authenticated linking.
        email=_dk_email(profile.get('email','')) if isinstance(profile.get('email'),str) else ''
        if link and not email.endswith('@gmail.com'): raise ValueError('link email')
        if email.endswith('@gmail.com'):
            stage="email_account_lookup"
            ek=_dk_emailkey(email); local_name=_acct_redis('GET',ek)
            if link and local_name!=link.get('name'): raise ValueError('link account mismatch')
            if local_name and local_name!=name and (link or not raw):
                local_key=_beta_userkey(local_name); local_raw=_acct_redis('GET',local_key)
                local=json.loads(local_raw) if local_raw else {}
                eligible=not local.get('blocked') and local.get('email_verified') is True and local.get('email')==email and local.get('google_subject') in (None,identity)
                explicit=bool(link and link.get('name')==local_name and link.get('version')==local.get('version'))
                if not eligible or not explicit:
                    app.logger.warning('DK_OAUTH link rejected eligible=%s explicit=%s duplicate=%s',eligible,explicit,bool(raw))
                    return finish(_beta_account_page('Hesap eşleştirilemedi. Mevcut hesabınızla giriş yapın veya destek ile iletişime geçin.',409))
                if raw:
                    duplicate=json.loads(raw)
                    if duplicate.get('blocked') or duplicate.get('google_subject')!=identity: raise ValueError('duplicate identity')
                    if not explicit and local.get('google_subject')!=identity:
                        return finish(_beta_account_page('Mevcut hesabınıza şifrenizle giriş yapın. Hesabım bölümünden Google hesabını bağlayın.',409))
                local['google_subject']=identity
                linked=json.dumps(local,separators=(',',':'))
                lua="if redis.call('GET',KEYS[1])~=ARGV[1] or redis.call('GET',KEYS[2])~=ARGV[2] then return 0 end; local g=redis.call('GET',KEYS[3]); if (g or '')~=ARGV[4] then return 0 end; redis.call('SET',KEYS[1],ARGV[3]); return 1"
                if int(_acct_redis('EVAL',lua,3,local_key,ek,key,local_raw,local_name,linked,raw or ''))!=1: raise RuntimeError('link conflict')
                name,key,raw=local_name,local_key,linked
            elif link: raise ValueError('link account missing')
        if not raw:
            stage="account_creation"
            if not state_data.get('consent'):
                ac=state_data.get('android_challenge','')
                if _acct_csrf_valid(ac):
                    csrf=_beta_csrf()
                    return finish(_beta_page('<main><h1>Hesap oluştur</h1><p>İlk Google kaydınız için kullanım koşullarını kabul edin.</p><form method="post" action="/auth/google/start"><input type="hidden" name="csrf" value="'+csrf+'"><input type="hidden" name="android_challenge" value="'+ac+'"><label><input type="checkbox" name="terms" value="1" required> <a href="/terms">Kullanım koşullarını</a> ve <a href="/privacy">gizlilik bildirimini</a> kabul ediyorum.</label><button class="download" type="submit">Google ile kayıt ol</button></form></main>',csrf=csrf))
                return finish(_acct_redirect(_BETA+'?mode=register&google=1',303))
            recovery=secrets.token_urlsafe(32); data=json.loads(_beta_record(secrets.token_urlsafe(48),recovery));data['google_subject']=identity; data.update(terms_version=_DK408_TERMS,terms_accepted_at=int(time.time()))
            newraw=json.dumps(data,separators=(',',':'))
            result=int(_acct_redis('EVAL',_BREGISTER,2,key,_BPRE+'count',newraw,_BMAX))
            if result==1: raw=newraw
            elif result==-1: raw=_acct_redis('GET',key);recovery=None
            else: return finish(_beta_account_page('BETA kayıt kapasitesi doldu.',409))
        stage="account_validation"
        data=json.loads(raw)
        if data.get('blocked') or data.get('google_subject')!=identity: raise ValueError()
        stage="profile_save"
        def profile_text(field,limit):
            value=profile.get(field,''); return value.strip()[:limit] if isinstance(value,str) else ''
        picture=profile_text('picture',2048)
        parsed=_go_parse.urlsplit(picture)
        if parsed.scheme!='https' or not (parsed.hostname or '').endswith('.googleusercontent.com') or parsed.username or parsed.password: picture=''
        info={'name':profile_text('name',160),'email':profile_text('email',320),'picture':picture}
        if data.get('google_profile')!=info:
            data['google_profile']=info
            updated=json.dumps(data,separators=(',',':'))
            if int(_acct_redis('EVAL',_BRESET,1,key,raw,updated))!=1: raise RuntimeError('profile conflict')
        if email.endswith('@gmail.com') and not link:
            stage='verified_email_index'
            current_raw=_acct_redis('GET',key)
            current_data=json.loads(current_raw) if current_raw else {}
            if current_data.get('google_subject')==identity and not current_data.get('blocked') and current_data.get('email') in (None,'',email):
                current_data.update(email=email,email_verified=True)
                lua="if redis.call('GET',KEYS[1])~=ARGV[1] then return 0 end; local owner=redis.call('GET',KEYS[2]); if owner and owner~=ARGV[2] then return 0 end; redis.call('SET',KEYS[1],ARGV[3]); redis.call('SET',KEYS[2],ARGV[2]); return 1"
                _acct_redis('EVAL',lua,2,key,_dk_emailkey(email),current_raw,name,json.dumps(current_data,separators=(',',':')))
        # Render an intermediate same-origin page so Strict session cookies work after OAuth.
        stage="session_creation"
        android_challenge=state_data.get('android_challenge','')
        if _acct_csrf_valid(android_challenge):
            handoff=secrets.token_urlsafe(32)
            key=_BPRE+'android-handoff:'+android_challenge+':'+handoff
            if _acct_redis('SET',key,json.dumps({'name':name,'version':data['version']}),'EX',120,'NX')!='OK': raise RuntimeError('handoff')
            target='intent://oauth/complete?code='+handoff+'#Intent;scheme=dkvideo;package=com.dkvideo.android.beta012;end'
            r=_beta_page('<main><h1>Google girişi tamamlandı</h1><p>DKVideo uygulamasına dön.</p><a class="download" href="'+target+'">DKVideo uygulamasını aç</a></main>',script='window.location.href='+json.dumps(target)+';')
            r.headers['Referrer-Policy']='no-referrer'
            return finish(r)
        r=_beta_login_response(name,data['version'])
        token_cookie=r.headers.getlist('Set-Cookie')
        # Commit a same-origin document before navigating with the Strict cookie.
        r=_beta_page('<main><p role="status">Giriş tamamlanıyor…</p><noscript><a class="download" href="/">Ana sayfaya devam et</a></noscript></main>',script='window.location.replace("/");')
        for c in token_cookie:r.headers.add('Set-Cookie',c)
        return finish(r)
    except Exception as exc:
        app.logger.warning("DK_OAUTH stage=%s exception=%s http_status=%s", stage, type(exc).__name__, getattr(exc, "code", None) if isinstance(exc, _go_error.HTTPError) else None)
        return finish(_beta_account_page('Google girişi tamamlanamadı. Tekrar deneyin.',400))

_go_old_page=_beta_account_page
def _beta_account_page(msg='',status=200,recovery=None):
    r=_go_old_page(msg,status,recovery)
    if not recovery and all(_go_config()):
        h=r.get_data(as_text=True).replace('E-posta ve Google ile giriş henüz etkin değil. Kurtarma kodunu saklayın.','E-posta doğrulaması henüz etkin değil. Kurtarma kodunu saklayın.').replace('<p><a href="'+_BETA+'?mode=reset">','<p><a class="download" href="/auth/google/start">Google ile giriş yap</a></p><p><a href="'+_BETA+'?mode=reset">',1)
        r.set_data(h)
    return r

_B28_CSS += """.dkprofilehead{display:flex;align-items:center;gap:14px;margin-bottom:20px}.dkprofilehead>div{min-width:0;overflow-wrap:anywhere}.dkprofilehead h2{margin:0 0 6px}.dkprofilehead p{margin:4px 0;font-size:14px}.dkavatar{width:58px;height:58px;flex:none;border-radius:50%;background:#2563eb;color:white;display:grid;place-items:center;font-weight:700;object-fit:cover}.dkverified{color:#86efac}.dkprofilerow{display:flex;justify-content:space-between;gap:10px;padding:14px 0;border-top:1px solid #35465e}.dkprofile .download{display:block;text-align:center;margin:16px 0}.dkprofile form button{color:#fca5a5}"""

# V40.5: verified email accounts, separate from existing Google identities.
def _dk_email(s):
    s=s.strip().lower()
    return s if len(s)<=254 and re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',s) else ''
def _dk_emailkey(email): return _BPRE+'email:'+_acct_hash.sha256(email.encode()).hexdigest()
def _dk_mail(email,code):
    key=os.getenv('BREVO_API_KEY','').strip()
    sender=os.getenv('BREVO_SENDER_EMAIL','').strip()
    if not key or not sender: raise RuntimeError('mail configuration')
    body=json.dumps({'sender':{'name':'DKVideo','email':sender},'to':[{'email':email}],'subject':'DKVideo doğrulama kodu','textContent':'Kodunuz: '+code+' (10 dakika geçerli). Bu kodu paylaşmayın.'}).encode()
    with _go_http.urlopen(_go_http.Request('https://api.brevo.com/v3/smtp/email',data=body,headers={'api-key':key,'Content-Type':'application/json','Accept':'application/json'}),timeout=12) as r: return json.loads(r.read(65536))

def _beta_account_page(msg='',status=200,recovery=None):
    csrf=_beta_csrf(); mode=request.args.get('mode','login'); esc=_acct_escape
    if mode not in ('login','register','reset','legacy','verify'): mode='login'
    if mode=='verify' and not msg: msg='Uygun hesap için kod gönderimi denenir. Gelen kutusu ve spam klasörünü kontrol edin. Google hesabınız varsa önce Google ile giriş yapmayı deneyin.'
    def field(label,name,typ='text',extra=''):
        return '<label>'+label+'</label><input name="'+name+'" type="'+typ+'" required '+extra+'>'
    pw=lambda label,name:field(label,name,'password','minlength="12" maxlength="128" autocomplete="new-password"')
    email=field('E-posta','email','email','maxlength="254" autocomplete="email"')
    if mode=='register':
        fields=field('Ad','first',extra='maxlength="80"')+field('Soyad','last',extra='maxlength="80"')+field('Kullanıcı adı','username',extra='pattern="[a-z0-9_]{3,24}" maxlength="24"')+email+pw('Şifre','password')+pw('Şifre tekrar','repeat')+'<label><input type="checkbox" name="terms" value="1" required> <a href="/terms">Kullanım koşullarını</a> kabul ediyorum.</label>'; action='email_register'; title='Hesap oluştur'; label='Doğrulama kodu gönder'
    elif mode=='reset': fields=email; action='email_reset'; title='Şifremi unuttum'; label='Kod gönder'
    elif mode=='verify':
        fields=email+field('6 haneli kod','code',extra='inputmode="numeric" pattern="[0-9]{6}" maxlength="6"')+pw('Şifre (kayıt için aynı şifreyi girin)','password')+pw('Şifre tekrar','repeat'); action='email_verify'; title='E-posta doğrulama'; label='Doğrula ve giriş yap'
    elif mode=='legacy': fields=field('Kullanıcı adı','username')+field('Kurtarma kodu','recovery')+pw('Yeni şifre','password'); action='reset'; title='Kurtarma koduyla sıfırla'; label='Şifreyi yenile'
    else: fields=field('E-posta veya kullanıcı adı','username',extra='autocomplete="username" maxlength="254"')+field('Şifre','password','password','autocomplete="current-password" maxlength="128"'); action='login'; title='Hoş geldiniz'; label='Giriş yap'
    google='<a class="download" style="display:block;text-align:center;background:white;color:#202124;margin-top:16px" href="/auth/google/start">Google ile giriş yap</a>' if all(_go_config()) else ''
    panel='<main class="dk42auth"><a href="/">← Anasayfa</a><a class="dklogo" href="/">DKVideo</a><section class="panel"><h1>'+title+'</h1><p role="status">'+esc(msg)+'</p>'
    if recovery: panel+='<p>Kurtarma kodunu güvenli saklayın: <strong>'+esc(recovery)+'</strong></p><a href="'+_BETA+'/create">Studio</a></section></main>'; return _beta_page(panel,status,csrf=csrf)
    panel+='<form method="post" action="'+_BETA+'?mode='+mode+'"><input type="hidden" name="csrf" value="'+csrf+'">'+fields+'<label><input id="dkshow" type="checkbox"> Şifreyi göster</label><button name="action" value="'+action+'">'+label+'</button></form>'+google+'<p><a href="'+_BETA+'?mode=reset">Şifremi unuttum</a></p><p><a href="'+_BETA+'?mode=register">Hesap oluştur</a> · <a href="'+_BETA+'">Giriş yap</a></p><p><a href="'+_BETA+'?mode=legacy">Kurtarma koduyla sıfırla</a></p><p><a href="'+_BETA+'?mode=verify">Kodum var</a></p></section></main>'
    return _beta_page(panel,status,csrf=csrf,script="document.getElementById('dkshow').addEventListener('change',e=>document.querySelectorAll('input[name=password],input[name=repeat]').forEach(x=>x.type=e.target.checked?'text':'password'));")

_dk45_original=app.view_functions['studio_beta_account']
def _dk45_auth():
    if request.method!='POST': return _dk45_original()
    action=request.form.get('action',''); username=request.form.get('username','').strip().lower()
    if action=='register': return _acct_redirect(_BETA+'?mode=register',303)
    if action not in ('email_register','email_reset','email_verify') and not (action=='login' and '@' in username): return _dk45_original()
    try:
        if not _beta_enabled() or not _acct_persistent(): return _beta_account_page('Sistem kapalı.',503)
        if not request.content_length or request.content_length>4096 or request.mimetype!='application/x-www-form-urlencoded' or not _beta_csrf_ok(request.form.get('csrf','')): return _beta_account_page('Geçersiz istek.',403)
        if _beta_current(): return _acct_redirect(_BETA+'/account',303)
        email=_dk_email(username if action=='login' else request.form.get('email',''))
        if not email: return _beta_account_page('Geçersiz e-posta.',400)
        ek=_dk_emailkey(email); pending=ek+':pending'; password=request.form.get('password','')
        if int(_acct_redis('EVAL',_BRATE,1,_BPRE+'email-global',60))>30 or int(_acct_redis('EVAL',_BRATE,1,ek+':rate',600))>8: return _beta_account_page('Daha sonra tekrar deneyin.',429)
        name=_acct_redis('GET',ek)
        raw=_acct_redis('GET',_beta_userkey(name)) if name else None
        data=json.loads(raw) if raw else None
        if action=='login':
            if not data or data.get('blocked') or not 12<=len(password)<=128 or not _acct_hmac.compare_digest(_acct_password(password,data['salt']),data['hash']): return _beta_account_page('E-posta veya şifre yanlış.',403)
            return _beta_login_response(name,data['version'])
        if action in ('email_register','email_reset'):
            if int(_acct_redis('EVAL',_BRATE,1,ek+':send',60))>1: return _beta_account_page('Yeni kod için 60 saniye bekleyin.',429)
            if action=='email_register':
                if not re.fullmatch(r'[a-z0-9_]{3,24}',username) or username.startswith('g_') or not 12<=len(password)<=128 or password!=request.form.get('repeat') or (request.form.get('terms')!='1' and not _dk40101_read()): return _beta_account_page('Kayıt bilgilerini kontrol edin.',400)
                first=request.form.get('first','').strip(); last=request.form.get('last','').strip()
                if not first or not last or len(first)>80 or len(last)>80: return _beta_account_page('Ad ve soyadı kontrol edin.',400)
                if name or _acct_redis('GET',_beta_userkey(username)): return _beta_account_page('Kayıt tamamlanamadı. Başka bilgiler deneyin.',409)
                recovery=secrets.token_urlsafe(32); record=json.loads(_beta_record(password,recovery)); record.update(email=email,display_name=first+' '+last,email_verified=True,terms_version=_DK408_TERMS,terms_accepted_at=int(time.time()))
                payload={'name':username,'record':record,'kind':'register'}
            else:
                if not data or data.get('blocked') or data.get('email_verified') is not True or data.get('email')!=email: return _dk408_begin(email,'reset')
                payload={'name':name,'kind':'reset','version':data['version']}
            code=str(secrets.randbelow(1000000)).zfill(6); salt=secrets.token_hex(16); payload.update(salt=salt,code=_acct_password(code,salt))
            saved_payload=json.dumps(payload)
            if _acct_redis('SET',pending,saved_payload,'EX',600)!='OK': raise RuntimeError('pending storage')
            try:
                _dk_mail(email,code)
            except Exception as exc:
                _acct_redis('EVAL',"if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) end; return 0",1,pending,saved_payload)
                app.logger.warning('DK_MAIL failure=%s http_status=%s',type(exc).__name__,getattr(exc,'code',None))
                return _dk408_begin(email,'register' if action=='email_register' else 'reset')
            return _dk408_begin(email,'register' if action=='email_register' else 'reset')
        saved=_acct_redis('GET',pending); p=json.loads(saved) if saved else None; code=request.form.get('code','')
        if not p or not re.fullmatch(r'[0-9]{6}',code) or not _acct_hmac.compare_digest(_acct_password(code,p['salt']),p['code']) or (p['kind']=='reset' and (not 12<=len(password)<=128 or password!=request.form.get('repeat'))): return _beta_account_page('Kod veya şifre geçersiz.',400)
        if p['kind']=='register':
            record=p['record']; name=p['name']
            if not record.get('terms_accepted_at') or not 12<=len(password)<=128 or not _acct_hmac.compare_digest(_acct_password(password,record['salt']),record['hash']): return _beta_account_page('Kayıt işlemini yeniden başlatın.',400)
            lua="if redis.call('GET',KEYS[4])~=ARGV[3] or redis.call('EXISTS',KEYS[1],KEYS[3])>0 or tonumber(redis.call('GET',KEYS[2]) or '0')>=tonumber(ARGV[2]) then return 0 end; redis.call('SET',KEYS[1],ARGV[1]); redis.call('INCR',KEYS[2]); redis.call('SET',KEYS[3],ARGV[4]); redis.call('DEL',KEYS[4]); return 1"
            ok=_acct_redis('EVAL',lua,4,_beta_userkey(name),_BPRE+'count',ek,pending,json.dumps(record),_BMAX,saved,name)
        else:
            if not data or data.get('blocked') or data.get('email_verified') is not True or data.get('email')!=email or name!=p['name'] or data['version']!=p['version']: return _beta_account_page('İşlem geçersiz.',400)
            record=dict(data); record.update(json.loads(_beta_record(password,secrets.token_urlsafe(32))))
            lua="if redis.call('GET',KEYS[1])~=ARGV[1] or redis.call('GET',KEYS[2])~=ARGV[3] then return 0 end; redis.call('SET',KEYS[1],ARGV[2]); redis.call('DEL',KEYS[2]); return 1"
            ok=_acct_redis('EVAL',lua,2,_beta_userkey(name),pending,raw,json.dumps(record),saved)
        if int(ok)!=1: return _beta_account_page('İşlem tamamlanamadı. Yeniden deneyin.',409)
        return _dk408_login_done(name,record['version'],p['kind']=='reset')
    except Exception as exc:
        app.logger.warning('DK_EMAIL exception=%s',type(exc).__name__); return _beta_account_page('E-posta işlemi tamamlanamadı.',503)
app.view_functions['studio_beta_account']=_dk45_auth

# V40.6: compact password visibility control.
_B28_CSS += " .dk42auth input[type=checkbox]{width:auto;display:inline-block;margin:0 8px 0 0;vertical-align:middle}.dk42auth label:has(#dkshow){display:flex;align-items:center;gap:6px}"

# V40.7 compact visual layer; existing auth and quota unchanged.
_B28_CSS += 'main{max-width:960px;padding-bottom:90px}h1{font-size:24px;margin:12px 0}h2{font-size:16px;margin:0 0 8px}.panel{padding:12px;margin:10px 0;border-color:#33465f;border-radius:12px}label{font-size:13px;margin:8px 0 4px}input,select,textarea{padding:8px;font-size:14px}select#ratio{width:auto;max-width:100%;min-height:36px}.dkinfo{font-size:12px}.b28quota{font-size:12px}button,.download{min-height:40px}input[type=file]{padding:10px;border:1px dashed #64748b} .dk47logo{width:32px;height:32px;vertical-align:middle;border-radius:8px;margin-right:7px}'

_dk47_page_old = _beta_page
def _beta_page(panel,status=200,script=None,csrf=None,translate=False):
    r=_dk47_page_old(panel,status,script,csrf,translate)
    if r.mimetype=='text/html':
        h=r.get_data(as_text=True)
        h=h.replace('</head>','<link rel="icon" href="data:image/webp;base64,UklGRv4VAABXRUJQVlA4IPIVAAAwXACdASoAAQABPjEYikOiIaESSj14IAMEpuwlba2jy16kTo2gn7N+OXh4ix6P+Oft6WB+iff39yv99+N/pn6AdLf5X0U+Jv7d/Yf3c/t/zP/aX8VfmB9p/uBfon/bP6T/hf+B/YP/////Er5hv5p/Nv+1/of3/+Z/0R/5T9IPcA/n39K/4nYeegB+yvq3f5v/v/4/99Pos/aH/xf6n9//oN/nP9U/4H58dwB+//sAeoPyO7if75+VPZB+glCn5T92vzn5f/Gjsd4BH4p/QP77+TP5T8q4AX6q/6/1EPlf9V6L/Mb52XHM0A/zN/wPTo/5/8v59/pv/w/5z4DP5n/Xf+V60Hr8/bz2TP19/+hU7JS31ot94a4GiAjps4t8T6+B++bxjwMs+ROCjIikLgGeUyuijLOaRwqYuHU02x5CLnceF/7lSv/FTKCEDAaPzeRN6nMMsO6ITpLRvgVW2LTaPsRj4ABRizh6m8EpsC0wIVk8ClhI+NVVy7tar09oGGPusjMh8kXyE4vPBeLDCFMB2gl9GkNlY8Q3EYMk4/zYaLKjXAucQZ/NmB+pcmmM1KvYcjyAbEQurLtyrtf/X1VbUOq39P4/Q5vt2h1xXfgS3q0H+zQn2hSGHD8gTfbAl7kZMoFnEffYpMgM6LKn+QdWII3YS8VhkOnas+14+amqEG6x19a77HK1UdWtPSNqjoD/pgMhckCCfYdr4N3C6v20IFDpXQf4LSJg9t39s14E2txUS01hJoWmqOI9Befc2kqYoOM+WadgSh2jr8Ug3yE4ph+obj6612/pxQvpbtUN8Cr0B7rI7Pm8mR6jWsbhfyte38/SDWvhcHWStaXc+dynkm8PX0dMyA2S2g38ImkuaMtRLjsI8zedwZLzoDE1VKti7ZNTqtEwfpzV//WqfU5CIuJAr8RX9LY8GNzAbsF7v4YQ/wOn5CjEfMYrPt2IV9u8olQkabeRITKhFqS7PAoW+tFvvD84GYsNgAD+/tAcAAAAAFaVdmAPauQPXyKxHo8mAC/EDOkElyv9VOeO9TIZcGAV8aTQPBAA2RsVFEIaPgYCC7JZl2ddwXhnV11pbM1fDZycOUq7dYlWNKuKyOPQ44FrDeg9Vtz/WC7n+z7EMt+GAVEuduaXWDFHtbELV7I71uTGqBAnf8/Er7w2nXjBhUkME9dq65TuzXaA4ck9CbRbs+HFNwY+yD66wLbie6hbe3RqalpgABLZjWMqd0QlbpqmjVODFwsvLDXurFhSXNzcAM5TLlo4AN2qIxAtYobcHuBYQs3ceLgr4j1iUXnX/SHg5Q+0OUe8Czf2iFEKII8SAzsKXx8F27wDUzDKuMdgFc+Ej59dv64tpiGQo8lTjcJdUOS7UzenfL6y4TYQXhFVFbRwnuMnETim/gp0ECIfihLtEmfDwoUzHdLgUbi+TFi1hxfT9QMioLRRuJZcj8sbjfHs2zydyQ9F4f29l7oSbEPcbJriHcQGo2WWte7qxIZ4nG3qRC0omiGNi1LXAtYBjyR3CeRCbFcHoElZTQB6be13pjdbuBSsFrorAM+9/ibiUK0jv+rQficQXW0H9d4ywvAoxEd1OPvXhy9uv25JrpRsOUJas2Hzu7SQ6MbUzA8yRzVqtAfV2RP3MVzqGCYiTXifSZdCt88Hjkfl/EsPIAdWQPk60LqT6aQTcEFEdNKM2eGg2ganXfk05lpptdzrC6zixEQ/iwdeZuzHBchudiN0ipS5uhd8aNY1G1t0vg+Lbcngy9FmrMHjWsp+VwUhaxcefElevPP2Y9BD+61OnnpbJ3765phxgDJh0zVmselNvgvMrFDv/1Bova+V72P/34EKWKRLmM3+GNZetIFDE7SE1ZIELJzQ6X8qD1tJMCovcl9JxcxPj4VgX6Mgx6vBrWbssUUQQmg3M7vm3QlTmAaRtsmEk5Ak4pXxOr+dTRkdS3SB1O6Rdtvyba3zFK3mFJVhiE/qY9Z88/J5XvI7eV7CTP1YEI6W0GODW2Wi2ZEGuzk4+X/ORaFm9XeZqF063q5Ft+84nPyEOnrLHW6HdRZ285k7OZ3U3g5/jjnZNK4xEYL1R3URJds2CuWh2ZmaGlNXhypZICXTO4VcvT8gnbZ1k9o53vZ7+YD4sG7+HE9l+QeZ3UpTsHw/o7k0P0YQOqZYJWiyIFgQC+FpdNbjBNfUzbA31ejAc7rOo27f4erilJW6e4ImadsZzkyTjWHrruL2byVHn/O9R34NupILBEsOkWKeakTNKg6WM7HTdyKVl2j4bjLob+M2koSBHgQAHbMrCC1iwZL51mSusHT1usqg5OzxM5suxm1VXLBh1O98pZeCRWtxNTroGoVtnidiIqzONi1lO+qH2ZDI6rEhAWvkaLVHCG9/LVz/45g8Mqyds8IyXqmXJ7lLIowBx4GmTe8Gou68WdA7Y+IRCme17L5g7f2Oy4wn9AXPwnkP9GaCjgb0Yn6AlQVRGB92Q9Cz1Ngzf33+e4utBMOLBpBa69Bt/FW/W+Ui/tmmvNhega9xFbC2+4236yWorlavfOvSdj7/DSSv+TyP+akwybGY3r0Ti7OMeQfvE9Iw0jUND4mlSS0ARF+MeQBb5Ib5I6EjacrT9Yyrz9rjMxumVTVxp4lIoL/5n2W1DsnT+62WgDpNDS3m7KsDVmH2cwG6PFjpoVsO5g19GK04pMoZmujRJRsNRXQ2rHnMJQiBGSOIi4RUx0d/3GSs62JZmrJF3oAhdL9w+hC4e//1HiY03/1SyvyK/LKOMhKtgwcJfsjtJeBCqyxOrIMdi0YSf3Y96u7z1nr4P3PnZEmOU52NPEJktbJqP6/dGev3UFv/GP/bbwV380dAh/zXT6bwrVeIq+K/PByNOdwqWIwnBD7EJxTp1DXL3DKPlvctebHL5Yg5mJifdAKSlSG3UGzS4UOcKXzK0xLJiRG6a877+Rv45YIszyISaX895eLO7c7YsUQ90J9tQtVOP6Ot/nMaWyc1/Z+CZVwptDZYJnQJDwh167QcuiW3D0aSNXDH4dLCGh0cqfYy/cifQfYflo/TjWF8puYvh2OI+vixu4fFKBAw6TCdf+Xe93MvSjAfIA7TV+7J/PdqlY+bvEgrnzL4iP78YLshthK3+Z1yAFFDkhNUUN7i5yNYUUr6UfT8u4brbdS5ZIkMN2k7XXXXp1kHNIKMMEpqMlat52Qi/n2nV77a3g7BZWUb0/g+rUbgZsgnTvM4KMzQXkB0F/woUK9SJx3kFiUwOOqFTKD4B1Lbx3oR0YPASnAU2J8kbdHt9DbZvf9/Zm0Vxt62WNqJnNr3mXcpfzuagxvxBsGvg279Btw4Mr5eNhetkzZAcJ6RHwUoZLNfLEUoM8yzhgg8KzvNMpKBiDGw0z25aafw9truSfqX/h+NSAFHWf/5qs5LMTRlXVRhJG0Rq1O94GdKV9Dfj9Oln1gkekBaZMU8htHJrY2n1knhayFp593kieqP7tHmzsN/7ZJR7bKoRCutGnq7Wsdx9m5Lb1B5g+9sfyTsf1Zo4urpNFpjkllFjmXGxcxh3Y3Kd2iGK1P9/yqe1NKhqA307HeJCgi8CKjMBuWhMKxXPLwOIYi4MU1vzhr3hwaEev3BKvA3dZVzjdFxKK7we4QrHyDlkp/7kSfMfMCxDddlTepbK7HE++cd8pzFebcWx8AzOqJwXXDyLGi0mhFwFQUg8MUidC+W5XgeVpWLCgsTa2TF3Q/Bgq3smpuh38+06vfbIasdVk7r5fd+tenWaKJDSCVWkApekClgusz0KRREAAibeJugil4J+oSfo+djTl9417en4m9hI8IaKs9DbUsr8+c96KvroCIBml/DJtfStxNo5cWeTGcjFaJPiL/P+iRKsg2UfgJvUJJA35O+3OV5Wb1saL014HgyfnX/qYboFgs1T/uD/MY1Pi1ZLBIAwMbNW580TbARWewqdfYixpted3TKXqAzGCX02hSV0bSvHc+cHE9bS4l77xB0rLO5Oqa/KA2KfnJ0Mi6tKgZDVOA78aAJ3cPruwQWyz/fHpDomfeY+huTY04hcJ0E+LTB1DMZ8SpiDAl5nxOr3Sz7yAkpEKHI+r/HZaMpznCrfgau5YkWycYy+X6tn9f9/kMXngqbhDKo/hUuV35ekmGjcLDNPkZTMhJpWOWzSASwzZyeiH3P/ACg9sRffwiR+fhub5NA6cOgqemhmuoK+2O45foXC2kN0kLG3Ymvt6k6/wgp8jPPe50v8P8NT7SIc22g13S1YfcQMhd0aMFv/e0sg9ylZteHn/Xx7F4Z9BrQvB9HQp21IXiJKA5ntNC7ViGHOGLCCIJiD7fGEWjXsBaw12gaSl83tEJrqD7I0fcLHtTiWsgiPEXgzAvVfkzoZZF3G+X546lIFWyBGb2DypEaYX9tL0YmBkhShwLd2ZFaSTN7n7fJX85AWPRT7lVtSEbNJ/BtekNzz7HBIzIZNcPxHfaPsO+H0Ql0OqUNpMrJhZ06feegmWOYyUXmpv2o4u5IgRg7dIR0PIyZ3jpimJ35tOpb7RJd//iX3I0Of2Ar09c7eREMcavWFApQn/v4C07WygWtNn0VG1MnkQsYMZztq1IQt3V9qQYKYJQaMuJ8C9eaA7+/fijw7MUkHBlmfJb/kbon3Hx+m93k8mCr/ycvigpt08EtonMe50nkibU2M896wHQg+MikNf5Uos6nOGFJLgp9GNIs52mylQXCyow055acyUcLpRqFhKP75yfieb9kfdKwy9FjV8EIQyhfqtfmgt56EEdqTM97ARCR9/0GH812rgA4y2Yy4gUsSxoLlNcP/E1lIof9G1t5o/VHZ7prD6qSIhI+/5wf8fW5ExIu+Lk9zrQhZAsjfypQWJFvc9YeP9C+3kuF8PZSQPr/g2rctA38Yf37Lf6A67BsnWFBUEtQyfHitBqQ0y633SpE9bPoFDlMVvP3STz9oHM/Bjt0oGS3ydcyNy8pDmAZ7bj76lLu6io+BY/EmwDPT1HN0YNfehi2bMqqnHsf9oSCyJLUexrVmzvqueUMq5qiUhU2eoPGtZt6kqRdkB1dBPUe27DbdGQGRempabvn5xSznxHJzY6EHnDeXvMsWoLHb3dos204xltM8535IbEzNIpdM4+BQg/zSzM4aKGyyYBfWrGSkUj0j8LnU9DJljCrJSaH/PEo+pZvZvXNx/6/EDPbulHb2Qh/AILAA+3BRVruEKjKMp0F65/YO3Bb+ms8U/NcIrJmkShfBZcqs0PpP4z+qUkzXlVA+JNPDDtnr7SJg5PQq1HX0Y4pQjGgYkD9OkBsxPWBzGlbkTEi8QY29TEIODc73RAQlehMqSPhXSy3hiVcqw//CaRPUDnmY6t2P8MJWsHj0IBCb0ruywj6IGVaxJqbsB999N839cHyzmTcoTgsxLowDSYFK21cx9i2Hz95xxLoK8h5f4Jr33f1DrNwZ73nPNN4PZsDQfi4XAbVc//xLl6i5Oea4bMUkeXT91rS87G+hNiBd9V3WFav8GJLXXETXNuAlrvCnhU6J/DW8O6+/GdhSaOC/COeGoM7OYyro0Xemf6GU/PddrKGnxY7KInRA/AO4pnxNg18DnQS242ishAI1Z2zDdWnPTaPRU5/mo6nX81hhQ2IbHbNR67lqhZIx+i0yaDX0+0s1QJQ/o7x6MDjbTDfzEN1kMbuHceh3F+0ji5uaGdgVTQbv3yEhR3O8ujEVwZpS164jldCrPhyuuPOpSLLK7vWIXGIngbwQkjf8AgGVsegvIdgvA36PIHAtPafLt7+OXRTJgsocK8uk2G0LmigZg4pZimeV3x+7N4MXowoP6WTT3OL2OULxXZ4DQ34ZQ5JerMiU6xE5kyFCMiFr60IcZkq+HYy6ZWaof8pxz5cU5kGvY51LhSYvZQf9oywFaRRREqwBCcZPCLHJf2Cu46zaFPaLCTN+mR8KpNXuJgkZ5rMw2vw9jFiEEsgM4Dc8GLsPARpTsAirXuIqkGHMxBq56WoCQNm+psppGqh8Wbf5LMcJrHg5KsZAw230Z3l//CA3yV9nPTQTroRF/ZHdMZE1geGOpz88oTOuOspNz/5bu6rqDExBn8ZgOGdUkY26/PoeQJ6xOlxxqMSqUCaVoPjW5P6zEWR6wXnSTHHmwxlqo4cebchjqacC849mlCD1LD1x7QJ4QbuvczFrn9cUgtb8iW6wMFPt3Q9vkH0UCC8lMnC4gZ0gK14HUHiCJb2ff2GJIek6voWOAJP+GdQel6jm83A5h5Jibi0yVKkl/xoyoQ321uN4ruatYtpSjUE0MInx7/F7rkL9SC4kbael/r46C1wnzaji43sdSoaiDNb1fgHs2NeRcQaAa+xG2Wz8J4kiD+PghYX7hdPNu3vwWNdxjSc+6gkAy+3wRWhmdvvNp/hHpinEIVFQf5mr169gWtgG+TnwEljKQ9uX5fDUUjrSeVye6/ezgAL4wMgem8XaLbog/bhZ5T1vZsr0F6zKdOi0U/l/eBofqbzAv34P96iaSO2BgXrmPkaUXuD+yvzm1FDinVw+0JEs3zzOCemXUSsvZcQBOhFYXx+c2B0rlo5iTEUvJ+/NjCL5m625Nm/pY0+JF049AUhQ/whF10aJFSHJKCGjqno02Alob2h1sg5L83toVS95WV/0BB8eRN0lOr7hHQwwmT9Jwq3DtKxQ7pwxqNdR/pdhi9ehr41j5LzHv19TUoeoHn0MgPfFocppK4alU+7t7iB2wjGFTiCG2M3IufBR9mUxqPIilrmADGJ3Os/KKZakrX2gYdn1Rslt/0si3W9qYr0ysBnNmvhxF14iuNWv1WOppvIMb11QUyXu+5MoZerOiw3Gie9MtiF8IO35wZZJyvqZTzH9VWLbclQUNgDmQIyBKE9mPTziX3+IeQTQu/kQyVpiFH5d2E2TenAQxeyFwzrz+PlsCS/uJ5FrRFBtKBimeh99hZAt6TwBW4/9Oq/5pQ+PL4OVrJeyc4zjDovSm+N1veivMXYKqymkp1nuEcoQZOWKy+K/ZGDhVIcgIef6P9CFuOnLGaN0lwJGrpP665qJvQGpNEQT3pFrdQdf9n0XQ3PGrdWxYKOanjU3pDlJiYCtLHvv5C//3YKiURFwNj+SxFsoi4P3G4N+AlMGGWVthduKu8XwN0U7UgA8IpT3ssGENR8QB7N4vT7rNQp61qMezGUheyq6yJrpXlmn/PUYlwp/oyEfs/2fgT0UKhjKkO3HGiKdAOuS3YjAzBba1hMJDriCOHrEJjRt6D6jBEejM715W+iQdf+IpiWnPT7cOCDspNJZyP2WbTBz1VWFYL0uXGADnxFmJm3dBoC9rjc4RRa57JNuuJtQJLxtQe+SO3YZrRx04zce9Q2aMhq3EHBbfePH/TooHN7qMqK4Vd3ArmRhRi3hDJ7SdCk+j1yFEuDnq8zP8EQFiE+qtcPhTwbPzFdA3aRepNTxqbP9ncYU4TXMGa0QZgD29/LhG8e64Mfg3v317aF7KG8oAAAAAAAAAAAAAAAAA==" ></head>',1)
        r.set_data(h)
        r.headers['Content-Security-Policy']=r.headers.get('Content-Security-Policy','').replace('img-src blob:', 'img-src blob: data:')
    return r

# V40.8 — same-origin migration; never trust arbitrary forwarded hosts.
def _dk408_origin():
    return 'https://dkvideo.onrender.com' if request.host.split(':')[0].lower()=='dkvideo.onrender.com' else 'https://zavix.onrender.com'

_DK408_TERMS="2026-12-05-v1"
_DK408_ICONS={'home': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 10 12 3l9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/></svg>', 'history': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12a9 9 0 1 0 2.7-6.4L3 8m0-5v5h5m4-1v5l4 2"/></svg>', 'studio': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m12 3 10 6-10 6L2 9zm-10 11 10 6 10-6M2 18l10 6 10-6"/></svg>', 'account': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 21v-2a8 8 0 0 1 16 0v2z"/></svg>', 'eye': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>', 'eyeoff': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m3 3 18 18M10 5.2A12 12 0 0 1 12 5c6.5 0 10 7 10 7a17 17 0 0 1-3 3.8M6 6.7A17 17 0 0 0 2 12s3.5 7 10 7a11 11 0 0 0 5-1.2"/></svg>', 'shield': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3 3 7v5c0 5 4 8 9 10 5-2 9-5 9-10V7z"/><path d="m9 12 2 2 4-4"/></svg>', 'card': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18"/></svg>', 'chart': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 3v18h17M8 17v-4m5 4V8m5 9V5"/></svg>', 'help': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 1 1 4 3c-1 .5-1 1-1 2m0 3h.01"/></svg>', 'settings': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2"/></svg>'}
_B28_CSS += 'html{color-scheme:dark} .dkbottom svg,.bottom-nav svg{width:24px;height:24px;display:block;margin:auto;overflow:visible}.dkbottom a,.bottom-nav .nav-item{display:flex;flex-direction:column;align-items:center;gap:4px;min-width:0;line-height:1.3}.dkbottom a[aria-current=page],.bottom-nav .active{color:#93c5fd}.dkbottom a[aria-current=page] svg,.bottom-nav .active svg{filter:drop-shadow(0 0 4px #3b82f680);stroke:#60a5fa}.dkbottom,.bottom-nav{padding-bottom:calc(10px + env(safe-area-inset-bottom))}.dkbottom a:not([aria-current=page]) b{color:inherit}.dkbottom a b{line-height:1}.dkbottom a{flex:1;max-width:220px}.zavix-public-links a{color:#93c5fd!important} @media(prefers-color-scheme:light){html{color-scheme:light}body{background:#f8fafc!important;color:#0f172a!important;--ink:#0f172a;--muted:#475569;--purple:#2563eb}main,header{color:#0f172a}h1,h2,h3,.dklogo,.dkword,.brand,.label,.mainlabel{color:#0f172a!important}p,.muted,.note,.status,.dkinfo,.version,.drawer-group,footer,.b28quota,.b28note{color:#475569!important}.panel,.feature,.dkdrawer,.drawer,.drawer-card,.history-entry,.dkbottom,.bottom-nav,.linkbox,.choices select,.dkaccountgroup,.dkprofilehead{background:#fff!important;border-color:#cbd5e1!important;color:#0f172a!important;box-shadow:none!important}input:not([type=checkbox]):not([type=radio]),select,textarea{background:#fff!important;color:#0f172a!important;border-color:#cbd5e1!important}input::placeholder{color:#64748b!important}a,.dk42auth a,.zavix-public-links a{color:#1d4ed8!important}.dklogo b,.brand b,h1 span,.dkword b{color:#2563eb!important}.paste,.lang-switch,.pro-link,.secondary,.tileicon,.platforms span:before,.platforms span:nth-child(n):before{background:#dbeafe!important;color:#1e40af!important;border-color:#bfdbfe!important}.download,.plan-link,button:not(.secondary):not(.nav-item):not(.menu-toggle):not(.drawer-row):not(.paste):not(.lang-switch):not(.dkeye){background:#2563eb;color:white}.drawer .drawer-row,.dkdrawer a,.dkbottom a,.bottom-nav .nav-item,.platforms span{color:#334155!important;border-color:#e2e8f0!important}.dkbottom a[aria-current=page],.bottom-nav .nav-item.active{color:#1d4ed8!important}.drawer-head,.menu-toggle{color:#0f172a!important}.dkverified{color:#166534!important}.dkprofilerow,header,.note{border-color:#cbd5e1!important}.dkmenu[open]>summary{background:#dbeafe!important}.dkbottom svg,.bottom-nav svg{filter:none!important}.dkdrawer a:hover,.drawer-row:hover{background:#eff6ff!important}}'

# V40.8 compact UI and secure multi-step email flow.
_DK408_FLOW='dk408_email_flow'
_DK408_CSS='''
body{line-height:1.45}main{max-width:760px;padding:12px 14px 100px}h1{font-size:23px;margin:15px 0 12px}h2{font-size:16px}.panel{padding:13px;margin:10px 0}.dkhead{gap:10px;padding:4px 0 12px}.dkhead .dklogo{display:flex;align-items:center}.dkhead .dklogo img{width:30px;height:30px;border-radius:7px;margin-right:7px}.dkdrawer a{font-size:13px;padding:9px 6px}.dkdrawer h3{margin:15px 0 5px}.dkinfo{margin:8px 0;font-size:12px}.dkinfo p{font-size:12px;margin:6px 0}.dkbottom a{font-size:11px}.dkbottom svg{width:25px;height:25px}.dk42auth{max-width:420px;margin:16px auto;padding:12px 14px 24px}.dk42auth .dklogo{font-size:25px;margin:12px 0 20px;display:flex;justify-content:center;align-items:center;gap:8px}.dk42auth .dklogo img{width:42px;height:42px;border-radius:10px}.dk42auth .panel{padding:18px}.dk42auth h1{font-size:23px;margin:0 0 16px}.dk42auth label{font-size:13px;margin:11px 0 5px}.dk42auth input:not([type=hidden]):not([type=checkbox]){width:100%;min-height:43px;margin:0;padding:10px 12px;font-size:16px}.dk42auth button{margin-top:12px;min-height:43px}.dk42auth .dkwrap{position:relative}.dk42auth .dkwrap input{padding-right:48px!important}.dk42auth .dkeye{position:absolute;top:0;right:0;width:44px!important;height:43px;min-height:0;margin:0;padding:10px;background:transparent!important;color:#94a3b8;border:0;box-shadow:none}.dkeye svg,.dkaccount svg,.dksetting svg{width:21px;height:21px}.dk42auth .dkauthlinks{text-align:center;font-size:13px;margin:14px 0 0}.dk42auth .dkauthlinks a{text-decoration:none}.dk42auth .dkterms{display:flex;align-items:flex-start;gap:8px;font-weight:400;font-size:12px;line-height:1.5;color:#94a3b8}.dk42auth .dkterms input{width:16px;height:16px;flex:none;margin:2px 0!important;accent-color:#2563eb}.dk42auth .dkgoogle{display:flex;gap:10px;align-items:center;justify-content:center;background:#fff!important;color:#202124!important;border:1px solid #dadce0;text-decoration:none;min-height:43px;border-radius:8px;font-size:14px;font-weight:600;margin-top:14px;padding:10px}.dkgoogle svg{width:19px;height:19px;flex:none}.dk42auth .dkcode{font-size:22px!important;letter-spacing:9px;text-align:center;font-variant-numeric:tabular-nums}.dk42auth [role=status]:empty{display:none}.dk42auth [role=status]{font-size:13px}.dkaccountgroup{padding:0;overflow:hidden}.dksetting{display:flex;align-items:center;gap:12px;padding:14px 12px;border-bottom:1px solid #334155;text-decoration:none;color:inherit!important;font-size:14px}.dksetting:last-child{border-bottom:0}.dksetting svg{color:#60a5fa;flex:none}.dksetting span{flex:1}.dksetting small{color:#94a3b8}.dksetting:hover{background:#ffffff08}.dkprofilehead{margin:0;gap:12px}.dkprofilehead h2{font-size:17px}.dkprofilehead p{font-size:13px}.dkavatar{position:relative;overflow:hidden;width:52px;height:52px}.dkavatar img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;border-radius:50%}.dksoon{text-align:center;padding:26px 18px}.dksoon p{font-size:14px}.dklogout{color:#fca5a5!important}.dk42auth .dkterms a{font-size:12px}.dkcompact .b28quota{font-size:12px}.dkcompact .b28quota p{margin:3px 0}.dkcompact .b28quota .muted{display:none}.dkcompact .panel h2{font-size:15px}.dkcompact .panel label{font-size:13px}.dkcompact .panel p{font-size:13px}.dkcompact .dkmore{font-size:12px;color:#94a3b8;margin:7px 0}.dkcompact .dkmore summary{cursor:pointer}.dkcompact .dkmore p{font-size:12px}.dkcompact .dkformat{display:flex;gap:6px;margin:6px 0 10px}.dkformat button{flex:1;width:auto;min-height:40px;margin:0;background:#172b46;border:1px solid #475569;color:#93c5fd;font-size:12px;padding:6px}.dkformat button[aria-pressed=true]{border-color:#60a5fa;background:#2563eb;color:#fff}.dkformat svg{width:17px;height:17px;vertical-align:middle;margin-right:4px}.dkcompact .dkselect-native{position:absolute!important;width:1px!important;height:1px!important;opacity:0;pointer-events:none}.dkcompact .dkadvanced{margin:10px 0}.dkcompact .dkadvanced>summary{padding:9px 0;cursor:pointer;font-size:13px;color:#93c5fd}.dkcompact .dkadvanced[open]>summary{margin-bottom:6px}
@media(prefers-color-scheme:light){.dk42auth .dkterms,.dksetting small,.dkcompact .dkmore{color:#475569}.dksetting{border-color:#e2e8f0}.dksetting:hover{background:#eff6ff}.dkcompact .dkadvanced>summary{color:#1d4ed8}.dkformat button{background:#eff6ff!important;color:#1e40af!important;border-color:#cbd5e1}.dkformat button[aria-pressed=true]{background:#2563eb!important;color:white!important}.dklogout{color:#b91c1c!important}.dk42auth .dkgoogle{color:#202124!important}.dk42auth .dkeye{color:#475569}.dk42auth .dkterms a{color:#1d4ed8!important}.dkavatar{background:#2563eb!important;color:#fff!important}}
'''
_B28_CSS += _DK408_CSS
_DK408_GOOGLE='<svg viewBox="0 0 48 48" aria-hidden="true"><path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/><path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.24 5.48-4.76 7.17l7.73 6C44.42 38.02 46.98 31.88 46.98 24.55z"/><path fill="#FBBC05" d="M10.54 28.59a14.4 14.4 0 0 1 0-9.18l-7.98-6.19a24 24 0 0 0 0 21.56z"/><path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.91-5.81l-7.73-6C30.04 37.63 27.28 38.5 24 38.5c-6.26 0-11.57-4.22-13.46-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/></svg>'

def _dk408_begin(email,kind):
    token=secrets.token_urlsafe(32)
    if _acct_redis('SET',_BPRE+'flow:'+token,json.dumps({'email':email,'kind':kind,'pending_hash':_acct_hash.sha256(str(_acct_redis('GET',_dk_emailkey(email)+':pending') or '').encode()).hexdigest()}),'EX',600)!='OK': raise RuntimeError('flow')
    r=_acct_redirect(_BETA+'?mode=code',303)
    r.set_cookie(_DK408_FLOW,token,max_age=600,path=_BETA,secure=True,httponly=True,samesite='Strict')
    return r

def _dk408_flow():
    token=request.cookies.get(_DK408_FLOW,'')
    if not _acct_csrf_valid(token): return None,None
    raw=_acct_redis('GET',_BPRE+'flow:'+token)
    return token,json.loads(raw) if raw else None

def _dk408_login_done(name,version,reset=False):
    r=_beta_login_response(name,version)
    if reset: r.headers['Location']=_BETA+'/account'
    token=request.cookies.get(_DK408_FLOW,'')
    if _acct_csrf_valid(token): _acct_redis('DEL',_BPRE+'flow:'+token)
    r.delete_cookie(_DK408_FLOW,path=_BETA,secure=True,httponly=True,samesite='Strict')
    return r

# Preserve the existing route handlers and registration validation, add a dedicated
# code-verification step for reset. A new password is accepted only after proof.
_dk408_auth_old=app.view_functions['studio_beta_account']
def _dk408_auth():
    if request.method!='POST': return _dk408_auth_old()
    action=request.form.get('action','')
    if action not in ('email_code','email_reset_finish','email_resend'): return _dk408_auth_old()
    try:
        if not _beta_enabled() or not _acct_persistent() or not request.content_length or request.content_length>4096 or request.mimetype!='application/x-www-form-urlencoded' or not _beta_csrf_ok(request.form.get('csrf','')): return _beta_account_page('Güvenlik doğrulaması geçersiz.',403)
        token,flow=_dk408_flow()
        if not flow: return _beta_account_page('Kodun süresi doldu. İşlemi yeniden başlatın.',400)
        email=flow['email']; ek=_dk_emailkey(email); pending=ek+':pending'; saved=_acct_redis('GET',pending); p=json.loads(saved) if saved else None
        if int(_acct_redis('EVAL',_BRATE,1,_BPRE+'email-global',60))>30 or int(_acct_redis('EVAL',_BRATE,1,ek+':rate',600))>8: return _beta_account_page('Çok fazla deneme. Daha sonra tekrar deneyin.',429)
        if p and flow.get('pending_hash')!=_acct_hash.sha256(saved.encode()).hexdigest():return _beta_account_page('İşlemi yeniden başlatın.',409)
        if action=='email_resend':
            if int(_acct_redis('EVAL',_BRATE,1,ek+':send',60))>1:return _beta_account_page('Yeni kod için 60 saniye bekleyin.',429)
            if p and p.get('kind')==flow['kind'] and not flow.get('verified'):
                code=str(secrets.randbelow(1000000)).zfill(6); salt=secrets.token_hex(16); p.update(salt=salt,code=_acct_password(code,salt)); replacement=json.dumps(p)
                if int(_acct_redis('EVAL',"if redis.call('GET',KEYS[1])~=ARGV[1] then return 0 end; redis.call('SET',KEYS[1],ARGV[2],'EX',600); return 1",1,pending,saved,replacement))!=1:return _beta_account_page('İşlemi yeniden başlatın.',409)
                _dk_mail(email,code)
            return _dk408_begin(email,flow['kind'])
        if not p or p.get('kind')!=flow['kind']: return _beta_account_page('Kod geçersiz veya süresi dolmuş.',400)
        if action=='email_code':
            code=request.form.get('code','')
            if not re.fullmatch(r'[0-9]{6}',code) or not _acct_hmac.compare_digest(_acct_password(code,p['salt']),p['code']): return _beta_account_page('Kod geçersiz. Tekrar deneyin.',400)
            if p['kind']=='register':
                record=p['record']; name=p['name']
                if not record.get('terms_accepted_at'): return _beta_account_page('Kayıt işlemini yeniden başlatın.',400)
                lua="if redis.call('GET',KEYS[4])~=ARGV[3] or redis.call('EXISTS',KEYS[1],KEYS[3])>0 or tonumber(redis.call('GET',KEYS[2]) or '0')>=tonumber(ARGV[2]) then return 0 end; redis.call('SET',KEYS[1],ARGV[1]); redis.call('INCR',KEYS[2]); redis.call('SET',KEYS[3],ARGV[4]); redis.call('DEL',KEYS[4]); return 1"
                ok=_acct_redis('EVAL',lua,4,_beta_userkey(name),_BPRE+'count',ek,pending,json.dumps(record),_BMAX,saved,name)
                if int(ok)!=1:return _beta_account_page('Kayıt tamamlanamadı. Tekrar deneyin.',409)
                return _dk408_login_done(name,record['version'])
            # Bind verified proof to this exact pending record and this browser.
            newtoken=secrets.token_urlsafe(32); flow.update(verified=_acct_hash.sha256(saved.encode()).hexdigest())
            if _acct_redis('SET',_BPRE+'flow:'+newtoken,json.dumps(flow),'EX',600)!='OK':raise RuntimeError('flow')
            _acct_redis('DEL',_BPRE+'flow:'+token)
            r=_acct_redirect(_BETA+'?mode=newpass',303);r.set_cookie(_DK408_FLOW,newtoken,max_age=600,path=_BETA,secure=True,httponly=True,samesite='Strict');return r
        if p['kind']!='reset' or not flow.get('verified') or not _acct_hmac.compare_digest(flow['verified'],_acct_hash.sha256(saved.encode()).hexdigest()):return _beta_account_page('Önce doğrulama kodunu girin.',403)
        password=request.form.get('password','')
        if not 12<=len(password)<=128 or password!=request.form.get('repeat'):return _beta_account_page('Şifreler eşleşmeli ve en az 12 karakter olmalı.',400)
        name=_acct_redis('GET',ek); raw=_acct_redis('GET',_beta_userkey(name)) if name else None; data=json.loads(raw) if raw else None
        if not data or data.get('blocked') or data.get('email_verified') is not True or data.get('email')!=email or name!=p['name'] or data['version']!=p['version']:return _beta_account_page('İşlem geçersiz.',400)
        record=dict(data); record.update(json.loads(_beta_record(password,secrets.token_urlsafe(32))))
        lua="if redis.call('GET',KEYS[1])~=ARGV[1] or redis.call('GET',KEYS[2])~=ARGV[3] then return 0 end; redis.call('SET',KEYS[1],ARGV[2]); redis.call('DEL',KEYS[2]); return 1"
        if int(_acct_redis('EVAL',lua,2,_beta_userkey(name),pending,raw,json.dumps(record),saved))!=1:return _beta_account_page('İşlem tamamlanamadı. Yeniden deneyin.',409)
        return _dk408_login_done(name,record['version'],True)
    except Exception as exc:
        app.logger.warning('DK408 email exception=%s',type(exc).__name__);return _beta_account_page('E-posta işlemi tamamlanamadı. Tekrar deneyin.',503)
app.view_functions['studio_beta_account']=_dk408_auth

_DK408_PW_JS="""document.querySelectorAll('.dkeye').forEach(b=>b.addEventListener('click',()=>{const x=b.parentElement.querySelector('input');const show=x.type==='password';x.type=show?'text':'password';b.setAttribute('aria-label',show?'Şifreyi gizle':'Şifreyi göster');b.setAttribute('aria-pressed',String(show));b.querySelector('.eyeon').hidden=show;b.querySelector('.eyeoff').hidden=!show;}));"""

def _beta_account_page(msg='',status=200,recovery=None):
    csrf=_beta_csrf(); esc=_acct_escape; mode=request.args.get('mode','login'); token=None; flow=None
    if mode in ('code','newpass'):
        try: token,flow=_dk408_flow()
        except Exception: flow=None
        if not flow: mode='reset';msg=msg or 'İşlemi yeniden başlatın.'
        elif mode=='newpass' and not flow.get('verified'):mode='code'
    if mode not in ('login','register','reset','legacy','verify','code','newpass'):mode='login'
    def field(label,name,typ='text',extra=''):
        return '<label for="dkf-'+name+'">'+label+'</label><input id="dkf-'+name+'" name="'+name+'" type="'+typ+'" required '+extra+'>'
    def pw(label,name,existing=False):
        return '<label for="dkf-'+name+'">'+label+'</label><div class="dkwrap"><input id="dkf-'+name+'" type="password" name="'+name+'" required '+('' if existing else 'minlength="12" ')+'maxlength="128" autocomplete="'+('current-password' if existing else 'new-password')+'"><button class="dkeye" type="button" aria-label="Şifreyi göster" aria-pressed="false"><span class="eyeon">'+_DK408_ICONS['eye']+'</span><span class="eyeoff" hidden>'+_DK408_ICONS['eyeoff']+'</span></button></div>'
    email=field('E-posta','email','email','maxlength="254" autocomplete="email"')
    terms='<label class="dkterms"><input type="checkbox" name="terms" value="1" required><span><a href="/terms" target="_blank" rel="noopener">Kullanım koşullarını</a> okudum, anladım ve kabul ediyorum. <a href="/privacy" target="_blank" rel="noopener">Gizlilik ve KVKK bilgileri</a>.</span></label>'
    back='<p class="dkauthlinks"><a href="'+_BETA+'">Girişe dön</a></p>'
    google=''
    if all(_go_config()):
        if mode=='login': google='<a class="dkgoogle" href="/auth/google/start">'+_DK408_GOOGLE+' Google ile giriş yap</a>'
        if mode=='register': google='<a class="dkgoogle" href="'+_BETA+'?mode=register&amp;google=1">'+_DK408_GOOGLE+' Google ile kayıt ol</a>'
    if mode=='register':
        title='Hesap oluştur';action='email_register';label='Kod gönder';fields=field('Ad','first',extra='maxlength="80" autocomplete="given-name"')+field('Soyad','last',extra='maxlength="80" autocomplete="family-name"')+field('Kullanıcı adı','username',extra='pattern="[a-z0-9_]{3,24}" maxlength="24" autocomplete="username"')+email+pw('Şifre','password')+pw('Şifre tekrar','repeat')+terms
        if request.args.get('google')=='1' and all(_go_config()):
            panel='<main class="dk42auth"><div class="dklogo"><b>DK</b>Video</div><section class="panel"><h1>Google ile kayıt ol</h1><p role="status">'+esc(msg)+'</p><form method="post" action="/auth/google/start"><input type="hidden" name="csrf" value="'+csrf+'">'+terms+'<button class="dkgoogle" type="submit">'+_DK408_GOOGLE+' Google ile devam et</button></form>'+back+'</section></main>'
            return _beta_page(panel,status,csrf=csrf)
    elif mode=='reset':title='Şifremi unuttum';action='email_reset';label='Kod gönder';fields=email;back+='<p class="dkauthlinks"><a href="'+_BETA+'?mode=legacy">Kurtarma kodu kullan</a></p>'
    elif mode=='code':title='Doğrulama kodu';action='email_code';label='Doğrula';fields='<p class="muted">E-postanıza gönderilen 6 haneli kodu girin.</p>'+field('Kod','code',extra='class="dkcode" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="one-time-code"');back='<form method="post" action="'+_BETA+'?mode=code"><input type="hidden" name="csrf" value="'+csrf+'"><button class="secondary" name="action" value="email_resend">Kodu tekrar gönder</button></form><p class="dkauthlinks"><a href="'+_BETA+'?mode='+('register' if flow['kind']=='register' else 'reset')+'">İşlemi yeniden başlat</a></p>'
    elif mode=='newpass':title='Yeni şifre oluştur';action='email_reset_finish';label='Şifremi güncelle';fields=pw('Yeni şifre','password')+pw('Yeni şifre tekrar','repeat');back=''
    elif mode=='verify':title='Kod ile doğrula';action='email_verify';label='Doğrula';fields=email+field('6 haneli kod','code',extra='class="dkcode" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="one-time-code"')+pw('Şifre','password')+pw('Şifre tekrar','repeat')
    elif mode=='legacy':title='Kurtarma koduyla sıfırla';action='reset';label='Şifreyi güncelle';fields=field('Kullanıcı adı','username')+field('Kurtarma kodu','recovery')+pw('Yeni şifre','password')
    else:title='Hoş geldiniz';action='login';label='Giriş yap';fields=field('E-posta veya kullanıcı adı','username',extra='autocomplete="username" maxlength="254"')+pw('Şifre','password',True);back='<p class="dkauthlinks"><a href="'+_BETA+'?mode=reset">Şifremi unuttum</a></p><p class="dkauthlinks">Hesabınız yok mu? <a href="'+_BETA+'?mode=register">Hesap oluştur</a></p>'
    panel='<main class="dk42auth">'+('<a class="dkback" href="/">‹ Ana sayfa</a>' if mode in ('login','register') else '')+'<div class="dklogo"><b>DK</b>Video</div><section class="panel"><h1>'+title+'</h1><p role="status">'+esc(msg)+'</p>'
    if recovery: return _beta_page(panel+'<p>Kurtarma kodunu güvenli saklayın.</p><p style="overflow-wrap:anywhere">'+esc(recovery)+'</p><a class="download" href="'+_BETA+'/account">Hesap ayarlarına geç</a></section></main>',status,csrf=csrf)
    panel+='<form method="post" action="'+_BETA+'?mode='+mode+'"><input type="hidden" name="csrf" value="'+csrf+'">'+fields+'<button name="action" value="'+action+'">'+label+'</button></form>'+google+back+'</section></main>'
    return _beta_page(panel,status,csrf=csrf,script=_DK408_PW_JS)

# Account center: actual existing functions are linked; unavailable features are
# explicitly labeled rather than simulating purchases or data-management actions.
def _dk408_setting(title,icon,url,detail=''):
    return '<a class="dksetting" href="'+url+'">'+_DK408_ICONS[icon]+'<span>'+title+'</span>'+('<small>'+detail+'</small>' if detail else '')+'<small>›</small></a>'

def dk408_account():
    if not _beta_enabled() or not _acct_persistent():return _acct_redirect(_BETA,303)
    try:
        current=_beta_current()
        if not current:return _acct_redirect(_BETA,303)
        name,raw,data=current; csrf=_beta_csrf();esc=_acct_escape;profile=data.get('google_profile') or {}; google=bool(data.get('google_subject'))
        display=profile.get('name') or data.get('display_name') or ('Google hesabı' if google else name);email=profile.get('email') or data.get('email') or '';photo=profile.get('picture','');initials=''.join(x[0] for x in display.split()[:2]).upper()[:2] or 'DK'
        avatar='<span class="dkavatar">'+esc(initials)
        try:
            pp=_go_parse.urlsplit(photo)
            if pp.scheme=='https' and (pp.hostname or '').endswith('.googleusercontent.com') and not pp.username and not pp.password:avatar+='<img src="'+esc(photo)+'" alt="" referrerpolicy="no-referrer">'
        except ValueError:pass
        avatar+='</span>'
        remaining='Kontrol edilemedi'
        try:
            code,done,pending=map(int,_acct_redis('EVAL',_BQUOTA,2,_BPRE+'quota:'+name+':'+_studio_week().isoformat(),_beta_userkey(name),'status','',int(time.time()),raw))
            if code==1:remaining=str(max(0,5-done))+' / 5'
        except Exception:pass
        base=_BETA+'/account'; tab=request.args.get('tab',''); top='<main>'+_dk_shell(); back='<p><a href="'+base+'">‹ Hesap merkezi</a></p>'
        if tab=='profile': body=back+'<h1>Kişisel bilgiler</h1><section class="panel"><div class="dkprofilehead">'+avatar+'<div><h2>'+esc(display)+'</h2><p>'+esc(email)+'</p></div></div><div class="dkprofilerow"><span>Kullanıcı adı</span><strong>'+esc(name)+'</strong></div><div class="dkprofilerow"><span>E-posta</span><strong>'+('Doğrulandı' if data.get('email_verified') else 'Doğrulanmadı')+'</strong></div></section>'
        elif tab=='security':body=back+'<h1>Giriş ve güvenlik</h1><section class="panel"><p>'+('Google hesabıyla giriş' if google else 'E-posta veya kullanıcı adıyla giriş')+'</p>'+('<p><a href="https://myaccount.google.com/security">Google güvenlik ayarları</a></p>' if google else '')+('<p><a href="'+_BETA+'/google-link?link=1">Google hesabını bağla</a></p>' if not google and data.get('email_verified') else '')+('<p><a href="'+base+'?tab=manage">Şifreyi değiştir</a></p>' if data.get('email_verified') else '')+'</section>'
        elif tab=='privacy':body=back+'<h1>Gizlilik ve izinler</h1><section class="panel"><p><a href="/privacy">Gizlilik politikası</a></p><p><a href="/terms">Kullanım koşulları</a></p><p><a href="/contact">Veri ve hesap talepleri</a></p><p class="muted">'+('Koşul sürümü: '+esc(data['terms_version']) if data.get('terms_version') else 'Önceki üyelik')+'</p></section>'
        elif tab=='usage':body=back+'<h1>Kullanım haklarım</h1><section class="panel"><div class="dkprofilerow"><span>Mevcut paket</span><strong>FREE</strong></div><div class="dkprofilerow"><span>Haftalık video hakkı</span><strong>'+esc(remaining)+'</strong></div><a class="download" href="'+_BETA+'/plans">Paketler</a></section>'
        elif tab=='manage':body=back+'<h1>Hesabı yönet</h1><section class="panel"><p>Şifreyi değiştirmek için oturumu kapatıp e-posta doğrulaması yapın.</p><form action="'+_BETA+'/password-start" method="post"><input type="hidden" name="csrf" value="'+csrf+'"><button type="submit">Şifre değiştir</button></form><p><a href="/contact">Hesap silme veya destek talebi</a></p></section>'
        elif tab=='payments':body=back+'<h1>Ödemeler ve satın alımlar</h1><section class="panel"><p>Satın alma sistemi henüz aktif değil.</p><a href="'+_BETA+'/plans">Paketleri incele</a></section>'
        elif tab=='media':body=back+'<h1>Medya galerim</h1><section class="panel"><p>Medya galerisi henüz aktif değil.</p><a href="/?view=history">İndirme geçmişi</a></section>'
        elif tab=='preferences':body=back+'<h1>Uygulama ayarları</h1><section class="panel"><p>Tema telefonunuzun ayarına otomatik uyum sağlar.</p><a href="/">Dil seçimi ana sayfada</a></section>'
        elif tab=='notifications':body=back+'<h1>Bildirimler</h1><section class="panel"><p>Bildirim ayarları henüz aktif değil.</p></section>'
        else:
            rows=[('Kişisel bilgiler','account',base+'?tab=profile',''),('Giriş ve güvenlik','shield',base+'?tab=security',''),('Gizlilik ve izinler','shield',base+'?tab=privacy',''),('Ödemeler ve satın alımlar','card',base+'?tab=payments',''),('Paketler ve abonelikler','studio',_BETA+'/plans','FREE'),('Kullanım haklarım','chart',base+'?tab=usage',esc(remaining)),('Medya galerim','studio',base+'?tab=media',''),('Bildirimler','help',base+'?tab=notifications',''),('Dil ve uygulama ayarları','settings',base+'?tab=preferences',''),('Yardım ve destek','help','/contact',''),('Hesabı yönet','settings',base+'?tab=manage','')]
            body='<h1>Hesap merkezi</h1><section class="panel"><div class="dkprofilehead">'+avatar+'<div><h2>'+esc(display)+'</h2><p>'+esc(email)+'</p><p class="dkverified">'+('E-posta doğrulandı' if data.get('email_verified') else 'FREE üyelik')+'</p></div></div></section><section class="panel dkaccountgroup">'+''.join(_dk408_setting(*row) for row in rows)+'</section><form action="'+_BETA+'" method="post"><input type="hidden" name="csrf" value="'+csrf+'"><button class="secondary dklogout" name="action" value="logout">Çıkış yap</button></form>'
        r=_beta_page(top+body+_dk_bottom()+'</main>',csrf=csrf,script="document.querySelectorAll('.dkavatar img').forEach(i=>{const fail=()=>i.remove();i.addEventListener('error',fail);if(i.complete&&!i.naturalWidth)fail();});")
        r.headers['Content-Security-Policy']=r.headers['Content-Security-Policy'].replace("img-src blob: data: 'self';", "img-src blob: data: 'self' https://*.googleusercontent.com;").replace('img-src blob: data:;', 'img-src blob: data: https://*.googleusercontent.com;')
        return r
    except Exception as exc:app.logger.warning('DK408 account exception=%s',type(exc).__name__);return _beta_account_page('Hesap bilgileri şu an kullanılamıyor.',503)
app.view_functions['dk_account_view']=dk408_account

@app.post(_BETA+'/password-start')
def dk408_password_start():
    if not _beta_csrf_ok(request.form.get('csrf','')):return _beta_account_page('Güvenlik doğrulaması geçersiz.',403)
    current=_beta_current()
    if not current:return _acct_redirect(_BETA,303)
    token=request.cookies.get(_BSESSION,'')
    if _acct_csrf_valid(token):_acct_redis('DEL',_beta_sessionkey(token))
    r=_acct_redirect(_BETA+'?mode=reset',303);r.delete_cookie(_BSESSION,path=_BETA,secure=True,httponly=True,samesite='Strict');return r

def _dk_bottom():
    items=[('/','home','Anasayfa'),('/?view=history','history','Geçmiş'),(_BETA+'/create','studio','Stüdyo'),(_BETA+'/account','account','Hesabım')]
    active='account' if request.path.startswith(_BETA+'/account') else 'studio'
    return '<nav class="dkbottom" aria-label="Alt navigasyon">'+''.join('<a href="'+u+'"'+(' aria-current="page"' if key==active else '')+'><b>'+_DK408_ICONS[key]+'</b>'+label+'</a>' for u,key,label in items)+'</nav>'

_dk408_shell_old=_dk_shell
def _dk_shell():
    return _dk408_shell_old().replace('V40.3 BETA','V40.8 BETA').replace('aria-label="Hesabım">♙','aria-label="Hesabım">'+_DK408_ICONS['account']).replace('<a class="dklogo" href="/"><b>DK</b>Video</a>','<a class="dklogo" href="/"><img src="/pwa-icon-192.png?v=4072" alt=""><span>DKVideo</span></a>')

_dk408_page_old=_beta_page
def _beta_page(panel,status=200,script=None,csrf=None,translate=False):
    r=_dk408_page_old(panel,status,script,csrf,translate)
    if r.mimetype=='text/html':
        h=r.get_data(as_text=True)
        # reuse embedded approved logo (no extra file deployment needed)
        m=re.search(r'<link rel="icon" href="(data:image/[^\"]+)"',h)
        if m:
            logo='<img src="'+m.group(1)+'" alt="" aria-hidden="true">'
            h=h.replace('<div class="dklogo"><b>DK</b>Video</div>','<div class="dklogo">'+logo+'<span>DKVideo</span></div>')
            h=h.replace('<a class="dklogo" href="/"><b>DK</b>Video</a>','<a class="dklogo" href="/">'+logo+'<span>DKVideo</span></a>')
        r.set_data(h.replace('</head>','<meta name="color-scheme" content="light dark"></head>',1))
        r.headers['Content-Security-Policy']=r.headers.get('Content-Security-Policy','').replace('img-src blob: data:', "img-src blob: data: 'self'")
    return r

_dk408_workspace_old=_b28_workspace
def _b28_workspace(tool):
    r=make_response(_dk408_workspace_old(tool))
    if r.status_code!=200 or r.mimetype!='text/html':return r
    h=r.get_data(as_text=True)
    # Work only on markup, never replace application JavaScript or form field IDs.
    start=h.find('<body'); end=h.find('</body>',start)
    if start<0 or end<0:return r
    prefix=h[:start];body=h[start:end];suffix=h[end:]
    body=re.sub(r'<body([^>]*)>',lambda m:'<body'+(re.sub(r'class="([^\"]*)"',r'class="\1 dkcompact"',m[1]) if 'class=' in m[1] else m[1]+' class="dkcompact"')+'>',body,count=1)
    parts=re.split(r'(<script\b[^>]*>.*?</script>)',body,flags=re.S)
    for i in range(0,len(parts),2):
        x=parts[i]
        if tool!='plans':
            x=re.sub(r'(<h1>[^<]*</h1>)<p class="muted">[^<]*</p>',r'\1',x,count=1)
            # Collapse long static notes but preserve interactive messages, consent and all IDs.
            x=re.sub(r'<p class="muted">([^<]{90,})</p>',r'<details class="dkmore"><summary>Bilgi</summary><p>\1</p></details>',x)
            x=re.sub(r'<p class="b28note">([^<]+)</p>',r'<details class="dkmore"><summary>Kullanım bilgileri</summary><p>\1</p></details>',x)
            x=x.replace('<h2>Fotoğraflardan video oluştur</h2>','').replace('<h2>AI görsel oluştur · V35</h2>','')
            x=x.replace('Gerçek AI video · Yakında','AI video · Yakında')
            x=x.replace('<small>5 ortak video hakkı · Pazartesi 00.00 (Türkiye saati). Başarısız veya iptal edilen çıktılar sayılmaz.</small>', '<details class="dkmore"><summary>Kota bilgisi</summary><small>5 ortak video hakkı · Pazartesi 00.00 (Türkiye saati). Başarısız veya iptal edilen çıktılar sayılmaz.</small></details>')
        parts[i]=x
    h=prefix+''.join(parts)+suffix
    # Enhance ratio control using the actual select values; keep the select and
    # its listeners intact and do not hide it until enhancement succeeds.
    csp=r.headers.get('Content-Security-Policy','');nonce=re.search(r"'nonce-([^']+)'",csp)
    if nonce and tool in ('create','story','edit','dub','captions'):
        js="""(()=>{const q=document.getElementById('ratio')||document.getElementById('eratio');if(!q||q.tagName!=='SELECT')return;const opts=[...q.options];if(!opts.length)return;const wrap=document.createElement('div');wrap.className='dkformat';for(const o of opts){let m=o.textContent.match(/(9:16|16:9|1:1)/);if(!m)continue;let b=document.createElement('button');b.type='button';const dims={'9:16':[10,16],'16:9':[18,10],'1:1':[14,14]}[m[0]];const ns='http://www.w3.org/2000/svg',ic=document.createElementNS(ns,'svg'),rect=document.createElementNS(ns,'rect');ic.setAttribute('viewBox','0 0 24 24');rect.setAttribute('x',(24-dims[0])/2);rect.setAttribute('y',(24-dims[1])/2);rect.setAttribute('width',dims[0]);rect.setAttribute('height',dims[1]);rect.setAttribute('rx','2');rect.setAttribute('fill','none');rect.setAttribute('stroke','currentColor');rect.setAttribute('stroke-width','1.7');ic.append(rect);b.append(ic,document.createTextNode(m[0]));b.dataset.value=o.value;b.setAttribute('aria-label',o.textContent);b.onclick=()=>{q.value=o.value;q.dispatchEvent(new Event('change',{bubbles:true}));sync()};wrap.appendChild(b)}if(wrap.children.length!==opts.length)return;function sync(){for(const b of wrap.children){b.disabled=q.disabled;b.setAttribute('aria-pressed',String(b.dataset.value===q.value))}}q.insertAdjacentElement('afterend',wrap);q.classList.add('dkselect-native');q.tabIndex=-1;q.setAttribute('aria-hidden','true');q.addEventListener('change',sync);const grid=q.parentElement.parentElement;if(grid.classList.contains('grid'))grid.classList.add('dkformatgrid');new MutationObserver(sync).observe(q,{attributes:true,attributeFilter:['disabled']});sync()})();"""
        h=h.replace('</body>','<script nonce="'+nonce[1]+'">'+js+'</script></body>',1)
        if tool in ('create','story'):
            advanced_js="""(()=>{const p=document.getElementById('photos')?.closest('.panel');if(!p)return;const field=id=>p.querySelector('#'+id),label=id=>p.querySelector('label[for='+id+']');const group=(title,start,end)=>{if(!start||!end||start.parentElement!==p||end.parentElement!==p)return;let a=[],n=start;while(n){a.push(n);if(n===end)break;n=n.nextElementSibling}if(a.at(-1)!==end)return;const d=document.createElement('details'),s=document.createElement('summary');d.className='dkadvanced';s.textContent=title;d.append(s);p.insertBefore(d,start);a.forEach(x=>d.append(x))};const quality=field('quality');if(quality){let last=quality.nextElementSibling;if(!last?.classList.contains('dkmore'))last=quality;group('Kalite ve çözünürlük',label('quality'),last)}const filter=field('fxfilter');const transition=field('fxtransition');if(filter&&transition){let start=filter.closest('.grid')||label('fxfilter');let last=transition.nextElementSibling;if(!last?.classList.contains('dkmore'))last=transition;group('Efekt ve geçiş',start,last)}group('Yazı ekle',label('caption'),field('caption'));const m=field('music');const volume=field('volume');if(m&&volume){let end=volume.nextElementSibling;if(end?.tagName!=='LABEL')end=volume;group('Müzik ve ses',label('music'),end)}})();"""
            h=h.replace('</body>','<script nonce="'+nonce[1]+'">'+advanced_js+'</script></body>',1)
    r.set_data(h);return r

_B28_CSS += " .dkeye span[hidden]{display:none!important} .dk42auth .dkgoogle{color:#202124!important} @media(prefers-color-scheme:light){.dk42auth .dklogo span,.dkhead .dklogo span{color:#0f172a}.dk42auth .dkgoogle{color:#202124!important}}"

_B28_CSS += " .dkformatgrid{grid-template-columns:1fr!important} .dkformatgrid>div{min-width:0} .dkformat button{white-space:nowrap} .dkformat svg{margin-right:3px} .dk42auth .dkback{font-size:12px;text-decoration:none} .dkcompact .dkadvanced{border-top:1px solid #334155} .dkcompact .dkadvanced>summary{font-weight:600} @media(prefers-color-scheme:light){.dkcompact .dkadvanced{border-color:#cbd5e1}}"

# V40.9 — account center, neutral system theme, compact navigation.
# Account IDs and quota keys remain immutable. Profile handles are display-only.
_DK409_BASE=_BETA+'/account'
_DK409_PREFS={'complete':'Üretim tamamlandığında','quota':'Kullanım hakkı uyarıları','renew':'Haklar yenilendiğinde','security':'Güvenlik bildirimleri','updates':'Yeni özellikler','offers':'Kampanyalar ve teklifler'}
_DK409_CSS='''
:root{color-scheme:dark;--dk-bg:#212121;--dk-card:#2b2b2b;--dk-field:#303030;--dk-text:#f5f5f5;--dk-sub:#b5b5b5;--dk-line:#414141;--dk-action:#f5f5f5;--dk-action-text:#171717;--dk-hover:#383838;--dk-menu:#171717;--dk-link:#e6e6e6;--ink:var(--dk-text);--muted:var(--dk-sub);--purple:var(--dk-text)}
@media(prefers-color-scheme:light){:root{color-scheme:light;--dk-bg:#fff;--dk-card:#f7f7f7;--dk-field:#f0f0f0;--dk-text:#202020;--dk-sub:#626262;--dk-line:#d9d9d9;--dk-action:#222;--dk-action-text:#fff;--dk-hover:#e8e8e8;--dk-menu:#f7f7f7;--dk-link:#262626}}
html,body{background:var(--dk-bg)!important;color:var(--dk-text)!important;--ink:var(--dk-text);--muted:var(--dk-sub);--purple:var(--dk-text)}html{color-scheme:light dark}body{font-family:system-ui,-apple-system,sans-serif}h1,h2,h3,strong,.dklogo,.dklogo b,.dklogo span,.dkword,.brand,.brand b,.hero h1 span,.eyebrow,.label,.mainlabel,.tileicon,.dkhead .dkaccount,.dkdrawer a,.drawer .drawer-row,.drawer-row i,.drawer button,.dksetting,.dksetting svg,.dkformat svg,.dkbottom b,.nav-item i,.dkdrawer h3{color:var(--dk-text)!important;-webkit-text-fill-color:currentColor!important}h1 span{background:none!important}p,.muted,small,.note,.dkinfo,.dkmore,.dkverified,.status,.drawer-group,.version,.label,.feature p,footer,.dksetting small,.dkcompact .dkmore,.dkcompact .dkadvanced>summary{color:var(--dk-sub)!important}a,.zavix-public-links a,.dk-guide a,.dk42auth .dkterms a{color:var(--dk-link)!important;text-underline-offset:3px}header,.dkhead,.note,.dkprofilerow,.dksetting,.dkcompact .dkadvanced,.dk-guide{border-color:var(--dk-line)!important}.panel,article,.feature,.history-entry,.drawer-card,.dkaccountgroup{background:var(--dk-card)!important;color:var(--dk-text)!important;border-color:var(--dk-line)!important;box-shadow:none!important;border-radius:14px}.panel{padding:14px}.linkbox,input:not([type=checkbox]):not([type=radio]):not([type=range]),select,textarea,.choices select,.dkformat button,.tileicon{background:var(--dk-field)!important;color:var(--dk-text)!important;border-color:var(--dk-line)!important;box-shadow:none!important}input::placeholder,textarea::placeholder{color:var(--dk-sub)!important}input,select,textarea{accent-color:#777}button,.download,.plan-link,input::file-selector-button{background:var(--dk-action)!important;color:var(--dk-action-text)!important;border-color:transparent!important;box-shadow:none!important;text-decoration:none!important}button.secondary,.paste,.lang-switch,.pro-link,.dkformat button,.dkeye{background:var(--dk-field)!important;color:var(--dk-text)!important;border-color:var(--dk-line)!important}.dkformat button[aria-pressed=true]{background:var(--dk-action)!important;color:var(--dk-action-text)!important}.dkformat button[aria-pressed=true] svg{color:inherit!important}.dk42auth .dkgoogle{background:#fff!important;color:#202124!important;border:1px solid #ddd!important}.linkbox input{background:transparent!important}.linkbox svg{color:var(--dk-sub)!important}.platforms span,.platforms span:before,.platforms span:nth-child(n):before{background:none!important;color:var(--dk-text)!important;border-color:var(--dk-line)!important}.platforms span:before{background:var(--dk-field)!important}.dkbottom,.bottom-nav{background:var(--dk-bg)!important;border-color:var(--dk-line)!important;box-shadow:none!important}.dkbottom a,.dkbottom a b,.bottom-nav .nav-item,.bottom-nav .nav-item i{color:var(--dk-sub)!important;background:transparent!important}.dkbottom a[aria-current=page],.dkbottom a[aria-current=page] b,.bottom-nav .nav-item.active,.bottom-nav .nav-item.active i{color:var(--dk-text)!important;font-weight:750}.dkbottom a[aria-current=page] svg,.bottom-nav .active svg{filter:none!important}.dkbottom svg,.bottom-nav svg{filter:none!important;box-shadow:none!important}.dkdrawer,.drawer{background:var(--dk-menu)!important;color:var(--dk-text)!important;box-shadow:none!important;padding:16px!important;max-width:340px;overscroll-behavior:contain}.dkdrawer{width:min(85vw,340px);padding-top:18px!important;box-shadow:0 0 0 100vmax #0007!important}.shade{background:#0006!important;backdrop-filter:blur(3px)}.dkdrawer a,.drawer .drawer-row{display:flex;align-items:center;gap:11px;min-height:42px;padding:9px 8px!important;border:0!important;border-radius:9px!important;font-size:14px!important;font-weight:500;box-shadow:none!important;background:transparent!important}.drawer-row b{display:none}.drawer-card{background:transparent!important;border:0!important;padding:8px!important}.drawer-group,.dkdrawer h3{font-size:11px!important;text-transform:none!important;letter-spacing:0!important;margin:18px 8px 4px!important}.dkdrawer a:hover,.drawer .drawer-row:hover,.dksetting:hover{background:var(--dk-hover)!important}.drawer button,.menu-toggle,.dkmenu>summary,.dkmenu[open]>summary,.dk42auth .dkeye,.bottom-nav button{background:transparent!important;color:var(--dk-text)!important;box-shadow:none!important}.dkmenu[open]>summary{background:var(--dk-field)!important}.dkmenu>summary{font-size:0}.dkmenu>summary span{display:block;width:23px;height:14px;margin:auto;border-top:2px solid currentColor;border-bottom:2px solid currentColor}.dkmenu[open]>summary:after{font-size:26px}.dk409-search{width:100%;margin:12px 0 4px;padding:9px!important;border-radius:12px!important}.dk409-menufoot{display:flex;gap:8px;align-items:center;position:sticky;bottom:0;background:var(--dk-menu);padding:10px 0 4px;border-top:1px solid var(--dk-line);margin-top:14px}.dk409-menufoot a,.dk409-menufoot button{border-radius:24px!important;background:var(--dk-field)!important;flex:1;text-align:center;justify-content:center;font-size:12px!important}.dk409-menufoot svg,.dkdrawer a svg,.drawer-row svg{width:20px;height:20px;flex:none}.dk409-menufoot a:first-child{background:var(--dk-action)!important;color:var(--dk-action-text)!important}.dk409-menufoot a:first-child svg{color:inherit!important}.dkdrawer .dk-guide a,.drawer .dk-guide a{padding-left:22px!important}.dk-guide{border:0!important}.dk-guide summary{padding:9px 8px!important}.dk409-group{display:grid;gap:8px}.dk409-group a,.dk409-group button{min-height:44px}.dk409-form{display:grid;gap:8px}.dk409-form label{margin:4px 0 0}.dk409-form input,.dk409-form textarea{width:100%;box-sizing:border-box}.dk409-form button{margin:8px 0 0;min-height:42px}.dk409-form textarea{min-height:88px}.dk409-switch{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:9px 0;border-bottom:1px solid var(--dk-line);font-size:14px}.dk409-switch input{width:20px!important;height:20px!important;margin:0!important;flex:none}.dk409-bar{height:8px;border-radius:9px;background:var(--dk-line);overflow:hidden;margin:14px 0}.dk409-bar i{height:100%;display:block;background:var(--dk-text);border-radius:9px}.dk409-tag{font-size:12px;color:var(--dk-sub);border:1px solid var(--dk-line);border-radius:20px;padding:4px 8px;display:inline-block}.dk409-back{font-size:13px;text-decoration:none}.dk409-status:empty{display:none}.dk409-status{padding:10px;background:var(--dk-field);border-radius:9px}.dkavatar{position:relative;overflow:hidden;background:var(--dk-field)!important;color:var(--dk-text)!important}.dkavatar img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;border-radius:50%}.dk409-row{display:flex;justify-content:space-between;gap:12px;align-items:center;padding:10px 0;border-bottom:1px solid var(--dk-line);overflow-wrap:anywhere}.dk409-row:last-child{border:0}.dk409-row strong{max-width:65%;text-align:right}.dk409-actions{display:flex;flex-wrap:wrap;gap:8px}.dk409-actions a{display:inline-block;padding:9px 12px;border-radius:9px;background:var(--dk-field);text-decoration:none}.dk409-danger{color:var(--dk-text)!important;border:1px solid var(--dk-line)!important;background:transparent!important}.dk409-form .dkwrap input{padding-right:48px!important}.dk409-form .dkeye{color:var(--dk-text)!important}.dk409-form .dkeye svg{width:20px;height:20px}.dk409-form .dkeye [hidden]{display:none!important}.dk409-form [type=checkbox]{accent-color:#777}.dk409-menufoot a[hidden],.dkdrawer [hidden],.drawer [hidden]{display:none!important}.dk409-summary{cursor:pointer;padding:8px 0}.dk409-plan h2{display:flex;align-items:center;justify-content:space-between;gap:8px}.dk409-plan p{font-size:14px;margin:8px 0}.dk409-note{font-size:12px}.dk409-profilephoto{max-width:100%;width:100%}.dk409-menufoot .dk409-close{flex:0}.dk409-status{font-size:14px}.progress,.progress:after{background:var(--dk-line)!important}.progress:after{background:var(--dk-text)!important}:focus-visible{outline:2px solid var(--dk-sub)!important;outline-offset:2px!important}body main{padding-bottom:max(105px,calc(85px + env(safe-area-inset-bottom)))}.drawer:not([hidden]){animation:dk409-in .17s ease-out}.dkmenu[open] .dkdrawer{animation:dk409-in .17s ease-out}@keyframes dk409-in{from{transform:translateX(-16px);opacity:.6}to{transform:translateX(0);opacity:1}}@media(prefers-reduced-motion:reduce){.drawer:not([hidden]),.dkmenu[open] .dkdrawer{animation:none}}.hero h1 span+span{margin-left:.22em!important}.dklogo img,.brand img{object-fit:contain}.dk42auth .dklogo img{width:42px;height:42px;vertical-align:middle;margin-right:8px}.dk42auth .dklogo{color:var(--dk-text)!important}.dk42auth .dklogo span{color:var(--dk-text)!important}.dk409-form button:disabled{opacity:.55}.dk409-legalfooter{font-size:12px;margin-top:12px}.dk409-empty{padding:16px 4px;text-align:center;color:var(--dk-sub)}
'''
# Attach one visual layer to public HTML, so index.html, legal.py, PWA and all
# existing Studio tools keep their original functionality and routes.
_DK409_MENU_JS=r'''(()=>{const d=document.querySelector('.dkdrawer,#drawer');if(!d)return;let q=d.querySelector('.dk409-search');if(!q){q=document.createElement('input');q.type='search';q.className='dk409-search';q.placeholder='Menüde ara';q.setAttribute('aria-label','Menüde ara');const top=d.querySelector('.drawer-head')||d.firstElementChild;if(top)top.after(q);else d.prepend(q)}const links=[...d.querySelectorAll('a,.drawer-row')];q.addEventListener('input',()=>{const term=q.value.trim().toLocaleLowerCase('tr');links.forEach(a=>{if(!a.closest('.dk409-menufoot'))a.hidden=!!term&&!a.textContent.toLocaleLowerCase('tr').includes(term)});if(term)d.querySelectorAll('details').forEach(x=>{x.open=true})});const foot=document.createElement('div');foot.className='dk409-menufoot';for(const [title,url] of [['＋ Yeni proje','/studio-beta/create'],['Ayarlar','/studio-beta/account?tab=preferences'],['Hesabım','/studio-beta/account']]){const a=document.createElement('a');a.href=url;a.textContent=title;foot.append(a)}d.append(foot);if(d.classList.contains('dkdrawer')){document.addEventListener('keydown',e=>{if(e.key==='Escape')d.closest('details').open=false})}const m=matchMedia('(prefers-color-scheme: dark)');const theme=()=>{const tag=document.querySelector('meta[name=theme-color]');if(tag)tag.content=m.matches?'#212121':'#ffffff'};theme();m.addEventListener?.('change',theme)})();'''
_DK409_EN={'Hesap merkezi':'Account center','Kişisel bilgiler':'Personal information','Giriş ve güvenlik':'Login and security','Gizlilik ve izinler':'Privacy and permissions','Ödemeler ve satın alımlar':'Payments and purchases','Paketler ve abonelikler':'Plans and subscriptions','Kullanım haklarım':'Usage allowance','Medya galerim':'Media gallery','Bildirimler':'Notifications','Dil ve uygulama ayarları':'Language and app settings','Yardım ve destek':'Help and support','Hesabı yönet':'Manage account','Çıkış yap':'Log out','Anasayfa':'Home','Ana sayfa':'Home','Geçmiş':'History','Stüdyo':'Studio','Hesabım':'Account','Görünen ad':'Display name','Profil kullanıcı adı':'Profile username','Kaydet':'Save','E-posta':'Email','Doğrulandı':'Verified','Doğrulanmadı':'Not verified','Google ile doğrulandı':'Verified by Google','Dil':'Language','Türkçe':'Turkish','İngilizce':'English','Telefon teması':'System theme','Otomatik':'Automatic','Sürüm':'Version','Uygulamayı yükle':'Install app','‹ Hesap merkezi':'‹ Account center','Mevcut paket':'Current plan','Haftalık video hakkı':'Weekly video allowance','Kalan':'Remaining','Kullanılan':'Used','Yenilenme':'Renews','Paketleri incele':'View plans','Aktif paket':'Active plan','Çok yakında':'Coming soon','Gizlilik politikası':'Privacy policy','Kullanım koşulları':'Terms of use','Verilerimi indir':'Download my data','Tüm cihazlardan çıkış':'Sign out all devices','Şifre değiştir':'Change password','Yeni şifre':'New password','Yeni şifre tekrar':'Repeat new password','Kod gönder':'Send code','Doğrulama kodu':'Verification code','Giriş yöntemi':'Sign-in method','Google hesabı':'Google account','E-posta ve şifre':'Email and password','Google güvenlik ayarları':'Google security settings','Hesap talepleri':'Account requests','İletişim':'Contact','Destek talebi':'Support request','Talep gönder':'Send request','Talep türü':'Request type','Mesajınız':'Your message','Menüde ara':'Search menu','Ayarlar':'Settings','＋ Yeni proje':'＋ New project','Video indir':'Download video','MP3 indir':'Download MP3','Fotoğraftan video':'Photo to video','Metinden video':'Text to video','Seslendirme':'Voiceover','Altyazı':'Captions','Video düzenleme':'Video editing','Çeviri ve dublaj':'Translation and dubbing','AI görsel oluştur':'Create AI image','Sosyal medya rehberi':'Social media guide','Üretim tamamlandığında':'When creation finishes','Kullanım hakkı uyarıları':'Usage alerts','Haklar yenilendiğinde':'Allowance renewed','Güvenlik bildirimleri':'Security alerts','Yeni özellikler':'New features','Kampanyalar ve teklifler':'Offers','Profil fotoğrafı':'Profile photo','Baş harfler':'Initials','Google fotoğrafı':'Google photo','Fotoğraf yükle':'Upload photo','Hesap bilgileri':'Account details','İndirme geçmişi':'Download history','Hesap silme talebi':'Account deletion request','Hesap dondurma talebi':'Account deactivation request','E-posta değişikliği talebi':'Email change request','Geri bildirim':'Feedback'}
_DK409_LANG_JS='''(()=>{const dict='''+json.dumps(_DK409_EN,ensure_ascii=False)+''';let lang='tr';try{lang=localStorage.getItem('zavix-language')||((navigator.language||'tr').startsWith('tr')?'tr':'en')}catch{}const s=document.querySelector('#dk409-language');if(s){s.value=lang;s.addEventListener('change',()=>{try{localStorage.setItem('zavix-language',s.value)}catch{}location.reload()})}if(lang!=='en')return;document.documentElement.lang='en';const nodes=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;while(n=nodes.nextNode()){if(n.parentElement.closest('script,style,textarea'))continue;const t=n.nodeValue.trim();if(dict[t])n.nodeValue=n.nodeValue.replace(t,dict[t])}document.querySelectorAll('[placeholder],[aria-label]').forEach(el=>{for(const a of ['placeholder','aria-label']){const v=el.getAttribute(a);if(dict[v])el.setAttribute(a,dict[v])}})})();'''
@app.after_request
def dk409_public_theme(r):
    path=request.path
    if not (path=='/' or path in ('/privacy','/terms','/contact') or path.startswith(_BETA) or path in ('/auth/google/callback','/auth/android/start','/auth/android/redeem')):return r
    if r.mimetype!='text/html' or r.direct_passthrough:return r
    h=r.get_data(as_text=True)
    if '</head>' not in h or '</body>' not in h:return r
    h=h.replace('</head>','<style id="dk409-theme">'+_DK409_CSS+('main p,main li,article p,article li{font-size:13px!important;line-height:1.65!important}main h1{font-size:23px!important}main h2{font-size:16px!important}' if path in ('/privacy','/terms','/contact') else '')+'</style></head>',1)
    h=re.sub(r'(<meta name="theme-color" content=")[^"]+(")',r'\g<1>#212121\2',h)
    csp=r.headers.get('Content-Security-Policy','');nonce=re.search(r"'nonce-([^']+)'",csp)
    if nonce or not csp:
        js=_DK409_MENU_JS+('' if path=='/' else _DK409_LANG_JS)
        h=h.replace('</body>','<script'+(' nonce="'+nonce[1]+'"' if nonce else '')+'>'+js+'</script></body>',1)
    h=h.replace('V40.8 BETA','V40.10.5 BETA').replace('V40.7.1 BETA','V40.10.5 BETA')
    r.set_data(h);return r

def _dk409_save(name,raw,data):
    if int(_acct_redis('EVAL',_BRESET,1,_beta_userkey(name),raw,json.dumps(data,separators=(',',':'),ensure_ascii=False)))!=1:raise ValueError('conflict')

def _dk409_verified(data):
    # Existing Google profiles are only saved after validated OIDC userinfo.
    # Do not equate Google verification with a local password-reset index.
    gp=data.get('google_profile') or {}; email=_dk_email(gp.get('email',''))
    if data.get('email_verified') is True and _dk_email(data.get('email','')):return data['email'],'Doğrulandı'
    if data.get('google_subject') and email:return email,'Google ile doğrulandı'
    return data.get('email') or email,'Doğrulanmadı'

def _dk409_row(label,value):return '<div class="dk409-row"><span>'+_acct_escape(str(label))+'</span><strong>'+_acct_escape(str(value))+'</strong></div>'
def _dk409_form(csrf,action,body,button='Kaydet'):
    return '<form class="dk409-form" method="post" action="'+_DK409_BASE+'/action"><input type="hidden" name="csrf" value="'+csrf+'"><input type="hidden" name="action" value="'+action+'">'+body+'<button type="submit">'+button+'</button></form>'
def _dk409_input(label,name,value='',extra=''):
    return '<label for="dk409-'+name+'">'+label+'</label><input id="dk409-'+name+'" name="'+name+'" value="'+_acct_escape(str(value))+'" '+extra+'>'
def _dk409_password(label,name):
    return '<label for="dk409-'+name+'">'+label+'</label><div class="dkwrap"><input id="dk409-'+name+'" type="password" name="'+name+'" required minlength="12" maxlength="128" autocomplete="new-password"><button class="dkeye" type="button" aria-label="Şifreyi göster" aria-pressed="false"><span class="eyeon">'+_DK408_ICONS['eye']+'</span><span class="eyeoff" hidden>'+_DK408_ICONS['eyeoff']+'</span></button></div>'
def _dk409_link(title,url):return '<a href="'+url+'">'+title+'</a>'
def _dk409_quota(name,raw):
    try:
        code,done,pending=map(int,_acct_redis('EVAL',_BQUOTA,2,_BPRE+'quota:'+name+':'+_studio_week().isoformat(),_beta_userkey(name),'status','',int(time.time()),raw))
        if code==1:return max(0,min(5,done)),max(0,min(5-done,pending))
    except Exception:pass
    return None,None

def _dk409_account(msg='',status=200,tab=None):
    if not _beta_enabled() or not _acct_persistent():return _acct_redirect(_BETA,303)
    try:
        cur=_beta_current()
        if not cur:return _acct_redirect(_BETA,303)
        name,raw,data=cur;csrf=_beta_csrf();esc=_acct_escape;gp=data.get('google_profile') or {}; google=bool(data.get('google_subject'))
        tab=tab if tab is not None else request.args.get('tab','');email,verified=_dk409_verified(data);display=data.get('profile_name') or gp.get('name') or data.get('display_name') or ('Google hesabı' if google else name);handle=data.get('profile_handle') or ('' if google and name.startswith('g_') else name)
        photo=data.get('profile_photo','');choice=data.get('profile_photo_mode','google' if google else 'initials');initials=''.join(x[0] for x in display.split()[:2]).upper()[:2] or 'DK';avatar='<span class="dkavatar">'+esc(initials)
        if choice=='custom' and photo.startswith('data:image/jpeg;base64,'):avatar+='<img src="'+esc(photo)+'" alt="">'
        elif choice=='google':
            p=_go_parse.urlsplit(gp.get('picture',''))
            if p.scheme=='https' and (p.hostname or '').endswith('.googleusercontent.com') and not p.username and not p.password:avatar+='<img src="'+esc(gp['picture'])+'" alt="" referrerpolicy="no-referrer">'
        avatar+='</span>';done,pending=_dk409_quota(name,raw);remaining='—' if done is None else str(5-done)+' / 5';base=_DK409_BASE;back='<p><a class="dk409-back" href="'+base+'">‹ Hesap merkezi</a></p>';note='<p class="dk409-status" role="status">'+esc(msg)+'</p>' if msg else ''
        title='Hesap merkezi';body='';js=_DK408_PW_JS+"document.querySelectorAll('.dkavatar img').forEach(i=>{const fail=()=>i.remove();i.addEventListener('error',fail);if(i.complete&&!i.naturalWidth)fail()});"
        if tab=='profile':
            title='Kişisel bilgiler';body='<section class="panel"><div class="dkprofilehead">'+avatar+'<div><h2>'+esc(display)+'</h2><p>'+esc(email)+'</p></div></div>'+_dk409_row('E-posta',verified)+_dk409_form(csrf,'profile',_dk409_input('Görünen ad','display',display,'required maxlength="80" autocomplete="name"')+_dk409_input('Profil kullanıcı adı','handle',handle,'maxlength="24" pattern="[a-zA-Z0-9_]{3,24}"')+'<p class="dk409-note">Profil adı giriş bilgilerinizi değiştirmez.</p><label for="dk409-photo-mode">Profil fotoğrafı</label><select id="dk409-photo-mode" name="photo_mode">'+''.join('<option value="'+k+'"'+(' selected' if choice==k else '')+'>'+v+'</option>' for k,v in [('initials','Baş harfler'),('google','Google fotoğrafı'),('custom','Fotoğraf yükle')] if k!='google' or google)+'</select><input type="file" id="dk409-photo-file" accept="image/jpeg,image/png,image/webp" aria-label="Fotoğraf yükle"><input type="hidden" name="photo" id="dk409-photo">')+'</section>'
            js+=r'''const f=document.getElementById('dk409-photo-file');f?.addEventListener('change',async()=>{const file=f.files[0];if(!file)return;const form=f.closest('form'),b=form.querySelector('button[type=submit]');b.disabled=true;try{if(file.size>10000000)throw Error();const im=await createImageBitmap(file),c=document.createElement('canvas');c.width=c.height=128;const s=Math.min(im.width,im.height);c.getContext('2d').drawImage(im,(im.width-s)/2,(im.height-s)/2,s,s,0,0,128,128);im.close();document.getElementById('dk409-photo').value=c.toDataURL('image/jpeg',.78);document.getElementById('dk409-photo-mode').value='custom'}catch{alert('Fotoğraf okunamadı. Başka bir dosya seçin.');f.value=''}finally{b.disabled=false}});'''
        elif tab in ('security','sessions','logins'):
            title={'security':'Giriş ve güvenlik','sessions':'Açık oturumlar','logins':'Giriş geçmişi'}[tab]
            body=_dk40102_security(tab,name,data,csrf,google,verified)
        elif tab=='privacy':
            title='Gizlilik ve izinler';body='<section class="panel dk409-group">'+_dk408_setting('Gizlilik politikası','shield','/privacy')+_dk408_setting('Kullanım koşulları','shield','/terms')+_dk408_setting('Verilerimi indir','account',base+'/export')+_dk408_setting('Veri ve hesap talepleri','help',base+'?tab=support')+'</section><section class="panel"><h2>Onay bilgileri</h2>'+_dk409_row('Koşul sürümü',data.get('terms_version') or 'Kayıtlı değil')+_dk409_row('Onay tarihi',_acct_dt.fromtimestamp(int(data['terms_accepted_at']),_acct_tz(_acct_delta(hours=3))).strftime('%d.%m.%Y %H:%M') if data.get('terms_accepted_at') else 'Kayıtlı değil')+'<p class="dk409-note">Gizlilik metni ve kişisel veri talepleri için yukarıdaki bağlantıları kullanın.</p></section>'
        elif tab=='payments':
            title='Ödemeler ve satın alımlar';body='<section class="panel"><h2>Çok yakında</h2><p>Ödeme, fatura ve satın alma geçmişi sistemleri henüz aktif değil. Ücret alınmıyor.</p>'+_dk409_link('Paketleri incele',_BETA+'/plans')+'</section>'
        elif tab=='usage':
            title='Kullanım haklarım';body='<section class="panel">'+_dk409_row('Mevcut paket','FREE')+_dk409_row('Kalan',remaining)+_dk409_row('Kullanılan','—' if done is None else str(done)+' / 5')+('<div class="dk409-bar" role="progressbar" aria-label="Kullanılan video hakkı" aria-valuemin="0" aria-valuemax="5" aria-valuenow="'+str(done)+'"><i style="width:'+str(done*20)+'%"></i></div>' if done is not None else '')+_dk409_row('Yenilenme',(_studio_week()+_acct_delta(days=7)).strftime('%d.%m.%Y')+' · 00.00')+'<p class="dk409-note">Başarısız ve iptal edilen video üretimleri sayılmaz. Görsel ve indirme hakları için yeni paketler henüz belirlenmedi.</p>'+_dk409_link('Paketleri incele',_BETA+'/plans')+'</section>'
        elif tab=='media':
            title='Medya galerim';body='<section class="panel"><h2>İndirme geçmişi</h2><p class="dk409-note">Bu cihazdaki indirme geçmişini görebilirsiniz. Kalıcı medya arşivi ve tekrar indirme henüz aktif değil.</p>'+_dk409_link('İndirme geçmişi','/?view=history')+'</section>'
        elif tab=='notifications':
            title='Bildirimler';body=_dk40102_notifications(data,csrf)+_dk40102_reply_notices(name)
        elif tab=='preferences':
            title='Dil ve uygulama ayarları';body='<section class="panel"><label for="dk409-language">Dil</label><select id="dk409-language"><option value="tr">Türkçe</option><option value="en">İngilizce</option></select>'+_dk409_row('Telefon teması','Otomatik')+_dk409_row('Sürüm','V40.10.5 BETA')+'<p class="dk409-note">Dil tercihi bu tarayıcıda kaydedilir. Bazı Stüdyo ve sistem mesajları henüz tamamen çevrilmemiştir.</p><p>'+_dk409_link('Uygulamayı yükle','/?install=1')+'</p></section>'
        elif tab=='support':
            title='Yardım ve destek';body=_dk40102_support_page(name,data,csrf)
        elif tab=='terms':
            title='Kullanım koşulları';body=_dk40102_terms_form(csrf)
        elif tab=='manage':
            title='Hesabı yönet';body='<section class="panel"><h2>Şifre değiştir</h2>'
            if email and verified!='Doğrulanmadı':
                body+=_dk409_form(csrf,'password_send','<p class="dk409-note">Doğrulama kodu kayıtlı e-postanıza gönderilir. Diğer oturumlar geçersiz kılınır.</p>','Kod gönder')+_dk409_form(csrf,'password_change',_dk409_input('Doğrulama kodu','code','','required inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="one-time-code"')+_dk409_password('Yeni şifre','password')+_dk409_password('Yeni şifre tekrar','repeat'),'Şifre değiştir')
            else:body+='<p>Doğrulanmış e-posta gerekli. Destek ile iletişime geçin.</p>'
            body+='</section><section class="panel"><h2>Hesap talepleri</h2><p class="dk409-note">E-posta değişikliği, hesabı dondurma ve silme talepleri destek üzerinden değerlendirilir; otomatik silme henüz aktif değildir.</p>'+_dk409_link('Destek talebi',base+'?tab=support')+'</section>'
        else:
            rows=[('Kişisel bilgiler','account',base+'?tab=profile',''),('Giriş ve güvenlik','shield',base+'?tab=security',''),('Gizlilik ve izinler','shield',base+'?tab=privacy',''),('Ödemeler ve satın alımlar','card',base+'?tab=payments',''),('Paketler ve abonelikler','studio',_BETA+'/plans','FREE'),('Kullanım haklarım','chart',base+'?tab=usage',remaining),('Medya galerim','studio',base+'?tab=media',''),('Bildirimler','help',base+'?tab=notifications',''),('Dil ve uygulama ayarları','settings',base+'?tab=preferences',''),('Yardım ve destek','help',base+'?tab=support',''),('Hesabı yönet','settings',base+'?tab=manage','')]
            body='<section class="panel"><div class="dkprofilehead">'+avatar+'<div><h2>'+esc(display)+'</h2><p>'+esc(email)+'</p><p class="dkverified">FREE · '+esc(verified)+'</p></div></div></section><section class="panel dkaccountgroup">'+''.join(_dk408_setting(*row) for row in rows)+'</section><form action="'+_BETA+'" method="post"><input type="hidden" name="csrf" value="'+csrf+'"><button class="secondary dklogout" name="action" value="logout">Çıkış yap</button></form>'
        r=_beta_page('<main>'+_dk_shell()+(back if tab else '')+'<h1>'+title+'</h1>'+note+body+_dk_bottom()+'</main>',status,csrf=csrf,script=js)
        r.headers['Content-Security-Policy']=re.sub(r'img-src ([^;]+);',lambda m:'img-src '+m[1]+' https://*.googleusercontent.com;',r.headers['Content-Security-Policy'],count=1)
        return r
    except Exception as exc:
        app.logger.warning('DK409 account exception=%s',type(exc).__name__);return _beta_account_page('Hesap bilgileri şu an kullanılamıyor.',503)

_DK409_SUPPORT={'bug':'Hata bildirimi','feedback':'Geri bildirim','rights':'Telif hakkı bildirimi','privacy':'Kişisel veri talebi','delete':'Hesap silme talebi','freeze':'Hesap dondurma talebi','email':'E-posta değişikliği talebi','refund':'İade ve ödeme desteği','other':'Diğer'}
app.view_functions['dk_account_view']=_dk409_account

@app.post(_DK409_BASE+'/action')
def dk409_account_action():
    if not request.content_length or request.content_length>50000 or request.mimetype!='application/x-www-form-urlencoded' or not _beta_csrf_ok(request.form.get('csrf','')):return _dk409_account('Güvenlik doğrulaması geçersiz.',403)
    tab='';action=request.form.get('action','')
    try:
        cur=_beta_current()
        if not cur:return _acct_redirect(_BETA,303)
        name,raw,data=cur;email,verified=_dk409_verified(data)
        if int(_acct_redis('EVAL',_BRATE,1,_BPRE+'dk409:action:'+name,60))>12:return _dk409_account('Çok fazla istek. Tekrar deneyin.',429)
        if action=='profile':
            tab='profile';display=request.form.get('display','').strip();handle=request.form.get('handle','').strip().lower();choice=request.form.get('photo_mode','');photo=request.form.get('photo','')
            if not 1<=len(display)<=80 or (handle and not re.fullmatch('[a-z0-9_]{3,24}',handle)) or choice not in ('initials','google','custom'):return _dk409_account('Profil bilgilerini kontrol edin.',400,tab)
            if choice=='google' and not data.get('google_subject'):return _dk409_account('Google hesabı bağlı değil.',400,tab)
            if photo:
                import base64
                if not photo.startswith('data:image/jpeg;base64,') or len(photo)>24000:return _dk409_account('Fotoğraf çok büyük veya geçersiz.',400,tab)
                buf=base64.b64decode(photo.split(',',1)[1],validate=True)
                if not buf.startswith(b'\xff\xd8\xff') or not buf.endswith(b'\xff\xd9'):return _dk409_account('Fotoğraf geçersiz.',400,tab)
                data['profile_photo']=photo
            if choice=='custom' and not data.get('profile_photo'):return _dk409_account('Önce fotoğraf seçin.',400,tab)
            if choice!='custom':data.pop('profile_photo',None)
            data.update(profile_name=display,profile_handle=handle,profile_photo_mode=choice);_dk409_save(name,raw,data)
        elif action=='notifications':
            tab='notifications';data['notification_prefs']={k:request.form.get(k)=='1' for k in _DK409_PREFS};sound=request.form.get('sound','standard');data['notification_sound']=sound if sound in ('silent','short','standard','soft') else 'standard';data['notification_vibration']=request.form.get('vibration')=='1';_dk409_save(name,raw,data)
        elif action=='revoke':
            tab='security'
            if request.form.get('confirm')!='1':return _dk409_account('Onay gerekli.',400,tab)
            data['version']=secrets.token_hex(16);_dk409_save(name,raw,data);r=_beta_login_response(name,data['version']);r.headers['Location']=_DK409_BASE+'?tab=security';return r
        elif action in ('password_send','password_change'):
            tab='manage';email=_dk_email(email or '')
            if not email or verified=='Doğrulanmadı':return _dk409_account('Doğrulanmış e-posta gerekli.',403,tab)
            ek=_dk_emailkey(email);owner=_acct_redis('GET',ek)
            if owner and owner!=name:return _dk409_account('Bu e-posta başka bir hesaba bağlı. Destek ile iletişime geçin.',409,tab)
            token=request.cookies.get(_BSESSION,'');key=_BPRE+'dk409:password:'+_acct_hash.sha256(token.encode()).hexdigest()
            if action=='password_send':
                if int(_acct_redis('EVAL',_BRATE,1,_BPRE+'dk409:pw-send:'+name,60))>1:return _dk409_account('Yeni kod için 60 saniye bekleyin.',429,tab)
                code=str(secrets.randbelow(1000000)).zfill(6);salt=secrets.token_hex(16);p=json.dumps({'email':email,'version':data['version'],'salt':salt,'hash':_acct_password(code,salt)})
                if _acct_redis('SET',key,p,'EX',600)!='OK':raise RuntimeError('code')
                try:_dk_mail(email,code)
                except Exception:_acct_redis('DEL',key);raise
                return _dk409_account('Doğrulama kodu gönderildi.',200,tab)
            if int(_acct_redis('EVAL',_BRATE,1,_BPRE+'dk409:pw-try:'+name,600))>6:return _dk409_account('Çok fazla deneme. Daha sonra tekrar deneyin.',429,tab)
            p_raw=_acct_redis('GET',key);p=json.loads(p_raw) if p_raw else {};code=request.form.get('code','');pw=request.form.get('password','')
            if not p or p.get('version')!=data['version'] or p.get('email')!=email or not re.fullmatch('[0-9]{6}',code) or not _acct_hmac.compare_digest(_acct_password(code,p['salt']),p['hash']):return _dk409_account('Kod yanlış veya süresi dolmuş.',400,tab)
            if not 12<=len(pw)<=128 or pw!=request.form.get('repeat'):return _dk409_account('Şifreler eşleşmeli ve en az 12 karakter olmalı.',400,tab)
            # Preserve existing recovery hash, account identity, quota and profile.
            salt=secrets.token_hex(16);data.update(salt=salt,hash=_acct_password(pw,salt),version=secrets.token_hex(16),email=email,email_verified=True)
            lua="if redis.call('GET',KEYS[1])~=ARGV[1] or redis.call('GET',KEYS[2])~=ARGV[2] then return 0 end; local e=redis.call('GET',KEYS[3]); if e and e~=ARGV[3] then return 0 end; redis.call('SET',KEYS[1],ARGV[4]); redis.call('SET',KEYS[3],ARGV[3]); redis.call('DEL',KEYS[2]); return 1"
            if int(_acct_redis('EVAL',lua,3,_beta_userkey(name),key,ek,raw,p_raw,name,json.dumps(data,separators=(',',':'))))!=1:return _dk409_account('İşlem çakıştı. Tekrar deneyin.',409,tab)
            r=_beta_login_response(name,data['version']);r.headers['Location']=_DK409_BASE+'?tab=security';return r
        elif action=='support':
            tab='support';kind=request.form.get('kind','');message=request.form.get('message','').strip();dest=_dk_email(os.getenv('ZAVIX_CONTACT_EMAIL',''));sender=_dk_email(os.getenv('BREVO_SENDER_EMAIL',''));api=os.getenv('BREVO_API_KEY','').strip()
            if kind not in _DK409_SUPPORT or not 5<=len(message)<=1000:return _dk409_account('Talep bilgilerini kontrol edin.',400,tab)
            if not dest or not sender or not api:return _dk409_account('Destek gönderimi henüz yapılandırılmadı. İletişim adresini kullanın.',503,tab)
            if int(_acct_redis('EVAL',_BRATE,1,_BPRE+'dk409:support:'+name,3600))>3:return _dk409_account('Saatlik destek talebi sınırı doldu.',429,tab)
            ticket='DK-'+secrets.token_hex(4).upper();payload={'sender':{'name':'DKVideo','email':sender},'to':[{'email':dest}],'subject':ticket+' · '+_DK409_SUPPORT[kind],'textContent':'Talep: '+ticket+'\nHesap: '+name+'\nE-posta: '+str(email)+'\n\n'+message}
            with _go_http.urlopen(_go_http.Request('https://api.brevo.com/v3/smtp/email',data=json.dumps(payload).encode(),headers={'api-key':api,'Content-Type':'application/json','Accept':'application/json'}),timeout=12) as response:result=json.loads(response.read(65536))
            if not result.get('messageId'):raise RuntimeError('support mail')
            data['support_requests']=(data.get('support_requests',[])+[{'id':ticket,'kind':kind,'at':int(time.time())}])[-15:];_dk409_save(name,raw,data)
        else:return _dk409_account('Geçersiz işlem.',400)
        return _dk409_account('Kaydedildi.' if action!='support' else 'Talebiniz destek adresine iletildi.',200,tab)
    except Exception as exc:
        app.logger.warning('DK409 action exception=%s',type(exc).__name__);return _dk409_account('İşlem tamamlanamadı. Tekrar deneyin.',503,tab)

@app.get(_DK409_BASE+'/export')
def dk409_export():
    try:
        cur=_beta_current()
        if not cur:return _acct_redirect(_BETA,303)
        name,raw,data=cur;done,pending=_dk409_quota(name,raw)
        # Explicit allowlist: never expose auth hashes, recovery tokens or session keys.
        out={k:data[k] for k in ('email','email_verified','display_name','profile_name','profile_handle','profile_photo_mode','profile_photo','terms_version','terms_accepted_at','notification_prefs','notification_sound','notification_vibration','support_requests') if k in data};out['google_profile']={k:v for k,v in (data.get('google_profile') or {}).items() if k in ('name','email','picture')};out['weekly_usage']={'used':done,'week':_studio_week().isoformat()}
        return Response(json.dumps(out,ensure_ascii=False,indent=2),mimetype='application/json',headers={'Content-Disposition':'attachment; filename="dkvideo-account.json"','Cache-Control':'no-store, private'})
    except Exception:return _dk409_account('Veriler şu an alınamıyor.',503,'privacy')

_dk409_login_previous=_beta_login_response
def _beta_login_response(name,version,recovery=None):
    r=_dk409_login_previous(name,version,recovery)
    try:_acct_redis('LPUSH',_BPRE+'dk409:log:'+name,int(time.time()));_acct_redis('LTRIM',_BPRE+'dk409:log:'+name,0,9)
    except Exception:pass
    return r

_dk409_workspace_previous=_b28_workspace
def _b28_workspace(tool):
    if tool!='plans':return _dk409_workspace_previous(tool)
    try:
        cur=_beta_current()
        if not cur:return _acct_redirect(_BETA,303)
        csrf=_beta_csrf();body='<main>'+_dk_shell()+'<p><a class="dk409-back" href="'+_DK409_BASE+'">‹ Hesap merkezi</a></p><h1>Paketler ve abonelikler</h1><section class="panel dk409-plan"><h2>DKVideo FREE <span class="dk409-tag">Aktif paket</span></h2><p>Ücretsiz BETA</p><p>✓ Haftalık 5 video hakkı</p><p>✓ HD / Full HD / deneysel 4K</p></section><section class="panel dk409-plan"><h2>DKVideo PRO <span class="dk409-tag">Çok yakında</span></h2><p>Genişletilmiş kullanım hakları ve premium araçlar.</p><p>Fiyat ve paket içeriği henüz kesinleşmedi.</p></section><section class="panel dk409-plan"><h2>Ek kullanım hakları</h2><p>Çok yakında</p></section>'+_dk_bottom()+'</main>'
        return _beta_page(body,csrf=csrf)
    except Exception:return _beta_account_page('Paketler şu an kullanılamıyor.',503)
_dk409_bottom_previous=_dk_bottom
def _dk_bottom():
    h=_dk409_bottom_previous()
    if request.path==_BETA+'/plans':h=h.replace(' aria-current="page"','').replace('href="'+_DK409_BASE+'"','href="'+_DK409_BASE+'" aria-current="page"')
    return h

# Final neutral overrides for legacy selectors and password eye placement.
_DK409_CSS+='''
.dk409-form .dkwrap{position:relative}.dk409-form .dkeye{position:absolute;right:0;top:0;width:44px!important;height:44px;min-height:0;margin:0;padding:10px;background:transparent!important;border:0!important}.dk409-form .dkwrap input{min-height:44px}.dkaccountgroup{padding:0!important}.dk42auth .dkterms input{accent-color:#777!important}.dk42auth .dkterms a,.dk42auth .dkback,.dk409-back,.dk-guide a{color:var(--dk-link)!important}.dk42auth .dkgoogle{color:#202124!important}.dk409-form .dk409-switch input{width:20px!important}.dkbottom .dkactive,.dkbottom a[aria-current=page] svg,.bottom-nav .nav-item.active svg{color:var(--dk-text)!important}.drawer .drawer-row i,.drawer .drawer-row svg,.drawer .drawer-row span,.dkdrawer a svg{color:var(--dk-text)!important}.drawer .plan-link,.drawer-card .plan-link{background:var(--dk-field)!important;color:var(--dk-text)!important}.dk409-menufoot a:first-child{color:var(--dk-action-text)!important}.dkdrawer .dk409-menufoot a,.drawer .dk409-menufoot a{border-radius:24px!important;min-height:40px;background:var(--dk-field)!important}.dkdrawer .dk409-menufoot a:first-child,.drawer .dk409-menufoot a:first-child{background:var(--dk-action)!important;color:var(--dk-action-text)!important}.dklogo,.dkhead .dklogo span,.dk42auth .dklogo span{color:var(--dk-text)!important}.dklogout{color:var(--dk-text)!important}.dkcompact .dkformat button[aria-pressed=true]{background:var(--dk-action)!important;color:var(--dk-action-text)!important}.dkcompact .dkformat button[aria-pressed=true] svg{color:inherit!important}.dkcompact .dkformat button{background:var(--dk-field)!important;color:var(--dk-text)!important}.dkcompact .dkformat button[aria-pressed=true]{background:var(--dk-action)!important;color:var(--dk-action-text)!important}.dkavatar{background:var(--dk-field)!important;color:var(--dk-text)!important}.dk409-menufoot{padding-bottom:max(5px,env(safe-area-inset-bottom))}.dkdrawer a[hidden],.drawer .drawer-row[hidden]{display:none!important}.dkdrawer a svg,.drawer-row svg{width:20px;height:20px;stroke:currentColor}.dk409-form button:disabled{cursor:wait}.dk409-form select{width:100%}.dk409-form label[for=dk409-photo-mode]{margin-top:12px}#pwa-hint{color:var(--dk-text)!important}.dk409-row .dkverified{color:var(--dk-text)!important}
'''
_DK409_MENU_JS+=r'''(()=>{const d=document.querySelector('.dkdrawer,#drawer');if(d){const paths={home:'M3 10 12 3l9 7v10H15v-7H9v7H3z',download:'M12 3v12m-5-5 5 5 5-5M4 20h16',music:'M9 18V5l12-2v13M9 18a3 3 0 1 1-3-3h3m12 1a3 3 0 1 1-3-3h3',history:'M3 12a9 9 0 1 0 3-7M3 4v6h6m3-3v5l4 3',film:'M4 4h16v16H4zM8 4v16m8-16v16M4 9h4m8 0h4M4 15h4m8 0h4',text:'M5 4h14v16H5zM8 8h8m-8 4h8m-8 4h5',mic:'M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0zM5 11v1a7 7 0 0 0 14 0v-1M12 19v3m-4 0h8',captions:'M3 5h18v14H3zM6 10h5m2 0h5M6 14h3m2 0h7',scissors:'M5 5a3 3 0 1 0 0 6 3 3 0 0 0 0-6m0 8a3 3 0 1 0 0 6 3 3 0 0 0 0-6m3-4 13 9M8 15 21 6',translate:'M3 5h11M8 3v2m4 0c0 5-3 9-8 11m1-8c1 3 4 6 8 7m1 5 4-10 4 10m-7-3h6',image:'M3 4h18v16H3zM7 15l4-4 3 3 2-2 5 5M8 8h.01',account:'M12 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8M4 21v-2a8 8 0 0 1 16 0v2z',plans:'M12 3 22 9 12 15 2 9zm-10 10 10 6 10-6m-20 4 10 6 10-6',settings:'M12 3v3m0 12v3M3 12h3m12 0h3M5 5l2 2m10 10 2 2M19 5l-2 2M7 17l-2 2M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8',help:'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20m-3-13a3 3 0 1 1 4 3c-1 .5-1 1-1 2m0 3h.01'};const match=a=>{const p=a.getAttribute('href')||a.id||'';return p==='/'||p==='drawer-home'?'home':p.includes('view=video')||p==='drawer-video'?'download':p.includes('mp3')?'music':p.includes('history')?'history':p.includes('/create')?'film':p.includes('/story')?'text':p.includes('/voice')?'mic':p.includes('/captions')?'captions':p.includes('/edit')?'scissors':p.includes('/dub')?'translate':p.includes('/image')?'image':p.includes('/plans')?'plans':p.includes('preferences')?'settings':p.includes('/account')?'account':p.includes('help')?'help':null};for(const a of d.querySelectorAll('a,.drawer-row')){if(a.closest('.dk409-menufoot')||a.querySelector('svg'))continue;const k=match(a);if(!k)continue;const i=a.querySelector('i');const s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('viewBox','0 0 24 24');s.setAttribute('fill','none');s.setAttribute('stroke','currentColor');s.setAttribute('stroke-width','1.7');s.setAttribute('stroke-linecap','round');s.setAttribute('stroke-linejoin','round');s.setAttribute('aria-hidden','true');const path=document.createElementNS(s.namespaceURI,'path');path.setAttribute('d',paths[k]);s.append(path);if(i)i.replaceWith(s);else{const label=a.textContent.trim().replace(/^[⌂↓♫◷▧▤♩▣✂◎✧♙◇]\s*/,'');a.textContent='';const span=document.createElement('span');span.textContent=label;a.append(s,span)}}}if(location.pathname==='/'&&new URLSearchParams(location.search).get('install')==='1'){const b=document.getElementById('drawer-install');if(b){const d=document.getElementById('drawer');const m=document.getElementById('menu-open');if(d?.hidden)m?.click();b.scrollIntoView({block:'center'});b.focus()}}})();'''
# Keep the installed logo, but update the manifest's neutral default colors.
try:
    import pwa as _dk409_pwa
    _dk409_pwa.MANIFEST.update(background_color='#212121',theme_color='#212121')
except Exception:pass

# V40.10 — presentation-only refinement; existing forms, IDs, API and account state retained.
_DK_GUIDE_PLATFORMS['youtube']='YouTube'
def _dk4010_guide(platform,topic):
    if platform not in _DK_GUIDE_PLATFORMS or topic not in _DK_GUIDE_TOPICS:
        return _beta_page('<main><h1>Rehber bulunamadı</h1><a href="/">Anasayfa</a></main>',404)
    title=_DK_GUIDE_TOPICS[topic][0]
    return _beta_page('<main>'+_dk_shell()+'<h1>'+_DK_GUIDE_PLATFORMS[platform]+' · '+title+'</h1><section class="panel dksoon"><h2>Çok yakında</h2><p>Bu özellik üzerinde çalışmalarımız devam ediyor. Geliştirme süreci tamamlandığında kullanıma sunulacaktır.</p></section>'+_dk_bottom()+'</main>')
app.view_functions['dk42_guide']=_dk4010_guide

_DK409_CSS += '''
@media(prefers-color-scheme:dark){:root{--dk-bg:#000;--dk-card:#262626;--dk-field:#333;--dk-menu:#171717;--dk-line:#404040;--dk-hover:#333;--dk-text:#f5f5f5;--dk-sub:#bdbdbd;--dk-action:#fff;--dk-action-text:#111}}
@media(prefers-color-scheme:light){:root{--dk-bg:#fff;--dk-card:#f2f2f2;--dk-field:#e8e8e8;--dk-menu:#f7f7f7;--dk-line:#d6d6d6}}
main>header,.dkhead{position:sticky;top:0;z-index:30;background:var(--dk-bg)!important;min-height:58px;padding:8px 0!important;box-shadow:none!important}main{overflow:visible!important}html{scroll-padding-top:76px} .dkhead .dkaccount{display:none!important}.dkbottom,.bottom-nav{z-index:31}.dkdrawer,.drawer{z-index:100!important}.dkmenu[open]>summary{z-index:101!important}.dkmenu[open] .dkdrawer{padding-top:18px!important}.shade{z-index:99!important}.dkhead:has(.dkmenu[open]){z-index:105}.drawer-head{position:sticky;top:0;background:var(--dk-menu);z-index:2;padding:5px 0}.dk409-menufoot{z-index:2}.dk409-menufoot a{min-height:40px!important}.dk4010-guide summary{display:flex;align-items:center;gap:10px;cursor:pointer;list-style:none;font-size:14px;padding:9px 8px;min-height:42px}.dk4010-guide summary::-webkit-details-marker{display:none}.dk4010-guide summary:after{content:'⌄';margin-left:auto}.dk4010-guide[open]>summary:after{content:'⌃'}.dk4010-guide a{padding-left:38px!important}.dk4010-brandicon{width:24px;height:24px;flex:none;display:inline-block;vertical-align:middle}.platforms span:before,.platforms span:nth-child(n):before{display:none!important}.platforms span .dk4010-brandicon{width:42px;height:42px;display:block;margin:0 auto 3px}.platforms span{gap:4px!important}.platforms .unavailable{opacity:.8}.dk4010-tools .panel{padding:12px!important;margin:8px 0!important;border:0!important}.dk4010-tools h1{font-size:22px;margin:14px 0 9px}.dk4010-tools h2{font-size:15px;margin:8px 0}.dk4010-tools label{font-size:13px}.dk4010-tools .dkformat{display:flex!important;flex-wrap:wrap!important;gap:6px!important;justify-content:flex-start!important}.dk4010-tools .dkformat button{width:auto!important;flex:0 0 auto!important;min-height:36px!important;height:36px!important;min-width:60px!important;padding:5px 9px!important;font-size:12px!important;line-height:1!important;border-radius:8px!important;display:inline-flex!important;align-items:center!important;justify-content:center!important;gap:3px!important}.dk4010-tools .dkformat svg{width:15px!important;height:15px!important;margin:0!important}.dk4010-tools .dkmore,.dk4010-tools .dkinfo{margin:5px 0!important;font-size:12px}.dk4010-tools .dkadvanced{padding:6px 0!important;margin:2px 0!important}.dk4010-quota{font-size:11px!important;text-align:center!important;color:var(--dk-sub)!important;margin:7px 0 2px!important;background:transparent!important;border:0!important;padding:0!important}.dk4010-quota p{font-size:11px!important;margin:3px 0!important}.dk4010-compact-info{font-size:11px!important;margin:8px 0;color:var(--dk-sub)!important}.dk4010-compact-info summary{cursor:pointer}.dk4010-compact-info p{font-size:12px}.dk4010-tools .dk4010-opt{display:flex;align-items:center;justify-content:space-between;gap:10px}.dk4010-tools .dk4010-opt input{appearance:none;width:34px!important;height:20px!important;border-radius:20px!important;background:var(--dk-line)!important;position:relative;flex:none;cursor:pointer}.dk4010-opt input:after{content:'';position:absolute;top:3px;left:3px;width:14px;height:14px;border-radius:50%;background:var(--dk-sub)}.dk4010-opt input:checked:after{left:17px;background:var(--dk-text)}.dk4010-opt input:checked{outline:1px solid var(--dk-sub)}.dk4010-tools .b28tiles{display:none!important}.dk4010-tools .dk4010-consent-note{font-size:11px!important;text-align:center;margin:5px 0;color:var(--dk-sub)!important}
'''
# Inline platform symbols, so no CDN, external tracking or extra upload is needed.
_DK4010_BRANDS={
 'TikTok':'<svg class="dk4010-brandicon" viewBox="0 0 48 48" aria-hidden="true"><rect width="48" height="48" rx="12" fill="#090909"/><path d="M26 9h6c0 5 3 8 8 9v6c-4 0-7-1-9-3v12a10 10 0 1 1-10-10h2v6h-2a4 4 0 1 0 4 4V9z" fill="#25f4ee" transform="translate(-1 1)"/><path d="M26 9h6c0 5 3 8 8 9v6c-4 0-7-1-9-3v12a10 10 0 1 1-10-10h2v6h-2a4 4 0 1 0 4 4V9z" fill="#fe2c55" transform="translate(1 0)"/><path d="M26 9h6c0 5 3 8 8 9v6c-4 0-7-1-9-3v12a10 10 0 1 1-10-10h2v6h-2a4 4 0 1 0 4 4V9z" fill="white"/></svg>',
 'Instagram':'<svg class="dk4010-brandicon" viewBox="0 0 48 48" aria-hidden="true"><defs><radialGradient id="dkigGRAD" cx=".25" cy="1" r="1.1"><stop stop-color="#ffdc80"/><stop offset=".38" stop-color="#f77737"/><stop offset=".65" stop-color="#c13584"/><stop offset="1" stop-color="#5851db"/></radialGradient></defs><rect width="48" height="48" rx="12" fill="url(#dkigGRAD)"/><rect x="10" y="10" width="28" height="28" rx="8" fill="none" stroke="white" stroke-width="3"/><circle cx="24" cy="24" r="7" stroke="white" stroke-width="3" fill="none"/><circle cx="33" cy="15" r="2" fill="white"/></svg>',
 'X':'<svg class="dk4010-brandicon" viewBox="0 0 48 48" aria-hidden="true"><rect width="48" height="48" rx="12" fill="#080808"/><path fill="white" d="M12 10h8l8 11 9-11h3L29 23l11 15h-8L23 26 13 38h-4l12-14L12 10zm5 3 17 22h2L19 13z"/></svg>',
 'YouTube':'<svg class="dk4010-brandicon" viewBox="0 0 48 48" aria-hidden="true"><rect x="3" y="9" width="42" height="30" rx="9" fill="#ff0033"/><path d="M20 16v16l13-8z" fill="white"/></svg>'}
_DK4010_PRE_JS='''(()=>{const logos='''+json.dumps(_DK4010_BRANDS,ensure_ascii=False)+''';const en=(()=>{try{return (localStorage.getItem('zavix-language')||navigator.language||'tr').startsWith('en')}catch{return false}})();let serial=0;function icon(name){const t=document.createElement('template');t.innerHTML=logos[name].replaceAll('dkigGRAD','dkigGRAD'+(++serial));return t.content.firstElementChild}const d=document.querySelector('.dkdrawer,#drawer');if(d){let marker=[...d.querySelectorAll('h3')].find(x=>/sosyal medya rehberi|social media guide/i.test(x.textContent));if(!marker){marker=document.createElement('h3');marker.className='drawer-group';marker.textContent=en?'Social media guide':'Sosyal medya rehberi';d.append(marker)}d.querySelectorAll('.dk-guide').forEach(x=>x.remove());let prev=marker;const topics=[['followers','Takipçi artırma','Grow followers'],['views','İzlenme artırma','Increase views'],['likes','Beğeni artırma','Increase likes'],['discovery','Keşfet ve etkileşim','Discovery and engagement'],['times','Paylaşım saatleri','Posting times']];for(const name of Object.keys(logos)){const el=document.createElement('details');el.className='dk-guide dk4010-guide';const sum=document.createElement('summary');sum.append(icon(name),document.createTextNode(name));el.append(sum);for(const [key,tr,eng] of topics){const a=document.createElement('a');a.className='drawer-row';a.href='/studio-beta/guide/'+name.toLowerCase()+'/'+key;a.textContent=en?eng:tr;el.append(a)}prev.after(el);prev=el}for(const a of d.querySelectorAll('a[href="/studio-beta/account"]'))a.remove()}for(const p of document.querySelectorAll('.platforms span')){const name=Object.keys(logos).find(x=>p.textContent.trim().startsWith(x));if(name&&!p.querySelector('svg'))p.prepend(icon(name))}})();'''
_DK4010_POST_JS=r'''(()=>{const d=document.querySelector('.dkdrawer,#drawer');if(d){d.querySelectorAll('a[href="/studio-beta/account"]').forEach(a=>a.remove());d.querySelectorAll('.dk409-menufoot a').forEach(a=>{if(a.getAttribute('href')==='/studio-beta/account')a.remove()})}document.querySelectorAll('.dkhead .dkaccount').forEach(a=>a.remove());const m=matchMedia('(prefers-color-scheme:dark)');function theme(){const t=document.querySelector('meta[name=theme-color]');if(t)t.content=m.matches?'#000000':'#ffffff'}theme();m.addEventListener?.('change',theme);const tool=location.pathname.split('/').filter(Boolean).pop();if(!['create','story','voice','captions','edit','dub','image'].includes(tool))return;document.body.classList.add('dk4010-tools');const by=id=>document.getElementById(id);const en=document.documentElement.lang==='en'||(()=>{try{return localStorage.getItem('zavix-language')==='en'}catch{return false}})();const text=(tr,eng)=>en?eng:tr;const target=by(({create:'create',story:'create',voice:'aigen',captions:'export',edit:'export',dub:'export',image:'imgo'})[tool]);const q=by('exportQuotaStatus'),panel=q?.closest('.panel');if(q&&panel&&target&&!panel.classList.contains('dkhidden')){const wrap=document.createElement('div');wrap.className='dk4010-quota';wrap.append(q);target.after(wrap);panel.hidden=true;panel.style.setProperty('display','none','important')}if(tool==='image'&&target){const q=by('imquota');if(q){q.classList.add('dk4010-quota');target.after(q)}const cost=by('imcost'),hist=by('imhistory');if(cost||hist){const details=document.createElement('details');details.className='dk4010-compact-info';const s=document.createElement('summary');s.textContent=text('Üretim bilgileri','Generation information');details.append(s);q?.after(details);for(const x of [cost,hist])if(x)details.append(x)}}
// Keep genuine user-controlled options, but display as compact switches.
for(const id of ['repeat','keepaudio','dubcaps']){const e=by(id);if(e&&!e.hidden&&e.type==='checkbox')e.closest('label')?.classList.add('dk4010-opt')}
// Group static long explanations without touching live status, error messages or form fields.
for(const p of document.querySelectorAll('main .panel p:not([id]):not([role]):not([class])')){if(p.closest('details,form')||p.querySelector('a,button,input,select,textarea,img,video,audio')||p.textContent.trim().length<100)continue;const det=document.createElement('details');det.className='dk4010-compact-info';const s=document.createElement('summary');s.textContent=text('Bilgi','Information');p.before(det);det.append(s,p)}for(const det of document.querySelectorAll('details.dkinfo,details.dkmore,details.dkadvanced'))det.open=false;
})();'''
_DK409_MENU_JS=_DK4010_PRE_JS+_DK409_MENU_JS+_DK4010_POST_JS
# Update the existing response layer's version text and browser/PWA default theme.
try:
    _dk409_pwa.MANIFEST.update(background_color='#000000',theme_color='#000000')
except Exception:pass
_DK409_CSS += '''.dkdrawer [hidden],.drawer [hidden]{display:none!important}.dk4010-tools .dkformat button[aria-pressed=true]{color:var(--dk-action-text)!important}.dk4010-tools .dkformat button[aria-pressed=true] svg{stroke:currentColor!important}'''
_DK409_MENU_JS += r'''(()=>{if(location.pathname!=='/studio-beta/image')return;const q=document.getElementById('imsize');if(!q||q.tagName!=='SELECT')return;const wrap=document.createElement('div');wrap.className='dkformat';const map={original:['Orijinal','Original'],portrait:['9:16','9:16'],landscape:['16:9','16:9'],square:['1:1','1:1']};const en=(()=>{try{return localStorage.getItem('zavix-language')==='en'}catch{return false}})();const sync=()=>{for(const b of wrap.children)b.setAttribute('aria-pressed',String(b.dataset.value===q.value))};for(const o of q.options){const b=document.createElement('button');b.type='button';b.dataset.value=o.value;b.textContent=map[o.value]?.[en?1:0]||o.textContent;b.addEventListener('click',()=>{q.value=o.value;q.dispatchEvent(new Event('change',{bubbles:true}));sync()});wrap.append(b)}if(wrap.childElementCount){q.after(wrap);q.hidden=true;q.style.setProperty('display','none','important');q.addEventListener('change',sync);sync()}})();'''
# Preserve the logo if the existing language switch replaces platform label text.
_DK409_MENU_JS += r'''(()=>{const p=document.querySelector('.platforms .unavailable');const svg=p?.querySelector('.dk4010-brandicon');if(p&&svg)new MutationObserver(()=>{if(!p.querySelector('.dk4010-brandicon'))p.prepend(svg.cloneNode(true))}).observe(p,{childList:true})})();'''

# V40.10.1 — drawer layout fixes and guest downloader terms acknowledgement.
# Existing account IDs, routes, Studio authorization and quotas remain unchanged.
_DK409_CSS += '''
.dkdrawer,.drawer{width:min(86vw,340px)!important;max-width:340px!important;overflow-y:auto!important;overflow-x:hidden!important;padding:0 16px 18px!important;box-sizing:border-box;overscroll-behavior:contain;scrollbar-width:thin}
.dkdrawer [hidden],.drawer [hidden]{display:none!important}.dkdrawer .dk409-menufoot,.drawer .dk409-menufoot{display:none!important}.dkdrawer>strong{display:none!important}
.dkmenu[open]>summary{position:fixed!important;top:10px!important;left:calc(min(86vw,340px) - 54px)!important;width:40px!important;height:40px!important;min-height:0!important;padding:0!important;line-height:40px!important;z-index:102!important;background:transparent!important;margin:0!important;box-shadow:none!important}.dkmenu[open]>summary:after{font-size:24px!important}.dkmenu[open]>summary span{display:none!important}
.dk40101-head,.drawer .drawer-head{position:sticky!important;top:0!important;background:var(--dk-menu)!important;z-index:2!important;display:flex;align-items:center;justify-content:space-between;gap:12px;height:56px;margin:0!important;padding:0!important;font-size:19px!important;font-weight:750;flex:none}.dk40101-head{padding-right:52px!important}.drawer #menu-close{height:36px!important;width:36px!important;min-height:0!important;padding:0!important;margin:0!important;line-height:1;font-size:24px!important;border:0!important;background:transparent!important;box-shadow:none!important}
.dkdrawer .dk409-search,.drawer .dk409-search{margin:4px 0 10px!important;height:40px!important;min-height:0!important;font-size:14px!important}.dk40101-pro{display:flex!important;align-items:center!important;justify-content:flex-start!important;gap:10px!important;width:100%!important;min-height:42px!important;margin:8px 0!important;text-align:left!important;text-decoration:none!important;background:var(--dk-field)!important;padding:8px!important;border-radius:9px!important}.dk40101-pro svg,.drawer-card svg,.dkdrawer a svg,.drawer .drawer-row svg{width:20px!important;height:20px!important;max-width:20px!important;max-height:20px!important;flex:0 0 20px!important;display:inline-block!important}.dk40101-pro span{flex:1;min-width:0}.dk40101-pro .dk40101-arrow{flex:0 0 auto;color:var(--dk-sub)}
.dkdrawer .dk4010-guide,.drawer .dk4010-guide{position:static!important;width:auto!important;max-width:100%!important;display:block;margin:0!important;overflow:visible!important;border:0!important}.dkdrawer .dk4010-guide>summary,.drawer .dk4010-guide>summary{position:static!important;inset:auto!important;z-index:auto!important;display:flex!important;align-items:center!important;gap:10px!important;justify-content:flex-start!important;min-height:42px!important;width:100%!important;height:auto!important;text-align:left!important;font-size:14px!important;line-height:1.4!important;background:transparent!important;border:0!important;margin:0!important;padding:8px!important;list-style:none!important;box-shadow:none!important}.dkdrawer .dk4010-guide>summary:after,.drawer .dk4010-guide>summary:after{content:'⌄'!important;position:static!important;margin-left:auto!important;font-size:14px!important}.dkdrawer .dk4010-guide[open]>summary:after,.drawer .dk4010-guide[open]>summary:after{content:'⌃'!important}.dk4010-guide>summary svg{width:24px!important;height:24px!important;max-width:24px!important;max-height:24px!important;flex:none!important}.dk4010-guide:not([open])>a{display:none!important}.dk4010-guide[open]>a:not([hidden]){display:flex!important;padding-left:36px!important;font-size:13px!important}.dk40101-social{padding:0 0 max(12px,env(safe-area-inset-bottom));margin-top:12px!important}.dk40101-social h3{margin:14px 8px 6px!important}.dkdrawer a,.drawer a{text-decoration:none!important}.dkdrawer .dkinfo,.drawer .version{display:none!important}
body.dk40101-open .dkhead>.dklogo,body.dk40101-open .dkhead>.dkaccount,body.dk40101-open main>header>.brand,body.dk40101-open main>header>.header-tools{visibility:hidden!important}body.dk40101-open .dkbottom,body.dk40101-open .bottom-nav{visibility:hidden!important}body.dk40101-open{overflow:hidden!important}.dkmenu[open] .dkdrawer{z-index:101!important}.dkhead:has(.dkmenu[open]){z-index:105!important}
.dk40101-consent{border:1px solid var(--dk-line);border-radius:16px;background:var(--dk-card);color:var(--dk-text);padding:20px;width:min(92vw,420px);max-height:85vh;overflow:auto;box-sizing:border-box;z-index:1000}.dk40101-consent::backdrop{background:#0009;backdrop-filter:blur(3px)}.dk40101-consent h2{font-size:19px;margin:0 0 10px}.dk40101-consent p{font-size:13px;margin:8px 0;line-height:1.5}.dk40101-consent label{display:flex;align-items:flex-start;gap:10px;font-size:13px;margin:16px 0}.dk40101-consent input[type=checkbox]{width:19px!important;height:19px!important;flex:none;margin:2px 0!important;accent-color:#777}.dk40101-consent button{display:block;width:100%;margin:8px 0 0!important;min-height:42px!important}.dk40101-consent .secondary{background:transparent!important;color:var(--dk-text)!important}.dk40101-consent .dk40101-error{color:var(--dk-text)!important;font-size:12px}.dkbottom svg,.bottom-nav svg{stroke:currentColor!important;filter:none!important}
'''
# Rebuild only drawer presentation after the existing scripts have run. Keep existing
# homepage menu buttons and their handlers; guides are independent native details.
_DK409_MENU_JS += r'''(()=>{const d=document.querySelector('.dkdrawer,#drawer');if(!d)return;const en=()=>{try{return (localStorage.getItem('zavix-language')||navigator.language||'tr').startsWith('en')}catch{return false}};const tr=(a,b)=>en()?b:a;const logos='''+json.dumps(_DK4010_BRANDS,ensure_ascii=False)+r''';const topics=[['followers','Takipçi artırma','Grow followers'],['views','İzlenme artırma','Increase views'],['likes','Beğeni artırma','Increase likes'],['discovery','Keşfet ve etkileşim','Discovery and engagement'],['times','Paylaşım saatleri','Posting times']];d.querySelectorAll('.dk409-menufoot,.drawer-card,.dk-guide,.dk40101-social').forEach(e=>e.remove());for(const h of d.querySelectorAll('h3'))if(/sosyal medya rehberi|social media guide/i.test(h.textContent.trim()))h.remove();for(const p of d.querySelectorAll('.version,.dkinfo'))if(/V40\./i.test(p.textContent))p.remove();let head=d.querySelector('.drawer-head');if(!head){head=document.createElement('div');head.className='dk40101-head';head.textContent='DKVideo';d.prepend(head)}let q=d.querySelector('.dk409-search');if(q){const replacement=q.cloneNode(true);q.replaceWith(replacement);q=replacement}else{q=document.createElement('input');q.type='search';q.className='dk409-search'}q.placeholder=tr('Menüde ara','Search menu');q.setAttribute('aria-label',q.placeholder);head.after(q);const plans=[...d.querySelectorAll('a[href="/studio-beta/plans"]')];const pro=plans.shift()||document.createElement('a');plans.forEach(a=>a.remove());pro.className='dk40101-pro';pro.href='/studio-beta/plans';pro.replaceChildren();const temp=document.createElement('template');temp.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M12 3 3 9l9 12 9-12zM3 9h18"/></svg>';const label=document.createElement('span');label.textContent='DKVideo PRO';const arrow=document.createElement('span');arrow.className='dk40101-arrow';arrow.textContent='›';pro.append(temp.content.firstElementChild,label,arrow);q.after(pro);for(const h of d.querySelectorAll('h3'))if(/^(Hesap|Hesap ve ayarlar|Account|Account and settings)$/i.test(h.textContent.trim())&&(!h.nextElementSibling||h.nextElementSibling.tagName==='H3'))h.remove();const sec=document.createElement('section');sec.className='dk40101-social';const title=document.createElement('h3');title.textContent=tr('Sosyal medya rehberi','Social media guide');sec.append(title);let i=0;for(const [name,svg] of Object.entries(logos)){const el=document.createElement('details');el.className='dk-guide dk4010-guide';const sum=document.createElement('summary');const t=document.createElement('template');t.innerHTML=svg.replaceAll('dkigGRAD','dk40101ig'+(++i));sum.append(t.content.firstElementChild,document.createTextNode(name));el.append(sum);for(const [slug,txt,eng] of topics){const a=document.createElement('a');a.className='drawer-row';a.href='/studio-beta/guide/'+name.toLowerCase()+'/'+slug;a.textContent=tr(txt,eng);el.append(a)}sec.append(el)}d.append(sec);const rows=[...d.querySelectorAll('a,.drawer-row')].filter(e=>!e.closest('.dk40101-social'));q.addEventListener('input',()=>{const term=q.value.trim().toLocaleLowerCase(en()?'en':'tr');const matches=x=>x.toLocaleLowerCase(en()?'en':'tr').includes(term);for(const e of rows)e.hidden=!!term&&!matches(e.textContent);for(const detail of sec.querySelectorAll('details')){const full=matches(detail.querySelector('summary').textContent);let found=false;for(const a of detail.querySelectorAll('a')){a.hidden=!!term&&!full&&!matches(a.textContent);if(!a.hidden)found=true}detail.hidden=!!term&&!found;if(term&&!detail.hidden)detail.open=true;else if(!term)detail.open=false}});const outer=d.closest('.dkmenu');const sync=()=>document.body.classList.toggle('dk40101-open',outer?outer.open:!d.hidden);if(outer){outer.addEventListener('toggle',sync);document.addEventListener('click',e=>{if(outer.open&&!outer.contains(e.target))outer.open=false});}else new MutationObserver(sync).observe(d,{attributes:true,attributeFilter:['hidden']});sync();document.addEventListener('keydown',e=>{if(e.key==='Escape'){if(outer)outer.open=false;else document.getElementById('menu-close')?.click()}})})();'''
# Guest acceptance: no personal identity, phone number, IMEI, GPS, content URLs or
# submitted media collected. Consent expires after 30 days. The optional IP log
# must be enabled explicitly after reviewing the privacy notice/legal basis.
from flask import jsonify as _dk40101_json
import ipaddress as _dk40101_ipaddress
_DK40101_VERSION='2026-12-05-site-v2'
_DK40101_COOKIE='__Host-dkvideo_guest_terms'
_DK40101_PREFIX='zavix:guest:terms:v2:'
_DK40101_TTL=30*86400
_DK40101_LOG_TTL=7*86400

def _dk40101_ip_enabled():
    return os.getenv('DKVIDEO_SECURITY_IP_LOG','0')=='1'

def _dk40101_ip():
    # Render's Cloudflare edge overwrites CF-Connecting-IP. Never use arbitrary
    # X-Forwarded-For entries. Outside Render, record only the direct peer.
    raw=request.headers.get('CF-Connecting-IP','') if request.host.split(':')[0].lower() in ('dkvideo.onrender.com','zavix.onrender.com') else (request.remote_addr or '')
    try:return str(_dk40101_ipaddress.ip_address(raw.strip()))
    except ValueError:return None

def _dk40101_device():
    ua=request.headers.get('User-Agent','')[:512].lower()
    return {'device':'mobile' if ('mobile' in ua or 'android' in ua or 'iphone' in ua) else 'desktop_or_tablet','os':next((x for x in ('android','iphone','ipad','windows','mac os','linux') if x in ua),'other'),'browser':next((x for x in ('edg','opr','samsungbrowser','firefox','chrome','safari') if x in ua),'other')}

def _dk40101_token_key():
    token=request.cookies.get(_DK40101_COOKIE,'')
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}',token):return None
    return _DK40101_PREFIX+_acct_hash.sha256(token.encode('ascii')).hexdigest()

def _dk40101_read():
    key=_dk40101_token_key()
    if not key:return None
    raw=_acct_redis('GET',key)
    if not raw:return None
    data=json.loads(raw)
    return key if data.get('version')==_DK40101_VERSION and data.get('accepted') is True else None

def _dk40101_reply(**kwargs):
    r=_dk40101_json(**kwargs);r.headers['Cache-Control']='no-store, private';return r

@app.route('/guest-terms',methods=['GET','POST'])
def dk40101_guest_terms():
    if request.headers.get('Sec-Fetch-Site') in ('cross-site','same-site') or (request.headers.get('Origin') and request.headers.get('Origin')!=_dk408_origin()):return _dk40101_reply(error='İstek reddedildi.'),403
    try:
        if request.method=='GET':
            record=_dk40105_record()
            return _dk40101_reply(accepted=bool(record),version=_DK40101_VERSION,ip_logging=_dk40101_ip_enabled(),permissions=(record or {}).get('permissions',{}))
        if request.headers.get('Origin')!=_dk408_origin() or not request.is_json or not request.content_length or request.content_length>1024:return _dk40101_reply(error='Geçersiz istek.'),400
        body=request.get_json(silent=True)
        if not isinstance(body,dict) or body.get('accepted') is not True or body.get('version')!=_DK40101_VERSION:return _dk40101_reply(error='Kullanım koşulları onayı gerekli.'),400
        prefs=body.get('permissions',{})
        if not isinstance(prefs,dict) or any(k not in ('image','translate') or type(v) is not bool for k,v in prefs.items()):return _dk40101_reply(error='Geçersiz izin seçimi.'),400
        existing=_dk40101_read()
        if existing:
            raw=_acct_redis('GET',existing)
            if not raw:return _dk40101_reply(error='Onay süresi doldu.'),409
            record=json.loads(raw); permissions=dict(record.get('permissions',{}));permissions.update(prefs)
            record['permissions']=permissions;record['permissions_updated_at']=int(time.time())
            lua="if redis.call('GET',KEYS[1])~=ARGV[1] then return 0 end; local ttl=redis.call('TTL',KEYS[1]); if ttl<=0 then return 0 end; redis.call('SET',KEYS[1],ARGV[2],'EX',ttl); return 1"
            if int(_acct_redis('EVAL',lua,1,existing,raw,json.dumps(record,separators=(',',':'))))!=1:return _dk40101_reply(error='İzinler değişti. Tekrar deneyin.'),409
            return _dk40101_reply(accepted=True,permissions=permissions)
        if int(_acct_redis('EVAL',_BRATE,1,_DK40101_PREFIX+'rate',60))>120:return _dk40101_reply(error='Sunucu yoğun. Tekrar deneyin.'),429
        token=secrets.token_urlsafe(32);key=_DK40101_PREFIX+_acct_hash.sha256(token.encode('ascii')).hexdigest()
        record={'accepted':True,'version':_DK40101_VERSION,'at':int(time.time()),'permissions':prefs,'permissions_updated_at':int(time.time()),**_dk40101_device()}
        if _acct_redis('SET',key,json.dumps(record,separators=(',',':')),'NX','EX',_DK40101_TTL)!='OK':raise RuntimeError('guest terms save failed')
        if _dk40101_ip_enabled():
            ip=_dk40101_ip()
            if ip:_acct_redis('SET',key+':ip',json.dumps({'ip':ip,'at':int(time.time())}),'EX',_DK40101_LOG_TTL)
        r=_dk40101_reply(accepted=True,permissions=prefs);r.set_cookie(_DK40101_COOKIE,token,max_age=_DK40101_TTL,path='/',secure=True,httponly=True,samesite='Lax');return r
    except Exception:
        app.logger.warning('DK40101 guest terms store unavailable');return _dk40101_reply(error='Onay sistemi şu an kullanılamıyor.'),503

@app.before_request
def dk40101_guest_guard():
    # Public downloader and preview, including browser-local account sessions
    # (the existing account cookie is intentionally scoped to /studio-beta).
    # Studio already requires an account; no anonymous quota bypass is added.
    if request.method!='POST' or request.path not in ('/download','/preview'):return None
    try:
        key=_dk40101_read()
        if not key:return _dk40101_reply(error='Önce kullanım koşullarını kabul edin.',code='terms_required'),403
        event={'operation':request.path[1:],'at':int(time.time())}
        if _dk40101_ip_enabled():
            ip=_dk40101_ip()
            if ip:event['ip']=ip
        # Only the latest operation attempt is retained; do not store links/media.
        _acct_redis('SET',key+':last',json.dumps(event,separators=(',',':')),'EX',_DK40101_LOG_TTL)
    except Exception:
        return _dk40101_reply(error='Onay sistemi şu an kullanılamıyor.'),503

_DK40101_GUEST_JS=r'''(()=>{if(location.pathname!=='/')return;const form=document.getElementById('form'),preview=document.getElementById('preview-button');if(!form)return;const en=()=>document.documentElement.lang==='en';const tr=(a,b)=>en()?b:a;let allowed=false,pending=null;const ask=async()=>{if(allowed)return true;if(pending)return pending;pending=(async()=>{let info;try{const r=await fetch('/guest-terms',{cache:'no-store'});info=await r.json();if(!r.ok)throw Error(info.error||'');if(info.accepted){allowed=true;return true}}catch{window.alert(tr('Onay sistemi şu an kullanılamıyor.','Consent service is unavailable.'));return false}return await new Promise(resolve=>{const d=document.createElement('dialog');d.className='dk40101-consent';d.setAttribute('aria-labelledby','dk40101-title');const title=document.createElement('h2');title.id='dk40101-title';title.textContent=tr('Kullanım koşulları','Terms of use');const p=document.createElement('p');p.textContent=tr('Yalnızca kullanma hakkınız olan içerikleri indirin.','Only download content you have permission to use.');const links=document.createElement('p');for(const [path,a,b] of [['/terms','Kullanım koşulları','Terms of use'],['/privacy','Gizlilik ve veri bilgileri','Privacy and data information']]){const link=document.createElement('a');link.href=path+'?lang='+(en()?'en':'tr');link.target='_blank';link.rel='noopener';link.textContent=tr(a,b);if(links.childNodes.length)links.append(document.createTextNode(' · '));links.append(link)}const notice=document.createElement('p');notice.textContent=tr('Onay tarihi, koşul sürümü ve temel cihaz bilgileri 30 gün; son işlem türü ve zamanı 7 gün saklanır.','Acceptance date, terms version and basic device information are retained for 30 days; the latest operation type and time for 7 days.')+(info.ip_logging?' '+tr('Güvenlik amacıyla IP adresi 7 gün saklanır.','IP address is retained for 7 days for security.'):'');const l=document.createElement('label');const c=document.createElement('input');c.type='checkbox';l.append(c,document.createTextNode(tr('Kullanım koşullarını okudum, anladım ve kabul ediyorum.','I have read and accept the terms of use.')));const b=document.createElement('button');b.type='button';b.textContent=tr('Kabul et ve devam et','Accept and continue');b.disabled=true;c.addEventListener('change',()=>b.disabled=!c.checked);const x=document.createElement('button');x.type='button';x.className='secondary';x.textContent=tr('Vazgeç','Cancel');const err=document.createElement('p');err.className='dk40101-error';err.setAttribute('role','status');d.append(title,p,links,notice,l,b,x,err);document.body.append(d);let done=false;const finish=value=>{if(done)return;done=true;d.close();d.remove();resolve(value)};x.onclick=()=>finish(false);d.addEventListener('cancel',e=>{e.preventDefault();finish(false)});b.onclick=async()=>{if(!c.checked)return;b.disabled=true;c.disabled=true;x.disabled=true;try{const r=await fetch('/guest-terms',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({accepted:true,version:info.version})});const j=await r.json();if(!r.ok||!j.accepted)throw Error(j.error||'');allowed=true;finish(true)}catch{err.textContent=tr('Onay kaydedilemedi. Tekrar deneyin.','Could not save acceptance. Try again.');b.disabled=false;c.disabled=false;x.disabled=false}};d.showModal()})})().finally(()=>{pending=null});return pending};let intent=false;document.addEventListener('submit',async e=>{if(e.target!==form||allowed)return;e.preventDefault();e.stopImmediatePropagation();if(intent)return;intent=true;try{if(await ask())form.requestSubmit()}finally{intent=false}},true);document.addEventListener('click',async e=>{if(!preview||!preview.contains(e.target)||allowed)return;e.preventDefault();e.stopImmediatePropagation();if(intent)return;intent=true;try{if(await ask())preview.click()}finally{intent=false}},true)})();'''

# V40.10.5 replaces the old home-only consent UI below.
# Update the existing legal pages with a specific, truthful guest-data notice.
try:
    import legal as _dk40101_legal
    for _lang in ('tr','en'):
        _title,_body=_dk40101_legal.PAGES['privacy'][_lang]
        _note=('<h2>Misafir kullanım kayıtları</h2><p>Kullanım koşullarını kabul ettiğinizde rastgele bir tarayıcı kimliği, onay tarihi, koşul sürümü ve temel cihaz, işletim sistemi ve tarayıcı türü 30 gün süreyle saklanır. Son işlem türü ve zamanı 7 gün saklanır. Amaç onayı belgelemek ve kötüye kullanımı incelemektir. Bu özellik içerik bağlantısı, telefon numarası, IMEI veya kesin konum kaydetmez. '+('Güvenlik amacıyla IP adresi de 7 gün saklanır. ' if _dk40101_ip_enabled() else 'Bu özellikte IP kaydı kapalıdır. ')+'Kayıtlar hizmetin Redis altyapısında tutulur. Veri talepleri için <a href="/contact">iletişim</a> sayfasını kullanın.</p>' if _lang=='tr' else '<h2>Guest usage records</h2><p>A random browser identifier, acceptance date, terms version and basic device, OS and browser category are kept for 30 days; the latest operation type and time are kept for 7 days to document acceptance and investigate misuse. This feature does not record content URLs, phone numbers, IMEI or precise location. '+('IP address is also retained for 7 days for security. ' if _dk40101_ip_enabled() else 'IP logging in this feature is disabled. ')+'Records are held in the service Redis infrastructure. Use the <a href="/contact">contact</a> page for data requests.</p>')
        _dk40101_legal.PAGES['privacy'][_lang]=(_title,_body+_note)
        _title,_body=_dk40101_legal.PAGES['terms'][_lang]
        _dk40101_legal.PAGES['terms'][_lang]=(_title,_body+('<h2>Misafir kullanım</h2><p>İndirme ve önizleme öncesinde kullanım koşullarının kabul edilmesi gerekir. Yalnızca yetkili olduğunuz içerikleri işleyin. Bu şartlar kanuni hak ve yükümlülükleri ortadan kaldırmaz.</p>' if _lang=='tr' else '<h2>Guest use</h2><p>Terms acceptance is required before download and preview. Only process content you have permission to use. These terms do not remove statutory rights or obligations.</p>'))
except (ImportError,KeyError,TypeError):
    app.logger.warning('DK40101 legal notice integration unavailable')

# V40.10.2: consistent controls, account security and persistent support tickets.
_DK40102_TICKET_PREFIX=_BPRE+'dk40102:ticket:'
_DK40102_TICKET_TTL=90*86400
_DK40102_STATES={'waiting':'Bekliyor','review':'İnceleniyor','answered':'Yanıtlandı','closed':'Çözüldü'}
_DK40102_FAQ=[
 ('Video veya MP3 nasıl indirilir?','İzinli video bağlantısını ana sayfaya yapıştırın. MP4 veya MP3 ve kaliteyi seçip İndir düğmesine basın.'),
 ('Video neden indirilemiyor?','Bağlantının açık, geçerli ve desteklenen bir içerik olduğundan emin olun. 60 MB sınırı ve platform kısıtları nedeniyle bazı videolar alınamayabilir.'),
 ('Fotoğraflardan nasıl video oluşturulur?','Stüdyo → Fotoğraftan video bölümünde 1–5 fotoğraf seçin. Boyut, süre, kalite ve isteğe bağlı müziği ayarlayın. Video oluştur düğmesine basın; işlemi bitince kaydedin.'),
 ('Metinden video nasıl oluşturulur?','Stüdyo → Metinden video bölümünde metin ve sahne ayarlarını girin. Şablonla oluşturulan videoyu önizleyip kaydedin. Bu araç gerçek AI video üretimi değildir.'),
 ('Seslendirme nasıl yapılır?','Seslendirme aracında metni, sunulan ses dilini ve hızı seçin. Ses oluştur düğmesine basın; sonucu dinleyin ve kaydedin.'),
 ('Otomatik altyazı nasıl eklenir?','Altyazı bölümünde MP4 veya WebM seçin. Türkçe otomatik altyazı oluşturun; sonucu kontrol edip düzenleyin. Tanıma hataları olabilir.'),
 ('Video nasıl düzenlenir?','Video düzenleme bölümünde dosyanızı seçin, mevcut kesme ve diğer düzenleme seçeneklerini kullanın, sonucu dışa aktarın.'),
 ('Çeviri ve dublaj nasıl yapılır?','Çeviri ve dublaj aracında desteklenen metin veya altyazıyı girin, hedef dili seçin ve sunulan işlemi başlatın. Sonucu kontrol edin.'),
 ('AI görsel nasıl oluşturulur?','AI görsel oluştur bölümünde görsel tarifinizi yazın, boyut ve stili seçin, gerekli işlem onayını verip oluşturun. Hizmet ve kota durumuna bağlıdır.'),
 ('Video haklarım ne zaman yenilenir?','Haftalık video hakları pazartesi 00.00’da Türkiye saatiyle yenilenir. Başarısız veya iptal edilen işlemler sayılmaz.'),
 ('Şifremi nasıl değiştirebilirim?','Hesabım → Giriş ve güvenlik → Şifre işlemleri bölümünde kayıtlı e-postanıza kod gönderin. Kodu ve yeni DKVideo şifrenizi girin.'),
 ('DKVideo PRO nasıl alınır?','Paketler bölümünde durumunu görebilirsiniz. Ödeme ve PRO satışları henüz etkin değildir.'),
 ('Destek talebi nasıl izlenir?','Talep türü, mesaj ve isteğe bağlı ekran görüntüsünü ekleyip gönderin. Son talepler bölümünde takip numarası, durum ve yönetici yanıtı görünür.')]

def _dk40102_terms_form(csrf):
    return '<section class="panel"><p class="dk409-note">Devam etmeden önce kurallarımızı inceleyin.</p><p><a href="/terms" target="_blank" rel="noopener">Kullanım koşulları</a> · <a href="/privacy" target="_blank" rel="noopener">Gizlilik ve KVKK bilgileri</a></p>'+_dk409_form(csrf,'terms_accept','<label class="dk40102-terms"><input type="checkbox" name="terms" value="1" required> Kullanım koşullarını okudum, anladım ve kabul ediyorum.</label>','Kabul et ve devam et')+'</section>'

def _dk40102_notifications(data,csrf):
    prefs=data.get('notification_prefs') or {};sound=data.get('notification_sound','standard')
    fields=''.join('<label class="dk409-switch dk40102-switch">'+v+'<input role="switch" type="checkbox" name="'+k+'" value="1"'+(' checked' if prefs.get(k) else '')+'></label>' for k,v in _DK409_PREFS.items())
    fields+='<label for="dk40102-sound">Bildirim sesi</label><select name="sound" id="dk40102-sound">'+''.join('<option value="'+k+'"'+(' selected' if sound==k else '')+'>'+v+'</option>' for k,v in [('silent','Sessiz'),('short','Kısa'),('standard','Standart'),('soft','Yumuşak')])+'</select><label class="dk409-switch dk40102-switch">Titreşim<input type="checkbox" role="switch" name="vibration" value="1"'+(' checked' if data.get('notification_vibration') else '')+'></label><button type="button" class="secondary" id="dk40102-test-sound">Sesi test et</button><p role="status" id="dk40102-sound-status" class="dk409-note"></p>'
    return '<section class="panel">'+_dk409_form(csrf,'notifications',fields)+'<p class="dk409-note">Tercihler kaydedilir. Ses testi uygulama içindedir; telefonun sistem bildirim sesi değiştirilmez. Arka plan bildirimleri henüz etkin değil.</p></section>'

_DK40102_LOGIN_PREVIOUS=_beta_login_response
def _beta_login_response(name,version,recovery=None):
    r=_DK40102_LOGIN_PREVIOUS(name,version,recovery)
    try:
        from http.cookies import SimpleCookie
        for value in r.headers.getlist('Set-Cookie'):
            cookie=SimpleCookie();cookie.load(value)
            if _BSESSION not in cookie:continue
            token=cookie[_BSESSION].value
            if not _acct_csrf_valid(token):continue
            sk=_beta_sessionkey(token)
            info={'key':sk,'at':int(time.time()),'version':version,**_dk40101_device()}
            key=_BPRE+'dk40102:sessions:'+name
            _acct_redis('LPUSH',key,json.dumps(info,separators=(',',':')));_acct_redis('LTRIM',key,0,19);_acct_redis('EXPIRE',key,604800)
    except Exception:pass
    return r

def _dk40102_security(tab,name,data,csrf,google,verified):
    esc=_acct_escape;base=_DK409_BASE
    if tab=='security':
        return '<section class="panel">'+_dk409_row('Giriş yöntemi','Google hesabı' if google else 'E-posta ve şifre')+_dk409_row('E-posta',verified)+'</section><section class="panel dk409-group">'+_dk408_setting('Şifre işlemleri','shield',base+'?tab=manage')+_dk408_setting('Açık oturumlar','account',base+'?tab=sessions')+_dk408_setting('Giriş geçmişi','help',base+'?tab=logins')+'</section><section class="panel">'+_dk409_form(csrf,'revoke','<label class="dk40102-revoke-fallback"><input type="checkbox" name="confirm" value="1" required> Diğer oturumları kapatmayı onaylıyorum.</label>','Diğer cihazlardan çıkış yap')+'</section>'
    if tab=='logins':
        logs=_acct_redis('LRANGE',_BPRE+'dk409:log:'+name,0,9) or []
        return '<section class="panel">'+(''.join(_dk409_row('Başarılı giriş',_acct_dt.fromtimestamp(int(x),_acct_tz(_acct_delta(hours=3))).strftime('%d.%m.%Y %H:%M')) for x in logs if str(x).isdigit()) or '<p>Henüz kayıt yok.</p>')+'</section>'
    current_key=_beta_sessionkey(request.cookies.get(_BSESSION,''));rows=[_dk409_row('Bu cihaz','Aktif')];seen={current_key}
    for raw in (_acct_redis('LRANGE',_BPRE+'dk40102:sessions:'+name,0,19) or []):
        try:
            item=json.loads(raw);key=item['key']
            if key in seen or item['version']!=data['version']:continue
            seen.add(key)
            if _acct_redis('GET',key)!=name+':'+data['version']:continue
            rows.append(_dk409_row(item['os']+' · '+item['browser'],_acct_dt.fromtimestamp(int(item['at']),_acct_tz(_acct_delta(hours=3))).strftime('%d.%m.%Y %H:%M')))
        except (ValueError,KeyError,TypeError):continue
    return '<section class="panel">'+''.join(rows)+'<p class="dk409-note">Bu sürümden sonraki girişler listelenir. Önceki oturumlar listede görünmeyebilir.</p>'+_dk409_form(csrf,'revoke','<label class="dk40102-revoke-fallback"><input type="checkbox" name="confirm" value="1" required> Diğer oturumları kapatmayı onaylıyorum.</label>','Diğer cihazlardan çıkış yap')+'</section>'

def _dk40102_ticket_key(ticket):
    return _DK40102_TICKET_PREFIX+ticket

def _dk40102_reply_notices(name):
    try:
        lua="local out={}; for _,id in ipairs(redis.call('LRANGE',KEYS[1],0,14)) do local raw=redis.call('GET',ARGV[1]..id); if raw then local t=cjson.decode(raw); if t.owner==ARGV[2] and t.reply and t.reply~='' then table.insert(out,id) end end end; return out"
        ids=_acct_redis('EVAL',lua,1,_BPRE+'dk40102:tickets:'+name,_DK40102_TICKET_PREFIX,name) or []
        return '<section class="panel"><h2>Destek yanıtları</h2>'+(''.join('<p><a href="'+_DK409_BASE+'?tab=support">'+_acct_escape(tid)+' · Yanıt var</a></p>' for tid in ids) or '<p class="dk409-note">Henüz destek yanıtı yok.</p>')+'</section>'
    except Exception:return '<section class="panel"><p class="dk409-note">Destek bildirimleri şu an alınamıyor.</p></section>'

def _dk40102_support_page(name,data,csrf):
    esc=_acct_escape
    faq='<section class="panel"><h2>Sıkça sorulan sorular</h2>'+''.join('<details class="dk40102-faq"><summary>'+esc(q)+'</summary><p>'+esc(a)+'</p></details>' for q,a in _DK40102_FAQ)+'</section>'
    fields='<label for="dk409-kind">Talep türü</label><select id="dk409-kind" name="kind">'+''.join('<option value="'+k+'">'+v+'</option>' for k,v in _DK409_SUPPORT.items())+'</select><label for="dk409-message">Mesajınız</label><textarea id="dk409-message" name="message" maxlength="1000" required></textarea><label for="dk40102-attachment">Ekran görüntüsü (isteğe bağlı)</label><input id="dk40102-attachment" type="file" accept="image/jpeg,image/png,image/webp"><input type="hidden" name="attachment" id="dk40102-attachment-data"><p id="dk40102-attachment-status" role="status" class="dk409-note"></p>'
    body=faq+'<section class="panel"><h2>Destek talebi</h2>'+_dk409_form(csrf,'support',fields,'Talep gönder')+'<p class="dk409-note">Şifre, doğrulama kodu, ödeme veya özel bilgi paylaşmayın. Talepler ve ekleri 90 gün saklanır.</p></section><section class="panel"><h2>Son talepler</h2>'
    lua="local out={}; for _,id in ipairs(redis.call('LRANGE',KEYS[1],0,14)) do local raw=redis.call('GET',ARGV[1]..id); if raw then local t=cjson.decode(raw); if t.owner==ARGV[2] then t.attachment=nil; table.insert(out,cjson.encode(t)) end end end; return out"
    tickets=_acct_redis('EVAL',lua,1,_BPRE+'dk40102:tickets:'+name,_DK40102_TICKET_PREFIX,name) or []
    found=False
    for raw in tickets:
        t=json.loads(raw);tid=t.get('id','')
        if t.get('owner')!=name:continue
        found=True;body+='<details class="dk40102-faq"><summary>'+esc(tid)+' · '+esc(_DK40102_STATES.get(t.get('state'),'Bekliyor'))+(' · Yanıt var' if t.get('reply') else '')+'</summary><p>'+esc(_DK409_SUPPORT.get(t.get('kind'),'Talep'))+'</p><p>'+esc(t.get('message',''))+'</p>'
        if t.get('reply'):body+='<p><strong>DKVideo destek:</strong> '+esc(t['reply'])+'</p>'
        if not t.get('mail_sent'):body+='<p class="dk409-note">Talep kayıtlı. E-posta iletimi doğrulanmadı.</p>'
        body+='</details>'
    for t in reversed(data.get('support_requests',[])):
        found=True;body+=_dk409_row(_DK409_SUPPORT.get(t.get('kind'),'Talep'),t.get('id','')+' · Önceki talep')
    return body+('' if found else '<p class="dk409-note">Henüz talep yok.</p>')+'</section><p><a href="/contact">İletişim</a></p>'

def _dk40102_mail(t):
    dest=_dk_email(os.getenv('ZAVIX_CONTACT_EMAIL',''));sender=_dk_email(os.getenv('BREVO_SENDER_EMAIL',''));api=os.getenv('BREVO_API_KEY','').strip()
    if not (dest and sender and api):return False
    payload={'sender':{'name':'DKVideo','email':sender},'to':[{'email':dest}],'subject':t['id']+' · '+_DK409_SUPPORT[t['kind']],'textContent':'Talep: '+t['id']+'\nHesap: '+t['owner']+'\nE-posta: '+t['email']+'\n\n'+t['message']+'\n\nYanıtla: '+_dk408_origin()+'/admin/dkvideo-support'}
    if t.get('attachment'):payload['attachment']=[{'name':'ekran-goruntusu.jpg','content':t['attachment']}]
    try:
        with _go_http.urlopen(_go_http.Request('https://api.brevo.com/v3/smtp/email',data=json.dumps(payload).encode(),headers={'api-key':api,'Content-Type':'application/json','Accept':'application/json'}),timeout=12) as response:return bool(json.loads(response.read(65536)).get('messageId'))
    except Exception:return False

_DK40102_ACTION_PREV=app.view_functions['dk409_account_action']
def _dk40102_action():
    if not request.content_length or request.content_length>600000 or request.mimetype!='application/x-www-form-urlencoded':return _dk409_account('Geçersiz istek.',400)
    action=request.form.get('action','')
    if action not in ('support','terms_accept'):return _DK40102_ACTION_PREV()
    tab='support' if action=='support' else 'terms'
    if not _beta_csrf_ok(request.form.get('csrf','')):return _dk409_account('Güvenlik doğrulaması geçersiz.',403,tab)
    try:
        cur=_beta_current()
        if not cur:return _acct_redirect(_BETA,303)
        name,raw,data=cur
        if action=='terms_accept':
            if request.form.get('terms')!='1':return _dk409_account('Onay gerekli.',400,tab)
            data.update(terms_version=_DK408_TERMS,terms_accepted_at=int(time.time()));_dk409_save(name,raw,data)
            return _acct_redirect(_DK409_BASE,303)
        kind=request.form.get('kind','');message=request.form.get('message','').strip();attachment=request.form.get('attachment','')
        if kind not in _DK409_SUPPORT or not 5<=len(message)<=1000:return _dk409_account('Talep bilgilerini kontrol edin.',400,tab)
        if attachment:
            import base64,binascii
            if not attachment.startswith('data:image/jpeg;base64,') or len(attachment)>180000:return _dk409_account('Ekran görüntüsü çok büyük veya geçersiz.',400,tab)
            try:buf=base64.b64decode(attachment.split(',',1)[1],validate=True)
            except (ValueError,binascii.Error):return _dk409_account('Ekran görüntüsü geçersiz.',400,tab)
            if not buf.startswith(b'\xff\xd8\xff') or not buf.endswith(b'\xff\xd9'):return _dk409_account('Ekran görüntüsü geçersiz.',400,tab)
            attachment=attachment.split(',',1)[1]
        if int(_acct_redis('EVAL',_BRATE,1,_BPRE+'dk409:support:'+name,3600))>3:return _dk409_account('Saatlik destek talebi sınırı doldu.',429,tab)
        tid='DK-'+secrets.token_hex(8).upper();email,_=_dk409_verified(data)
        t={'id':tid,'owner':name,'email':str(email or ''),'kind':kind,'message':message,'attachment':attachment,'at':int(time.time()),'state':'waiting','reply':'','mail_sent':False}
        key=_dk40102_ticket_key(tid);user_index=_BPRE+'dk40102:tickets:'+name;admin_index=_BPRE+'dk40102:all-tickets';saved=json.dumps(t,ensure_ascii=False,separators=(',',':'))
        lua="if not redis.call('SET',KEYS[1],ARGV[1],'NX','EX',ARGV[3]) then return 0 end; redis.call('LPUSH',KEYS[2],ARGV[2]); redis.call('LTRIM',KEYS[2],0,14); redis.call('EXPIRE',KEYS[2],ARGV[3]); redis.call('LPUSH',KEYS[3],ARGV[2]); redis.call('LTRIM',KEYS[3],0,999); redis.call('EXPIRE',KEYS[3],ARGV[3]); return 1"
        if int(_acct_redis('EVAL',lua,3,key,user_index,admin_index,saved,tid,_DK40102_TICKET_TTL))!=1:raise RuntimeError('ticket storage')
        if _dk40102_mail(t):
            t['mail_sent']=True
            # Don't overwrite an intervening admin reply.
            _acct_redis('EVAL',"if redis.call('GET',KEYS[1])~=ARGV[1] then return 0 end; return redis.call('SET',KEYS[1],ARGV[2],'KEEPTTL') and 1",1,key,saved,json.dumps(t,ensure_ascii=False,separators=(',',':')))
        return _acct_redirect(_DK409_BASE+'?tab=support',303)
    except Exception as exc:
        app.logger.warning('DK40102 action exception=%s',type(exc).__name__);return _dk409_account('İşlem tamamlanamadı. Son talepleri kontrol edin.',503,tab)
app.view_functions['dk409_account_action']=_dk40102_action

@app.route('/admin/dkvideo-support',methods=['GET','POST'])
def dk40102_admin_support():
    denied=authorize()
    if denied is not None:return denied
    csrf=_beta_csrf();esc=_acct_escape;status=200;note=''
    try:
        if request.method=='POST':
            if not request.content_length or request.content_length>16000 or not _beta_csrf_ok(request.form.get('csrf','')):return private_response('Geçersiz güvenlik doğrulaması.',403)
            tid=request.form.get('ticket','');state=request.form.get('state','');reply=request.form.get('reply','').strip()
            if not re.fullmatch(r'DK-[A-F0-9]{16}',tid) or state not in _DK40102_STATES or len(reply)>2000 or (state=='answered' and not reply):return private_response('Geçersiz talep bilgileri.',400)
            key=_dk40102_ticket_key(tid);raw=_acct_redis('GET',key)
            if not raw:return private_response('Talep bulunamadı.',404)
            t=json.loads(raw);t.update(state=state,reply=reply,updated=int(time.time()))
            lua="if redis.call('GET',KEYS[1])~=ARGV[1] then return 0 end; return redis.call('SET',KEYS[1],ARGV[2],'KEEPTTL') and 1"
            if int(_acct_redis('EVAL',lua,1,key,raw,json.dumps(t,ensure_ascii=False,separators=(',',':'))))!=1:return private_response('Talep değişti, yeniden deneyin.',409)
            return _acct_redirect('/admin/dkvideo-support',303)
        page=max(0,min(99,int(request.args.get('page','0'))));ids=_acct_redis('LRANGE',_BPRE+'dk40102:all-tickets',page*10,page*10+9) or [];body='<p>Son talepler · Yanıtlar kullanıcının destek ekranında görünür.</p>'
        for tid in ids:
            if not re.fullmatch(r'DK-[A-F0-9]{16}',tid):continue
            raw=_acct_redis('GET',_dk40102_ticket_key(tid))
            if not raw:continue
            t=json.loads(raw);body+='<section><h2>'+esc(tid)+' · '+esc(_DK40102_STATES.get(t.get('state'),'Bekliyor'))+'</h2><p>'+esc(t.get('email',''))+' · '+esc(_DK409_SUPPORT.get(t.get('kind'),'Talep'))+'</p><p>'+esc(t.get('message',''))+'</p>'
            if t.get('attachment'):body+='<p><img alt="Talep ekran görüntüsü" src="data:image/jpeg;base64,'+esc(t['attachment'])+'"></p>'
            body+='<form method="post"><input type="hidden" name="csrf" value="'+csrf+'"><input type="hidden" name="ticket" value="'+esc(tid)+'"><label>Durum <select name="state">'+''.join('<option value="'+k+'"'+(' selected' if t.get('state')==k else '')+'>'+v+'</option>' for k,v in _DK40102_STATES.items())+'</select></label><label>Yanıt<textarea name="reply" maxlength="2000">'+esc(t.get('reply',''))+'</textarea></label><button>Kaydet</button></form></section>'
        body+='<p><a href="?page='+str(max(0,page-1))+'">Önceki</a> · <a href="?page='+str(min(99,page+1))+'">Sonraki</a></p>'
    except Exception:
        body='<p>Destek kayıtları şu an alınamıyor.</p>';status=503
    r=private_response('<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>DKVideo Destek</title><style>body{font:15px system-ui;background:#000;color:#eee;max-width:780px;margin:24px auto;padding:0 14px}section{background:#262626;padding:14px;border-radius:12px;margin:14px 0;overflow-wrap:anywhere}p{white-space:pre-wrap}textarea,select,button{display:block;box-sizing:border-box;max-width:100%;padding:9px;margin:8px 0;background:#333;color:white;border:1px solid #555;border-radius:8px}textarea{width:100%;min-height:90px}img{max-width:100%;max-height:500px}a{color:#ddd}</style><main><a href="/admin">‹ Yönetim paneli</a><h1>DKVideo Destek</h1>'+body+'</main></html>',status)
    r.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; img-src data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    return _beta_set_csrf(r,csrf)

_DK40102_ADMIN_PREV=app.view_functions['admin']
def _dk40102_admin_link():
    r=make_response(_DK40102_ADMIN_PREV())
    if r.status_code==200 and r.mimetype=='text/html' and not r.direct_passthrough:
        h=r.get_data(as_text=True);r.set_data(h.replace('</main>','<p><a href="/admin/dkvideo-support">DKVideo destek talepleri →</a></p></main>',1))
    return r
app.view_functions['admin']=_dk40102_admin_link

# Existing registration and Google first-registration handlers already require
# explicit acceptance. Older members missing the record must accept before tools.
@app.before_request
def dk40102_member_terms_guard():
    tool=request.path.removeprefix(_BETA+'/') if request.path.startswith(_BETA+'/') else ''
    if tool not in ('create','story','voice','captions','edit','dub','image','quota','transcribe','image-status'):return None
    try:
        cur=_beta_current()
        if not cur or (cur[2].get('terms_version')==_DK408_TERMS and cur[2].get('terms_accepted_at')):return None
        if request.method=='GET' and tool not in ('quota','image-status'):return _acct_redirect(_DK409_BASE+'?tab=terms',303)
        return _dk40101_reply(error='Önce kullanım koşullarını kabul edin.',code='terms_required'),403
    except Exception:return _dk40101_reply(error='Onay sistemi şu an kullanılamıyor.'),503

# Retain the user-facing data notice; no raw IP logging is enabled here.
try:
    for _lang in ('tr','en'):
        _title,_body=_dk40101_legal.PAGES['privacy'][_lang]
        _extra=('<h2>Destek ve oturum kayıtları</h2><p>Destek talepleri, yanıtlar ve isteğe bağlı ekran görüntüleri 90 gün süreyle saklanır ve destek e-postasına iletilebilir. E-posta hizmetinin saklama süresi ayrıca geçerlidir. Yeni oturumların temel cihaz türü, tarayıcısı ve başlangıç zamanı en fazla 7 gün saklanır. Özel bilgilerinizi talep ekinde paylaşmayın.</p>' if _lang=='tr' else '<h2>Support and session records</h2><p>Support requests, replies and optional screenshots are retained for 90 days and may be emailed to support. Email-service retention is separate. New session records contain basic device type, browser and login time for up to 7 days. Do not share sensitive information in attachments.</p>')
        _dk40101_legal.PAGES['privacy'][_lang]=(_title,_body+_extra)
except (NameError,KeyError,TypeError):pass

_DK409_CSS += '''
/* Compact menus and a non-overlapping drawer header. */
.dkdrawer.dk40102-drawer,.drawer.dk40102-drawer{display:flex!important;flex-direction:column!important;overflow:hidden!important;padding-bottom:0!important;max-height:100dvh!important}
.dkdrawer.dk40102-drawer[hidden],.drawer.dk40102-drawer[hidden],.dkmenu:not([open]) .dk40102-drawer{display:none!important}
.dk40102-drawer>.dk40101-head,.dk40102-drawer>.drawer-head{position:relative!important;top:auto!important;flex:0 0 56px!important;z-index:3!important;overflow:hidden!important;background:var(--dk-menu)!important}
.dk40102-scroll{flex:1 1 auto;min-height:0;overflow-y:auto;overflow-x:hidden;overscroll-behavior:contain;padding:0 0 max(18px,env(safe-area-inset-bottom));scrollbar-width:thin;isolation:isolate}
.dk40102-scroll .dk40101-social{padding-bottom:6px}.dk40102-support{margin-top:12px;padding-bottom:12px}.dk40102-scroll h3{font-size:12px!important}.dk40102-scroll a{min-height:40px}
.dk40102-crown{display:inline-block!important;width:auto!important;height:auto!important;font-size:.87em;line-height:1;vertical-align:baseline;flex:0 0 auto!important;margin-left:4px;color:inherit!important}
.dk40102-native{position:absolute!important;inline-size:1px!important;block-size:1px!important;opacity:0!important;pointer-events:none!important;margin:0!important;padding:0!important;clip-path:inset(50%)}
.dk40102-select{width:100%!important;min-height:42px!important;margin:0 0 8px!important;padding:8px 12px!important;display:flex!important;justify-content:space-between!important;align-items:center!important;text-align:left!important;font-size:14px!important;font-weight:400!important;background:var(--dk-field)!important;color:var(--dk-text)!important;border:1px solid var(--dk-line)!important;border-radius:9px!important;gap:8px;box-shadow:none!important}.dk40102-select span:first-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.dk40102-select[hidden]{display:none!important}.dk40102-select:disabled{opacity:.5}
.dk40102-dialog{background:var(--dk-card);color:var(--dk-text);border:1px solid var(--dk-line);border-radius:14px;max-width:calc(100vw - 28px);width:268px;padding:10px;max-height:70dvh;overflow:auto;box-sizing:border-box;font:14px system-ui}.dk40102-dialog::backdrop{background:#0007;backdrop-filter:blur(2px)}.dk40102-dialog h2{font-size:14px;margin:3px 4px 8px;font-weight:650}.dk40102-dialog button{display:flex!important;align-items:center!important;justify-content:space-between!important;gap:8px;width:100%!important;min-height:40px!important;line-height:1.35!important;text-align:left!important;font-size:13px!important;font-weight:400!important;padding:7px 9px!important;margin:2px 0!important;background:transparent!important;color:var(--dk-text)!important;border:0!important;border-radius:8px!important;box-shadow:none!important}.dk40102-dialog button[aria-current=true]{background:var(--dk-field)!important;font-weight:600!important}.dk40102-dialog button:disabled{opacity:.45}.dk40102-dialog .dk40102-primary{background:var(--dk-action)!important;color:var(--dk-action-text)!important;justify-content:center!important;font-weight:650!important}.dk40102-dialog p{font-size:13px;margin:8px 4px;color:var(--dk-sub)}
.dk40102-switch{font-size:13px!important;gap:12px;min-height:44px}.dk40102-switch input[type=checkbox]{appearance:none!important;-webkit-appearance:none!important;position:relative!important;width:38px!important;height:22px!important;border:1px solid var(--dk-line)!important;border-radius:22px!important;background:#6a6a6a!important;flex:none!important;margin:0!important;cursor:pointer;padding:0!important}.dk40102-switch input:before{content:'';position:absolute;left:3px;top:3px;width:14px;height:14px;border-radius:50%;background:#fff;transition:transform .15s}.dk40102-switch input:checked{background:var(--dk-action)!important}.dk40102-switch input:checked:before{transform:translateX(16px);background:var(--dk-action-text)!important}.dk40102-switch input:focus-visible{outline:2px solid var(--dk-text);outline-offset:3px}
.dk40102-revoke-fallback[hidden]{display:none!important}.dk40102-faq{border-bottom:1px solid var(--dk-line);padding:0!important;margin:0!important}.dk40102-faq:last-child{border-bottom:0}.dk40102-faq summary{cursor:pointer;list-style:none;display:flex;justify-content:space-between;align-items:center;gap:10px;min-height:40px;font-size:13px!important;font-weight:600;padding:7px 0}.dk40102-faq summary::-webkit-details-marker{display:none}.dk40102-faq summary:after{content:'⌄';font-size:16px;color:var(--dk-sub)}.dk40102-faq[open] summary:after{content:'⌃'}.dk40102-faq p{font-size:13px!important;line-height:1.55;overflow-wrap:anywhere;white-space:pre-wrap;color:var(--dk-sub)!important;margin:5px 0 10px}.dk40102-terms{display:flex!important;align-items:flex-start;gap:8px;font-size:13px!important;font-weight:400!important}.dk40102-terms input{width:18px!important;height:18px!important;flex:none;accent-color:#777}.dk40101-consent{width:min(90vw,340px)!important;padding:15px!important}.dk40101-consent h2{font-size:17px!important}.dk40101-consent p,.dk40101-consent label{font-size:12px!important}.dk40101-consent button{font-size:13px!important}
body.dk40102-legal main p,body.dk40102-legal main li,body.dk40102-legal article p,body.dk40102-legal article li{font-size:13px!important;line-height:1.65!important}body.dk40102-legal h1{font-size:23px!important}body.dk40102-legal h2{font-size:16px!important}
@media(prefers-reduced-motion:reduce){.dk40102-switch input:before{transition:none}}
'''
_DK409_MENU_JS += r'''(()=>{
const path=location.pathname;if(['/privacy','/terms','/contact'].includes(path))document.body.classList.add('dk40102-legal');
const d=document.querySelector('.dkdrawer,#drawer');
if(d){const sec=d.querySelector('.dk40101-social');const head=d.querySelector('.dk40101-head,.drawer-head');if(sec&&head){
 const normalize=value=>value.trim().toLocaleLowerCase('tr-TR').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').replace(/ı/g,'i').replace(/\s+/g,' ');
 const headingSelector='h2,h3,h4,strong,.drawer-title,.drawer-section-title,.menu-label,.section-title,.drawer-group';
 const guideNames=new Set(['sosyal medya rehberi','social media guide']);
 const supportNames=new Set(['bilgi','bilgi ve destek','information','information and support','help and support']);
 for(const e of [...d.querySelectorAll(headingSelector)])if(!sec.contains(e)&&(guideNames.has(normalize(e.textContent))||supportNames.has(normalize(e.textContent))))e.remove();
 const en=(()=>{try{return (localStorage.getItem('zavix-language')||document.documentElement.lang||navigator.language||'tr').startsWith('en')}catch{return false}})();
 const support=document.createElement('section');support.className='dk40102-support';const h=document.createElement('h3');h.textContent=en?'Information and support':'Bilgi ve destek';support.append(h);
 const routes=[['/privacy','Gizlilik','Privacy','M12 22s8-4 8-12V5l-8-3-8 3v5c0 8 8 12 8 12z'],['/terms','Kullanım koşulları','Terms of use','M6 3h9l4 4v14H6zM14 3v5h5M9 12h7m-7 4h7'],['/contact','İletişim','Contact','M3 5h18v14H3zM3 6l9 7 9-7']];
 for(const [route,tr,eng,shape] of routes){
   const matches=[...d.querySelectorAll('a[href]')].filter(a=>{try{return new URL(a.getAttribute('href'),document.baseURI).pathname===route}catch{return false}});
   const link=matches.shift()||document.createElement('a');matches.forEach(a=>a.remove());if(!link.hasAttribute('href'))link.href=route;
   link.classList.add('drawer-row','dk40103-support-link');link.replaceChildren();const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('fill','none');svg.setAttribute('stroke','currentColor');svg.setAttribute('stroke-width','1.7');svg.setAttribute('stroke-linecap','round');svg.setAttribute('stroke-linejoin','round');svg.setAttribute('aria-hidden','true');const p=document.createElementNS(svg.namespaceURI,'path');p.setAttribute('d',shape);svg.append(p);const label=document.createElement('span');label.textContent=en?eng:tr;link.append(svg,label);support.append(link);
 }
 // V40.10.4: guide precedes settings; support is always last.
 const settings=[...d.children].find(e=>e.matches(headingSelector)&&['ayarlar','settings'].includes(normalize(e.textContent)));
 const firstSetting=settings||d.querySelector('#drawer-language,#drawer-install,#drawer-help,#drawer-share');
 if(firstSetting&&firstSetting.parentNode===d)d.insertBefore(sec,firstSetting);else d.append(sec);
 d.append(support);const scroll=document.createElement('div');scroll.className='dk40102-scroll';for(const node of [...d.childNodes])if(node!==head&&!(node.nodeType===1&&node.id==='menu-close'))scroll.append(node);d.append(scroll);d.classList.add('dk40102-drawer');
 const query=d.querySelector('.dk409-search');if(query)query.addEventListener('input',()=>{const term=normalize(query.value);for(const a of support.querySelectorAll('a'))a.hidden=!!term&&!normalize(a.textContent).includes(term);support.hidden=!!term&&![...support.querySelectorAll('a')].some(a=>!a.hidden)});
 }}
// Use a real SVG-independent crown glyph, only where PRO is a visible label.
const crownNodes=[...document.querySelectorAll('h2,h3,.pro-link,.plan-link,.dk40101-pro span,.header-tools a,.header-tools a span,.pro-link span,.plan-link span,.dk409-tag')];for(const e of crownNodes){if(e.closest('.dk40102-crown')||e.querySelector('.dk40102-crown'))continue;for(const n of [...e.childNodes])if(n.nodeType===3&&/\bPRO\b/.test(n.textContent)&&!n.textContent.includes('👑')){const m=n.textContent.match(/^(.*?\bPRO\b)(.*)$/s);if(!m)continue;const c=document.createElement('span');c.className='dk40102-crown';c.setAttribute('aria-hidden','true');c.textContent='👑';n.replaceWith(document.createTextNode(m[1]),c,document.createTextNode(m[2]));break}}
// Accessible small modal choices; keep original select as source of truth for forms and tool scripts.
if(typeof HTMLDialogElement!=='undefined'&&HTMLDialogElement.prototype.showModal){
const enhance=s=>{if(s.dataset.dk40102||s.multiple||s.size>1||s.classList.contains('dkselect-native')||s.closest('.dkformat')||s.hidden||getComputedStyle(s).display==='none')return;s.dataset.dk40102='1';const b=document.createElement('button');b.type='button';b.className='dk40102-select';b.setAttribute('aria-haspopup','dialog');const label=s.labels?.[0];const caption=(label?.textContent||s.getAttribute('aria-label')||'Seçim yap').trim();b.setAttribute('aria-label',caption);const value=document.createElement('span'),arrow=document.createElement('span');arrow.textContent='⌄';arrow.setAttribute('aria-hidden','true');b.append(value,arrow);s.after(b);s.classList.add('dk40102-native');s.tabIndex=-1;const refresh=()=>{value.textContent=s.selectedOptions[0]?.textContent||'Seçim yap';b.disabled=s.disabled;b.hidden=s.hidden||s.style.display==='none';b.setAttribute('aria-label',caption+': '+value.textContent)};refresh();s.addEventListener('change',refresh);s.addEventListener('input',refresh);s.closest('form')?.addEventListener('change',()=>setTimeout(refresh,0));new MutationObserver(refresh).observe(s,{attributes:true,childList:true,subtree:true,characterData:true});if(label)label.addEventListener('click',e=>{if(e.target===label){e.preventDefault();b.click()}});b.onclick=()=>{refresh();if(b.disabled)return;const dlg=document.createElement('dialog');dlg.className='dk40102-dialog';const h=document.createElement('h2');h.textContent=caption;dlg.append(h);dlg.setAttribute('aria-label',caption);for(const opt of [...s.options]){if(opt.hidden)continue;const item=document.createElement('button');item.type='button';item.disabled=opt.disabled||!!opt.closest('optgroup[disabled]');item.textContent=opt.textContent;item.setAttribute('aria-current',String(opt.selected));if(opt.selected){const tick=document.createElement('span');tick.textContent='✓';tick.setAttribute('aria-hidden','true');item.append(tick)}item.onclick=()=>{s.value=opt.value;s.dispatchEvent(new Event('input',{bubbles:true}));s.dispatchEvent(new Event('change',{bubbles:true}));refresh();dlg.close()};dlg.append(item)}dlg.addEventListener('click',e=>{if(e.target===dlg)dlg.close()});dlg.addEventListener('close',()=>{dlg.remove();b.focus()},{once:true});document.body.append(dlg);dlg.showModal();dlg.querySelector('[aria-current=true]:not(:disabled)')?.focus()};};
const enhanceAll=()=>document.querySelectorAll('select').forEach(enhance);enhanceAll();new MutationObserver(ms=>{if(ms.some(m=>[...m.addedNodes].some(n=>n.nodeType===1&&(n.matches('select')||n.querySelector('select')))))enhanceAll()}).observe(document.body,{childList:true,subtree:true});
// Revoke action keeps server CSRF validation; confirmation is not automatic.
for(const f of document.querySelectorAll('form'))if(f.querySelector('input[name=action][value=revoke]')){const c=f.querySelector('input[name=confirm]');if(!c)continue;c.required=false;c.closest('label').hidden=true;let confirmed=false;f.addEventListener('submit',e=>{if(confirmed){confirmed=false;return}e.preventDefault();const dlg=document.createElement('dialog');dlg.className='dk40102-dialog';const h=document.createElement('h2');h.textContent='Diğer cihazlardan çıkış?';const p=document.createElement('p');p.textContent='Bu cihaz açık kalır. Diğer DKVideo oturumları kapanır.';const ok=document.createElement('button'),cancel=document.createElement('button');ok.type=cancel.type='button';ok.className='dk40102-primary';ok.textContent='Çıkış yap';cancel.textContent='Vazgeç';dlg.append(h,p,ok,cancel);document.body.append(dlg);dlg.addEventListener('close',()=>dlg.remove(),{once:true});cancel.onclick=()=>dlg.close();ok.onclick=()=>{dlg.close();c.checked=true;confirmed=true;f.requestSubmit()};dlg.showModal()})}
}
// Registration/member acceptance stays mandatory and unchecked by default.
for(const c of document.querySelectorAll('input[name=terms][type=checkbox][required]')){const f=c.closest('form');if(!f)continue;const btn=f.querySelector('button[type=submit],button[name=action]');if(!btn)continue;const sync=()=>{btn.disabled=!c.checked};c.addEventListener('change',sync);sync()}
const test=document.getElementById('dk40102-test-sound');if(test)test.addEventListener('click',async()=>{const val=document.getElementById('dk40102-sound').value;const status=document.getElementById('dk40102-sound-status');const vibrate=document.querySelector('input[name=vibration]')?.checked;if(vibrate&&navigator.vibrate)navigator.vibrate(90);if(val==='silent'){status.textContent='Sessiz mod.';return}try{const AC=window.AudioContext||window.webkitAudioContext;if(!AC)throw Error();const ac=new AC();await ac.resume();const notes=val==='short'?[740]:val==='soft'?[440,554]:[660,880];notes.forEach((n,i)=>{const o=ac.createOscillator(),g=ac.createGain(),t=ac.currentTime+i*.14;o.type='sine';o.frequency.value=n;g.gain.setValueAtTime(.001,t);g.gain.exponentialRampToValueAtTime(.10,t+.025);g.gain.exponentialRampToValueAtTime(.001,t+.12);o.connect(g);g.connect(ac.destination);o.start(t);o.stop(t+.13);if(i===notes.length-1)o.onended=()=>ac.close()});status.textContent='Test sesi oynatıldı.'}catch{status.textContent='Bu cihaz ses testini desteklemiyor.'}});
const file=document.getElementById('dk40102-attachment');if(file)file.addEventListener('change',async()=>{const out=document.getElementById('dk40102-attachment-data'),status=document.getElementById('dk40102-attachment-status'),button=file.closest('form').querySelector('button[type=submit]');out.value='';if(!file.files[0]){status.textContent='';return}button.disabled=true;try{const f=file.files[0];if(f.size>10000000)throw Error();const im=await createImageBitmap(f),scale=Math.min(1,1000/Math.max(im.width,im.height)),c=document.createElement('canvas');c.width=Math.max(1,Math.round(im.width*scale));c.height=Math.max(1,Math.round(im.height*scale));const ctx=c.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,c.width,c.height);ctx.drawImage(im,0,0,c.width,c.height);im.close();let q=.8,encoded=c.toDataURL('image/jpeg',q);while(encoded.length>180000&&q>.22){q-=.12;encoded=c.toDataURL('image/jpeg',q)}if(encoded.length>180000)throw Error();out.value=encoded;status.textContent='Ekran görüntüsü eklendi.'}catch{file.value='';status.textContent='Görsel eklenemedi. Başka bir dosya seçin.'}finally{button.disabled=false}});
})();'''

# V40.10.3: drawer support rows only.
_DK409_CSS += """.dk40102-support .dk40103-support-link{display:flex!important;align-items:center!important;justify-content:flex-start!important;gap:12px!important;padding:8px!important;min-height:42px!important;text-decoration:none!important}.dk40102-support .dk40103-support-link[hidden],.dk40102-support[hidden]{display:none!important}.dk40103-support-link svg{width:20px!important;height:20px!important;flex:0 0 20px!important}.dk40102-support h3{margin:12px 8px 6px!important}.dk40102-scroll{min-height:0!important;max-height:100%;box-sizing:border-box}"""

# V40.10.5 — one browser-wide terms acknowledgement, compact voice information.
# Separate optional processor choices are never inferred from terms acceptance.
def _dk40105_record():
    key=_dk40101_token_key()
    if not key:return None
    raw=_acct_redis('GET',key)
    if not raw:return None
    data=json.loads(raw)
    return data if data.get('version')==_DK40101_VERSION and data.get('accepted') is True else None

@app.before_request
def dk40105_studio_terms_guard():
    if request.method!='POST' or request.path not in tuple(_BETA+'/'+x for x in ('voice','transcribe','image','quota','create','story','edit','captions','dub')):return None
    try:
        record=_dk40105_record()
        if not record:return _dk40101_reply(error='Önce kullanım koşullarını kabul edin.',code='terms_required'),403
        if request.path==_BETA+'/image' and record.get('permissions',{}).get('image') is not True:
            return _dk40101_reply(error='Görsel işleme izni gerekli.',code='permission_required'),403
    except Exception:return _dk40101_reply(error='Onay sistemi şu an kullanılamıyor.'),503

try:
    for _lang in ('tr','en'):
        _title,_body=_dk40101_legal.PAGES['privacy'][_lang]
        _notice=('<h2>İşleme bilgileri ve izinler</h2><p>Seslendirme metni ve altyazı için çıkarılan ses, seçtiğiniz işlemi gerçekleştirmek için DKVideo sunucusunda işlenir. Cihaz sesleri işletim sisteminin çevrim içi hizmetini kullanabilir. Yapay görsel tarifleri Cloudflare Workers AI hizmetine; dış çeviri için seçilen metin MyMemory hizmetine gönderilir. Bu iki dış işlem için ayrıca izin seçebilirsiniz. Hassas veya izinsiz içerik göndermeyin. İzinler bu tarayıcıda 30 güne kadar saklanır, <a href="/?permissions=1">işleme izinleri</a> sayfasından değiştirilebilir.</p>' if _lang=='tr' else '<h2>Processing information and permissions</h2><p>Voice text and audio extracted for captions are processed on DKVideo servers to provide the selected service. Device voices may use an online operating-system service. AI image prompts are sent to Cloudflare Workers AI; text selected for external translation is sent to MyMemory. These two external processing options require separate permission. Do not send sensitive or unauthorized material. Choices are retained for up to 30 days in this browser and can be changed in <a href="/?permissions=1">processing permissions</a>.</p>')
        _dk40101_legal.PAGES['privacy'][_lang]=(_title,_body+_notice)
        _title,_body=_dk40101_legal.PAGES['terms'][_lang]
        _dk40101_legal.PAGES['terms'][_lang]=(_title,_body+('<p>Üye ve misafir kullanıcıların siteyi kullanmadan önce koşulları kabul etmesi gerekir.</p>' if _lang=='tr' else '<p>Members and guests must accept the terms before using the site.</p>'))
except (NameError,KeyError,TypeError):pass

_DK409_CSS += r"""
.dk40105-terms{width:min(90vw,340px)!important;padding:18px!important;max-height:86dvh!important;margin:auto!important;overflow:auto!important;font:14px/1.5 system-ui;border-radius:16px!important}.dk40105-terms h2{font-size:18px!important;margin:0 0 10px!important}.dk40105-terms p{font-size:13px!important;margin:8px 0!important}.dk40105-terms label{display:flex!important;align-items:flex-start!important;gap:9px;font-size:13px!important;line-height:1.5;padding:7px 0!important;font-weight:400!important}.dk40105-terms input[type=checkbox]{width:19px!important;height:19px!important;min-height:0!important;flex:0 0 19px;margin:2px 0 0!important}.dk40105-terms button{width:100%!important;min-height:42px!important;font-size:14px!important;margin-top:8px!important;padding:9px!important}.dk40105-terms button:disabled{opacity:.45!important}.dk40105-terms a{display:inline-block;font-size:13px!important;margin-right:12px}.dk40105-terms details{font-size:12px;margin:10px 0}.dk40105-terms summary{cursor:pointer;padding:7px 0}.dk40105-terms::backdrop{background:#000b;backdrop-filter:blur(4px)}.dk40105-terms .dk40105-error{color:var(--dk-text)!important;font-size:12px!important}.dk40105-voice-info{font-size:12px!important;color:var(--dk-sub)!important;margin-top:10px!important}.dk40105-voice-info summary{cursor:pointer;padding:4px 0}.dk40105-voice-info p{font-size:12px!important;line-height:1.5!important}.dk4010-tools #aistatus:empty,.dk4010-tools #speechstatus:empty{display:none!important}
"""
_DK40105_JS=r'''
(()=>{
 const path=location.pathname;if(path!=='/'&&!path.startsWith('/studio-beta')&&path!=='/auth/google/callback')return;
 if(typeof HTMLDialogElement==='undefined'||!HTMLDialogElement.prototype.showModal)return;
 const en=(()=>{try{return localStorage.getItem('zavix-language')==='en'||document.documentElement.lang==='en'}catch{return document.documentElement.lang==='en'}})();
 const tr=(a,b)=>en?b:a;let state=null,pending=null;
 const el=(tag,text,cls)=>{const x=document.createElement(tag);if(text)x.textContent=text;if(cls)x.className=cls;return x};
 const permissions={image:tr('AI görsel tarifimin Cloudflare Workers AI hizmetinde işlenmesine izin veriyorum.','I allow my AI image prompt to be processed by Cloudflare Workers AI.'),translate:tr('Çeviri metnimin MyMemory hizmetine gönderilmesine izin veriyorum.','I allow my translation text to be sent to MyMemory.')};
 const get=async()=>{const r=await fetch('/guest-terms',{cache:'no-store',credentials:'same-origin'});const j=await r.json();if(!r.ok)throw Error();state=j;return j};
 const save=async(prefs)=>{const r=await fetch('/guest-terms',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({accepted:true,version:state.version,permissions:prefs})});const j=await r.json();if(!r.ok||!j.accepted)throw Error();state={...state,...j};return true};
 function dialog(title){const d=el('dialog','','dk40101-consent dk40105-terms');const h=el('h2',title);h.id='dk40105-dialog-title';d.setAttribute('aria-labelledby',h.id);d.append(h);document.body.append(d);return d}
 function box(parent,label,checked=false){const l=el('label'),c=el('input');c.type='checkbox';c.checked=checked;l.append(c,el('span',label));parent.append(l);return c}
 function registration(){for(const c of document.querySelectorAll('.dk42auth input[name=terms][type=checkbox]')){const f=c.closest('form');if(!f||!state?.accepted)continue;c.checked=true;c.dispatchEvent(new Event('change',{bubbles:true}));c.closest('label').hidden=true;c.closest('label').style.setProperty('display','none','important')}}
 function prompt(mode='terms',kind=null){return new Promise(resolve=>{
   const isTerms=mode==='terms',isSettings=mode==='settings';const d=dialog(isTerms?tr('DKVideo kullanım koşulları','DKVideo terms of use'):isSettings?tr('İşleme izinleri','Processing permissions'):tr('İşleme izni','Processing permission'));
   const finish=v=>{d.close();d.remove();resolve(v)};let required=null;const choices={};
   if(isTerms){d.append(el('p',tr('Devam etmeden önce kullanım koşullarını ve gizlilik bilgilerini inceleyin.','Review the terms and privacy information before continuing.')));const links=el('p');for(const [url,t] of [['/terms',tr('Kullanım koşulları','Terms of use')],['/privacy',tr('Gizlilik ve KVKK bilgileri','Privacy and data information')]]){const a=el('a',t);a.href=url+'?lang='+(en?'en':'tr');a.target='_blank';a.rel='noopener';links.append(a)}d.append(links,el('p',tr('İndirme bağlantısı, seslendirme metni ve altyazı için çıkarılan ses seçtiğiniz hizmet için işlenir. Yalnızca izinli içerik kullanın.','Download links, voice text and audio extracted for captions are processed for your requested service. Only use authorized content.')));required=box(d,tr('Kullanım koşullarını okudum, anladım ve kabul ediyorum.','I have read, understood and accept the terms of use.'));const optional=el('details');optional.append(el('summary',tr('İsteğe bağlı dış hizmet izinleri','Optional external service permissions')));for(const k of Object.keys(permissions))choices[k]=box(optional,permissions[k]);d.append(optional,el('p',tr('Onay ve temel cihaz bilgileri 30 güne kadar saklanır.','Acceptance and basic device information are retained for up to 30 days.')+(state.ip_logging?' '+tr('IP adresi güvenlik için 7 gün saklanır.','IP address is kept for 7 days for security.') : '')));
   }else if(isSettings){d.append(el('p',tr('Dış hizmet izinlerini buradan değiştirebilirsiniz.','Change external processing permissions here.')));for(const k of Object.keys(permissions))choices[k]=box(d,permissions[k],state.permissions?.[k]===true)}else{choices[kind]=box(d,permissions[kind]);required=choices[kind];d.append(el('p',tr('Bu izin aynı tarayıcıda hatırlanır. Özel bilgi göndermeyin.','This permission is remembered in this browser. Do not send sensitive information.')))}
   const b=el('button',isTerms?tr('Kabul et ve devam et','Accept and continue'):tr('Kaydet','Save'));b.type='button';b.disabled=!!required&&!required.checked;required?.addEventListener('change',()=>b.disabled=!required.checked);const err=el('p','','dk40105-error');err.setAttribute('role','status');d.append(b,err);
   if(!isTerms){const x=el('button',tr('Vazgeç','Cancel'),'secondary');x.type='button';x.onclick=()=>finish(false);d.append(x)}
   d.addEventListener('cancel',e=>{e.preventDefault();if(!isTerms)finish(false)});
   b.onclick=async()=>{if(required&&!required.checked)return;b.disabled=true;try{const prefs={};for(const [k,c] of Object.entries(choices))prefs[k]=c.checked;await save(prefs);registration();finish(true)}catch{err.textContent=tr('Onay kaydedilemedi. Tekrar deneyin.','Could not save. Try again.');b.disabled=false}};d.showModal();
 })}
 function unavailable(){return new Promise(resolve=>{const d=dialog(tr('Onay sistemi kullanılamıyor','Terms service unavailable'));d.append(el('p',tr('Bağlantıyı kontrol edip yeniden deneyin.','Check your connection and retry.')));const b=el('button',tr('Tekrar dene','Retry'));b.onclick=()=>{d.close();d.remove();resolve(false)};d.addEventListener('cancel',e=>e.preventDefault());d.append(b);d.showModal()})}
 async function ready(){if(state?.accepted)return true;if(pending)return pending;pending=(async()=>{for(;;){try{await get();if(state.accepted){registration();return true}return await prompt()}catch{await unavailable()}}})().finally(()=>pending=null);return pending}
 const pair=[['imconsent','imgo','image'],['aiconsent','aigen',null],['asrconsent','transcribe',null],['dubconsent','dubtranslate','translate'],['dubvoiceconsent','dubvoice',null]];
 for(const [cid,bid,kind] of pair){const c=document.getElementById(cid),b=document.getElementById(bid);if(!c||!b)continue;const l=c.closest('label');if(l){l.hidden=true;l.style.setProperty('display','none','important')}c.checked=false;let running=false;b.addEventListener('click',e=>{if(state?.accepted&&(!kind||state.permissions?.[kind]===true)){c.checked=true;return}e.preventDefault();e.stopImmediatePropagation();if(running)return;running=true;(async()=>{try{if(!await ready())return;if(kind&&state.permissions?.[kind]!==true&&!await prompt('permission',kind))return;if(!b.disabled)b.click()}finally{running=false}})()},true)}
 // For the public downloader, do not start the original handlers before the receipt.
 const form=document.getElementById('form'),preview=document.getElementById('preview-button');let intent=false;
 document.addEventListener('submit',e=>{if(path!=='/'||e.target!==form||state?.accepted)return;e.preventDefault();e.stopImmediatePropagation();if(intent)return;intent=true;ready().then(ok=>{if(ok)form.requestSubmit()}).finally(()=>intent=false)},true);
 document.addEventListener('click',e=>{if(path!=='/'||!preview||!preview.contains(e.target)||state?.accepted)return;e.preventDefault();e.stopImmediatePropagation();if(intent)return;intent=true;ready().then(ok=>{if(ok)preview.click()}).finally(()=>intent=false)},true);
 // The voice panels keep live errors and output elements, but collapse static notes and attribution.
 if(path==='/studio-beta/voice')for(const id of ['aigen','speak']){const p=document.getElementById(id)?.closest('.panel');if(!p)continue;const info=el('details','','dk40105-voice-info');info.append(el('summary',tr('Bilgi ve lisans','Information and licence')));const h=p.querySelector('h2');if(h&&id==='aigen')h.textContent=tr('AI seslendirme','AI voiceover');for(const x of [...p.querySelectorAll('p,details')]){if(x.closest('details')&&x.tagName!=='DETAILS')continue;if(x.tagName==='DETAILS'){if(x.textContent.includes('Piper')||x.textContent.includes('lisans')){for(const child of [...x.children])if(child.tagName!=='SUMMARY')info.append(child);x.remove()}continue}const t=x.textContent.trim();if(x.id==='aistatus'||x.id==='speechstatus'){if(/^(Metin sunucuda işlenir|Tarayıcının ses motorunu kullanır|Text is processed|Uses the browser)/.test(t)){info.append(el('p',t));x.textContent=''}continue}if(!x.id&&!x.hasAttribute('role')&&(/^(Ses modeli:|Cihazdaki sesler;|Türkçe ve İngilizce yapay|Metin sunucuda işlenir|Voice model:|Device voices)/.test(t))){info.append(x)}}if(info.children.length>1)p.append(info)}
 ready().then(async ok=>{if(ok&&new URLSearchParams(location.search).get('permissions')==='1'){await prompt('settings');const u=new URL(location.href);u.searchParams.delete('permissions');history.replaceState(null,'',u)}});
})();

'''
_DK409_MENU_JS += _DK40105_JS


# V40.11 first unified editor; keep classic mode for rollback.
_DK411_HTML = '<style>\n#ed{--edbg:#000;--edcard:#202020;--edtext:#eee;--edmuted:#aaa;--edline:#444;background:var(--edbg);color:var(--edtext);max-width:900px;margin:auto;padding:10px 12px 24px;min-height:100dvh;font:14px system-ui}#ed *{box-sizing:border-box}#ed button,#ed a.edbtn,#ed select,#ed input,#ed textarea{font:inherit;color:var(--edtext)!important;background:var(--edcard)!important;border:1px solid var(--edline)!important;border-radius:8px!important;padding:8px!important;min-height:40px;margin:0!important}#ed button{cursor:pointer}#ed button:disabled{opacity:.45}#ed .primary{background:var(--edtext)!important;color:var(--edbg)!important;font-weight:700}#ed .edhead{display:flex;gap:7px;align-items:center;position:sticky;top:0;z-index:5;background:var(--edbg);padding:7px 0}#ed .edhead strong{flex:1;min-width:0}#ed .edhead a{text-decoration:none;color:inherit}#ed .edpreview{height:clamp(180px,37dvh,390px);display:grid;place-items:center;background:var(--edcard);border-radius:12px;overflow:hidden}#ed canvas{display:block;max-height:100%;max-width:100%;width:auto;height:auto;margin:0!important;border-radius:0!important;background:#000!important}#ed .edrow{display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin:8px 0}#ed .edrow span{flex:1}#ed .edrow button{flex:0 0 auto}#ed .edrow input[type=range]{flex:1;min-width:70px;padding:0!important;accent-color:var(--edtext)}#ed .edtrack{display:flex;align-items:stretch;gap:4px;overflow-x:auto;padding:8px 0;min-height:68px}#ed .edclip{flex:0 0 auto;min-width:64px;max-width:200px;display:grid;place-items:center;gap:3px;overflow:hidden}#ed .edclip[aria-pressed=true],#ed .edtools button[aria-pressed=true]{outline:2px solid var(--edtext);outline-offset:-2px}#ed .edclip img,#ed .edclip video{height:40px;width:100%;object-fit:cover;margin:0!important;border-radius:4px!important}#ed .edclip small{font-size:11px;white-space:nowrap;max-width:100%;overflow:hidden;text-overflow:ellipsis}#ed .edtools{display:flex;overflow-x:auto;gap:6px;padding:8px 0}#ed .edtools button{min-width:70px;white-space:nowrap}#ed .edpanel{background:var(--edcard);padding:12px;border-radius:10px;margin:8px 0}#ed label{font-size:12px;font-weight:500;margin:7px 0 3px;color:var(--edmuted)}#ed .edgrid{display:grid;grid-template-columns:1fr 1fr;gap:8px}#ed input,#ed select,#ed textarea{width:100%}#ed .edrow input[type=checkbox]{width:18px;min-height:18px}#ed .edratios button{min-height:36px!important}#ed p,#ed small{color:var(--edmuted)!important;font-size:12px;margin:5px 0}#ed [hidden]{display:none!important}#ed #edResult{width:100%;max-height:300px}#ed #edStatus{min-height:20px;overflow-wrap:anywhere}#ed .edmedia{position:absolute;width:1px;height:1px;overflow:hidden;opacity:0;pointer-events:none}#ed .edbar{height:4px;background:var(--edline);border-radius:4px;overflow:hidden}#ed .edbar div{height:100%;background:var(--edtext);width:0}#ed .edlink{color:var(--edtext);text-decoration:underline}#ed .edfoot{font-size:11px;color:var(--edmuted);text-align:center} @media(prefers-color-scheme:light){#ed{--edbg:#fff;--edcard:#f0f0f0;--edtext:#171717;--edmuted:#555;--edline:#ccc}} \n\n#ed #edResultPanel{scroll-margin-top:64px;margin:10px 0;padding:12px}#ed #edResultPanel strong{display:block;margin-bottom:8px}#ed #edResult{display:block;width:100%;height:auto;max-height:32dvh;object-fit:contain;background:#000;border-radius:8px}#ed .edresultactions{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:8px}#ed .edresultactions a,#ed .edresultactions button{flex:1 1 auto;text-align:center;text-decoration:none;display:flex;justify-content:center;align-items:center}#ed #edDownload{flex-basis:100%}#ed #edResultPanel[hidden],#ed #edResultPanel [hidden]{display:none!important}\n\n/* V40.11.2: the viewport clips only the output canvas, never its CSS layout. */\n#ed .edpreview{position:relative!important;display:block!important;min-width:0!important;min-height:0!important;width:100%!important;overflow:hidden!important}\n#ed #edCanvas{position:absolute!important;top:50%!important;left:50%!important;transform:translate(-50%,-50%)!important;display:block!important;width:var(--ed-canvas-w,1px)!important;height:var(--ed-canvas-h,1px)!important;max-width:none!important;max-height:none!important;min-width:0!important;min-height:0!important;aspect-ratio:auto!important;object-fit:contain!important;margin:0!important;padding:0!important;border:0!important}\n#ed .edclip img{object-fit:contain!important;background:#000!important}\n#ed .edframe{margin-top:12px;display:grid;gap:4px}#ed .edframe label{display:flex;justify-content:space-between;align-items:center;margin:4px 0 0}#ed .edframe input[type=range]{accent-color:var(--edtext);min-height:30px!important;padding:0!important}#ed .edframe output{font-variant-numeric:tabular-nums;color:var(--edtext)}#ed .edframe button{justify-self:start}\n</style>\n<div id="ed"><div class="edhead"><a class="edbtn" href="/" aria-label="Ana sayfa">‹</a><strong>DKVideo Editör</strong><button id="edUndo" aria-label="Geri al">↶</button><button id="edRedo" aria-label="İleri al">↷</button><button class="primary" id="edExport">Dışa aktar</button></div>\n<div class="edpreview"><canvas id="edCanvas" width="360" height="640"></canvas></div>\n<div class="edrow"><button id="edPlay">▶ Oynat</button><input id="edSeek" type="range" min="0" max="1" step="0.01" value="0" aria-label="Zaman çizelgesi konumu"><small id="edTime">0:00 / 0:00</small></div>\n<div class="edbar"><div id="edBar"></div></div><p id="edStatus" role="status" aria-live="polite">Fotoğraf veya video ekleyerek başla.</p><button id="edCancel" hidden>İptal</button><button id="edReopen" hidden>Son videoyu aç</button><section id="edResultPanel" class="edpanel" hidden aria-labelledby="edResultTitle" tabindex="-1"><div class="edresulthead"><strong id="edResultTitle">Video hazır</strong><button id="edResultClose" type="button" aria-label="Video hazır penceresini kapat">×</button></div><video id="edResult" controls playsinline preload="metadata" hidden></video><p id="edResultInfo"></p><div class="edresultactions"><a id="edDownload" class="edbtn primary" hidden>↓ Videoyu indir</a><button id="edShare" type="button" hidden>Paylaş</button><button id="edContinue" type="button">Düzenlemeye devam et</button></div><p id="edDownloadNote" role="status">Videoyu cihazına kaydetmek için İndir\'e dokun.</p></section>\n<div class="edrow"><span>Medya</span><button id="edAdd">＋ Ekle</button><input id="edFiles" type="file" accept="image/jpeg,image/png,image/webp,video/mp4,video/webm,video/quicktime" multiple hidden></div><div id="edTrack" class="edtrack" aria-label="Klipler"></div>\n<div class="edrow"><small id="edAudioLabel">Müzik: yok · Seslendirme: yok</small></div>\n<div class="edtools" id="edTools"><button data-tab="clip">✂ Düzenle</button><button data-tab="sound">♫ Ses</button><button data-tab="text">T Metin</button><button data-tab="fx">✧ Efekt</button><button data-tab="ai">✦ AI görsel</button><button data-tab="settings">▣ Format</button></div>\n<section class="edpanel" data-panel="clip"><div class="edrow"><button id="edLeft">←</button><button id="edRight">→</button><button id="edSplit">Böl</button><button id="edDelete">Sil</button></div><div class="edgrid"><div><label for="edStart">Başlangıç (sn)</label><input id="edStart" type="number" min="0" step="0.1"></div><div><label for="edEnd">Bitiş / fotoğraf süresi (sn)</label><input id="edEnd" type="number" min="0.25" step="0.1"></div></div><div class="edgrid"><div><label for="edFit">Kadraj</label><select id="edFit"><option value="contain">Tam sığdır</option><option value="cover">Doldur</option><option value="blur">Bulanık arka plan</option></select></div><div><label for="edRotate">Döndür</label><select id="edRotate"><option value="0">0°</option><option value="90">90°</option><option value="180">180°</option><option value="270">270°</option></select></div></div><div class="edframe"><label for="edZoom">Yakınlaştırma <output id="edZoomValue">100%</output></label><input id="edZoom" type="range" min="0.5" max="3" step="0.05" value="1"><label for="edPanX">Sağa / sola <output id="edPanXValue">0%</output></label><input id="edPanX" type="range" min="-100" max="100" step="1" value="0"><label for="edPanY">Yukarı / aşağı <output id="edPanYValue">0%</output></label><input id="edPanY" type="range" min="-100" max="100" step="1" value="0"><button id="edFrameReset" type="button">Ortala / sıfırla</button></div></section>\n<section class="edpanel" data-panel="sound" hidden><div class="edrow"><button id="edMusicAdd">＋ Müzik</button><button id="edMusicRemove">Müziği kaldır</button><input type="file" id="edMusic" accept="audio/*" hidden></div><label for="edMusicVolume">Müzik seviyesi</label><input type="range" id="edMusicVolume" min="0" max="1" step="0.05" value="0.5"><label for="edOriginal">Video sesi</label><input type="range" id="edOriginal" min="0" max="1" step="0.05" value="1"><label for="edVoiceText">Yapay seslendirme</label><textarea id="edVoiceText" rows="2" maxlength="250" placeholder="Seslendirilecek metin"></textarea><div class="edgrid"><select id="edVoiceLang" aria-label="Ses dili"><option value="tr">Türkçe</option><option value="en">İngilizce</option></select><select id="edVoiceRate" aria-label="Ses hızı"><option value="0.85">Yavaş</option><option value="1" selected>Normal</option><option value="1.15">Hızlı</option></select></div><div class="edrow"><button id="edVoiceGo">Ses oluştur ve ekle</button><button id="edVoiceRemove">Sesi kaldır</button></div><small>Seslendirme metni sunucuda işlenir. Yapay ses: Antalia / LJSpeech, Piper. <a class="edlink" href="https://huggingface.co/ozgurguler/piper-tr-antalia-medium" target="_blank" rel="noopener">Model ve lisans</a>.</small></section>\n<section class="edpanel" data-panel="text" hidden><label for="edText">Video yazısı</label><textarea id="edText" maxlength="100" rows="2" placeholder="Metin ekle"></textarea><div class="edgrid"><div><label for="edTextPos">Konum</label><select id="edTextPos"><option value="bottom">Alt</option><option value="center">Orta</option><option value="top">Üst</option></select></div><div><label for="edTextSize">Boyut</label><select id="edTextSize"><option value="0.04">Küçük</option><option value="0.055" selected>Normal</option><option value="0.08">Büyük</option></select></div></div><p>Bu yazı tüm kliplerde görünür.</p></section>\n<section class="edpanel" data-panel="fx" hidden><label for="edFilter">Seçili klip filtresi</label><select id="edFilter"><option value="none">Orijinal</option><option value="grayscale(1)">Siyah beyaz</option><option value="sepia(.8)">Sıcak</option><option value="saturate(1.5)">Canlı</option><option value="contrast(1.25)">Kontrast</option></select><label for="edMotion">Fotoğraf hareketi</label><select id="edMotion"><option value="none">Yok</option><option value="zoom">Yakınlaş</option></select><label for="edFade">Geçiş</label><select id="edFade"><option value="none">Kesme</option><option value="fade">Siyaha geçiş</option></select></section>\n<section class="edpanel" data-panel="ai" hidden><label for="edPrompt">Görsel tarifi</label><textarea id="edPrompt" maxlength="500" rows="3" placeholder="Oluşturmak istediğin görsel"></textarea><select id="edStyle" aria-label="Görsel stili"><option value="natural">Doğal</option><option value="realistic">Gerçekçi</option><option value="cinematic">Sinematik</option><option value="anime">Anime</option><option value="3d">3D</option></select><p>Tarif Cloudflare Workers AI hizmetinde işlenir. <a class="edlink" href="/?permissions=1" target="_blank" rel="noopener">İşleme izinleri</a></p><button id="edImageGo">Görsel oluştur ve ekle</button><p>Gerçek AI hareketlendirme ve dudak senkronizasyonu henüz aktif değil. Fotoğrafa yakınlaşma efekti uygulanabilir.</p></section>\n<section class="edpanel" data-panel="settings" hidden><div class="edrow edratios" id="edRatios"><button data-ratio="9:16">9:16</button><button data-ratio="16:9">16:9</button><button data-ratio="1:1">1:1</button></div><label for="edQuality">Dışa aktarma kalitesi</label><select id="edQuality"><option value="480">480p</option><option value="720" selected>720p</option><option value="1080">1080p</option></select><p>En fazla 10 klip, toplam 30 saniye. MP4 desteklenmezse WebM. Medya cihazında işlenir.</p><a class="edlink" href="/studio-beta/captions">Otomatik altyazı</a> · <a class="edlink" href="/studio-beta/dub">Çeviri ve dublaj</a></section>\n<p class="edfoot" id="edQuota">Kullanım hakkı kontrol ediliyor…</p><div id="edMedia" class="edmedia" aria-hidden="true"></div><p class="edfoot"><a class="edlink" href="/studio-beta/create?classic=1">Klasik fotoğraf aracı</a> · <a class="edlink" href="/studio-beta/edit?classic=1">Klasik video aracı</a></p></div>\n'
_DK411_JS = "(()=>{'use strict';\nconst $=id=>document.getElementById(id), root=$('ed'), cv=$('edCanvas'), ctx=cv.getContext('2d'), status=s=>$('edStatus').textContent=s;\nconst assets=new Map();let serial=0,clips=[],selected=-1,settings={ratio:'9:16',quality:'720',text:'',pos:'bottom',size:.055,music:null,voice:null,musicVolume:.5,original:1},past=[],future=[],time=0,playing=false,busy=false,loading=false,stopRequested=false,raf=0,active=null,ac=null,dest=null,master=null,recorder=null,output=null,outputFile=null,csrf=null;\nconst dur=c=>c.end-c.start,total=()=>clips.reduce((s,c)=>s+dur(c),0),startOf=i=>clips.slice(0,i).reduce((s,c)=>s+dur(c),0), clamp=(n,a,b)=>Math.min(b,Math.max(a,n));\nconst fmt=n=>`${Math.floor(n/60)}:${String(Math.floor(n%60)).padStart(2,'0')}`;const snap=()=>JSON.stringify({clips,settings,selected});function remember(){past.push(snap());if(past.length>25)past.shift();future=[]}function restore(s){const d=JSON.parse(s);clips=d.clips;settings=d.settings;selected=d.selected;time=clamp(time,0,total());dimensions();refresh();draw(time)}function mutate(fn){if(busy||playing||loading)return;remember();fn();time=clamp(time,0,total());refresh();draw(time)}\nfunction waitEvent(el,ev,ms=8000){return new Promise((resolve,reject)=>{let tm;const done=(e)=>{clearTimeout(tm);el.removeEventListener(ev,ok);el.removeEventListener('error',fail);e?reject(e):resolve()};const ok=()=>done(),fail=()=>done(Error('Medya açılamadı.'));el.addEventListener(ev,ok,{once:true});el.addEventListener('error',fail,{once:true});tm=setTimeout(()=>done(Error('Medya zamanında yüklenemedi.')),ms)})}\nasync function asset(file,kind){if(assets.size>=35||[...assets.values()].reduce((n,a)=>n+a.file.size,0)+file.size>100*1024*1024)throw Error('Bu proje için medya sınırına ulaşıldı (100 MB).');if(!file.size||file.size>(kind==='image'?8:kind==='audio'?12:60)*1024*1024)throw Error('Dosya boyutu sınırı aşıldı.');const url=URL.createObjectURL(file),el=document.createElement(kind==='image'?'img':kind);try{if(kind==='image'){const ready=waitEvent(el,'load');el.src=url;await ready;if(el.naturalWidth*el.naturalHeight>24000000)throw Error('Fotoğraf çözünürlüğü çok yüksek.')}else{el.preload='auto';el.playsInline=true;const ready=waitEvent(el,'loadeddata');el.src=url;$('edMedia').append(el);await ready;if(!Number.isFinite(el.duration)||el.duration<=0||el.duration>300)throw Error('Medya süresi desteklenmiyor.')}const id=String(++serial);assets.set(id,{id,kind,el,url,name:file.name||'AI medya',file});return id}catch(e){el.remove();URL.revokeObjectURL(url);throw e}}\nfunction addClip(id){const a=assets.get(id),remaining=30-total();if(clips.length>=10||remaining<.25)throw Error('En fazla 10 klip / 30 saniye.');const d=Math.min(remaining,a.kind==='image'?3:a.el.duration);if(d<.25)throw Error('Klip çok kısa.');remember();clips.push({id,start:0,end:d,fit:'contain',zoom:1,panX:0,panY:0,rotate:0,filter:'none',motion:'none',fade:'none'});selected=clips.length-1;time=startOf(selected);refresh();draw(time)}\nconst viewport=cv.parentElement;\nfunction fitPreview(){const rect=viewport.getBoundingClientRect();if(!rect.width||!rect.height)return;const scale=Math.min(rect.width/cv.width,rect.height/cv.height);cv.style.setProperty('--ed-canvas-w',(cv.width*scale)+'px');cv.style.setProperty('--ed-canvas-h',(cv.height*scale)+'px')}\nif(typeof ResizeObserver!=='undefined')new ResizeObserver(fitPreview).observe(viewport);else window.addEventListener('resize',fitPreview);\nfunction dimensions(output=false){const s=Number(settings.quality);let w=s,h=s;if(settings.ratio==='9:16')h=Math.round(s*16/9/2)*2;else if(settings.ratio==='16:9')w=Math.round(s*16/9/2)*2;const divisor=output?1:(s===1080?3:2);cv.width=Math.round(w/divisor);cv.height=Math.round(h/divisor);fitPreview()}\nfunction locate(t){let offset=0;for(let i=0;i<clips.length;i++){const c=clips[i];if(t<offset+dur(c)||i===clips.length-1)return {c,i,local:clamp(t-offset,0,Math.max(0,dur(c)-.001))};offset+=dur(c)}return null}\nfunction draw(t){const w=cv.width,h=cv.height;ctx.fillStyle='#000';ctx.fillRect(0,0,w,h);const p=locate(t);if(!p){ctx.fillStyle='#aaa';ctx.font=`${Math.round(w*.045)}px system-ui`;ctx.textAlign='center';ctx.fillText('Medya ekle',w/2,h/2);return}const {c,local}=p,a=assets.get(c.id),el=a.el,iw=a.kind==='image'?el.naturalWidth:el.videoWidth,ih=a.kind==='image'?el.naturalHeight:el.videoHeight;if(iw&&ih){const rot=c.rotate%180!==0;const rw=rot?ih:iw,rh=rot?iw:ih;const cover=Math.max(w/rw,h/rh),contain=Math.min(w/rw,h/rh);const zoom=clamp(Number(c.zoom)||1,.5,3),px=clamp(Number(c.panX)||0,-100,100)*w/100,py=clamp(Number(c.panY)||0,-100,100)*h/100;const scale=(c.fit==='cover'?cover:contain)*zoom*(a.kind==='image'&&c.motion==='zoom'?1+.15*local/dur(c):1);\nif(c.fit==='blur'){ctx.save();ctx.translate(w/2,h/2);ctx.rotate(c.rotate*Math.PI/180);ctx.filter=`blur(${Math.max(5,Math.round(Math.min(w,h)*.025))}px) brightness(.72)`;const bg=cover*1.16;try{ctx.drawImage(el,-iw*bg/2,-ih*bg/2,iw*bg,ih*bg)}catch{}ctx.restore()}\nctx.save();ctx.translate(w/2+px,h/2+py);ctx.rotate(c.rotate*Math.PI/180);ctx.filter=c.filter;try{ctx.drawImage(el,-iw*scale/2,-ih*scale/2,iw*scale,ih*scale)}catch{}ctx.restore();if(c.fade==='fade'){let alpha=1-Math.min(1,local/.35,(dur(c)-local)/.35);ctx.fillStyle=`rgba(0,0,0,${clamp(alpha,0,1)})`;ctx.fillRect(0,0,w,h)}}if(settings.text&&t>=layerStart('text')){const y=settings.pos==='top'?h*.12:settings.pos==='center'?h*.5:h*.87,fs=Math.round(w*settings.size);ctx.font=`bold ${fs}px system-ui`;ctx.textAlign='center';ctx.textBaseline='middle';ctx.lineWidth=Math.max(2,fs*.12);ctx.strokeStyle='#000';ctx.fillStyle='#fff';ctx.strokeText(settings.text,w/2,y,w*.9);ctx.fillText(settings.text,w/2,y,w*.9)} }\nasync function seekMedia(el,t){if(Math.abs(el.currentTime-t)<.045)return;const p=waitEvent(el,'seeked');el.currentTime=t;await p}\nlet seekSerial=0;async function scrub(t){const version=++seekSerial;time=clamp(t,0,total());const p=locate(time);if(p){const a=assets.get(p.c.id);if(a.kind==='video'){try{await seekMedia(a.el,p.c.start+p.local)}catch(e){status(e.message)}}}if(version===seekSerial){draw(time);clock()}}\nfunction clock(){ $('edSeek').max=total()||1;$('edSeek').value=time;$('edTime').textContent=`${fmt(time)} / ${fmt(total())}`; $('edBar').style.width=(total()?100*time/total():0)+'%'}\nconst frameFields=[['edZoom','zoom',1],['edPanX','panX',0],['edPanY','panY',0]];\nfunction frameLabel(id){$(id+'Value').textContent=(id==='edZoom'?Math.round(Number($(id).value)*100):Number($(id).value))+'%'}\nfunction frameTime(){if(locate(time)?.i!==selected)time=startOf(selected)}\nfunction refresh(){const c=clips[selected];$('edTrack').replaceChildren();clips.forEach((c,i)=>{const a=assets.get(c.id),b=document.createElement('button');b.type='button';b.className='edclip';b.style.width=clamp(dur(c)*25,64,170)+'px';b.setAttribute('aria-pressed',String(i===selected));b.draggable=true;b.addEventListener('dragstart',e=>e.dataTransfer.setData('text/plain',String(i)));b.addEventListener('dragover',e=>e.preventDefault());b.addEventListener('drop',e=>{e.preventDefault();const j=Number(e.dataTransfer.getData('text/plain'));if(Number.isInteger(j)&&j>=0&&j<clips.length&&j!==i)mutate(()=>{const [x]=clips.splice(j,1);clips.splice(i,0,x);selected=i;time=startOf(i)})});const img=document.createElement(a.kind==='image'?'img':'span');if(a.kind==='image'){img.src=a.url;img.alt=''}else img.textContent='▶ Video';const label=document.createElement('small');label.textContent=`${dur(c).toFixed(1)} sn`;b.append(img,label);b.title=a.name;b.onclick=()=>{if(busy||playing)return;selected=i;refresh();scrub(startOf(i))};$('edTrack').append(b)});\nfor(const id of ['edStart','edEnd','edFit','edRotate','edZoom','edPanX','edPanY','edFrameReset','edFilter','edMotion','edFade','edSplit','edDelete','edLeft','edRight'])$(id).disabled=!c||busy||playing||loading;if(c){$('edStart').value=c.start.toFixed(1);$('edEnd').value=c.end.toFixed(1);$('edStart').disabled=assets.get(c.id).kind==='image'||busy||playing||loading;$('edFit').value=c.fit;for(const [id,key,def] of frameFields){$(id).value=c[key]??def;frameLabel(id)}$('edRotate').value=String(c.rotate);$('edFilter').value=c.filter;$('edMotion').value=c.motion;$('edFade').value=c.fade} $('edText').value=settings.text;$('edTextPos').value=settings.pos;$('edTextSize').value=settings.size;$('edQuality').value=settings.quality;$('edMusicVolume').value=settings.musicVolume;$('edOriginal').value=settings.original;for(const b of $('edRatios').querySelectorAll('button')){b.setAttribute('aria-pressed',String(b.dataset.ratio===settings.ratio));b.classList.toggle('primary',b.dataset.ratio===settings.ratio)}$('edAudioLabel').textContent=`Müzik: ${settings.music?assets.get(settings.music).name:'yok'} · Seslendirme: ${settings.voice?'hazır':'yok'}`;\n$('edUndo').disabled=!past.length||busy||playing||loading;$('edRedo').disabled=!future.length||busy||playing||loading;$('edExport').disabled=!clips.length||busy||playing||loading;$('edPlay').disabled=!clips.length||busy||loading;$('edPlay').textContent=playing?'Ⅱ Duraklat':'▶ Oynat';$('edSeek').disabled=busy||playing||loading;$('edCancel').hidden=!busy;for(const id of ['edAdd','edMusicAdd','edMusicRemove','edVoiceGo','edVoiceRemove','edImageGo','edText','edTextPos','edTextSize','edMusicVolume','edOriginal','edQuality'])$(id).disabled=busy||playing||loading;for(const b of $('edRatios').querySelectorAll('button'))b.disabled=busy||playing||loading;clock()}\nfunction selectTab(tab){for(const p of root.querySelectorAll('[data-panel]'))p.hidden=p.dataset.panel!==tab;for(const b of $('edTools').querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset.tab===tab))}for(const b of $('edTools').querySelectorAll('button'))b.onclick=()=>selectTab(b.dataset.tab);selectTab('clip');\n$('edAdd').onclick=()=>$('edFiles').click();$('edFiles').onchange=async()=>{const files=[...$('edFiles').files];$('edFiles').value='';if(!files.length)return;loading=true;refresh();try{for(const f of files){if(clips.length>=10||total()>=29.75)throw Error('Proje sınırına ulaşıldı.');const kind=f.type.startsWith('image/')?'image':f.type.startsWith('video/')?'video':null;if(!kind)throw Error('Desteklenmeyen dosya türü.');addClip(await asset(f,kind))}status('Medya eklendi.');await scrub(time)}catch(e){status(e.message)}finally{loading=false;refresh()}};\n$('edUndo').onclick=()=>{if(past.length&&!busy&&!playing&&!loading){future.push(snap());restore(past.pop());scrub(time)}};$('edRedo').onclick=()=>{if(future.length&&!busy&&!playing&&!loading){past.push(snap());restore(future.pop());scrub(time)}};\n$('edDelete').onclick=()=>mutate(()=>{clips.splice(selected,1);selected=Math.min(selected,clips.length-1);time=selected<0?0:startOf(selected);scrub(time)});for(const [id,delta] of [['edLeft',-1],['edRight',1]])$(id).onclick=()=>{const j=selected+delta;if(j<0||j>=clips.length)return;mutate(()=>{[clips[selected],clips[j]]=[clips[j],clips[selected]];selected=j;time=startOf(j);scrub(time)})};\n$('edSplit').onclick=()=>{const p=locate(time);if(!p||clips.length>=10||p.local<.25||dur(p.c)-p.local<.25)return status('Bölmek için zaman çizelgesinde klibin ortasına git.');mutate(()=>{const c=p.c,split=c.start+p.local;clips.splice(p.i,1,{...c,end:split},{...c,start:split});selected=p.i+1})};\nfor(const id of ['edStart','edEnd'])$(id).onchange=()=>{const c=clips[selected];if(!c)return;const a=assets.get(c.id),s=a.kind==='image'?c.start:Number($('edStart').value),e=Number($('edEnd').value),max=a.kind==='image'?30:a.el.duration;if(!Number.isFinite(s)||!Number.isFinite(e)||s<0||e>max||e-s<.25||total()-dur(c)+e-s>30.001){status('Geçerli başlangıç ve bitiş seç; toplam en fazla 30 saniye.');refresh();return}mutate(()=>{c.start=s;c.end=e;time=startOf(selected);scrub(time)})};\nfor(const [id,key] of [['edFit','fit'],['edRotate','rotate'],['edFilter','filter'],['edMotion','motion'],['edFade','fade']])$(id).onchange=()=>{const c=clips[selected];if(c)mutate(()=>{c[key]=id==='edRotate'?Number($(id).value):$(id).value;frameTime();scrub(time)})};\nfor(const [id,key,def] of frameFields){$(id).oninput=()=>{const c=clips[selected];if(!c||busy||playing||loading)return;frameLabel(id);frameTime();const old=c[key];c[key]=Number($(id).value);draw(time);clock();c[key]=old};$(id).onchange=()=>{const c=clips[selected];if(!c)return;const v=Number($(id).value);mutate(()=>{c[key]=v;frameTime();scrub(time)})}}\n$('edFrameReset').onclick=()=>{const c=clips[selected];if(c)mutate(()=>{c.zoom=1;c.panX=0;c.panY=0;frameTime();scrub(time)})};\nfor(const [id,key,num] of [['edText','text',false],['edTextPos','pos',false],['edTextSize','size',true],['edQuality','quality',false],['edMusicVolume','musicVolume',true],['edOriginal','original',true]])$(id).onchange=()=>{const v=$(id).value;mutate(()=>{settings[key]=num?Number(v):v;if(key==='quality')dimensions()})};for(const b of $('edRatios').querySelectorAll('button'))b.onclick=()=>mutate(()=>{settings.ratio=b.dataset.ratio;dimensions()});$('edSeek').oninput=()=>{scrub(Number($('edSeek').value))};\n$('edMusicAdd').onclick=()=>$('edMusic').click();$('edMusic').onchange=async()=>{const f=$('edMusic').files[0];$('edMusic').value='';if(!f)return;loading=true;refresh();try{const id=await asset(f,'audio');remember();settings.music=id;settings.musicAt=0;status('Müzik eklendi.')}catch(e){status(e.message)}finally{loading=false;refresh()}};for(const [id,key] of [['edMusicRemove','music'],['edVoiceRemove','voice']])$(id).onclick=()=>mutate(()=>{settings[key]=null});\nasync function req(path,options={}){const r=await fetch(path,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.timeout(path.endsWith('/image')||path.endsWith('/voice')?110000:40000),...options});if(!r.ok){let d;try{d=await r.json()}catch{}throw Error(d?.error||'İşlem başarısız.')}return r}async function quota(){const d=await(await req('/studio-beta/quota')).json();csrf=d.csrf;$('edQuota').textContent=`Kalan haftalık video hakkı: ${d.remaining}/5`;return d}async function terms(){const d=await(await req('/guest-terms')).json();if(!d.accepted)throw Error('Önce kullanım koşullarını kabul edin.');return d}async function post(path,data){if(!csrf)await quota();return req(path,{method:'POST',headers:{'Content-Type':'application/json','X-Zavix-Studio':'1','X-Zavix-CSRF':csrf},body:JSON.stringify(data)})}async function qaction(action,ticket){const d=await(await post('/studio-beta/quota',{action,ticket})).json();$('edQuota').textContent=`Kalan haftalık video hakkı: ${d.remaining}/5`;return d}\n$('edVoiceGo').onclick=async()=>{if(loading||busy||playing)return;const text=$('edVoiceText').value.trim();if(!text)return status('Seslendirilecek metni yaz.');loading=true;refresh();try{await terms();status('Ses oluşturuluyor…');const r=await post('/studio-beta/voice',{text,rate:Number($('edVoiceRate').value),language:$('edVoiceLang').value});const blob=await r.blob();if(!blob.type.startsWith('audio/'))throw Error('Ses yanıtı geçersiz.');const id=await asset(new File([blob],'AI seslendirme.mp3',{type:blob.type}),'audio');remember();settings.voice=id;settings.voiceAt=0;status('Seslendirme projeye eklendi.')}catch(e){status(e.message)}finally{loading=false;refresh()}};\n$('edImageGo').onclick=async()=>{if(loading||busy||playing)return;const prompt=$('edPrompt').value.trim();if(!prompt)return status('Görsel tarifini yaz.');if(clips.length>=10||total()>=29.75)return status('Proje sınırı doldu.');loading=true;refresh();try{const d=await terms();if(!d.permissions?.image)throw Error('Önce İşleme izinleri bağlantısından AI görsel iznini aç.');status('Görsel oluşturuluyor…');const r=await post('/studio-beta/image',{prompt,style:$('edStyle').value,quality:'standard',consent:true});const blob=await r.blob();if(!blob.type.startsWith('image/'))throw Error('Görsel yanıtı geçersiz.');addClip(await asset(new File([blob],'AI görsel',{type:blob.type}),'image'));status('AI görsel projeye eklendi.')}catch(e){status(e.message)}finally{loading=false;refresh()}};\n// A shared clock for preview and export. Native media is played through a local Web Audio mix.\nasync function audioInit(){if(!ac){const AudioCtx=window.AudioContext||window.webkitAudioContext;if(!AudioCtx)throw Error('Tarayıcı ses miksajını desteklemiyor.');ac=new AudioCtx();dest=ac.createMediaStreamDestination();master=ac.createGain();master.connect(ac.destination);master.connect(dest)}await ac.resume();for(const a of assets.values()){if(a.kind==='image'||a.gain)continue;const source=ac.createMediaElementSource(a.el);a.gain=ac.createGain();source.connect(a.gain);a.gain.connect(master)}}\nfunction pauseAll(){for(const a of assets.values())if(a.kind!=='image')a.el.pause();active=null}async function startBackground(t){for(const key of ['music','voice']){const id=settings[key];if(!id)continue;const a=assets.get(id),local=t-layerStart(key),length=layerDuration(key);a.gain.gain.value=key==='music'?settings.musicVolume:1;a.el.loop=key==='music';if(local<0||local>=length){a.el.pause();continue}if(a.el.paused){await seekMedia(a.el,key==='music'?local%a.el.duration:local);await a.el.play()}}}\nasync function activate(p){if(active)active.el.pause();active=null;if(!p)return;const a=assets.get(p.c.id);if(a.kind==='video'){await seekMedia(a.el,p.c.start+p.local);a.gain.gain.value=settings.original;await a.el.play();active=a}}\nasync function run(from,exporting){let current=-1,offset=from;stopRequested=false;await audioInit();pauseAll();await startBackground(from);let last=performance.now();return new Promise((resolve,reject)=>{const finish=(err)=>{cancelAnimationFrame(raf);pauseAll();err?reject(err):resolve()};const step=async now=>{try{if(stopRequested||document.hidden&&exporting){if(exporting)throw Error('Dışa aktarma iptal edildi.');return finish()}const delta=Math.max(0,now-last)/1000;last=now;if(current!==-1)offset=Math.min(total(),offset+delta);time=offset;await startBackground(offset);const p=locate(offset);if(p&&p.i!==current){await activate(p);current=p.i;last=performance.now()}draw(time);clock();if(offset>=total()-.001)return finish();raf=requestAnimationFrame(step)}catch(e){finish(e)}};raf=requestAnimationFrame(step)})}\n$('edPlay').onclick=async()=>{if(busy||loading)return;if(playing){stopRequested=true;return}if(!clips.length)return;playing=true;refresh();try{await run(time>=total()-.03?0:time,false)}catch(e){status(e.message)}finally{playing=false;refresh()}};\n$('edCancel').onclick=()=>{stopRequested=true};\n\nfunction canShareOutput(){try{return !!(outputFile&&navigator.share&&navigator.canShare&&navigator.canShare({files:[outputFile]}))}catch{return false}}\n$('edShare').onclick=async()=>{if(!canShareOutput())return;try{await navigator.share({files:[outputFile],title:'DKVideo'})}catch(e){if(e.name!=='AbortError')$('edDownloadNote').textContent='Paylaşım açılamadı. Videoyu indirip paylaşabilirsin.'}};\n$('edDownload').addEventListener('click',()=>{$('edDownloadNote').textContent='İndirme isteği gönderildi. Chrome’un İndirilenler bölümünü kontrol et.'});\n$('edContinue').onclick=()=>{$('edResult').pause();$('edResultPanel').hidden=true;$('edReopen').hidden=false;$('edExport').focus({preventScroll:true})};$('edResultClose').onclick=$('edContinue').onclick;\n$('edReopen').onclick=()=>{if(!outputFile)return;$('edResultPanel').hidden=false;$('edReopen').hidden=true;$('edResultPanel').scrollIntoView({block:'start'})};\n$('edExport').onclick=async()=>{if(busy||playing||loading||!clips.length)return;if(!cv.captureStream||!window.MediaRecorder)return status('Güncel Chrome kullan.');busy=true;stopRequested=false;refresh();let ticket=null,committed=false,stream=null;try{await audioInit();await terms();await quota();const withAudio=!!(settings.music||settings.voice||(settings.original>0&&clips.some(c=>assets.get(c.id).kind==='video')));const mime=(withAudio?['video/mp4;codecs=avc1,mp4a.40.2','video/mp4','video/webm;codecs=vp8,opus','video/webm']:['video/mp4;codecs=avc1','video/mp4','video/webm;codecs=vp8','video/webm']).find(x=>MediaRecorder.isTypeSupported(x));if(!mime)throw Error('Video dışa aktarma desteklenmiyor.');ticket=(await qaction('reserve')).ticket;if(stopRequested)throw Error('İptal edildi.');dimensions(true);time=0;await scrub(0);stream=cv.captureStream(30);if(withAudio)for(const t of dest.stream.getAudioTracks())stream.addTrack(t);const chunks=[];recorder=new MediaRecorder(stream,{mimeType:mime,videoBitsPerSecond:settings.quality==='1080'?5000000:2500000});const done=new Promise((resolve,reject)=>{recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};recorder.onerror=()=>reject(Error('Video kaydı başarısız.'));recorder.onstop=()=>resolve(new Blob(chunks,{type:recorder.mimeType||mime}))});done.catch(()=>{});status('Video hazırlanıyor. Ekranı açık tut.');recorder.start();await run(0,true);recorder.stop();const blob=await done;if(!blob.size||stopRequested)throw Error('Dışa aktarma tamamlanmadı.');await qaction('commit',ticket);committed=true;if(output)URL.revokeObjectURL(output);const extension=blob.type.includes('mp4')?'mp4':'webm';outputFile=new File([blob],`dkvideo-${Date.now()}.${extension}`,{type:extension==='mp4'?'video/mp4':'video/webm'});output=URL.createObjectURL(outputFile);$('edResult').src=output;$('edResult').hidden=false;$('edDownload').href=output;$('edDownload').download=outputFile.name;$('edDownload').hidden=false;$('edResultInfo').textContent=`${extension.toUpperCase()} · ${settings.quality}p · ${fmt(total())} · ${(blob.size/1048576).toFixed(1)} MB`;$('edShare').hidden=!canShareOutput();$('edDownloadNote').textContent='Videoyu cihazına kaydetmek için İndir’e dokun.';$('edResultPanel').hidden=false;$('edReopen').hidden=true;status('Video hazır. İndirebilirsin.');}catch(e){status(e.message||'Dışa aktarma başarısız.')}finally{if(recorder&&recorder.state!=='inactive')try{recorder.stop()}catch{}recorder=null;if(stream)stream.getVideoTracks().forEach(t=>t.stop());pauseAll();if(ticket&&!committed)try{await qaction('release',ticket)}catch{}busy=false;dimensions();refresh();scrub(time);if(committed&&outputFile&&!$('edResultPanel').hidden){$('edResultPanel').focus({preventScroll:true});$('edResultPanel').scrollIntoView({block:'start',behavior:'auto'})}}};\nwindow.addEventListener('pagehide',()=>{stopRequested=true;pauseAll()});document.addEventListener('visibilitychange',()=>{if(document.hidden&&(busy||playing))stopRequested=true});dimensions();refresh();draw(0);quota().catch(e=>$('edQuota').textContent=e.message);\n})();\n"

_dk411_workspace_old=_b28_workspace
def _b28_workspace(tool):
    if tool not in ('create','edit') or request.args.get('classic')=='1':
        return _dk411_workspace_old(tool)
    if not _beta_enabled() or not _acct_persistent():
        return _beta_account_page('Stüdyo şu an kullanılamıyor.',503)
    try:
        if not _beta_current():return _acct_redirect(_BETA,303)
        csrf=_beta_csrf()
        r=_beta_page(_DK411_HTML,script=_DK411_JS,csrf=csrf)
        h=r.get_data(as_text=True).replace('<title>ZAVIX Studio BETA</title>','<title>DKVideo Editör</title>')
        r.set_data(h)
        return r
    except Exception:
        app.logger.exception('DKVideo editor unavailable')
        return _beta_account_page('Editör şu an kullanılamıyor.',503)

# Both historical routes open the same editor, except the explicit fallback.
# The existing GET route functions look up _b28_workspace dynamically.
_DK409_MENU_JS += r'''(()=>{const d=document.querySelector('.dkdrawer,#drawer');if(!d)return;const matches=[...d.querySelectorAll('a[href]')];for(const a of matches){let p;try{p=new URL(a.getAttribute('href'),location.href).pathname}catch{continue}if(p==='/studio-beta/edit'){a.remove();continue}if(p==='/studio-beta/create'){let text=[...a.childNodes].find(n=>n.nodeType===3&&n.textContent.trim());const span=a.querySelector('span');const title=document.documentElement.lang==='en'?'Create and edit video':'Video oluştur ve düzenle';if(span)span.textContent=title;else if(text)text.textContent=' '+title;else a.append(document.createTextNode(title));if(span?.hasAttribute('data-tr'))span.setAttribute('data-tr','Video oluştur ve düzenle')}}})();'''
_DK409_EN['Video oluştur ve düzenle']='Create and edit video'


# V40.11.3 — homepage download and preview coordination; editor unchanged.
import preview as _dk40113_preview
import progress as _dk40113_progress
_dk40113_preview.SCRIPT = "<script>\n(()=>{\nconst get=id=>document.getElementById(id), input=get('url'), btn=get('preview-button'), card=get('preview-card'), cover=get('preview-cover'), msg=get('preview-message');\nif(!input||!btn||!card||!cover||!msg)return;\nconst words={tr:{button:'Video önizle',loading:'Önizleme hazırlanıyor…',invalid:'Geçerli bir video bağlantısı gir.',busy:'Sunucu yoğun. Tekrar deneyebilirsin.',unavailable:'Önizleme alınamadı. İndirmeyi deneyebilir veya tam video bağlantısını kullanabilirsin.',timeout:'Önizleme zaman aşımına uğradı. İndirmeyi deneyebilirsin.',youtube:'YouTube önizlemesi şu anda kısıtlı.',title:'Başlık bilgisi yok',duration:'Süre',quality:'Çözünürlükler',unknown:'Bilinmiyor',terms_required:'Önce kullanım koşullarını kabul et.',service:'Önizleme hizmeti geçici olarak kullanılamıyor.'},en:{button:'Preview video',loading:'Preparing preview…',invalid:'Enter a valid video link.',busy:'Server busy. Try again.',unavailable:'Preview unavailable. Try downloading or use the full video link.',timeout:'Preview timed out. You can try downloading.',youtube:'YouTube preview is currently limited.',title:'Title unavailable',duration:'Duration',quality:'Resolutions',unknown:'Unknown',terms_required:'Accept the terms first.',service:'Preview service temporarily unavailable.'}};\nconst t=k=>(words[document.documentElement.lang]||words.tr)[k]||k;\nlet state='',info=null,active=null,revision=0,source='',debounce,blocked=false;\nfunction render(){btn.textContent=t(active?'loading':'button');btn.disabled=!!active||input.disabled||blocked;msg.textContent=state?t(state):'';card.hidden=!info;if(!info)return;get('preview-platform').textContent=info.platform||'';get('preview-title').textContent=info.title||t('title');const d=info.duration;get('preview-duration').textContent=t('duration')+': '+(Number.isFinite(d)?Math.floor(d/60)+':'+String(d%60).padStart(2,'0'):t('unknown'));const r=Array.isArray(info.resolutions)?info.resolutions:[];get('preview-quality').textContent=t('quality')+': '+(r.length?r.map(n=>n+'p').join(' · '):t('unknown'));}\nfunction clear(){revision++;info=null;state='';cover.hidden=true;cover.removeAttribute('src');render();}\nfunction valid(u){try{const p=new URL(u);return p.protocol==='https:'&&['www.tiktok.com','vm.tiktok.com','vt.tiktok.com','www.instagram.com','instagram.com','x.com','twitter.com','www.x.com','www.twitter.com','mobile.x.com','mobile.twitter.com','www.youtube.com','youtube.com','m.youtube.com','youtu.be'].includes(p.hostname)&&p.pathname!=='/'}catch{return false}}\nfunction schedule(){clearTimeout(debounce);const u=input.value.trim();if(u===source&&(active||info))return;clear();if(!valid(u)||blocked)return;debounce=setTimeout(()=>{if(!blocked&&!input.disabled&&!active)btn.click()},850)}\ninput.addEventListener('input',schedule);get('paste')?.addEventListener('click',()=>setTimeout(()=>{if(input.value.trim()!==source&&!active&&!blocked)schedule()},500));\ncover.addEventListener('error',()=>{cover.hidden=true;card.classList.add('no-cover')});\nbtn.addEventListener('click',()=>{\n clearTimeout(debounce);if(active||blocked||input.disabled)return;const url=input.value.trim();if(!valid(url)){state='invalid';render();return;}\n clear();const current=revision;source=url;state='loading';const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),35000);\n active=(async()=>{try{const res=await fetch('/preview',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({url}),signal:controller.signal});const data=await res.json().catch(()=>({}));if(current!==revision)return;if(!res.ok){state=data.code==='terms_required'?'terms_required':res.status===429?'busy':res.status===504?'timeout':res.status>=500?'service':Object.hasOwn(words.tr,data.error)?data.error:'unavailable';return;}if(!data||typeof data!=='object'||!data.platform){state='unavailable';return;}info=data;state='';card.classList.toggle('no-cover',!data.thumbnail);if(data.thumbnail){cover.src=data.thumbnail;cover.hidden=false;}}catch(e){if(current===revision)state=e.name==='AbortError'?'timeout':'unavailable';}finally{clearTimeout(timer);active=null;render();if(!blocked&&input.value.trim()!==source&&valid(input.value.trim()))schedule();}})();render();\n});\nwindow.dkDownloadPreview={async pause(){blocked=true;clearTimeout(debounce);render();if(active)await active;},resume(){blocked=false;render();}};\nnew MutationObserver(render).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});new MutationObserver(render).observe(input,{attributes:true,attributeFilter:['disabled']});render();\n})();\n</script>"
_dk40113_progress.SCRIPT = "<script>\n(()=>{\nconst el=id=>document.getElementById(id),form=el('form'),box=el('real-progress'),bar=el('real-progress-bar');if(!form||!box||typeof say!=='function'||typeof translate!=='function')return;\nconst words={tr:{waiting:'Önizleme tamamlanıyor…',preparing:'Video bilgileri alınıyor…',source:'Video sunucuya indiriliyor…',processing:'Dosya hazırlanıyor…',transfer:'Telefona aktarılıyor…',received:'Dosya hazır',download:'Dosyayı indir',ready:'Dosya hazır. İndirmek için aşağıdaki düğmeye bas.',failed:'Video indirilemedi. Bağlantıyı kontrol edip tekrar dene.',timeout:'İndirme zaman aşımına uğradı. Daha kısa bir video veya tam bağlantıyı dene.',network:'Sunucuya bağlanılamadı. Tekrar dene.',busy:'Sunucu yoğun. Biraz sonra tekrar dene.',terms:'Önce kullanım koşullarını kabul et.',invalid:'Geçerli bir HTTPS video bağlantısı gir.'},en:{waiting:'Finishing preview…',preparing:'Fetching video details…',source:'Downloading video to server…',processing:'Preparing file…',transfer:'Transferring to device…',received:'File ready',download:'Download file',ready:'File ready. Tap the button below to save it.',failed:'Could not download. Check the link and try again.',timeout:'Download timed out. Try a shorter video or full link.',network:'Could not connect. Try again.',busy:'Server busy. Try again shortly.',terms:'Accept the terms first.',invalid:'Enter a valid HTTPS video link.'}};\nconst t=k=>(words[document.documentElement.lang]||words.tr)[k]||k;const finite=x=>typeof x==='number'&&Number.isFinite(x)&&x>=0;\nlet display={phase:'preparing'},resultURL=null,recorded=false,completedFmt='',completedQuality='';\nconst save=document.createElement('a');save.className='download';save.id='dk40113-save';save.hidden=true;save.style.cssText='display:block;text-align:center;margin:8px 0;';box.after(save);\nfunction clearSave(){save.hidden=true;save.removeAttribute('href');if(resultURL){URL.revokeObjectURL(resultURL);resultURL=null;}recorded=false;}\nsave.addEventListener('click',()=>{if(!resultURL||recorded)return;recorded=true;try{if(typeof recordDownload==='function')recordDownload(completedFmt,completedQuality)}catch{}say('Dosya tarayıcının indirme yöneticisine gönderildi.');});\nwindow.addEventListener('pagehide',e=>{if(!e.persisted)clearSave()});\nfunction render(){const d=display;el('real-phase').textContent=t(d.phase);const known=finite(d.done)&&finite(d.total)&&d.total>0;let p=known?Math.min(d.phase==='received'?100:99,Math.floor(d.done/d.total*100)):null;if(d.phase==='received')p=100;if(p===null)bar.removeAttribute('value');else bar.value=p;el('real-percent').textContent=p===null?'':(d.estimated?'≈ ':'')+p+'%';el('real-progress-meta').textContent=finite(d.done)?(d.done/1048576).toFixed(1)+' MB'+(known?' / '+(d.total/1048576).toFixed(1)+' MB':''):'';save.textContent='↓ '+t('download');}\nfunction show(d){display=d;box.hidden=false;render();}new MutationObserver(render).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});\nform.onsubmit=async e=>{\n e.preventDefault();if(busy)return;const url=el('url').value.trim();try{if(new URL(url).protocol!=='https:')throw Error()}catch{say(t('invalid'));return}\n const fmt=el('format').value,quality=el('quality').value,btn=el('go'),key=Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('');\n busy=true;clearSave();[btn,el('format'),el('quality'),el('url'),el('paste')].forEach(x=>x.disabled=true);el('progress').hidden=true;btn.textContent=translate('Hazırlanıyor…');say('');show({phase:'waiting'});\n let active=true,transfer=false,timer,success=false;\n async function poll(){if(!active||transfer)return;const ctrl=new AbortController(),deadline=setTimeout(()=>ctrl.abort(),3500);try{const r=await fetch('/download-progress/'+key,{cache:'no-store',signal:ctrl.signal});if(r.ok){const d=await r.json();if(active&&!transfer&&['preparing','source','processing'].includes(d.phase))show(d)}}catch{}finally{clearTimeout(deadline);if(active&&!transfer)timer=setTimeout(poll,1800)}}\n try{\n   if(window.dkDownloadPreview)await window.dkDownloadPreview.pause();show({phase:'preparing'});timer=setTimeout(poll,1200);\n   const xhr=new XMLHttpRequest();xhr.open('POST','/download');xhr.responseType='blob';xhr.timeout=115000;xhr.setRequestHeader('Content-Type','application/json');xhr.setRequestHeader('X-Zavix-Progress',key);xhr.setRequestHeader('X-Zavix-Lang',document.documentElement.lang==='en'?'en':'tr');\n   const blob=await new Promise((resolve,reject)=>{let settled=false;const finish=(err,b)=>{if(settled)return;settled=true;clearTimeout(watchdog);err?reject(err):resolve(b)};const watchdog=setTimeout(()=>{finish(Error(t('timeout')));xhr.abort()},120000);\n     xhr.onprogress=ev=>{if(settled||xhr.status!==200)return;transfer=true;clearTimeout(timer);show({phase:'transfer',done:ev.loaded,total:ev.lengthComputable?ev.total:null});};\n     xhr.onload=async()=>{const type=(xhr.getResponseHeader('Content-Type')||'').toLowerCase();if(xhr.status>=200&&xhr.status<300&&xhr.response?.size&&(type.startsWith('video/')||type.startsWith('audio/')||type.includes('octet-stream'))){finish(null,xhr.response);return;}let data={};try{data=JSON.parse(await xhr.response.text())}catch{}const msg=data.code==='terms_required'?t('terms'):xhr.status===429?t('busy'):xhr.status===504?t('timeout'):typeof data.error==='string'?data.error:t('failed');finish(Error(msg));};\n     xhr.onerror=()=>finish(Error(t('network')));xhr.ontimeout=()=>finish(Error(t('timeout')));xhr.onabort=()=>finish(Error(t('failed')));try{xhr.send(JSON.stringify({url,format:fmt,quality}))}catch{finish(Error(t('network')))}\n   });\n   transfer=true;resultURL=URL.createObjectURL(blob);completedFmt=fmt;completedQuality=quality;save.href=resultURL;save.download='DKVideo.'+fmt;save.hidden=false;show({phase:'received',done:blob.size,total:blob.size});success=true;say(t('ready'));\n }catch(err){say(err.message||t('failed'));}finally{active=false;clearTimeout(timer);if(!success)box.hidden=true;el('format').disabled=false;el('quality').disabled=el('format').value==='mp3';el('url').disabled=false;el('paste').disabled=false;busy=false;btn.disabled=false;btn.textContent=translate('↓  İndir');window.dkDownloadPreview?.resume();}\n};\n})();\n</script>"
_DK409_CSS += '\n#real-progress,.preview-card{background:var(--dk-card)!important;color:var(--dk-text)!important;border:1px solid var(--dk-line)!important;box-shadow:none!important}#real-progress-bar{accent-color:var(--dk-action)!important;color:var(--dk-action)!important}#real-progress-bar::-webkit-progress-bar{background:var(--dk-field)!important;border-radius:8px}#real-progress-bar::-webkit-progress-value{background:var(--dk-action)!important;border-radius:8px}#real-progress-bar::-moz-progress-bar{background:var(--dk-action)!important}#real-progress-meta,.preview-meta,.preview-message{color:var(--dk-sub)!important}.preview-title,#real-phase,#real-percent{color:var(--dk-text)!important}.preview-cover{background:var(--dk-field)!important}#dk40113-save[hidden]{display:none!important}#dk40113-save{background:var(--dk-action)!important;color:var(--dk-action-text)!important;border-radius:10px;padding:12px;text-decoration:none!important}'

# Log only status and error category, never URLs or account information.
_dk40113_preview_old=app.view_functions["video_preview"]
def _dk40113_preview_view():
    r=make_response(_dk40113_preview_old())
    if r.status_code>=400:
        data=r.get_json(silent=True) or {}
        code=data.get("error", "unknown") if isinstance(data,dict) else "unknown"
        app.logger.warning("DKVideo preview result: HTTP %s (%s)",r.status_code,code if code in ("invalid","youtube","busy","unavailable","timeout") else "unknown")
    return r
app.view_functions["video_preview"]=_dk40113_preview_view


# V40.11.4: private Studio / social guide beta. Never trust client-side hiding.
# Set DKVIDEO_OWNER_EMAIL to the owner's verified Google account on Render.
from flask import g as _dk40114_g
_DK40114_PUBLIC_SUFFIXES=frozenset(('', '/account','/account/action','/account/export','/password-start','/google-link','/plans','/test-access'))

def _dk40114_owner():
    if hasattr(_dk40114_g,'dk40114_owner'):return _dk40114_g.dk40114_owner
    _dk40114_g.dk40114_owner=False
    configured=_dk_email(os.getenv('DKVIDEO_OWNER_EMAIL','').strip())
    if not configured:return False
    try:
        current=_beta_current()
        if not current:return False
        data=current[2];profile=data.get('google_profile') or {}
        # This profile and subject are set only by validated Google OIDC userinfo.
        actual=_dk_email(profile.get('email',''))
        _dk40114_g.dk40114_owner=bool(data.get('google_subject') and actual and _acct_hmac.compare_digest(actual.encode(),configured.encode()))
    except Exception:
        app.logger.warning('DKVideo private beta access check unavailable')
    return _dk40114_g.dk40114_owner

@app.get(_BETA+'/test-access')
def dk40114_access_status():
    r=make_response({'allowed':_dk40114_owner()})
    r.headers['Cache-Control']='private, no-store, max-age=0'
    r.headers['Vary']='Cookie'
    return r

def _dk40114_guard():
    path=request.path
    if not path.startswith(_BETA+'/') or path[len(_BETA):] in _DK40114_PUBLIC_SUFFIXES:return None
    if _dk40114_owner():return None
    # Public editor only: preserve the owner-only classic workspaces and AI endpoints.
    if path in (_BETA+'/create',_BETA+'/edit') and request.method in ('GET','HEAD') and request.args.get('classic')!='1':return None
    if path==_BETA+'/quota' and request.method in ('GET','HEAD','POST'):return None
    if path==_BETA+'/story' and request.method in ('GET','HEAD'):
        if not _beta_current():return _acct_redirect(_BETA,303)
        r=_beta_page('<main><h1>Metinden video</h1><section class="panel"><p>Bu özel test için proje sahibinin Google hesabıyla giriş yapılması gerekiyor.</p><a class="download" href="/studio-beta/account">Hesabım</a><p><a href="/studio-beta">Giriş ekranı</a></p></section></main>',403)
        r.headers['Cache-Control']='private, no-store, max-age=0';r.headers['Vary']='Cookie';return r
    if request.method not in ('GET','HEAD') or path in (_BETA+'/quota',_BETA+'/image-status'):
        r=make_response({'error':'Test aşamasında, yakında sizlerle.','code':'private_beta'},403)
    else:
        r=_beta_page('<main><h1>DKVideo</h1><section class="panel"><h2>Test aşamasında</h2><p>Yakında sizlerle.</p><a class="download" href="/">Ana sayfaya dön</a></section></main>',403)
    r.headers['Cache-Control']='private, no-store, max-age=0';r.headers['Vary']='Cookie'
    return r
# Run before other beta guards, so no private tool can be reached directly.
app.before_request_funcs.setdefault(None,[]).insert(0,_dk40114_guard)

_DK409_CSS += """\n.dk40114-note{display:block!important;font-size:11px!important;line-height:1.4!important;font-weight:400!important;color:var(--dk-sub)!important;margin:3px 0 8px!important;letter-spacing:0!important;text-transform:none!important}.dk40114-lock{display:inline-block!important;width:13px!important;height:13px!important;margin-left:6px;vertical-align:middle;stroke:currentColor;fill:none}.dk40114-lock[hidden]{display:none!important}.dk40114-private[data-dk-locked='1']{display:none!important}.dk40114-restricted{cursor:default!important}.dk40114-restricted h3{margin-bottom:2px!important}\n"""
_DK40114_MENU_JS=r"""
(()=>{
 const d=document.querySelector('.dkdrawer,#drawer');
 if(!d)return;
 const norm=s=>s.trim().toLocaleLowerCase('tr-TR').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').replace(/ı/g,'i');
 const en=()=>{try{return (localStorage.getItem('zavix-language')||document.documentElement.lang||'tr').startsWith('en')}catch{return false}};
 const note=()=>en()?'In testing · Coming soon':'Test aşamasında · Yakında sizlerle';
 const toolPaths=new Set(['story','voice','captions','dub','image','transcribe','quota','image-status'].map(s=>'/studio-beta/'+s));
 const privateRows=new Set();
 const route=a=>{try{return new URL(a.getAttribute('href'),location.href).pathname}catch{return ''}};
 for(const a of d.querySelectorAll('a[href]'))if(toolPaths.has(route(a)))privateRows.add(a);
 for(const e of d.querySelectorAll('.drawer-row,.future,span,p,div')){
   if(/^(gercek ai video|real ai video)/.test(norm(e.textContent))&&(e.children.length===0||e.matches('.drawer-row,.future')))privateRows.add(e.closest('.drawer-row,.future')||e);
 }
 const social=d.querySelector('.dk40101-social');
 if(social)for(const e of social.querySelectorAll('details'))privateRows.add(e);
 const headings=[...d.querySelectorAll('h2,h3,h4,strong,.drawer-title,.drawer-section-title,.menu-label,.section-title,.drawer-group')].filter(e=>['dkvideo studio','dkvideo studyo','sosyal medya rehberi','social media guide'].includes(norm(e.textContent)));
 const notes=[];for(const h of headings){
   const small=document.createElement('small');small.className='dk40114-note';small.textContent=note();h.after(small);notes.push(small);
   const lock=document.createElementNS('http://www.w3.org/2000/svg','svg');lock.setAttribute('viewBox','0 0 24 24');lock.setAttribute('class','dk40114-lock');lock.setAttribute('stroke-width','1.7');lock.setAttribute('aria-hidden','true');const path=document.createElementNS(lock.namespaceURI,'path');path.setAttribute('d','M7 10V7a5 5 0 0 1 10 0v3M5 10h14v11H5z');lock.append(path);h.append(lock);
 }
 const setAllowed=allowed=>{
   for(const e of privateRows){e.classList.add('dk40114-private');e.dataset.dkLocked=allowed?'0':'1';if(!allowed&&e.tagName==='DETAILS')e.open=false;}
   for(const h of headings){h.querySelector('.dk40114-lock')?.toggleAttribute('hidden',allowed);h.classList.toggle('dk40114-restricted',!allowed);}
   for(const n of notes){const studio=/^dkvideo (studio|studyo)/.test(norm(n.previousElementSibling?.textContent||''));n.textContent=studio?(en()?'Video editor · BETA; other tools coming soon':'Video düzenleyici · BETA; diğer araçlar yakında'):note();}
 };
 setAllowed(false);
 // The beta session cookie is scoped to /studio-beta; this endpoint receives it.
 // UI never grants permission: every private endpoint is independently checked.
 fetch('/studio-beta/test-access',{credentials:'same-origin',cache:'no-store'}).then(r=>r.ok?r.json():null).then(j=>setAllowed(j?.allowed===true)).catch(()=>setAllowed(false));
})();
"""
_DK409_MENU_JS += _DK40114_MENU_JS


# V40.11.5: stable stage progress, bounded public metadata cache and codec preference.
import hashlib as _dk40115_hashlib
import threading as _dk40115_threading
import time as _dk40115_time
from collections import OrderedDict as _dk40115_OrderedDict
_dk40115_preview_cache=_dk40115_OrderedDict()
_dk40115_preview_lock=_dk40115_threading.Lock()
_dk40115_preview_previous=app.view_functions['video_preview']
def _dk40115_preview_view():
    # Existing before_request consent and security gates still run on cache hits.
    data=request.get_json(silent=True)
    link=_dk40113_preview.valid_link(data.get('url')) if isinstance(data,dict) else None
    if not link or request.headers.get('Sec-Fetch-Site')=='cross-site':
        return _dk40115_preview_previous()
    url,host=link
    if host.endswith('youtube.com') or host=='youtu.be':return _dk40115_preview_previous()
    key=_dk40115_hashlib.sha256(url.encode()).digest()
    now=_dk40115_time.monotonic()
    with _dk40115_preview_lock:
        cached=_dk40115_preview_cache.get(key)
        if cached and cached[0]>now:
            _dk40115_preview_cache.move_to_end(key)
            r=make_response(cached[1]);r.headers['Cache-Control']='private, no-store';return r
        if cached:_dk40115_preview_cache.pop(key,None)
    r=make_response(_dk40115_preview_previous())
    if r.status_code==200:
        payload=r.get_json(silent=True)
        if isinstance(payload,dict) and payload.get('platform') and len(r.get_data())<=32768:
            with _dk40115_preview_lock:
                _dk40115_preview_cache[key]=(_dk40115_time.monotonic()+90,payload)
                _dk40115_preview_cache.move_to_end(key)
                while len(_dk40115_preview_cache)>64:_dk40115_preview_cache.popitem(last=False)
    return r
app.view_functions['video_preview']=_dk40115_preview_view

# Prefer AVC/AAC among matching resolution choices; do not force transcoding
# on the small Render instance or discard existing available formats.
_dk40115_tracked_previous=_dk40113_progress.tracked_popen
def _dk40115_tracked_popen(cmd,**kwargs):
    cmd=list(cmd)
    if '--merge-output-format' in cmd and 'mp4' in cmd and '--' in cmd:
        if '-S' in cmd:
            i=cmd.index('-S')+1
            cmd[i]+= ',vcodec:h264,acodec:aac'
        else:
            i=cmd.index('--');cmd[i:i]=['-S','res,vcodec:h264,acodec:aac']
    return _dk40115_tracked_previous(cmd,**kwargs)
_dk40113_progress.tracked_popen=_dk40115_tracked_popen

_dk40113_preview.SCRIPT = "<script>\n(()=>{\nconst get=id=>document.getElementById(id), input=get('url'), btn=get('preview-button'), card=get('preview-card'), cover=get('preview-cover'), msg=get('preview-message');\nif(!input||!btn||!card||!cover||!msg)return;\nconst words={tr:{button:'Video önizle',loading:'Önizleme hazırlanıyor…',invalid:'Geçerli bir video bağlantısı gir.',busy:'Sunucu yoğun. Tekrar deneyebilirsin.',unavailable:'Önizleme alınamadı. İndirmeyi deneyebilir veya tam video bağlantısını kullanabilirsin.',timeout:'Önizleme zaman aşımına uğradı. İndirmeyi deneyebilirsin.',youtube:'YouTube önizlemesi şu anda kısıtlı.',title:'Başlık bilgisi yok',duration:'Süre',quality:'Çözünürlükler',unknown:'Bilinmiyor',terms_required:'Önce kullanım koşullarını kabul et.',service:'Önizleme hizmeti geçici olarak kullanılamıyor.'},en:{button:'Preview video',loading:'Preparing preview…',invalid:'Enter a valid video link.',busy:'Server busy. Try again.',unavailable:'Preview unavailable. Try downloading or use the full video link.',timeout:'Preview timed out. You can try downloading.',youtube:'YouTube preview is currently limited.',title:'Title unavailable',duration:'Duration',quality:'Resolutions',unknown:'Unknown',terms_required:'Accept the terms first.',service:'Preview service temporarily unavailable.'}};\nconst t=k=>(words[document.documentElement.lang]||words.tr)[k]||k;\nlet state='',info=null,active=null,revision=0,source='',debounce,blocked=false;\nfunction render(){btn.textContent=t(active?'loading':'button');btn.disabled=!!active||input.disabled||blocked;msg.textContent=state?t(state):'';card.hidden=!info;if(!info)return;get('preview-platform').textContent=info.platform||'';get('preview-title').textContent=info.title||t('title');const d=info.duration;get('preview-duration').textContent=t('duration')+': '+(Number.isFinite(d)?Math.floor(d/60)+':'+String(d%60).padStart(2,'0'):t('unknown'));const r=Array.isArray(info.resolutions)?info.resolutions:[];get('preview-quality').textContent=t('quality')+': '+(r.length?r.map(n=>n+'p').join(' · '):t('unknown'));}\nfunction clear(){revision++;info=null;state='';cover.hidden=true;cover.removeAttribute('src');render();}\nfunction valid(u){try{const p=new URL(u);return p.protocol==='https:'&&['www.tiktok.com','vm.tiktok.com','vt.tiktok.com','www.instagram.com','instagram.com','x.com','twitter.com','www.x.com','www.twitter.com','mobile.x.com','mobile.twitter.com','www.youtube.com','youtube.com','m.youtube.com','youtu.be'].includes(p.hostname)&&p.pathname!=='/'}catch{return false}}\nfunction schedule(){clearTimeout(debounce);const u=input.value.trim();if(u===source&&(active||info))return;clear();if(!valid(u)||blocked)return;debounce=setTimeout(()=>{if(!blocked&&!input.disabled&&!active)btn.click()},350)}\ninput.addEventListener('input',schedule);get('paste')?.addEventListener('click',()=>setTimeout(()=>{if(input.value.trim()!==source&&!active&&!blocked)schedule()},100));\ncover.addEventListener('error',()=>{cover.hidden=true;card.classList.add('no-cover')});\nbtn.addEventListener('click',()=>{\n clearTimeout(debounce);if(active||blocked||input.disabled)return;const url=input.value.trim();if(!valid(url)){state='invalid';render();return;}\n clear();const current=revision;source=url;state='loading';const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),35000);\n active=(async()=>{try{const res=await fetch('/preview',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({url}),signal:controller.signal});const data=await res.json().catch(()=>({}));if(current!==revision)return;if(!res.ok){state=data.code==='terms_required'?'terms_required':res.status===429?'busy':res.status===504?'timeout':res.status>=500?'service':Object.hasOwn(words.tr,data.error)?data.error:'unavailable';return;}if(!data||typeof data!=='object'||!data.platform){state='unavailable';return;}info=data;state='';card.classList.toggle('no-cover',!data.thumbnail);if(data.thumbnail){cover.src=data.thumbnail;cover.hidden=false;}}catch(e){if(current===revision)state=e.name==='AbortError'?'timeout':'unavailable';}finally{clearTimeout(timer);active=null;render();if(!blocked&&input.value.trim()!==source&&valid(input.value.trim()))schedule();}})();render();\n});\nwindow.dkDownloadPreview={async pause(){blocked=true;clearTimeout(debounce);render();if(active)await active;},resume(){blocked=false;render();}};\nnew MutationObserver(render).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});new MutationObserver(render).observe(input,{attributes:true,attributeFilter:['disabled']});render();\n})();\n</script>"
_dk40113_progress.SCRIPT = "<script>\n(()=>{\nconst el=id=>document.getElementById(id),form=el('form'),box=el('real-progress'),bar=el('real-progress-bar');if(!form||!box||typeof say!=='function'||typeof translate!=='function')return;\nconst words={tr:{waiting:'Önizleme tamamlanıyor…',preparing:'Video bilgileri alınıyor…',source:'Video sunucuya indiriliyor…',processing:'Dosya hazırlanıyor…',transfer:'Telefona aktarılıyor…',received:'Dosya hazır',download:'Dosyayı indir',ready:'Dosya hazır. İndirmek için aşağıdaki düğmeye bas.',failed:'Video indirilemedi. Bağlantıyı kontrol edip tekrar dene.',timeout:'İndirme zaman aşımına uğradı. Daha kısa bir video veya tam bağlantıyı dene.',network:'Sunucuya bağlanılamadı. Tekrar dene.',busy:'Sunucu yoğun. Biraz sonra tekrar dene.',terms:'Önce kullanım koşullarını kabul et.',invalid:'Geçerli bir HTTPS video bağlantısı gir.'},en:{waiting:'Finishing preview…',preparing:'Fetching video details…',source:'Downloading video to server…',processing:'Preparing file…',transfer:'Transferring to device…',received:'File ready',download:'Download file',ready:'File ready. Tap the button below to save it.',failed:'Could not download. Check the link and try again.',timeout:'Download timed out. Try a shorter video or full link.',network:'Could not connect. Try again.',busy:'Server busy. Try again shortly.',terms:'Accept the terms first.',invalid:'Enter a valid HTTPS video link.'}};\nconst t=k=>(words[document.documentElement.lang]||words.tr)[k]||k;const finite=x=>typeof x==='number'&&Number.isFinite(x)&&x>=0;\nlet display={phase:'preparing'},resultURL=null,recorded=false,completedFmt='',completedQuality='';\nconst save=document.createElement('a');save.className='download';save.id='dk40113-save';save.hidden=true;save.style.cssText='display:block;text-align:center;margin:8px 0;';box.after(save);\nfunction clearSave(){save.hidden=true;save.removeAttribute('href');if(resultURL){URL.revokeObjectURL(resultURL);resultURL=null;}recorded=false;}\nsave.addEventListener('click',()=>{if(!resultURL||recorded)return;recorded=true;try{if(typeof recordDownload==='function')recordDownload(completedFmt,completedQuality)}catch{}say('Dosya tarayıcının indirme yöneticisine gönderildi.');});\nwindow.addEventListener('pagehide',e=>{if(!e.persisted)clearSave()});\nlet shown=0;\nfunction render(){const d=display;el('real-phase').textContent=t(d.phase);const known=finite(d.done)&&finite(d.total)&&d.total>0;\n const ratio=known?Math.max(0,Math.min(1,d.done/d.total)):0;\n let p=d.phase==='received'?100:d.phase==='transfer'?85+Math.floor(ratio*14):d.phase==='processing'?80:d.phase==='source'?10+Math.floor(ratio*65):0;\n shown=Math.max(shown,p);bar.value=shown;el('real-percent').textContent=(shown>0&&shown<100?'≈ ':'')+shown+'%';\n const note=document.documentElement.lang==='en'?'Estimated overall progress':'Tahmini toplam ilerleme';\n el('real-progress-meta').textContent=(shown>0&&shown<100?note:'')+(finite(d.done)?(shown>0&&shown<100?' · ':'')+(d.done/1048576).toFixed(1)+' MB'+(known?' / '+(d.total/1048576).toFixed(1)+' MB':''):'');save.textContent='↓ '+t('download');}\nfunction show(d){if(d.phase==='waiting')shown=0;display=d;box.hidden=false;render();}new MutationObserver(render).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});\nform.onsubmit=async e=>{\n e.preventDefault();if(busy)return;const url=el('url').value.trim();try{if(new URL(url).protocol!=='https:')throw Error()}catch{say(t('invalid'));return}\n const fmt=el('format').value,quality=el('quality').value,btn=el('go'),key=Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('');\n busy=true;clearSave();[btn,el('format'),el('quality'),el('url'),el('paste')].forEach(x=>x.disabled=true);el('progress').hidden=true;btn.textContent=translate('Hazırlanıyor…');say('');show({phase:'waiting'});\n let active=true,transfer=false,timer,success=false;\n async function poll(){if(!active||transfer)return;const ctrl=new AbortController(),deadline=setTimeout(()=>ctrl.abort(),3500);try{const r=await fetch('/download-progress/'+key,{cache:'no-store',signal:ctrl.signal});if(r.ok){const d=await r.json();if(active&&!transfer&&['preparing','source','processing'].includes(d.phase))show(d)}}catch{}finally{clearTimeout(deadline);if(active&&!transfer)timer=setTimeout(poll,1800)}}\n try{\n   if(window.dkDownloadPreview)await window.dkDownloadPreview.pause();show({phase:'preparing'});timer=setTimeout(poll,1200);\n   const xhr=new XMLHttpRequest();xhr.open('POST','/download');xhr.responseType='blob';xhr.timeout=115000;xhr.setRequestHeader('Content-Type','application/json');xhr.setRequestHeader('X-Zavix-Progress',key);xhr.setRequestHeader('X-Zavix-Lang',document.documentElement.lang==='en'?'en':'tr');\n   const blob=await new Promise((resolve,reject)=>{let settled=false;const finish=(err,b)=>{if(settled)return;settled=true;clearTimeout(watchdog);err?reject(err):resolve(b)};const watchdog=setTimeout(()=>{finish(Error(t('timeout')));xhr.abort()},120000);\n     xhr.onprogress=ev=>{if(settled||xhr.status!==200)return;transfer=true;clearTimeout(timer);show({phase:'transfer',done:ev.loaded,total:ev.lengthComputable?ev.total:null});};\n     xhr.onload=async()=>{const type=(xhr.getResponseHeader('Content-Type')||'').toLowerCase();if(xhr.status>=200&&xhr.status<300&&xhr.response?.size&&(type.startsWith('video/')||type.startsWith('audio/')||type.includes('octet-stream'))){finish(null,xhr.response);return;}let data={};try{data=JSON.parse(await xhr.response.text())}catch{}const msg=data.code==='terms_required'?t('terms'):xhr.status===429?t('busy'):xhr.status===504?t('timeout'):typeof data.error==='string'?data.error:t('failed');finish(Error(msg));};\n     xhr.onerror=()=>finish(Error(t('network')));xhr.ontimeout=()=>finish(Error(t('timeout')));xhr.onabort=()=>finish(Error(t('failed')));try{xhr.send(JSON.stringify({url,format:fmt,quality}))}catch{finish(Error(t('network')))}\n   });\n   transfer=true;resultURL=URL.createObjectURL(blob);completedFmt=fmt;completedQuality=quality;save.href=resultURL;save.download='DKVideo-'+new Date().toISOString().replace(/[:.]/g,'-')+'.'+fmt;save.hidden=false;show({phase:'received',done:blob.size,total:blob.size});success=true;say(t('ready'));\n }catch(err){say(err.message||t('failed'));}finally{active=false;clearTimeout(timer);if(!success)box.hidden=true;el('format').disabled=false;el('quality').disabled=el('format').value==='mp3';el('url').disabled=false;el('paste').disabled=false;busy=false;btn.disabled=false;btn.textContent=translate('↓  İndir');window.dkDownloadPreview?.resume();}\n};\n})();\n</script>"
_DK409_CSS += "\n#real-progress-bar{display:block!important;width:100%!important;height:7px!important;animation:none!important;transition:none!important}#real-progress-bar::-webkit-progress-value{transition:none!important;animation:none!important}#real-percent{white-space:nowrap;font-variant-numeric:tabular-nums}#real-progress-meta{font-size:11px!important}"


# V40.11.6: public TikTok metadata fallback and explicit upstream error reporting.
# Official oEmbed provides presentation metadata only, never a media-download URL.
import json as _dk40116_json
import urllib.parse as _dk40116_parse
import urllib.request as _dk40116_http
import optimize as _dk40116_optimize

class _DK40116_NoRedirect(_dk40116_http.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

_dk40116_opener=_dk40116_http.build_opener(_DK40116_NoRedirect())
def _dk40116_oembed(url):
    endpoint='https://www.tiktok.com/oembed?'+_dk40116_parse.urlencode({'url':url})
    req=_dk40116_http.Request(endpoint,headers={'Accept':'application/json'})
    with _dk40116_opener.open(req,timeout=4) as response:
        raw=response.read(65537)
    if len(raw)>65536:return None
    data=_dk40116_json.loads(raw)
    if not isinstance(data,dict) or data.get('type')!='video':return None
    if str(data.get('provider_name','')).lower()!='tiktok':return None
    title=data.get('title')
    thumb=_dk40113_preview.thumbnail_url(data.get('thumbnail_url'))
    if not isinstance(title,str) or not title.strip():title=''
    if not title and not thumb:return None
    return {'platform':'TikTok','title':title[:240],'thumbnail':thumb,
            'duration':None,'resolutions':[],'metadata_only':True}

_dk40116_preview_original=_dk40115_preview_previous
def _dk40116_preview_upstream():
    response=make_response(_dk40116_preview_original())
    if response.status_code!=422 or request.headers.get('Sec-Fetch-Site')=='cross-site':return response
    error=response.get_json(silent=True)
    if not isinstance(error,dict) or error.get('error')!='unavailable':return response
    data=request.get_json(silent=True)
    link=_dk40113_preview.valid_link(data.get('url')) if isinstance(data,dict) else None
    if not link or link[1] not in ('www.tiktok.com','vm.tiktok.com','vt.tiktok.com'):return response
    # Share the existing bounded worker slot; no fallback when busy or denied.
    if not _dk40113_preview.slot.acquire(blocking=False):return response
    try:
        result=_dk40116_oembed(link[0])
        if result:
            app.logger.info('DKVideo TikTok: official oEmbed metadata available; download unverified')
            return make_response(result)
    except Exception as exc:
        app.logger.info('DKVideo TikTok oEmbed unavailable (%s)',type(exc).__name__)
    finally:
        _dk40113_preview.slot.release()
    return response
# Preserve the consent checks, validated URL handling and successful-preview cache.
_dk40115_preview_previous=_dk40116_preview_upstream
_dk40113_preview.SCRIPT=_dk40113_preview.SCRIPT.replace(
    "title:'Başlık bilgisi yok'", "metadata_only:'TikTok önizlemesi gösteriliyor; indirme erişimi henüz doğrulanmadı.',title:'Başlık bilgisi yok'",1).replace(
    "title:'Title unavailable'", "metadata_only:'TikTok preview only; download access is not verified.',title:'Title unavailable'",1).replace(
    "info=data;state='';", "info=data;state=data.metadata_only?'metadata_only':'';",1)
_dk40116_optimize.MESSAGES['tiktok']=(
    'TikTok bu videonun bilgilerini sunucuya vermedi (10231). İndirme izni olan başka bir herkese açık videoyu dene.',
    'TikTok did not provide this video to the server (10231). Try another public video you have permission to download.')
@app.after_request
def _dk40116_download_diagnostics(response):
    if request.path=='/download' and request.method=='POST' and response.status_code>=400:
        payload=response.get_json(silent=True)
        code=payload.get('code') if isinstance(payload,dict) else None
        app.logger.warning('DKVideo download HTTP %s category=%s',response.status_code,
                           code if code in _dk40116_optimize.MESSAGES else 'unknown')
    return response


# V40.11.7 — one download action, stale-result isolation, actual speed/ETA.
_dk40113_preview.SCRIPT = "<script>\n(()=>{\nconst get=id=>document.getElementById(id), input=get('url'), btn=get('preview-button'), card=get('preview-card'), cover=get('preview-cover'), msg=get('preview-message');\nif(!input||!btn||!card||!cover||!msg)return;\nconst words={tr:{button:'Video önizle',loading:'Önizleme hazırlanıyor…',invalid:'Geçerli bir video bağlantısı gir.',busy:'Sunucu yoğun. Tekrar deneyebilirsin.',unavailable:'Önizleme alınamadı. İndirmeyi deneyebilir veya tam video bağlantısını kullanabilirsin.',timeout:'Önizleme zaman aşımına uğradı. İndirmeyi deneyebilirsin.',youtube:'YouTube önizlemesi şu anda kısıtlı.',metadata_only:'TikTok önizlemesi gösteriliyor; indirme erişimi henüz doğrulanmadı.',title:'Başlık bilgisi yok',duration:'Süre',quality:'Çözünürlükler',unknown:'Bilinmiyor',terms_required:'Önce kullanım koşullarını kabul et.',service:'Önizleme hizmeti geçici olarak kullanılamıyor.'},en:{button:'Preview video',loading:'Preparing preview…',invalid:'Enter a valid video link.',busy:'Server busy. Try again.',unavailable:'Preview unavailable. Try downloading or use the full video link.',timeout:'Preview timed out. You can try downloading.',youtube:'YouTube preview is currently limited.',metadata_only:'TikTok preview only; download access is not verified.',title:'Title unavailable',duration:'Duration',quality:'Resolutions',unknown:'Unknown',terms_required:'Accept the terms first.',service:'Preview service temporarily unavailable.'}};\nconst t=k=>(words[document.documentElement.lang]||words.tr)[k]||k;\n\nlet state='',info=null,active=null,revision=0,source='',desired='',debounce,blocked=false,pending=false;\nfunction valid(u){try{const p=new URL(u);return u.length<=4000&&p.protocol==='https:'&&!p.username&&!p.password&&(!p.port||p.port==='443')&&['www.tiktok.com','vm.tiktok.com','vt.tiktok.com','www.instagram.com','instagram.com','x.com','twitter.com','www.x.com','www.twitter.com','mobile.x.com','mobile.twitter.com','www.youtube.com','youtube.com','m.youtube.com','youtu.be'].includes(p.hostname)&&p.pathname!=='/'}catch{return false}}\nfunction snapshot(){const u=input.value.trim();return {url:u,ready:valid(u)&&u===source&&u===desired&&!pending&&!active&&(!!info||['unavailable','timeout','busy','service','youtube'].includes(state)),fallback:!info,metadataOnly:!!info?.metadata_only};}\nfunction render(){btn.textContent=t(active||pending?'loading':'button');btn.disabled=!!active||input.disabled||blocked;msg.textContent=state?t(state):'';card.hidden=!info;if(info){get('preview-platform').textContent=info.platform||'';get('preview-title').textContent=info.title||t('title');const d=info.duration;get('preview-duration').textContent=t('duration')+': '+(Number.isFinite(d)?Math.floor(d/60)+':'+String(d%60).padStart(2,'0'):t('unknown'));const r=Array.isArray(info.resolutions)?info.resolutions:[];get('preview-quality').textContent=t('quality')+': '+(r.length?r.map(n=>n+'p').join(' · '):t('unknown'));}document.dispatchEvent(new Event('dk-preview-state'));}\nfunction clear(){revision++;info=null;cover.hidden=true;cover.removeAttribute('src');card.classList.remove('no-cover');}\nfunction queue(){clearTimeout(debounce);if(blocked||active||!pending||!valid(desired))return;debounce=setTimeout(()=>{if(!blocked&&!input.disabled&&!active&&pending)btn.click()},350)}\nfunction schedule(){const u=input.value.trim();if(u===desired)return;desired=u;clear();source='';pending=valid(u);state=pending?'loading':u?'invalid':'';render();queue();}\ninput.addEventListener('input',schedule);input.addEventListener('change',schedule);get('paste')?.addEventListener('click',()=>setTimeout(schedule,100));\ncover.addEventListener('error',()=>{cover.hidden=true;card.classList.add('no-cover')});\nbtn.addEventListener('click',()=>{\n clearTimeout(debounce);if(active||blocked||input.disabled)return;const url=input.value.trim();if(!valid(url)){pending=false;state='invalid';render();return;}\n if(url!==desired){desired=url;clear()};const current=revision;source=url;pending=false;state='loading';const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),35000);\n active=(async()=>{try{const res=await fetch('/preview',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({url}),signal:controller.signal});const data=await res.json().catch(()=>({}));if(current!==revision)return;if(!res.ok){state=data.code==='terms_required'?'terms_required':res.status===429?'busy':res.status===504?'timeout':res.status>=500?'service':Object.hasOwn(words.tr,data.error)?data.error:'unavailable';return;}if(!data||typeof data!=='object'||!data.platform){state='unavailable';return;}info=data;state=data.metadata_only?'metadata_only':'';card.classList.toggle('no-cover',!data.thumbnail);if(data.thumbnail){cover.src=data.thumbnail;cover.hidden=false;}}catch(e){if(current===revision)state=e.name==='AbortError'?'timeout':'unavailable';}finally{clearTimeout(timer);active=null;render();queue();}})();render();\n});\nwindow.dkDownloadPreview={snapshot,async pause(){blocked=true;clearTimeout(debounce);render();if(active)await active;},resume(){blocked=false;render();queue();}};\nnew MutationObserver(render).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});new MutationObserver(render).observe(input,{attributes:true,attributeFilter:['disabled']});schedule();render();\n})();\n</script>"
_dk40113_progress.SCRIPT = "<script>\n(()=>{\nconst el=id=>document.getElementById(id),form=el('form'),box=el('real-progress'),bar=el('real-progress-bar'),btn=el('go'),input=el('url');if(!form||!box||!btn||!input||typeof say!=='function'||typeof translate!=='function')return;\nconst words={tr:{waiting:'Önizleme tamamlanıyor…',preparing:'Video bilgileri alınıyor…',source:'Video sunucuya indiriliyor…',processing:'Dosya hazırlanıyor…',transfer:'Telefona aktarılıyor…',received:'Dosya hazır',download:'Dosyayı indir',ready:'Dosya hazır. İndirmek için aşağıdaki düğmeye bas.',failed:'Video indirilemedi. Bağlantıyı kontrol edip tekrar dene.',timeout:'İndirme zaman aşımına uğradı. Daha kısa bir video veya tam bağlantıyı dene.',network:'Sunucuya bağlanılamadı. Tekrar dene.',busy:'Sunucu yoğun. Biraz sonra tekrar dene.',terms:'Önce kullanım koşullarını kabul et.',invalid:'Geçerli bir HTTPS video bağlantısı gir.'},en:{waiting:'Finishing preview…',preparing:'Fetching video details…',source:'Downloading video to server…',processing:'Preparing file…',transfer:'Transferring to device…',received:'File ready',download:'Download file',ready:'File ready. Tap the button below to save it.',failed:'Could not download. Check the link and try again.',timeout:'Download timed out. Try a shorter video or full link.',network:'Could not connect. Try again.',busy:'Server busy. Try again shortly.',terms:'Accept the terms first.',invalid:'Enter a valid HTTPS video link.'}};\nconst t=k=>(words[document.documentElement.lang]||words.tr)[k]||k;const finite=x=>typeof x==='number'&&Number.isFinite(x)&&x>=0;\n\nconst en=()=>document.documentElement.lang==='en', tr=(a,b)=>en()?b:a;\nlet display={phase:'preparing'},resultURL=null,resultName='',recorded=false,completedFmt='',completedQuality='',resultSource='',shown=0,observed=input.value.trim(),dispatched=false;\nfunction clearResult(){if(resultURL){const old=resultURL;if(dispatched)setTimeout(()=>URL.revokeObjectURL(old),30000);else URL.revokeObjectURL(old);}resultURL=null;resultName='';recorded=false;dispatched=false;resultSource='';shown=0;bar.value=0;box.hidden=true;el('real-phase').textContent='';el('real-percent').textContent='';el('real-progress-meta').textContent='';}\nfunction sameResult(){return !!resultURL&&resultSource===input.value.trim()&&completedFmt===el('format').value&&completedQuality===el('quality').value;}\nfunction sync(){const p=window.dkDownloadPreview?.snapshot();const ready=!!p?.ready&&p.url===input.value.trim();btn.hidden=busy||(!ready&&!sameResult());btn.disabled=busy||(!ready&&!sameResult());btn.textContent=sameResult()?tr('↓ Tekrar indir','↓ Download again'):p?.fallback&&ready?tr('↓ Yine de indir','↓ Download anyway'):tr('↓ İndir','↓ Download');}\nfunction saveFile(){if(!sameResult())return;const a=document.createElement('a');a.href=resultURL;a.download=resultName;a.style.display='none';document.body.append(a);try{a.click();dispatched=true;if(!recorded){recorded=true;try{if(typeof recordDownload==='function')recordDownload(completedFmt,completedQuality)}catch{}}say(tr('Dosya hazır. İndirme tarayıcıya gönderildi.','File ready. Download sent to browser.'));}catch{say(tr('Dosya hazır. Tekrar indir düğmesine bas.','File ready. Tap Download again.'));}finally{a.remove();}}\nfunction changed(){const u=input.value.trim();if(u!==observed){observed=u;clearResult();say('');}sync();}\ninput.addEventListener('input',changed);input.addEventListener('change',changed);document.addEventListener('dk-preview-state',changed);el('paste')?.addEventListener('click',()=>setTimeout(changed,120));for(const id of ['format','quality'])el(id).addEventListener('change',()=>{if(!busy){clearResult();say('');sync()}});\nwindow.addEventListener('pagehide',e=>{if(!e.persisted&&resultURL){URL.revokeObjectURL(resultURL);resultURL=null;}});\nfunction render(){const d=display;el('real-phase').textContent=t(d.phase);const known=finite(d.done)&&finite(d.total)&&d.total>0;const ratio=known?Math.max(0,Math.min(1,d.done/d.total)):0;\n let p=d.phase==='received'?100:d.phase==='transfer'?85+Math.floor(ratio*14):d.phase==='processing'?80:d.phase==='source'?10+Math.floor(ratio*65):0;\n shown=Math.max(shown,p);bar.value=shown;el('real-percent').textContent=(shown>0&&shown<100?'≈ ':'')+shown+'%';\n const parts=[];if(finite(d.done))parts.push((d.done/1048576).toFixed(1)+' MB'+(known?' / '+(d.total/1048576).toFixed(1)+' MB':''));if(finite(d.speed)&&d.speed>0)parts.push((d.speed/1048576).toFixed(2)+' MB/s');if(finite(d.eta)&&d.phase!=='received')parts.push(tr('Kalan ≈ ','Remaining ≈ ')+Math.ceil(d.eta)+' '+tr('sn','s'));if(shown>0&&shown<100)parts.push(tr('Tahmini ilerleme','Estimated progress'));el('real-progress-meta').textContent=parts.join(' · ');}\nfunction show(d){display=d;box.hidden=false;render();}\nnew MutationObserver(()=>{if(!box.hidden)render();sync()}).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});\nform.onsubmit=async e=>{\n e.preventDefault();if(busy)return;changed();if(sameResult()){saveFile();return}const url=input.value.trim(),p=window.dkDownloadPreview?.snapshot();if(!p?.ready||p.url!==url)return;\n const fmt=el('format').value,quality=el('quality').value,key=Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('');\n busy=true;clearResult();[el('format'),el('quality'),input,el('paste')].forEach(x=>x.disabled=true);el('progress').hidden=true;say('');show({phase:'waiting'});sync();\n let active=true,transfer=false,timer,success=false,transferStart=0;\n async function poll(){if(!active||transfer)return;const ctrl=new AbortController(),deadline=setTimeout(()=>ctrl.abort(),3500);try{const r=await fetch('/download-progress/'+key,{cache:'no-store',signal:ctrl.signal});if(r.ok){const d=await r.json();if(active&&!transfer&&['preparing','source','processing'].includes(d.phase))show(d)}}catch{}finally{clearTimeout(deadline);if(active&&!transfer)timer=setTimeout(poll,1800)}}\n try{\n   if(window.dkDownloadPreview)await window.dkDownloadPreview.pause();show({phase:'preparing'});timer=setTimeout(poll,1200);\n   const xhr=new XMLHttpRequest();xhr.open('POST','/download');xhr.responseType='blob';xhr.timeout=115000;xhr.setRequestHeader('Content-Type','application/json');xhr.setRequestHeader('X-Zavix-Progress',key);xhr.setRequestHeader('X-Zavix-Lang',en()?'en':'tr');\n   const blob=await new Promise((resolve,reject)=>{let settled=false;const finish=(err,b)=>{if(settled)return;settled=true;clearTimeout(watchdog);err?reject(err):resolve(b)};const watchdog=setTimeout(()=>{finish(Error(t('timeout')));xhr.abort()},120000);\n     xhr.onprogress=ev=>{if(settled||xhr.status!==200)return;transfer=true;clearTimeout(timer);if(!transferStart)transferStart=performance.now();const secs=(performance.now()-transferStart)/1000,total=ev.lengthComputable?ev.total:null,speed=secs>=0.25?ev.loaded/secs:null;show({phase:'transfer',done:ev.loaded,total,speed,eta:total&&speed>0?Math.max(0,(total-ev.loaded)/speed):null});};\n     xhr.onload=async()=>{const type=(xhr.getResponseHeader('Content-Type')||'').toLowerCase();if(xhr.status>=200&&xhr.status<300&&xhr.response?.size&&(type.startsWith('video/')||type.startsWith('audio/')||type.includes('octet-stream'))){finish(null,xhr.response);return;}let data={};try{data=JSON.parse(await xhr.response.text())}catch{}const msg=data.code==='terms_required'?t('terms'):xhr.status===429?t('busy'):xhr.status===504?t('timeout'):typeof data.error==='string'?data.error:t('failed');finish(Error(msg));};\n     xhr.onerror=()=>finish(Error(t('network')));xhr.ontimeout=()=>finish(Error(t('timeout')));xhr.onabort=()=>finish(Error(t('failed')));try{xhr.send(JSON.stringify({url,format:fmt,quality}))}catch{finish(Error(t('network')))}\n   });\n   transfer=true;if(input.value.trim()!==url)throw Error(t('failed'));resultURL=URL.createObjectURL(blob);resultSource=url;completedFmt=fmt;completedQuality=quality;resultName='DKVideo-'+new Date().toISOString().replace(/[:.]/g,'-')+'.'+fmt;show({phase:'received',done:blob.size,total:blob.size});success=true;saveFile();\n }catch(err){say(err.message||t('failed'));}finally{active=false;clearTimeout(timer);if(!success)box.hidden=true;el('format').disabled=false;el('quality').disabled=el('format').value==='mp3';input.disabled=false;el('paste').disabled=false;busy=false;window.dkDownloadPreview?.resume();sync();}\n};sync();\n})();\n</script>"
_DK409_CSS += "\n#form #go[hidden],#real-progress[hidden]{display:none!important}#real-progress-meta{font-variant-numeric:tabular-nums}"
_dk40117_tracked_previous = _dk40113_progress.tracked_popen
def _dk40117_tracked_popen(cmd, **kwargs):
    cmd = list(cmd)
    if '--' in cmd and 'yt_dlp' in cmd and '--retries' in cmd:
        at = cmd.index('--')
        i = cmd.index('--retries')
        if i + 1 < at and cmd[i+1] == '1':
            cmd[i+1] = '2'
        if '--fragment-retries' not in cmd[:at]:
            cmd[at:at] = ['--fragment-retries', '2']
    return _dk40117_tracked_previous(cmd, **kwargs)
_dk40113_progress.tracked_popen = _dk40117_tracked_popen


# V40.11.8 — isolated public TikTok photo support.
def _dk40118_make_photo_support():
    """Bounded public TikTok photo posts, no credentials or access circumvention."""
    import io
    import json
    import re
    import time
    import threading
    import zipfile
    from collections import OrderedDict
    from html.parser import HTMLParser
    from urllib.parse import urlsplit, urljoin
    from urllib.request import Request, build_opener, HTTPRedirectHandler
    from urllib.error import HTTPError

    MAX_PHOTOS = 35
    MAX_IMAGE = 8 * 1024 * 1024
    MAX_TOTAL = 60 * 1024 * 1024
    PAGE_MAX = 4 * 1024 * 1024
    POST = re.compile(r'/@[A-Za-z0-9_.-]+/photo/([0-9]+)/?')
    IG_POST = re.compile(r'/(?:p|reel)/[A-Za-z0-9_-]+/?')
    X_POST = re.compile(r'/[A-Za-z0-9_]+/status/[0-9]+(?:/photo/[0-9]+)?/?')
    def photo_platform(value):
        host=urlsplit(value).hostname
        return 'Instagram' if host in ('www.instagram.com','instagram.com') else 'X' if host in ('x.com','twitter.com','www.x.com','www.twitter.com','mobile.twitter.com','mobile.x.com') else 'TikTok'
    SHORT = re.compile(r'/[A-Za-z0-9]+/?')
    CDNS = ('tiktokcdn.com','tiktokcdn-us.com','tiktokcdn-eu.com','tiktokcdn-eu.net','tiktokcdn.net','tiktokcdn.com.cn','tiktokv.com','byteoversea.com')
    class PhotoError(Exception): pass
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl): return None
    OPENER = build_opener(NoRedirect())
    CACHE = OrderedDict()
    LOCK = threading.Lock()

    def safe_url(url, cdn=False):
        if not isinstance(url,str) or len(url)>4000: return None
        try:
            p=urlsplit(url); h=p.hostname or ''
            if p.scheme!='https' or p.username is not None or p.password is not None or p.port not in (None,443): return None
            if cdn:
                return url if any(h==s or h.endswith('.'+s) for s in CDNS+('cdninstagram.com','fbcdn.net','twimg.com')) else None
            if h in ('www.instagram.com','instagram.com') and IG_POST.fullmatch(p.path): return 'https://www.instagram.com'+p.path.rstrip('/')+'/'
            if h in ('x.com','twitter.com','www.x.com','www.twitter.com','mobile.twitter.com','mobile.x.com') and X_POST.fullmatch(p.path): return 'https://x.com'+re.sub(r'/photo/[0-9]+/?$','',p.path).rstrip('/')
            if h in ('www.tiktok.com','tiktok.com','m.tiktok.com') and POST.fullmatch(p.path): return 'https://www.tiktok.com'+p.path.rstrip('/')
            if h in ('vt.tiktok.com','vm.tiktok.com') and SHORT.fullmatch(p.path): return 'https://'+h+p.path
            if h=='www.tiktok.com' and re.fullmatch(r'/t/[A-Za-z0-9]+/?',p.path): return 'https://'+h+p.path
        except ValueError: pass
        return None

    class Embedded(HTMLParser):
        def __init__(self): super().__init__(convert_charrefs=False); self.active=False; self.parts=[]
        def handle_starttag(self, tag, attrs):
            if tag=='script' and dict(attrs).get('id')=='__UNIVERSAL_DATA_FOR_REHYDRATION__': self.active=True
        def handle_endtag(self,tag):
            if tag=='script': self.active=False
        def handle_data(self,data):
            if self.active: self.parts.append(data)

    def parse_page(raw, postid):
        p=Embedded(); p.feed(raw.decode('utf-8','replace')); p.close()
        try:
            if not p.parts: raise PhotoError('metadata_missing')
            root=json.loads(''.join(p.parts)); scope=root.get('__DEFAULT_SCOPE__') or {}; detail=scope.get('webapp.photo-detail') or scope.get('webapp.video-detail') or {}
            if detail.get('statusCode',0) not in (0,'0',None): raise PhotoError('upstream_denied')
            item=detail['itemInfo']['itemStruct']
            if str(item.get('id'))!=str(postid): raise PhotoError('id_mismatch')
            if item.get('privateItem') or item.get('secret') or (item.get('author') or {}).get('privateAccount'): raise PhotoError('private_post')
            imgs=(item.get('imagePost') or {}).get('images')
            if not imgs: raise PhotoError('images_missing')
            if not isinstance(imgs,list) or not 1<=len(imgs)<=MAX_PHOTOS: raise PhotoError('unavailable')
            urls=[]
            for img in imgs:
                candidates=[]
                for field in ('imageURL','imageUrl','displayImage','ownerWatermarkImage'):
                    entry=img.get(field)
                    if isinstance(entry,dict):
                        values=entry.get('urlList') or entry.get('url_list') or []
                        if isinstance(values,list): candidates.extend(values)
                if not candidates: raise PhotoError('image_urls_missing')
                if not isinstance(candidates,list): raise PhotoError('unavailable')
                candidates=[u for u in candidates if safe_url(u,True)]
                if not candidates: raise PhotoError('cdn_unavailable')
                # Prefer URLs advertised as JPEG, otherwise detect the actual file type.
                urls.append(sorted(candidates,key=lambda u: not bool(re.search(r'\.jpe?g(?:\?|$)',u,re.I)))[0])
            return {'title':str(item.get('desc') or 'TikTok')[:240],'urls':urls}
        except (ValueError,KeyError,TypeError,AttributeError): raise PhotoError('unavailable') from None

    def fetch(url, limit, deadline, cdn=False):
        for _ in range(4):
            url=safe_url(url,cdn)
            if not url: raise PhotoError('unavailable')
            remaining=deadline-time.monotonic()
            if remaining<=0: raise PhotoError('timeout')
            req=Request(url,headers={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36','Accept':'image/jpeg,image/png,image/webp' if cdn else 'text/html,application/xhtml+xml','Accept-Language':'en-US,en;q=0.9'})
            try:
                with OPENER.open(req,timeout=min(5,remaining)) as res:
                    raw=bytearray()
                    while True:
                        if time.monotonic()>deadline: raise PhotoError('timeout')
                        chunk=res.read(min(65536,limit+1-len(raw)))
                        if not chunk: break
                        raw.extend(chunk)
                        if len(raw)>limit: raise PhotoError('size')
                    return url,bytes(raw)
            except HTTPError as e:
                with e:
                    if e.code not in (301,302,303,307,308): raise PhotoError('upstream_http_'+str(e.code)) from None
                    loc=e.headers.get('Location')
                    if not loc: raise PhotoError('unavailable')
                    url=urljoin(url,loc)
            except (OSError,ValueError): raise PhotoError('network_error') from None
        raise PhotoError('redirect_limit')

    def gallery_metadata(url):
        # Public URLs only, no user credentials or external configuration.
        import subprocess
        import sys
        import tempfile
        import os
        with tempfile.TemporaryDirectory(prefix='dk-photo-') as folder:
            output=os.path.join(folder,'urls.txt')
            try:
                with open(output,'wb') as out:
                    # -g emits media URLs; never download arbitrary files with this subprocess.
                    proc=subprocess.run([sys.executable,'-m','gallery_dl','--config-ignore','--no-input','--range','1-36','--filter',"extension in ('jpg','jpeg','png','webp')",'-g',url],cwd=folder,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.DEVNULL,timeout=22,check=False)
                if proc.returncode!=0: raise PhotoError('gallery_unavailable')
                with open(output,'rb') as src: raw=src.read(1024*1024+1)
            except subprocess.TimeoutExpired: raise PhotoError('timeout') from None
            except OSError: raise PhotoError('gallery_unavailable') from None
        if len(raw)>1024*1024: raise PhotoError('size')
        urls=list(dict.fromkeys(line.strip() for line in raw.decode('utf-8','replace').splitlines() if safe_url(line.strip(),True)))
        if not 1<=len(urls)<=MAX_PHOTOS: raise PhotoError('gallery_unavailable')
        return {'title':photo_platform(url),'urls':urls}

    def metadata(url):
        key=safe_url(url)
        if not key: raise PhotoError('unavailable')
        with LOCK:
            entry=CACHE.get(key)
            if entry and entry[0]>time.monotonic(): return entry[1]
        if photo_platform(key)!='TikTok':
            result=gallery_metadata(key)
            with LOCK:
                CACHE[key]=(time.monotonic()+120,result); CACHE.move_to_end(key)
                while len(CACHE)>32: CACHE.popitem(last=False)
            return result
        try:
            final,raw=fetch(key,PAGE_MAX,time.monotonic()+12)
            match=POST.fullmatch(urlsplit(final).path)
            if not match: raise PhotoError('not_photo')
            try:
                result=parse_page(raw,match.group(1))
            except PhotoError as exc:
                if str(exc) not in ('unavailable','metadata_missing','images_missing','image_urls_missing','cdn_unavailable'): raise
                result=gallery_metadata(final)
        except PhotoError as exc:
            if str(exc) not in ('unavailable','metadata_missing'): raise
            # A short link may be resolved by the alternate engine, but accept only photo outputs.
            if POST.fullmatch(urlsplit(key).path): result=gallery_metadata(key)
            else: raise
        with LOCK:
            CACHE[key]=(time.monotonic()+120,result); CACHE.move_to_end(key)
            while len(CACHE)>32: CACHE.popitem(last=False)
        return result

    def image_type(raw):
        if raw.startswith(b'\xff\xd8\xff') and raw.endswith(b'\xff\xd9'): return 'jpg','image/jpeg'
        if raw.startswith(b'\x89PNG\r\n\x1a\n'): return 'png','image/png'
        if len(raw)>=12 and raw[:4]==b'RIFF' and raw[8:12]==b'WEBP': return 'webp','image/webp'
        raise PhotoError('unavailable')

    def download(url, choice):
        info=metadata(url); urls=info['urls']
        if choice=='all': indices=list(range(len(urls)))
        elif isinstance(choice,str) and re.fullmatch(r'[0-9]{1,2}',choice) and 0<=int(choice)<len(urls): indices=[int(choice)]
        else: raise PhotoError('invalid')
        deadline=time.monotonic()+70; total=0; files=[]
        for index in indices:
            _,raw=fetch(urls[index],min(MAX_IMAGE,MAX_TOTAL-total),deadline,True)
            ext,mime=image_type(raw); total+=len(raw)
            files.append((f'DKVideo-{index+1:02d}.{ext}',mime,raw))
        if len(files)==1:
            name,mime,raw=files[0];return raw,mime,name
        output=io.BytesIO()
        with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_STORED) as z:
            for name,_,raw in files: z.writestr(name,raw)
        if output.tell()>MAX_TOTAL: raise PhotoError('size')
        return output.getvalue(),'application/zip','DKVideo-photos.zip'

    from types import SimpleNamespace
    return SimpleNamespace(metadata=metadata, download=download, safe_url=safe_url, PhotoError=PhotoError, POST=POST, parse_page=parse_page, image_type=image_type)
_dk40118_photo=_dk40118_make_photo_support()
from flask import send_file as _dk40118_send_file
from server import slot as _dk40118_slot, lock as _dk40118_lock, recent as _dk40118_recent
import io as _dk40118_io

def _dk40118_rate():
    with _dk40118_lock:
        now=time.monotonic()
        while _dk40118_recent and _dk40118_recent[0]<now-60: _dk40118_recent.popleft()
        if len(_dk40118_recent)>=5:return False
        _dk40118_recent.append(now);return True

def _dk40118_same_origin():
    origin=request.headers.get('Origin')
    return request.headers.get('Sec-Fetch-Site') not in ('cross-site','same-site') and (not origin or origin==_dk408_origin())

def _dk40118_preview_error(code,status):
    r=make_response({'error':code},status);r.headers['Cache-Control']='private, no-store';return r

_dk40118_previous_preview=app.view_functions['video_preview']
def _dk40118_preview():
    data=request.get_json(silent=True)
    url=data.get('url') if isinstance(data,dict) else None
    canonical=_dk40118_photo.safe_url(url)
    if not canonical:return _dk40118_previous_preview()
    if not _dk40118_same_origin():
        app.logger.warning('DKVideo photo preview origin rejected')
        return _dk40118_preview_error('invalid',403)
    direct='/photo/' in canonical
    original=None
    if not direct:
        original=make_response(_dk40118_previous_preview())
        # Do not alter successful normal video previews or retry a denied request.
        payload=original.get_json(silent=True) if original.status_code==200 else None
        metadata_only=isinstance(payload,dict) and payload.get('metadata_only') is True
        if original.status_code not in (400,422) and not metadata_only:return original
        failure_payload=original.get_json(silent=True)
        if isinstance(failure_payload,dict) and failure_payload.get('error') in ('restricted','tiktok_unavailable'):return original
    if not _dk40118_slot.acquire(blocking=False):return original if original is not None else _dk40118_preview_error('busy',429)
    try:
        if direct and not _dk40118_rate():return _dk40118_preview_error('busy',429)
        info=_dk40118_photo.metadata(canonical)
        result={'platform':('Instagram' if 'instagram.com/' in canonical else 'X' if canonical.startswith('https://x.com/') else 'TikTok'),'title':info['title'],'thumbnail':info['urls'][0],
                'duration':None,'resolutions':[],'kind':'photo','photos':info['urls']}
        r=make_response(result);r.headers['Cache-Control']='private, no-store';return r
    except _dk40118_photo.PhotoError as exc:
        app.logger.warning('DKVideo photo preview category=%s',str(exc))
        if original is not None:return original
        return _dk40118_preview_error('timeout' if str(exc)=='timeout' else 'unavailable',504 if str(exc)=='timeout' else 422)
    except Exception:
        app.logger.warning('DKVideo photo preview unavailable');return original if original is not None else _dk40118_preview_error('unavailable',422)
    finally:_dk40118_slot.release()
app.view_functions['video_preview']=_dk40118_preview

_dk40118_previous_download=app.view_functions['download']
def _dk40118_download():
    data=request.get_json(silent=True)
    if not isinstance(data,dict) or data.get('format')!='photo':return _dk40118_previous_download()
    en=request.headers.get('X-Zavix-Lang')=='en'
    def err(tr,eng,status):
        r=make_response({'error':eng if en else tr},status);r.headers['Cache-Control']='private, no-store';return r
    if not _dk40118_same_origin():return err('İstek reddedildi.','Request rejected.',403)
    if not _dk40118_photo.safe_url(data.get('url')):return err('Geçerli bir fotoğraf bağlantısı gerekli.','A valid photo link is required.',400)
    if not _dk40118_rate():return err('Sunucu yoğun. Tekrar dene.','Server busy. Try again.',429)
    if not _dk40118_slot.acquire(blocking=False):return err('Başka bir içerik işleniyor.','Another item is being processed.',429)
    try:
        raw,mime,name=_dk40118_photo.download(data['url'],data.get('quality'))
        r=_dk40118_send_file(_dk40118_io.BytesIO(raw),mimetype=mime,as_attachment=True,download_name=name)
        r.headers['Cache-Control']='private, no-store';return r
    except _dk40118_photo.PhotoError as exc:
        app.logger.warning('DKVideo photo download category=%s',str(exc))
        if str(exc)=='size':return err('Fotoğraf 8 MB veya toplam 60 MB sınırını aşıyor.','Image exceeds 8 MB or total exceeds 60 MB.',413)
        if str(exc)=='timeout':return err('Fotoğraf işlemi zaman aşımına uğradı. Tek tek dene.','Photo request timed out. Try individual images.',504)
        if str(exc)=='invalid':return err('Geçersiz fotoğraf seçimi.','Invalid photo selection.',400)
        return err('Fotoğraflar alınamadı. Herkese açık ve indirme iznin olan bir gönderi dene.','Photos unavailable. Try a public post you have permission to download.',422)
    except Exception:
        app.logger.warning('DKVideo photo download unavailable');return err('Fotoğraf alınamadı.','Photo unavailable.',422)
    finally:_dk40118_slot.release()
app.view_functions['download']=_dk40118_download

# Preserve existing preview state machine and download transport; only add a photo choice.
_dk40113_preview.SCRIPT=_dk40113_preview.SCRIPT.replace("metadataOnly:!!info?.metadata_only", "metadataOnly:!!info?.metadata_only,photos:info?.kind==='photo'?info.photos:null")
_dk40113_preview.SCRIPT=_dk40113_preview.SCRIPT.replace("const d=info.duration;", "if(info.kind==='photo'){get('preview-duration').textContent=info.photos.length+(document.documentElement.lang==='en'?' photos':' fotoğraf');get('preview-quality').textContent=document.documentElement.lang==='en'?'Photo post':'Fotoğraf paylaşımı';}else{const d=info.duration;")
_dk40113_preview.SCRIPT=_dk40113_preview.SCRIPT.replace("r.length?r.map(n=>n+'p').join(' · '):t('unknown'));}document.dispatchEvent", "r.length?r.map(n=>n+'p').join(' · '):t('unknown'));}}document.dispatchEvent")
_dk40113_preview.SCRIPT=_dk40113_preview.SCRIPT.replace('controller.abort(),35000','controller.abort(),55000')
_dk40113_progress.SCRIPT=_dk40113_progress.SCRIPT.replace("let display={phase:", "const fmtOriginal=[...el('format').options].map(o=>o.cloneNode(true)),qualityOriginal=[...el('quality').options].map(o=>o.cloneNode(true));let photoMode=false,photoSource='',photoURLs=[],oldFormat=el('format').value,oldQuality=el('quality').value;\nfunction photoChoices(p){const list=Array.isArray(p?.photos)&&p.ready?p.photos:null;const on=!!list;if(!busy&&(on!==photoMode||(on&&photoSource!==p.url))){if(on){if(!photoMode){oldFormat=el('format').value;oldQuality=el('quality').value;}photoMode=true;photoSource=p.url;photoURLs=list;el('format').replaceChildren(new Option(tr('Fotoğraf · Görsel','Photo · Image'),'photo'));el('quality').replaceChildren();if(list.length>1)el('quality').add(new Option(tr('Tüm fotoğraflar','All photos')+' ('+list.length+')','all'));list.forEach((_,i)=>el('quality').add(new Option(tr('Fotoğraf ','Photo ')+(i+1),String(i))));}else{photoMode=false;photoSource='';photoURLs=[];el('format').replaceChildren(...fmtOriginal.map(o=>o.cloneNode(true)));el('quality').replaceChildren(...qualityOriginal.map(o=>o.cloneNode(true)));el('format').value='mp4';el('quality').value='best';el('quality').disabled=false;}clearResult();}if(photoMode){const i=Number(el('quality').value);const src=photoURLs[Number.isInteger(i)?i:0];const cover=el('preview-cover');if(src&&cover&&cover.getAttribute('src')!==src){cover.src=src;cover.hidden=false;}}}\nlet display={phase:",1)
_dk40113_progress.SCRIPT=_dk40113_progress.SCRIPT.replace("const ready=!!p?.ready", "photoChoices(p);const ready=!!p?.ready",1)
_dk40113_progress.SCRIPT=_dk40113_progress.SCRIPT.replace("tr('↓ İndir','↓ Download');}","photoMode?tr('↓ Fotoğraf indir','↓ Download photo'):tr('↓ İndir','↓ Download');}",1)
_dk40113_progress.SCRIPT=_dk40113_progress.SCRIPT.replace("timer=setTimeout(poll,1200);", "if(fmt!=='photo')timer=setTimeout(poll,1200);",1)
_dk40113_progress.SCRIPT=_dk40113_progress.SCRIPT.replace("type.startsWith('video/')||type.startsWith('audio/')||type.includes('octet-stream')", "fmt==='photo'?(['image/jpeg','image/png','image/webp','application/zip'].some(m=>type.split(';')[0]===m)):(type.startsWith('video/')||type.startsWith('audio/')||type.includes('octet-stream'))",1)
_dk40113_progress.SCRIPT=_dk40113_progress.SCRIPT.replace("+'.'+fmt;show({phase:'received'", "+'.'+(fmt==='photo'?({'image/jpeg':'jpg','image/png':'png','image/webp':'webp','application/zip':'zip'}[blob.type.split(';')[0]]||'jpg'):fmt);show({phase:'received'",1)
_dk40113_progress.SCRIPT=_dk40113_progress.SCRIPT.replace("el('format').disabled=false;el('quality').disabled=el('format').value==='mp3';", "el('format').disabled=false;el('quality').disabled=el('format').value==='mp3';",1)
_DK409_MENU_JS+=r"""
(()=>{if(location.pathname!=='/')return;const change=()=>{const en=document.documentElement.lang==='en';const label=document.getElementById('link-label');if(label)label.textContent=en?'CONTENT LINK':'İÇERİK BAĞLANTISI';const title=document.querySelector('.hero h1 span:last-child');if(title)title.textContent=en?'Download your content.':'İçeriğini indir.';};change();new MutationObserver(change).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});})();
"""

# Compact download-only presentation. Existing request, permission and save paths remain intact.
_DK409_CSS += r"""
#dkdownload .preview-card{grid-template-columns:76px minmax(0,1fr)!important;gap:10px!important;padding:10px!important}
#dkdownload .preview-cover{max-height:104px;object-fit:contain}
#dkdownload .preview-title{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
#dkdownload .dk-direct-actions{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:10px 0}
#dkdownload .dk-direct-actions[hidden]{display:none!important}
#dkdownload .dk-direct-actions button{border:1px solid var(--dk-line);background:var(--dk-field);color:var(--dk-text);border-radius:10px;padding:10px 6px;font:inherit;font-size:13px;font-weight:600;cursor:pointer}
#dkdownload .dk-direct-actions button:disabled{opacity:.5}
#dkdownload .dk-direct-actions button:first-child{background:var(--dk-action);color:var(--dk-action-text)}
#dkdownload .dk-loading-dot{display:inline-block;width:11px;height:11px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;animation:dkPreviewSpin .7s linear infinite;margin-right:7px;vertical-align:-1px}
@keyframes dkPreviewSpin{to{transform:rotate(360deg)}}
@media(prefers-reduced-motion:reduce){#dkdownload .dk-loading-dot{animation:none}}
"""
_DK409_MENU_JS += r"""
(()=>{
 if(location.pathname!=='/')return;
 const input=document.getElementById('url'),form=document.getElementById('form'),go=document.getElementById('go'),fmt=document.getElementById('format'),quality=document.getElementById('quality'),msg=document.getElementById('preview-message');
 if(!input||!form||!go||!fmt||!quality||!msg)return;
 const row=document.createElement('div');row.className='dk-direct-actions';row.hidden=true;
 const primary=document.createElement('button'),secondary=document.createElement('button');
 primary.type=secondary.type='button';row.append(primary,secondary);go.before(row);
 const en=()=>document.documentElement.lang==='en';
 function refresh(){
   const p=window.dkDownloadPreview?.snapshot();
   const photo=Array.isArray(p?.photos)&&p.photos.length>0;
   const usable=!!p?.ready&&!p.fallback&&!p.metadataOnly&&p.url===input.value.trim();
   row.hidden=!usable;primary.disabled=secondary.disabled=go.disabled||input.disabled;
   primary.textContent=photo?(en()?'Download photo':'Fotoğraf indir'):(en()?'Download video':'Video indir');
   secondary.textContent=photo?(en()?'Download all':'Tümünü indir'):(en()?'Download MP3':'MP3 indir');
   secondary.hidden=photo&&p.photos.length<2;
   if(photo&&p.photos.length<2)row.style.gridTemplateColumns='1fr';else row.style.gridTemplateColumns='';
   go.style.display=usable?'none':'';
 }
 function run(all){
   const p=window.dkDownloadPreview?.snapshot();if(!p?.ready||go.disabled||input.disabled)return;
   if(Array.isArray(p.photos)&&p.photos.length){
     fmt.value='photo';
     quality.value=all&&p.photos.length>1?'all':quality.value==='all'?'0':quality.value;
   }else{fmt.value=all?'mp3':'mp4';fmt.dispatchEvent(new Event('change',{bubbles:true}));}
   quality.dispatchEvent(new Event('change',{bubbles:true}));
   form.requestSubmit();
 }
 primary.onclick=()=>run(false);secondary.onclick=()=>run(true);
 document.addEventListener('dk-preview-state',refresh);
 let lastInput=input.value.trim();
 function resetNewLink(){
   const next=input.value.trim();
   if(next===lastInput)return;
   lastInput=next;
   if([...fmt.options].some(o=>o.value==='mp4')){
     fmt.value='mp4';quality.value='best';quality.disabled=false;
     fmt.dispatchEvent(new Event('change',{bubbles:true}));
   }
   refresh();
 }
 input.addEventListener('input',resetNewLink);
 input.addEventListener('change',resetNewLink);
 new MutationObserver(refresh).observe(go,{attributes:true,attributeFilter:['hidden','disabled']});
 new MutationObserver(refresh).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
 function loading(){
   const text=msg.textContent;
   if(!/^(Önizleme hazırlanıyor|Preparing preview)/.test(text)||msg.querySelector('.dk-loading-dot'))return;
   const dot=document.createElement('span');dot.className='dk-loading-dot';dot.setAttribute('aria-hidden','true');msg.prepend(dot);
 }
 new MutationObserver(loading).observe(msg,{childList:true,subtree:true});refresh();loading();
})();
"""

# Center the native clipboard prompt even for installed Beta 0.1.3 clients.
_DK409_CSS += r"""
#dk-clipboard-offer{top:50%!important;left:50%!important;transform:translate(-50%,-50%)!important;max-width:280px!important;box-sizing:border-box;background:#252525!important;color:#fff!important;border:1px solid #a0a0a0!important;box-shadow:0 0 0 100vmax rgba(0,0,0,.55),0 8px 28px rgba(0,0,0,.65)!important;z-index:2147483000!important}
#dk-clipboard-offer>div:first-child{font-size:14px!important;font-weight:700!important}
#dk-clipboard-offer button:first-child{background:#333!important;color:#fff!important;border:1px solid #888!important}
#dk-clipboard-offer button:last-child{background:#fff!important;color:#111!important;font-weight:700!important;border:1px solid #fff!important}
#dk-clipboard-offer button:focus-visible{outline:2px solid #ddd;outline-offset:2px}
"""

# Instagram-only routing; all other platforms delegate unchanged.
import instagram_media as _dk_ig
_dk_ig_previous_preview=app.view_functions['video_preview']
def _dk_ig_preview():
    data=request.get_json(silent=True)
    url=_dk_ig.canonical(data.get('url')) if isinstance(data,dict) else None
    if not url:return _dk_ig_previous_preview()
    if not _dk40118_same_origin():return _dk40118_preview_error('invalid',403)
    if not _dk40118_rate():return _dk40118_preview_error('busy',429)
    if not _dk40118_slot.acquire(blocking=False):return _dk40118_preview_error('busy',429)
    try:
        result=_dk_ig.preview(url)
        response=make_response(result);response.headers['Cache-Control']='private, no-store';return response
    except _dk_ig.InstagramError as exc:
        code=str(exc);app.logger.warning('DKVideo Instagram isolated preview category=%s',code)
        return _dk40118_preview_error(code,504 if code=='timeout' else 422)
    finally:_dk40118_slot.release()
app.view_functions['video_preview']=_dk_ig_preview

# Instagram API download routing, preserving existing non-Instagram handlers.
_dk_ig_previous_download=app.view_functions['download']
def _dk_ig_download():
    data=request.get_json(silent=True)
    url=_dk_ig.canonical(data.get('url')) if isinstance(data,dict) else None
    if not url or not _dk_ig.provider_enabled():return _dk_ig_previous_download()
    if not _dk40118_same_origin():return _dk40116_optimize.failure('rejected',403)
    if not _dk40118_rate():return _dk40116_optimize.failure('busy',429)
    if not _dk40118_slot.acquire(blocking=False):return _dk40116_optimize.failure('busy',429)
    try:
        raw,mime,name=_dk_ig.download(url,data.get('format'),data.get('quality'))
        response=_dk40118_send_file(_dk40118_io.BytesIO(raw),mimetype=mime,as_attachment=True,download_name=name)
        response.headers['Cache-Control']='private, no-store'
        return response
    except _dk_ig.InstagramError as exc:
        code=str(exc);app.logger.warning('DKVideo Instagram API download category=%s',code)
        safe=code if code in _dk40116_optimize.MESSAGES else 'unavailable'
        return _dk40116_optimize.failure(safe,413 if safe=='size' else 504 if safe=='timeout' else 400 if safe in ('invalid','options') else 422)
    finally:_dk40118_slot.release()
app.view_functions['download']=_dk_ig_download


# V40.11.9: monochrome frosted navigation drawer; existing routes and menu state retained.
_DK409_CSS += r"""
:root{--dk-glass-width:min(82vw,340px);--dk-glass-bg:linear-gradient(155deg,rgba(58,58,58,.97),rgba(20,20,20,.96) 43%,rgba(39,39,39,.97));--dk-glass-edge:#777;--dk-glass-row:rgba(255,255,255,.055);--dk-glass-selected:rgba(255,255,255,.19);--dk-glass-shade:rgba(0,0,0,.46)}
@media(prefers-color-scheme:light){:root{--dk-glass-bg:linear-gradient(155deg,rgba(255,255,255,.98),rgba(235,235,235,.97));--dk-glass-edge:#b8b8b8;--dk-glass-row:rgba(0,0,0,.045);--dk-glass-selected:rgba(0,0,0,.11);--dk-glass-shade:rgba(0,0,0,.23)}}
body.dk40101-open .dkhead>.dklogo,body.dk40101-open main>header>.brand,body.dk40101-open main>header>.header-tools,body.dk40101-open .dkbottom,body.dk40101-open .bottom-nav{visibility:visible!important}
.shade,.dk-glass-overlay{position:fixed!important;inset:0!important;background:var(--dk-glass-shade)!important;-webkit-backdrop-filter:blur(12px);backdrop-filter:blur(12px);z-index:99!important;animation:dkGlassFade .25s ease both}
.dk-glass-overlay[hidden],.shade[hidden]{display:none!important}
.dkhead:has(.dkmenu[open]){z-index:105!important;background:transparent!important;box-shadow:none!important}
.dkhead:has(.dkmenu[open])>.dklogo{filter:blur(12px);pointer-events:none}
.dkdrawer,.drawer{position:fixed!important;inset:8px auto 8px 8px!important;width:var(--dk-glass-width)!important;max-width:340px!important;max-height:calc(100dvh - 16px)!important;height:auto!important;background:var(--dk-glass-bg)!important;border:1px solid var(--dk-glass-edge)!important;border-radius:24px!important;box-shadow:inset 0 1px 1px #ffffff30,8px 10px 30px #0005!important;padding:0 12px 12px!important}
.dkmenu[open] .dkdrawer,.drawer:not([hidden]){animation:dkGlassSlide .28s cubic-bezier(.2,.75,.25,1) both}
.dkmenu[open]>summary{left:calc(var(--dk-glass-width) - 42px)!important;top:19px!important;border-radius:50%!important;background:var(--dk-glass-row)!important;border:1px solid var(--dk-line)!important}
.dkdrawer .dk40101-head,.drawer .drawer-head{background:transparent!important;border-bottom:1px solid var(--dk-line)!important;min-height:70px!important;margin-bottom:10px!important}
.dk-glass-brand{width:30px;height:30px;object-fit:contain;border-radius:7px;flex:none}
.dkdrawer .dk40101-head,.drawer .drawer-head{justify-content:flex-start!important}
.drawer #menu-close{margin-left:auto!important;border-radius:50%!important;background:var(--dk-glass-row)!important;border:1px solid var(--dk-line)!important}
.dkdrawer a,.drawer .drawer-row,.dkdrawer .dk4010-guide>summary,.drawer .dk4010-guide>summary{background:var(--dk-glass-row)!important;border:1px solid transparent!important;border-radius:12px!important;margin:4px 0!important;min-height:42px!important;padding:9px 10px!important}
.dkdrawer a:hover,.drawer .drawer-row:hover,.dkdrawer .dk4010-guide>summary:hover,.drawer .dk4010-guide>summary:hover,.dk-glass-current{background:var(--dk-glass-selected)!important;border-color:var(--dk-glass-edge)!important}
.dk-glass-current{box-shadow:inset 0 1px 1px #ffffff28!important}
.dkdrawer .dk409-search,.drawer .dk409-search{border-radius:12px!important}
@keyframes dkGlassFade{from{opacity:0}to{opacity:1}}
@keyframes dkGlassSlide{from{transform:translateX(calc(-100% - 12px));opacity:.4}to{transform:translateX(0);opacity:1}}
@media(prefers-reduced-motion:reduce){.shade,.dk-glass-overlay,.dkmenu[open] .dkdrawer,.drawer:not([hidden]){animation:none!important}}
"""
_DK409_MENU_JS += r"""
(()=>{
 const d=document.querySelector('.dkdrawer,#drawer');if(!d)return;
 const outer=d.closest('.dkmenu');
 const head=d.querySelector('.dk40101-head,.drawer-head');
 const logo=document.querySelector('.brand img,.dklogo img');
 if(head&&logo&&!head.querySelector('img')){const img=logo.cloneNode(true);img.className='dk-glass-brand';img.alt='';head.prepend(img)}
 if(outer){
   const overlay=document.createElement('div');overlay.className='dk-glass-overlay';overlay.hidden=true;overlay.setAttribute('aria-hidden','true');document.body.append(overlay);
   const sync=()=>{overlay.hidden=!outer.open;outer.querySelector('summary')?.setAttribute('aria-expanded',String(outer.open))};
   outer.addEventListener('toggle',sync);overlay.addEventListener('click',()=>{outer.open=false});sync();
 }
 const path=location.pathname;
 const current=[...d.querySelectorAll('a[href]')].find(a=>{try{return new URL(a.href).pathname===path}catch{return false}})||(path==='/'?d.querySelector('#drawer-home'):null);
 if(current)current.classList.add('dk-glass-current');
})();
"""


# V40.12: unified monochrome visual system, reference-based surfaces.
_DK409_CSS += r"""
:root{--dk-ref-surface:linear-gradient(155deg,#292a2c,#1a1b1d);--dk-ref-edge:#55565a;--dk-ref-button:linear-gradient(180deg,#fafafa,#c4c5c7);--dk-ref-wave:radial-gradient(ellipse at 72% 100%,#66676b80,transparent 64%);--dk-glass-bg:linear-gradient(150deg,rgba(48,49,52,.93),rgba(29,30,32,.96) 45%,rgba(54,55,58,.92));--dk-glass-width:min(76vw,340px)}
@media(prefers-color-scheme:dark){:root{--dk-bg:#151618;--dk-card:#202123;--dk-field:#252628;--dk-line:#48494c;--dk-hover:#343537;--dk-text:#f7f7f7;--dk-sub:#bcbdbf;--dk-action:#e4e4e5;--dk-action-text:#141414}}
@media(prefers-color-scheme:light){:root{--dk-ref-surface:linear-gradient(150deg,#fff,#ececee);--dk-ref-edge:#c6c7ca;--dk-ref-button:linear-gradient(180deg,#55565a,#202123);--dk-ref-wave:radial-gradient(ellipse at 72% 100%,#b7b8bc80,transparent 64%);--dk-glass-bg:linear-gradient(150deg,rgba(255,255,255,.97),rgba(231,232,234,.96));--dk-action-text:#fff}}
body{background:var(--dk-bg)!important;color:var(--dk-text)!important}
main>header,.dkhead{isolation:isolate;min-height:76px!important;border:0!important;position:sticky!important;top:0;background:var(--dk-bg)!important}
main>header:before,.dkhead:before{content:'';position:absolute;z-index:-1;inset:0 -14px -9px;background:var(--dk-ref-wave);border-radius:0 0 65% 28% / 0 0 34% 24%;pointer-events:none}
.dkhead:has(.dkmenu[open]):before{display:none}
.brand,.dklogo{letter-spacing:-.6px!important;font-weight:800!important}
#menu-open,.dkmenu>summary{font-size:0!important;width:42px!important;height:42px!important;display:grid!important;place-items:center!important;background:transparent!important;border:0!important;box-shadow:none!important;padding:0!important}
#menu-open:before,.dkmenu:not([open])>summary:before{content:'';width:22px;height:16px;border-top:2px solid currentColor;border-bottom:2px solid currentColor;background:linear-gradient(currentColor,currentColor) center/100% 2px no-repeat;border-radius:1px}
.dkmenu:not([open])>summary span{display:none!important}
.dkmenu[open]>summary:after{font-size:24px!important}
.panel,.feature,.linkbox,.choices select,.dkaccountgroup,.dkprofilehead,.history-entry{background:var(--dk-ref-surface)!important;border:1px solid var(--dk-ref-edge)!important;border-radius:16px!important;box-shadow:inset 0 1px 0 #ffffff0c!important}
.download,#go,.dk40102-dialog .dk40102-primary{background:var(--dk-ref-button)!important;color:var(--dk-action-text)!important;border:1px solid var(--dk-ref-edge)!important;border-radius:16px!important;box-shadow:inset 0 1px 1px #ffffff55!important;min-height:46px;font-weight:750!important}
input:not([type=checkbox]):not([type=radio]):not([type=range]),select,textarea{border-radius:12px!important}
.bottom-nav,.dkbottom{background:var(--dk-ref-surface)!important;border-top:1px solid var(--dk-ref-edge)!important}
.dk-ref-home .hero{text-align:center!important;padding:24px 4px 16px!important}
.dk-ref-home .hero h1{font-size:clamp(22px,5.6vw,34px)!important;line-height:1.2!important;font-weight:800!important;letter-spacing:-.5px!important;margin:8px 0!important}
.dk-ref-home .hero .eyebrow{display:none!important}
.dk-ref-home .hero p{font-size:12px!important;margin:10px 0 0!important}
.dk-ref-home #dkdownload>.panel{background:transparent!important;border:0!important;box-shadow:none!important;padding:0!important}
.dk-ref-home .linkbox{min-height:52px!important;border-radius:17px!important}
.dk-ref-home #go{width:100%!important;min-height:48px!important;font-size:17px!important}
.dk-ref-home .platforms{display:grid!important;grid-template-columns:repeat(3,minmax(0,1fr))!important;gap:10px!important;margin:20px 0 10px!important}
.dk-ref-home .platforms>span,.dk-ref-home .platforms>a{display:flex!important;flex-direction:column!important;align-items:center!important;justify-content:center!important;gap:8px!important;min-height:84px!important;padding:10px 4px!important;background:var(--dk-ref-surface)!important;border:1px solid var(--dk-ref-edge)!important;border-radius:15px!important;text-align:center!important;font-size:12px!important;color:var(--dk-text)!important;text-decoration:none!important}
.dk-ref-home .platforms svg{width:30px!important;height:30px!important;margin:0!important}
.dk-ref-home .platforms .dk4010-brandicon{filter:grayscale(1)!important}
.dk-ref-home .platforms .unavailable{opacity:.85}
.dkdrawer,.drawer{left:0!important;top:8px!important;bottom:8px!important;border-radius:0 26px 26px 0!important;border-left:0!important;box-shadow:inset -1px 0 2px #ffffff30,8px 0 30px #0006!important}
.dkmenu[open]>summary{left:calc(var(--dk-glass-width) - 48px)!important}
.dkdrawer .dk40101-head,.drawer .drawer-head{min-height:90px!important;background:var(--dk-ref-wave)!important;font-size:23px!important;letter-spacing:-.7px!important;border-radius:0 0 65% 20% / 0 0 22% 12%!important}
.dkdrawer .dk-glass-brand,.drawer .dk-glass-brand{width:38px;height:38px}
.dkdrawer a,.drawer .drawer-row,.dkdrawer .dk4010-guide>summary,.drawer .dk4010-guide>summary{background:transparent!important;border:0!important;border-bottom:1px solid var(--dk-line)!important;border-radius:0!important;margin:0!important;min-height:44px!important;font-size:14px!important}
.dkdrawer .dk-glass-current,.drawer .dk-glass-current{border:1px solid var(--dk-ref-edge)!important;border-radius:16px!important;background:var(--dk-glass-selected)!important;box-shadow:inset 0 1px 2px #ffffff55,0 0 12px #ffffff19!important}
.dkdrawer .dk4010-brandicon,.drawer .dk4010-brandicon{filter:grayscale(1)!important}
"""
_DK409_MENU_JS += r"""
(()=>{
 if(location.pathname!=='/')return;
 document.body.classList.add('dk-ref-home');
 const h=document.querySelector('#dkdownload .hero h1');
 const en=()=>{try{return (localStorage.getItem('zavix-language')||document.documentElement.lang||'tr').startsWith('en')}catch{return false}};
 if(h){const update=()=>{const t=en()?'Download social media videos quickly and easily':'Sosyal Medya Videoları Hızlı ve Kolayca İndirin';if(h.textContent!==t)h.textContent=t};update();document.getElementById('language')?.addEventListener('click',()=>queueMicrotask(update))}
 const input=document.getElementById('url');if(input)input.placeholder=en()?'Paste video link...':'Video bağlantısını yapıştır...';
 const tiles=document.querySelector('#dkdownload .platforms');
 if(tiles&&!tiles.querySelector('.dk-ref-shortcut')){
   const make=(label,eng,shape,action)=>{const a=document.createElement('a');a.className='dk-ref-shortcut';a.href='#';const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('fill','none');svg.setAttribute('stroke','currentColor');svg.setAttribute('stroke-width','1.7');svg.setAttribute('aria-hidden','true');const p=document.createElementNS(svg.namespaceURI,'path');p.setAttribute('d',shape);svg.append(p);const t=document.createElement('span');t.textContent=en()?eng:label;a.append(svg,t);a.addEventListener('click',e=>{e.preventDefault();action()});return a};
   const open=(guide)=>{document.getElementById('menu-open')?.click();const d=document.querySelector('#drawer');const target=guide?d?.querySelector('.dk40101-social'):Array.from(d?.querySelectorAll('h3')||[]).find(e=>/studio|stüdyo/i.test(e.textContent));requestAnimationFrame(()=>target?.scrollIntoView({block:'start',behavior:'smooth'}))};
   tiles.append(make('Stüdyo','Studio','M3 8h18v13H3zM3 8l2-5 16 2-2 4M8 4l3 5m3-4 3 4M10 12l5 3-5 3z',()=>open(false)),make('Sosyal medya rehberi','Social media guide','M12 5v16M12 6C8 3 4 3 2 5v14c4-2 7-1 10 2 3-3 6-4 10-2V5c-2-2-6-2-10 1z',()=>open(true)));
   const x=[...tiles.children].find(e=>e.textContent.trim()==='X');const yt=tiles.querySelector('.unavailable');if(x&&yt)tiles.insertBefore(yt,x);
 }
})();
"""


# V40.12.1: keep only the four original platform tiles on the home screen.
_DK409_CSS += r"""
.dk-ref-home .platforms{grid-template-columns:repeat(2,minmax(0,1fr))!important}
.dk-ref-home .platforms>.dk-ref-shortcut{display:none!important}
.dk-ref-home .platforms .dk4010-brandicon,.dkdrawer .dk4010-brandicon,.drawer .dk4010-brandicon{filter:none!important}
"""
_DK409_MENU_JS += r"""
(()=>{if(location.pathname==='/')document.querySelectorAll('#dkdownload .platforms>.dk-ref-shortcut').forEach(e=>e.remove())})();
"""


# V40.12.2: plain close icon and visible PWA installation feedback.
_DK409_CSS += r"""
body .drawer #menu-close,body .dkmenu[open]>summary{border:0!important;border-radius:0!important;background:transparent!important;box-shadow:none!important;outline-offset:2px}
body .drawer #menu-close:before,body .drawer #menu-close:after{content:none!important}
body .drawer #menu-close{font-size:28px!important;color:var(--dk-text)!important;flex:0 0 44px!important;width:44px!important;height:44px!important}
body .drawer #menu-close:focus:not(:focus-visible),body .dkmenu[open]>summary:focus:not(:focus-visible){outline:none!important}
"""
# V40.12.4: remove redundant download instructions from side navigation.
_DK409_CSS += r"""
#drawer-help,#drawer-tip{display:none!important}
"""
_DK409_MENU_JS += r"""
(()=>{const d=document.querySelector('.dkdrawer,#drawer');if(!d)return;d.querySelectorAll('#drawer-help,#drawer-tip').forEach(e=>e.hidden=true);})();
"""


# V40.12.6: external Google authorization with one-use proof-bound Android handoff.
@app.get('/auth/android/start')
def dk_android_auth_start():
    challenge=request.args.get('challenge','')
    if not _acct_csrf_valid(challenge): return _beta_page('<main>Geçersiz giriş isteği.</main>',400)
    # Existing accounts authenticate directly. New accounts still require explicit consent.
    return dk_google_start()

@app.post('/auth/android/redeem')
def dk_android_auth_redeem():
    import base64 as _b64
    if not request.content_length or request.content_length>1024 or request.mimetype!='application/x-www-form-urlencoded':return _beta_page('<main>Geçersiz giriş isteği.</main>',400)
    code=request.form.get('code','');proof=request.form.get('proof','')
    if not _acct_csrf_valid(code) or not _acct_csrf_valid(proof):return _beta_page('<main>Geçersiz giriş isteği.</main>',400)
    challenge=_b64.urlsafe_b64encode(_acct_hash.sha256(proof.encode('ascii')).digest()).decode().rstrip('=')
    try:
        raw=_acct_redis('EVAL',"local v=redis.call('GET',KEYS[1]); if v then redis.call('DEL',KEYS[1]) end; return v",1,_BPRE+'android-handoff:'+challenge+':'+code)
        if not raw:raise ValueError()
        item=json.loads(raw);name=item['name'];version=item['version']
        data=json.loads(_acct_redis('GET',_beta_userkey(name)) or '{}')
        if data.get('blocked') or data.get('version')!=version:raise ValueError()
        r=_beta_login_response(name,version)
        page=_beta_page('<main><p>Giriş tamamlanıyor…</p><a href="/">Ana sayfa</a></main>',script='window.location.replace("/");')
        for c in r.headers.getlist('Set-Cookie'):page.headers.add('Set-Cookie',c)
        page.headers['Referrer-Policy']='no-referrer';return page
    except Exception:return _beta_page('<main><p>Giriş süresi doldu. Tekrar deneyin.</p><a href="/studio-beta">Giriş yap</a></main>',400)


# V40.12.7: resolve published APK version at the server; retain working beta fallback.
@app.get('/download/android-apk')
def dk_android_apk_download():
    latest='https://github.com/ikimsesizlersoka-bot/Zavix/releases/download/android-beta-0.1.4/DKVideo-Android-Beta-0.1.4.apk'
    response=_acct_redirect(latest,302);response.headers['Cache-Control']='no-store';return response


# V40.12.8: compact monochrome OAuth consent; direct download, no API dependency.
_DK409_CSS += r"""
body:has(form[action="/auth/google/start"] input[name="android_challenge"]) main{max-width:380px;margin:8vh auto 0;padding:22px}
body:has(input[name="android_challenge"]) form{display:grid;gap:18px}
body:has(input[name="android_challenge"]) label{display:flex!important;align-items:flex-start;gap:10px;font-size:13px!important;line-height:1.6}
body:has(input[name="android_challenge"]) input[type=checkbox]{width:18px!important;height:18px!important;flex:none;margin:3px 0!important;accent-color:#777}
body:has(input[name="android_challenge"]) a{color:inherit!important}
body:has(input[name="android_challenge"]) button{width:100%;background:var(--dk-action,#ddd)!important;color:var(--dk-action-text,#111)!important;border-radius:12px}
"""


# Text-to-video stage 1: isolated UI; existing access guards remain active.
_dktv_previous_workspace = _b28_workspace
_DK409_CSS += r"""
#dktv{max-width:460px;margin:auto;padding:12px 16px 28px;display:grid;gap:12px}
#dktv *{box-sizing:border-box} #dktv header{display:flex;align-items:center;gap:12px}
#dktv h1{font-size:19px!important;margin:0!important;flex:1}
#dktv header a{font-size:26px;text-decoration:none;min-width:44px;text-align:center}
#dktv label,#dktv legend{font-size:13px;font-weight:600;margin:0 0 5px}
#dktv textarea,#dktv select{width:100%;min-width:0;font-size:16px!important;border:1px solid var(--dk-line);border-radius:10px;background:var(--dk-field);color:var(--dk-text);padding:10px}
#dktv textarea{min-height:100px;resize:vertical}
#dktv .tv-preview{height:140px;display:grid;place-content:center;justify-items:center;gap:8px;border:1px solid var(--dk-line);border-radius:12px;background:var(--dk-card);color:var(--dk-sub);font-size:12px}
#dktv .tv-preview svg{width:32px;height:32px}
#dktv .tv-pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
#dktv fieldset{border:0;padding:0;margin:0;min-width:0}
#dktv .tv-ratios{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:7px}
#dktv .tv-ratios label{display:grid;place-items:center;gap:5px;position:relative;padding:8px 2px;margin:0;border:1px solid var(--dk-line);border-radius:9px;background:var(--dk-card);cursor:pointer}
#dktv .tv-ratios input{position:absolute;opacity:0;width:1px;height:1px}
#dktv .tv-ratios label:has(input:checked){border-color:var(--dk-text);background:var(--dk-hover)}
#dktv .tv-ratios label:has(input:focus-visible){outline:2px solid var(--dk-text)}
#dktv .tv-ratios svg{width:29px;height:29px}
#dktv small{color:var(--dk-sub);font-size:12px}
#dktv button{margin:0;width:100%;min-height:44px;border-radius:10px}
"""
_DKTV_HTML = '''<main id="dktv"><header><a href="/studio-beta/create" aria-label="Geri dön">‹</a><h1>Metinden video</h1></header>
<div class="tv-preview"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M3 8h18v13H3zM3 8l2-5 16 2-2 3M8 4l3 4m3-3 3 3M10 12l5 3-5 3z"/></svg><span>Video önizleme alanı</span></div>
<div><label for="tv-prompt">Video açıklaması</label><textarea id="tv-prompt" maxlength="2000" placeholder="Oluşturmak istediğiniz videoyu tarif edin…"></textarea><small id="tv-count">0 / 2000</small></div>
<div><label for="tv-style">Video tarzı</label><select id="tv-style"><option>Gerçekçi</option><option>Sinematik</option><option>Anime</option><option>3D</option><option>Çizgi film</option></select></div>
<fieldset><legend>Görüntü oranı</legend><div class="tv-ratios">''' + ''.join(
    '<label><input type="radio" name="tv-ratio" value="'+ratio+'"'+(' checked' if ratio=='9:16' else '')+'><svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><rect x="'+str((32-w)/2)+'" y="'+str((32-h)/2)+'" width="'+str(w)+'" height="'+str(h)+'" rx="2"/></svg>'+ratio+'</label>'
    for ratio,w,h in [('9:16',14,25),('16:9',25,14),('1:1',21,21),('4:5',19,24)]
) + '''</div></fieldset><div class="tv-pair"><div><label for="tv-duration">Süre</label><select id="tv-duration"><option>5 sn</option><option>10 sn</option><option>15 sn</option><option>30 sn</option></select></div><div><label for="tv-quality">Kalite</label><select id="tv-quality"><option>480p</option><option selected>720p</option><option>1080p</option></select></div></div>
<button type="button" disabled>Video oluştur</button><small>Arayüz testi · Video üretimi henüz aktif değil.</small></main>'''
_DKTV_JS = r"""(()=>{const p=document.getElementById('tv-prompt'),c=document.getElementById('tv-count');if(!p||!c)return;const update=()=>{c.textContent=p.value.length+' / 2000'};p.addEventListener('input',update);update()})();"""
def _b28_workspace(tool):
    if tool != 'story':
        return _dktv_previous_workspace(tool)
    if not _beta_enabled() or not _acct_persistent():
        return _beta_account_page('Stüdyo şu an kullanılamıyor.',503)
    try:
        if not _beta_current():return _acct_redirect(_BETA,303)
        return _beta_page(_DKTV_HTML,script=_DKTV_JS,csrf=_beta_csrf())
    except Exception:
        app.logger.exception('Text-to-video UI unavailable')
        return _beta_account_page('Stüdyo şu an kullanılamıyor.',503)



# Text-to-video stage 2: free public LTX demo, private owner testing only.
_DK409_CSS += r"""
#dktv header{position:static!important;inset:auto!important;transform:none!important;background:none!important;box-shadow:none!important;border-radius:0!important;min-height:44px!important}
#dktv header:before,#dktv header:after{display:none!important}
#dktv .tv-preview{height:auto;min-height:140px;background:var(--dk-card,#222)!important;overflow:hidden;display:grid;place-items:center}
#dktv .tv-preview video{width:100%;max-height:460px;object-fit:contain;background:#111!important;margin:0!important;border-radius:10px}
#dktv .tv-preview [hidden]{display:none!important}
#dktv #tv-consent{accent-color:#777!important}
#dktv video{width:100%;max-height:460px;background:#111!important}
#dktv #tv-go{background:var(--dk-action,#ddd)!important;color:var(--dk-action-text,#111)!important}
#dktv #tv-consent{width:18px!important;height:18px!important;flex:none}
#dktv .tv-consent-row{display:flex!important;align-items:flex-start;gap:8px}
"""
_DKTV_HTML = _DKTV_HTML.replace('<option>5 sn</option><option>10 sn</option><option>15 sn</option><option>30 sn</option>','<option value="2">2 sn</option><option value="5">5 sn</option><option value="8.5">8,5 sn</option>').replace('<option>480p</option><option selected>720p</option><option>1080p</option>','<option value="standard">Standart</option><option value="high">Yüksek</option>')
_DKTV_HTML = _DKTV_HTML.replace('<button type="button" disabled>Video oluştur</button><small>Arayüz testi · Video üretimi henüz aktif değil.</small></main>','<small>LTX Video · ZeroGPU ücretsiz test kotası. Ücretli alternatif kullanılmaz.</small><label class="tv-consent-row"><input id="tv-consent" type="checkbox">Video tarifimin ücretsiz MyMemory çeviri hizmetine (Türkçe seçildiğinde) ve Hugging Face LTX demosuna gönderilmesini kabul ediyorum.</label><button id="tv-go" type="button" disabled>Video oluştur</button><small id="tv-status" role="status" aria-live="polite"></small><video id="tv-result" controls playsinline hidden></video><a id="tv-save" hidden target="_blank" rel="noopener noreferrer">Videoyu aç / indir</a></main>')
_DKTV_HTML = _DKTV_HTML.replace('<div class="tv-preview">','<div class="tv-preview" id="tv-preview"><div id="tv-placeholder" style="display:grid;justify-items:center;gap:8px">').replace('<span>Video önizleme alanı</span></div>','<span>Video önizleme alanı</span></div><video id="tv-result" controls playsinline hidden></video></div>').replace('<video id="tv-result" controls playsinline hidden></video><a id="tv-save"','<a id="tv-save"').replace('<div><label for="tv-style">','<div><label for="tv-language">Komut dili</label><select id="tv-language"><option value="tr">Türkçe (otomatik çeviri)</option><option value="en">İngilizce</option></select><small id="tv-translated" hidden></small></div><div><label for="tv-style">')
_DKTV_HTML = _DKTV_HTML.replace('<fieldset><legend>Görüntü oranı</legend>','<div><label for="tv-motion">Hareket hızı</label><select id="tv-motion"><option value="normal" selected>Normal</option><option value="slow">Ağır çekim</option><option value="fast">Hızlı</option></select></div><fieldset><legend>Görüntü oranı</legend>')

# Magic Hour owner-only text-to-video pilot. No automatic paid fallback.
import urllib.request as _mh_http
import urllib.error as _mh_err
import urllib.parse as _mh_parse

_DKTV_HTML = _DKTV_HTML.replace('LTX Video · ZeroGPU ücretsiz test kotası. Ücretli alternatif kullanılmaz.','Magic Hour · LTX-2.5 · Özel kredi testi. 5 sn / 480p, tahmini 120 kredi.').replace('Video tarifimin ücretsiz MyMemory çeviri hizmetine (Türkçe seçildiğinde) ve Hugging Face LTX demosuna gönderilmesini kabul ediyorum.','Video tarifimin Magic Hour hizmetine gönderilmesini ve bir üretim için kredi kullanılmasını kabul ediyorum.').replace('<option value="2">2 sn</option><option value="5">5 sn</option><option value="8.5">8,5 sn</option>','<option value="5">5 sn</option>').replace('<option value="standard">Standart</option><option value="high">Yüksek</option>','<option value="standard">480p</option>').replace('Türkçe (otomatik çeviri)','Türkçe').replace('name="tv-ratio" value="4:5"','name="tv-ratio" value="4:5" disabled')
def _mh_call(path, payload=None):
    key=os.getenv('MAGIC_HOUR_API_KEY','').strip()
    if not key: raise RuntimeError('missing_key')
    req=_mh_http.Request('https://api.magichour.ai/v1/'+path,data=None if payload is None else json.dumps(payload).encode('utf-8'),headers={'Authorization':'Bearer '+key,'Content-Type':'application/json','Accept':'application/json'})
    with _mh_http.urlopen(req,timeout=20) as r:
        return json.loads(r.read(262144))

def _mh_failure(exc):
    if isinstance(exc,_mh_err.HTTPError):
        code=exc.code
        messages={400:'Video ayarları reddedildi.',401:'API anahtarı geçersiz.',402:'Magic Hour kredisi yetersiz.',403:'API erişimi reddedildi.',429:'İstek sınırı aşıldı.'}
        app.logger.warning('Magic Hour HTTP %s',code)
        return voice_error(messages.get(code,'Magic Hour bağlantı hatası.')+' (HTTP '+str(code)+')',502)
    app.logger.warning('Magic Hour request failed: %s',type(exc).__name__)
    return voice_error('Magic Hour bağlantısı tamamlanamadı. Tekrar kredi harcamadan önce paneli kontrol edin.',502)

@app.post(_BETA+'/story')
def dktv_generate():
    if not _dk40114_owner():return voice_error('Yalnızca proje sahibi.',403)
    data=request.get_json(silent=True)
    if not isinstance(data,dict) or not _beta_csrf_ok(data.get('csrf','')):return voice_error('Oturum doğrulaması başarısız.',403)
    if data.get('consent') is not True:return voice_error('Kredi kullanım onayı gerekli.',400)
    prompt=data.get('prompt','');ratio=data.get('ratio')
    if not isinstance(prompt,str) or not 1<=len(prompt.strip())<=2400 or ratio not in ('9:16','16:9','1:1'):return voice_error('Geçersiz video ayarları.',400)
    if not os.getenv('MAGIC_HOUR_API_KEY','').strip():return voice_error('Magic Hour API anahtarı eksik.',503)
    try:
        # One submission per day, including ambiguous upstream failures.
        lock='zavix:magichour:pilot:'+str(int(time.time())//86400)
        if _acct_redis('SET',lock,'1','NX','EX',172800)!='OK':return voice_error('Günlük özel test hakkı kullanıldı. Magic Hour panelinden sonucu kontrol edin.',429)
        result=_mh_call('text-to-video',{'end_seconds':5,'style':{'prompt':prompt.strip()},'aspect_ratio':ratio,'audio':False,'model':'ltx-2.5','name':'DKVideo test','resolution':'480p'})
        pid=result.get('id','')
        if not isinstance(pid,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}',pid):raise RuntimeError('invalid_project')
        _acct_redis('SET','zavix:magichour:job:'+pid,'1','EX',86400)
        return {'id':pid,'credits_charged':result.get('credits_charged')}
    except Exception as exc:return _mh_failure(exc)

@app.get(_BETA+'/story/magic-status/<pid>')
def dktv_magic_status(pid):
    if not _dk40114_owner():return voice_error('Yalnızca proje sahibi.',403)
    try:
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,128}',pid) or not _acct_redis('GET','zavix:magichour:job:'+pid):return voice_error('Üretim bulunamadı.',404)
        result=_mh_call('video-projects/'+pid)
        status=result.get('status')
        if status in ('error','canceled'):return {'status':status,'error':'Magic Hour üretimi tamamlayamadı.'}
        if status=='complete':
            files=result.get('downloads') or []
            url=files[0].get('url','') if files else ''
            u=_mh_parse.urlsplit(url)
            if u.scheme!='https' or not u.hostname or u.username or u.password:return voice_error('Geçerli video adresi alınamadı.',502)
            return {'status':'complete','url':url}
        return {'status':status}
    except Exception as exc:return _mh_failure(exc)

_DKTV_JS = r"""(()=>{
const e=id=>document.getElementById(id),p=e('tv-prompt'),b=e('tv-go'),s=e('tv-status'),c=e('tv-consent'),v=e('tv-result');let busy=false;
const update=()=>{e('tv-count').textContent=p.value.length+' / 2000';b.disabled=busy||!p.value.trim()||!c.checked};
p.addEventListener('input',update);c.addEventListener('change',update);update();
const api='/studio-beta/story';
async function read(r){const d=await r.json();if(!r.ok)throw Error(d.error||'Sunucu hatası');return d}
b.onclick=async()=>{if(busy||!p.value.trim()||!c.checked)return;if(!confirm('5 saniye / 480p video. Tahmini 120 kredi kullanılır. Onaylıyor musunuz?'))return;busy=true;update();e('tv-placeholder').hidden=false;v.hidden=true;v.removeAttribute('src');v.load();e('tv-save').hidden=true;
try{
const motion={normal:'Natural real-time motion at ordinary speed.',slow:'Smooth slow motion.',fast:'Brisk natural motion.'}[e('tv-motion').value];
const style={'Gerçekçi':'photorealistic','Sinematik':'cinematic','Anime':'anime','3D':'3D animation','Çizgi film':'cartoon'}[e('tv-style').value]||'';
const prompt=p.value.trim()+'. '+style+'. '+motion;
s.textContent='Magic Hour üretimi başlatılıyor…';
const job=await read(await fetch(api,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({csrf:document.getElementById('mh-csrf').value,consent:true,prompt,ratio:document.querySelector('input[name="tv-ratio"]:checked').value})}));
for(let n=0;n<90;n++){await new Promise(r=>setTimeout(r,5000));const d=await read(await fetch(api+'/magic-status/'+encodeURIComponent(job.id),{cache:'no-store'}));if(d.status==='error'||d.status==='canceled')throw Error(d.error||'Üretim başarısız.');if(d.status!=='complete'){s.textContent='Video hazırlanıyor…';continue}
s.textContent='Önizleme yükleniyor…';await new Promise((resolve,reject)=>{const timer=setTimeout(()=>{cleanup();reject(Error('Önizleme yüklenemedi.'))},45000);function cleanup(){clearTimeout(timer);v.removeEventListener('loadeddata',ok);v.removeEventListener('error',bad)}function ok(){cleanup();resolve()}function bad(){cleanup();reject(Error('Video açılamadı.'))}v.addEventListener('loadeddata',ok);v.addEventListener('error',bad);v.src=d.url;v.load()});v.defaultPlaybackRate=1;v.playbackRate=1;v.hidden=false;e('tv-placeholder').hidden=true;e('tv-save').href=d.url;e('tv-save').hidden=false;s.textContent='Video hazır. '+v.duration.toFixed(2)+' sn · '+v.videoWidth+' × '+v.videoHeight;v.scrollIntoView({block:'center',behavior:'smooth'});return}
throw Error('Üretim bekleme süresi doldu. Yeni istek göndermeden önce Magic Hour panelini kontrol edin.');
}catch(x){s.textContent=x.message||'Bağlantı hatası.'}finally{busy=false;update()}};
})();"""
_dktv_stage1_workspace=_b28_workspace
def _b28_workspace(tool):
    if tool!='story':return _dktv_stage1_workspace(tool)
    if not _dk40114_owner():return _acct_redirect(_BETA,303)
    csrf=_beta_csrf()
    r=_beta_page(_DKTV_HTML.replace('</main>','<input type="hidden" id="mh-csrf" value="'+csrf+'"></main>'),script=_DKTV_JS,csrf=csrf)
    csp=r.headers.get('Content-Security-Policy','')
    r.headers['Content-Security-Policy']=csp.replace('media-src blob:','media-src blob: https:')
    return r

# Release the tested mobile editor from feature/studio-editor-mobile; no test-server routes.
# Studio mobile editor refinement: scoped to the editor, no downloader changes.
_DK411_HTML += r"""
<style>
#ed .edhead{padding:8px 0;gap:6px}
#ed .edhead strong{font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#ed .edhead button,#ed .edhead .edbtn{min-width:40px}
#ed .edtools{scrollbar-width:none;scroll-snap-type:x proximity}
#ed .edtools button{scroll-snap-align:start;min-height:44px}
#ed .edtrack{min-height:74px}
#ed .edclip{border-radius:8px!important}
#ed .edpanel{padding:10px}
#ed .edrow{gap:6px}
#ed #edStatus:empty{display:none}
#ed .edhead .edbtn{display:grid;place-items:center;text-decoration:none}
@media(max-width:480px){
#ed{padding:8px 10px 20px}
#ed .edpreview{height:clamp(170px,34dvh,300px)}
#ed .edhead strong{font-size:14px}
#ed .edhead button,#ed .edhead .edbtn{padding:6px!important}
#ed .edgrid{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
#ed .edtools button{min-width:66px;font-size:12px}
#ed .edpanel select,#ed .edpanel input[type=number]{min-width:0}
}
</style>
"""

# V40.13 Studio-only workspace layout. Preserve the original editor engine.
_DK411_HTML = _DK411_HTML.replace(
    '<div class="edpreview"><canvas',
    '<div class="edpreview" id="edViewport"><canvas',1
).replace(
    '<div class="edrow"><button id="edPlay">',
    '<div class="edrow edtransport"><button type="button" id="edExpand" aria-label="Önizlemeyi büyüt" aria-pressed="false">⛶</button><button id="edPlay">',1
).replace(
    '<div class="edrow"><span>Medya</span>',
    '<div class="edrow edtrackhead"><span>Zaman çizelgesi</span>',1
).replace(
    '<div id="edTrack" class="edtrack" aria-label="Klipler"></div>',
    '<div class="edruler" aria-hidden="true"><span>Klipler</span><span>Medya sırası</span></div><div id="edTrack" class="edtrack" aria-label="Klipler"></div>',1
).replace(
    '<p class="edfoot"><a class="edlink" href="/studio-beta/create?classic=1">',
    '<details class="edfoot"><summary>Diğer araçlar</summary><p><a class="edlink" href="/studio-beta/create?classic=1">',1
).replace('Klasik video aracı</a></p></div>','Klasik video aracı</a></p></details></div>',1)
_DK411_HTML += r"""
<style>
#ed{padding-bottom:24px!important}
#ed .edpreview{background:#161616;height:clamp(160px,36dvh,380px)}
#ed .edtransport{margin:5px 0;flex-wrap:nowrap}
#ed .edtransport #edPlay{font-size:12px;white-space:nowrap}
#ed .edtransport #edTime{white-space:nowrap;font-variant-numeric:tabular-nums}
#ed .edtransport #edExpand{min-width:38px;font-size:20px}
#ed .edtrackhead{margin:8px 0 2px;font-size:12px}
#ed .edruler{display:flex;justify-content:space-between;padding:4px 5px;color:var(--edmuted);font-size:10px;background:var(--edcard);border-radius:6px 6px 0 0}
#ed .edtrack{background:var(--edcard);border-radius:0 0 8px 8px;padding:6px;min-height:66px}
#ed .edtrack:empty::before{content:"＋ Medya ekle";align-self:center;margin:auto;color:var(--edmuted);font-size:12px}
#ed .edtools{position:sticky;bottom:0;background:var(--edbg);z-index:4;padding:6px 0;gap:5px;border-top:1px solid var(--edline)}
#ed .edtools button{border-color:transparent!important;background:transparent!important;font-size:12px}
#ed .edtools button[aria-pressed=true]{outline:none;background:var(--edcard)!important;border-color:var(--edline)!important}
#ed .edtools button span{display:block;font-size:20px;line-height:1.15}
#ed .edtools button small{display:block;font-size:11px}
#ed .edpanel{margin:5px 0}
#ed.ed-expanded .edpreview{height:66dvh!important}
#ed .edfoot summary{cursor:pointer}
</style>
"""
_DK411_JS += r"""
(()=>{
 const root=document.getElementById('ed'), expand=document.getElementById('edExpand');
 if(!root||!expand)return;
 expand.addEventListener('click',()=>{
   const on=root.classList.toggle('ed-expanded');
   expand.setAttribute('aria-pressed',String(on));
   expand.setAttribute('aria-label',on?'Önizlemeyi küçült':'Önizlemeyi büyüt');
   window.dispatchEvent(new Event('resize'));
   if(on)root.querySelector('.edpreview').scrollIntoView({block:'start'});
 });
 const track=document.getElementById('edTrack'), add=document.getElementById('edAdd');
 track.addEventListener('click',e=>{if(e.target===track&&!track.children.length&&!add.disabled)add.click()});
 for(const b of root.querySelectorAll('#edTools button')){
   const label=b.textContent.trim(), split=label.indexOf(' ');
   if(split<0)continue;
   const icon=document.createElement('span'), name=document.createElement('small');
   icon.textContent=label.slice(0,split);icon.setAttribute('aria-hidden','true');
   name.textContent=label.slice(split+1);b.setAttribute('aria-label',name.textContent);
   b.replaceChildren(icon,name);
 }
})();
"""

# Studio timeline: synchronized lanes reflecting the existing playback/export model.
_DK411_HTML = _DK411_HTML.replace(
 '<div class="edruler" aria-hidden="true"><span>Klipler</span><span>Medya sırası</span></div><div id="edTrack" class="edtrack" aria-label="Klipler"></div>',
 '<div id="edTimeline" class="edtimeline"><div id="edTimelineInner" class="edtimelineinner"><div id="edRuler" class="edruler" aria-label="Zaman cetveli"></div><div id="edTrack" class="edtrack" aria-label="Video ve fotoğraf"></div><div id="edMusicLane" class="edlane" aria-label="Müzik"></div><div id="edVoiceLane" class="edlane" aria-label="Seslendirme"></div><div id="edTextLane" class="edlane" aria-label="Metin"></div><div id="edPlayhead" aria-hidden="true"></div></div></div><div class="edrow edtimelinezoom"><button type="button" id="edZoomOut" aria-label="Zaman çizelgesini uzaklaştır">−</button><small>Zaman çizelgesi</small><button type="button" id="edZoomIn" aria-label="Zaman çizelgesini yakınlaştır">＋</button></div>',1)
_DK411_HTML += r"""
<style>
#ed .edtimeline{overflow-x:auto;overscroll-behavior-x:contain;background:var(--edcard);border-radius:8px}
#ed .edtimelineinner{position:relative;min-width:100%;padding:0!important}
#ed #edRuler{position:relative;height:26px;display:block;padding:0;cursor:pointer;overflow:hidden}
#ed #edRuler span{position:absolute;top:3px;white-space:nowrap;border-left:1px solid var(--edline);padding-left:2px;font-size:10px}
#ed #edTrack{overflow:hidden;gap:0;padding:0;min-height:56px;height:56px;border-radius:0}
#ed #edTrack .edclip{min-width:0!important;max-width:none!important;border-radius:3px!important;padding:2px!important;overflow:hidden}
#ed .edlane{height:30px;position:relative;border-top:1px solid var(--edline);overflow:hidden}
#ed .edlane button{position:absolute;top:3px;left:0;min-height:23px!important;height:23px;padding:2px 5px!important;font-size:10px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;text-align:left}
#ed .edlane:empty::before{content:attr(aria-label);font-size:10px;color:var(--edmuted);padding:6px;display:block}
#ed #edPlayhead{position:absolute;top:0;bottom:0;width:2px;background:var(--edtext);pointer-events:none;z-index:2}
#ed .edtimelinezoom{margin:3px 0}
#ed .edtimelinezoom small{flex:1;text-align:center}
#ed .edtimelinezoom button{min-height:30px!important;padding:3px 10px!important}
</style>
"""
# Inject within the original closure to share real project time and audio/text state.
_DK411_JS = _DK411_JS.replace(
 'const frameFields=',
 r"""let pixelsPerSecond=44;
function layerStart(key){return clamp(Number(settings[key+'At'])||0,0,Math.max(0,total()-.25))}
function layerDuration(key){const remaining=Math.max(0,total()-layerStart(key));return key==='voice'&&settings.voice?Math.min(remaining,assets.get(settings.voice).el.duration):remaining}
function setLayerStart(key,value){mutate(()=>{settings[key+'At']=Math.round(clamp(value,0,Math.max(0,total()-.25))*100)/100});scrub(time)}
async function renderWaveform(button,key,duration,label){
 const a=assets.get(settings[key]);if(!a)return;
 const wave=document.createElement('canvas');wave.setAttribute('aria-hidden','true');wave.style.cssText='position:absolute;inset:0;width:100%;height:100%;pointer-events:none;opacity:.55';
 const name=document.createElement('span');name.textContent=label;name.style.cssText='position:relative;z-index:1;pointer-events:none;text-shadow:0 1px 3px #000;color:#fff';
 button.replaceChildren(wave,name);button.setAttribute('aria-label',label);button.style.background='#414141';
 try{
  if(!a.wavePromise)a.wavePromise=(async()=>{const C=window.OfflineAudioContext||window.webkitOfflineAudioContext;if(!C)throw Error('Ses dalgası desteklenmiyor');const decoder=new C(1,1,22050);const data=await decoder.decodeAudioData(await a.file.arrayBuffer());const count=Math.max(1,Math.ceil(data.duration*100)),peaks=new Float32Array(count);for(let channel=0;channel<data.numberOfChannels;channel++){const pcm=data.getChannelData(channel);for(let i=0;i<count;i++){const start=Math.floor(i*pcm.length/count),end=Math.min(pcm.length,Math.floor((i+1)*pcm.length/count));let peak=peaks[i];for(let j=start;j<end;j++)peak=Math.max(peak,Math.abs(pcm[j]));peaks[i]=peak}}return {peaks,duration:data.duration}})().catch(()=>null);
  const data=await a.wavePromise;if(!button.isConnected)return;if(!data){button.title+=' · Ses dalgası okunamadı';return}
  const w=Math.max(1,Math.min(4096,Math.round(button.clientWidth))),h=Math.max(1,button.clientHeight);wave.width=w;wave.height=h;const c=wave.getContext('2d');c.fillStyle='#eee';for(let x=0;x<w;x+=3){let peak=0;const t=x/w*duration,end=Math.min(duration,(x+3)/w*duration);for(let u=t;u<end;u+=.01){const local=key==='music'?u%data.duration:u;if(local>=data.duration)continue;peak=Math.max(peak,data.peaks[Math.min(data.peaks.length-1,Math.floor(local*100))]||0)}const half=peak*(h/2-1);c.fillRect(x,h/2-half,1.5,Math.max(1,2*half))}
 }catch{if(button.isConnected)button.title+=' · Ses dalgası okunamadı'}
}
function bindLayerDrag(b,key){
 b.style.touchAction='none';b.title='Katmanı sürükle veya ok tuşlarını kullan';let drag=null;
 b.addEventListener('pointerdown',e=>{if(b.disabled||e.button!==0||drag)return;drag={id:e.pointerId,x:e.clientX,start:layerStart(key),moved:false};b.setPointerCapture(e.pointerId)});
 b.addEventListener('pointermove',e=>{if(!drag||drag.id!==e.pointerId)return;const dx=e.clientX-drag.x;if(Math.abs(dx)>4)drag.moved=true;if(!drag.moved)return;const v=clamp(drag.start+dx/pixelsPerSecond,0,Math.max(0,total()-.25));b.style.left=(v*pixelsPerSecond)+'px';const remaining=total()-v;const duration=key==='voice'&&settings.voice?Math.min(remaining,assets.get(settings.voice).el.duration):remaining;b.style.width=Math.max(1,duration*pixelsPerSecond)+'px'});
 b.addEventListener('pointerup',e=>{if(!drag||drag.id!==e.pointerId)return;const d=drag;drag=null;if(d.moved){e.preventDefault();setLayerStart(key,d.start+(e.clientX-d.x)/pixelsPerSecond)}});
 b.addEventListener('pointercancel',()=>{drag=null;refresh()});b.addEventListener('lostpointercapture',()=>{if(drag){drag=null;refresh()}});
 b.addEventListener('keydown',e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();setLayerStart(key,layerStart(key)+(e.key==='ArrowRight'?.25:-.25))}});
}
function timelineClock(){const h=$('edPlayhead');if(h)h.style.left=(time*pixelsPerSecond)+'px'}
function timelineRefresh(){
 const ruler=$('edRuler');if(!ruler)return;
 const length=total(),width=Math.max($('edTimeline').clientWidth,Math.ceil(length*pixelsPerSecond)+2);
 $('edTimelineInner').style.width=width+'px';
 ruler.replaceChildren();
 const step=pixelsPerSecond>=70?1:pixelsPerSecond>=35?2:5;
 for(let t=0;t<=width/pixelsPerSecond;t+=step){const tick=document.createElement('span');tick.style.left=(t*pixelsPerSecond)+'px';tick.textContent=fmt(t);ruler.append(tick)}
 const lanes=[['edMusicLane',settings.music?'♫ '+assets.get(settings.music).name:'',layerDuration('music'),'sound','music'],['edVoiceLane',settings.voice?'Seslendirme':'',layerDuration('voice'),'sound','voice'],['edTextLane',settings.text||'',layerDuration('text'),'text','text']];
 for(const [id,label,duration,tab,key] of lanes){const lane=$(id);lane.replaceChildren();if(!label||!duration)continue;const b=document.createElement('button');b.type='button';b.textContent=label;b.style.width=Math.max(1,duration*pixelsPerSecond)+'px';b.disabled=busy||playing||loading;b.style.left=(layerStart(key)*pixelsPerSecond)+'px';b.onclick=()=>selectTab(tab);bindLayerDrag(b,key);lane.append(b);if(key!=='text')renderWaveform(b,key,duration,label)}
 $('edZoomIn').disabled=pixelsPerSecond>=100||busy||playing||loading;
 $('edZoomOut').disabled=pixelsPerSecond<=20||busy||playing||loading;
 timelineClock();
}
$('edRuler').addEventListener('click',e=>{if(busy||playing||loading)return;scrub((e.clientX-$('edRuler').getBoundingClientRect().left)/pixelsPerSecond)});
$('edZoomIn').onclick=()=>{if(busy||playing||loading)return;pixelsPerSecond=Math.min(100,pixelsPerSecond*1.4);refresh()};
$('edZoomOut').onclick=()=>{if(busy||playing||loading)return;pixelsPerSecond=Math.max(20,pixelsPerSecond/1.4);refresh()};
const frameFields=""",1
).replace(
 "clamp(dur(c)*25,64,170)+'px'",
 "(dur(c)*pixelsPerSecond)+'px'",1
).replace(
 "$('edBar').style.width=(total()?100*time/total():0)+'%'}",
 "$('edBar').style.width=(total()?100*time/total():0)+'%';timelineClock()}",1
).replace(
 "b.disabled=busy||playing||loading;clock()}",
 "b.disabled=busy||playing||loading;timelineRefresh();clock()}",1
)


# Studio phase 2: independent picture-in-picture video track.
_DK411_HTML = _DK411_HTML.replace('<div id="edMusicLane"', '<div id="edOverlayLane" class="edlane" aria-label="Video bindirme"></div><div id="edMusicLane"',1).replace('<button data-tab="sound">','<button data-tab="overlay">▣ Bindirme</button><button data-tab="sound">',1).replace('<section class="edpanel" data-panel="sound" hidden>', '<section class="edpanel" data-panel="overlay" hidden><div class="edrow"><button id="edOverlayAdd" type="button">＋ Video</button><button id="edOverlayRemove" type="button">Kaldır</button><input id="edOverlayFile" type="file" accept="video/mp4,video/webm,video/quicktime" hidden></div><label for="edOverlaySize">Boyut</label><input id="edOverlaySize" type="range" min=".2" max="1" step=".05"><label for="edOverlayX">Yatay konum</label><input id="edOverlayX" type="range" min="0" max="1" step=".05"><label for="edOverlayY">Dikey konum</label><input id="edOverlayY" type="range" min="0" max="1" step=".05"><label for="edOverlayAlpha">Şeffaflık</label><input id="edOverlayAlpha" type="range" min=".1" max="1" step=".05"><label for="edOverlayVolume">Ses seviyesi</label><input id="edOverlayVolume" type="range" min="0" max="1" step=".05"></section><section class="edpanel" data-panel="sound" hidden>',1).replace('Bu yazı tüm kliplerde görünür.','Metnin başlangıcını zaman çizelgesinde taşıyabilirsin.',1)
_DK411_JS = _DK411_JS.replace(
 "function layerDuration(key){",
 r"""function overlayAt(t){const a=assets.get(settings.overlay),local=t-layerStart('overlay');return a&&local>=0&&local<layerDuration('overlay')?{a,local}:null}
function drawOverlay(t){const p=overlayAt(t);if(!p)return;const el=p.a.el,w=cv.width,h=cv.height;if(!el.videoWidth||!el.videoHeight)return;const scale=Math.min(w/el.videoWidth,h/el.videoHeight)*(settings.overlaySize??.45),dw=el.videoWidth*scale,dh=el.videoHeight*scale;ctx.save();ctx.globalAlpha=settings.overlayAlpha??1;try{ctx.drawImage(el,(w-dw)*(settings.overlayX??1),(h-dh)*(settings.overlayY??1),dw,dh)}finally{ctx.restore()}}
async function syncOverlay(t,play){const a=assets.get(settings.overlay);if(!a)return;const p=overlayAt(t);if(!p){a.el.pause();return}if(!play||a.el.paused||Math.abs(a.el.currentTime-p.local)>.25)await seekMedia(a.el,p.local);if(play){a.gain.gain.value=settings.overlayVolume??0;if(a.el.paused)await a.el.play()}}
const overlayFields=[['edOverlaySize','overlaySize',.45],['edOverlayX','overlayX',1],['edOverlayY','overlayY',1],['edOverlayAlpha','overlayAlpha',1],['edOverlayVolume','overlayVolume',0]];
$('edOverlayAdd').onclick=()=>$('edOverlayFile').click();
$('edOverlayFile').onchange=async()=>{const f=$('edOverlayFile').files[0];$('edOverlayFile').value='';if(!f||busy||playing||loading||!clips.length)return;loading=true;refresh();try{const id=await asset(f,'video');remember();settings.overlay=id;settings.overlayAt=0;await syncOverlay(time,false);status('Bindirme eklendi.')}catch(e){status(e.message)}finally{loading=false;refresh();draw(time)}};
$('edOverlayRemove').onclick=()=>mutate(()=>{assets.get(settings.overlay)?.el.pause();settings.overlay=null});
for(const [id,key,def] of overlayFields)$(id).onchange=()=>{const v=Number($(id).value);mutate(()=>{settings[key]=v})};
function overlayControls(){const locked=busy||playing||loading;$('edOverlayAdd').disabled=locked||!clips.length;$('edOverlayRemove').disabled=locked||!settings.overlay;for(const [id,key,def] of overlayFields){$(id).disabled=locked||!settings.overlay;$(id).value=settings[key]??def}}
function layerDuration(key){""",1
).replace("key==='voice'&&settings.voice?Math.min(remaining,assets.get(settings.voice).el.duration):remaining","(key==='voice'||key==='overlay')&&settings[key]?Math.min(remaining,assets.get(settings[key]).el.duration):remaining").replace(
 "const lanes=[['edMusicLane'", "const lanes=[['edOverlayLane',settings.overlay?assets.get(settings.overlay).name:'',layerDuration('overlay'),'overlay','overlay'],['edMusicLane'",1
).replace("if(key!=='text')renderWaveform","if(key==='music'||key==='voice')renderWaveform",1).replace(
 "if(settings.text&&t>=layerStart('text'))", "drawOverlay(t);if(settings.text&&t>=layerStart('text'))",1
).replace("if(version===seekSerial){draw(time);clock()}","if(version===seekSerial){try{await syncOverlay(time,false)}catch(e){status(e.message)}if(version===seekSerial){draw(time);clock()}}",1).replace(
 "await startBackground(offset);const p=locate(offset);","await startBackground(offset);await syncOverlay(offset,true);const p=locate(offset);",1
).replace("timelineRefresh();clock()}","overlayControls();timelineRefresh();clock()}",1).replace(
 "const withAudio=!!(settings.music||settings.voice||", "const withAudio=!!(settings.music||settings.voice||(settings.overlay&&(settings.overlayVolume??0)>0)||",1
)


# Phase 2 integration: ensure updated frames after layer timing and editor resize.
_DK411_JS = _DK411_JS.replace("draw(time);clock()}}", "draw(time);clock()}}",1)
_DK411_JS = _DK411_JS.replace("if(!p){ctx.fillStyle='#aaa';", "if(!p){ctx.fillStyle='#aaa';",1)
_DK411_JS = _DK411_JS.replace("function overlayControls(){", "function overlayControls(){",1)
_DK411_HTML += r"""
<style>
#ed .edlane button canvas{max-width:none!important;max-height:none!important;width:100%!important;height:100%!important;background:transparent!important}
#ed .edlane button{min-width:0!important;max-width:none!important;box-sizing:border-box}
#ed #edTrack .edclip{flex:0 0 auto}
</style>
"""


# Studio mobile usability: softer neutral surfaces and clearer visual hierarchy.
_DK411_HTML += r"""
<style>
#ed{--edbg:#252628;--edcard:#353638;--edtext:#f0f0f0;--edmuted:#c2c3c5;--edline:#515256}
#ed .edpreview{background:#303134!important;border:1px solid #494a4d;border-radius:10px}
#ed .edhead{background:var(--edbg)!important}
#ed .edhead button,#ed .edhead .edbtn{min-height:36px;padding:6px 9px!important}
#ed .edtimeline{background:#303134;border:1px solid #515256}
#ed #edTrack{background:#393a3d}
#ed .edlane{background:#303134;border-top:1px solid #515256}
#ed .edlane:empty::before{color:#c2c3c5}
#ed .edpanel{background:#303134;border:1px solid #515256}
#ed .edtools button[aria-pressed=true]{background:#47484b!important;border-color:#747579!important}
#ed button:disabled{opacity:.55}
#ed .edbar{background:#505154}
#ed .edtimelinezoom button{min-height:30px!important}
@media(prefers-color-scheme:light){
#ed{--edbg:#f1f1f2;--edcard:#fff;--edtext:#252628;--edmuted:#56575b;--edline:#c4c5c7}
#ed .edpreview{background:#dedfe1!important;border-color:#c4c5c7}
#ed .edtimeline,#ed .edlane,#ed .edpanel{background:#e5e6e8;border-color:#c4c5c7}
#ed #edTrack{background:#d9dade}
#ed .edlane:empty::before{color:#56575b}
#ed .edtools button[aria-pressed=true]{background:#d7d8da!important;border-color:#9c9da0!important}
#ed .edbar{background:#c4c5c7}
}
</style>
"""


# Approved DKVideo mobile editor workspace: visual refinement only, shared engine retained.
_DK411_HTML = _DK411_HTML.replace('<strong>DKVideo Editör</strong>','<strong class="edbrand"><span class="edbrandmark" aria-hidden="true">▷</span><span>DKVideo Stüdyo<small>Video Düzenleyici</small></span></strong>',1).replace('<div class="edpreview" id="edViewport"><canvas id="edCanvas" width="360" height="640"></canvas></div>','<div class="edpreview" id="edViewport"><canvas id="edCanvas" width="360" height="640"></canvas><span id="edRatioBadge" class="edratioBadge">9:16</span><button type="button" id="edCenterPlay" aria-label="Oynat">▶</button></div>',1).replace('<div class="edrow edtransport"><button type="button" id="edExpand"','<div class="edrow edtransport"><button type="button" id="edExpand"',1).replace('<div class="edrow edtrackhead"><span>Zaman çizelgesi</span>','<div class="edrow edtrackhead"><span>Zaman çizelgesi</span><button type="button" id="edZoomOutHead" aria-label="Uzaklaştır">−</button><button type="button" id="edZoomInHead" aria-label="Yakınlaştır">＋</button>',1).replace('<div class="edrow"><small id="edAudioLabel">','<div class="edrow edaudiolabel"><small id="edAudioLabel">',1)
_DK411_HTML += r"""
<style>
#ed{--edbg:#27292d;--edcard:#34373c;--edtext:#f5f5f6;--edmuted:#c5c7cc;--edline:#565a61;--edpanel:#303237;--edtrack:#383b40;--edaccent:#ae9bdc;--edsound:#48405b;background:var(--edbg)!important;padding:8px 10px 18px!important}
#ed .edhead{gap:5px;min-height:50px;padding:5px 0 9px!important;border-bottom:1px solid var(--edline)}
#ed .edhead strong.edbrand{display:flex;align-items:center;gap:5px;line-height:1.15;font-size:13px;overflow:visible;white-space:normal}
#ed .edbrandmark{font-size:25px;line-height:1;flex:none}
#ed .edbrand small{display:block;font-weight:400;font-size:10px;white-space:nowrap;margin:3px 0 0}
#ed .edhead button,#ed .edhead .edbtn{min-width:30px!important;min-height:35px!important;padding:5px 7px!important;border-radius:9px!important;font-size:14px}
#ed #edExport{background:#f4f4f5!important;color:#222428!important;font-size:12px;white-space:nowrap}
#ed .edpreview{height:clamp(160px,31dvh,340px);background:radial-gradient(ellipse at center,#42454c,#303237)!important;border-color:var(--edline);margin-top:8px}
#ed #edCanvas{border-radius:9px!important;outline:1px solid #858890;outline-offset:-1px}
#ed .edratioBadge{position:absolute;left:9px;top:9px;padding:4px 7px;background:#25272bd9;border:1px solid #62656c;border-radius:6px;color:#fff;font-size:11px;pointer-events:none}
#ed #edCenterPlay{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);background:#25272bd9!important;color:#fff!important;border:1px solid #777b82!important;font-size:22px;min-height:42px;width:44px;z-index:1}
#ed #edCenterPlay:disabled{display:none}
#ed .edtransport{padding:5px 7px;background:var(--edpanel);border-radius:9px;margin:5px 0!important;gap:5px}
#ed .edtransport button{min-height:33px!important;padding:5px!important}
#ed .edtransport #edTime{font-size:10px}
#ed #edSeek{min-width:35px;min-height:27px!important}
#ed #edStatus{font-size:11px;min-height:0;margin:4px 0}
#ed .edtrackhead{gap:4px;margin:8px 0 4px!important;font-size:13px;font-weight:650}
#ed .edtrackhead button{min-height:30px!important;padding:3px 8px!important;border-radius:7px!important}
#ed .edtimeline{background:var(--edpanel);border-color:var(--edline);border-radius:9px}
#ed #edTrack{background:var(--edtrack);min-height:52px;height:52px}
#ed #edRuler{height:24px}
#ed .edlane{height:29px;background:var(--edpanel);border-color:var(--edline)}
#ed .edlane button{background:var(--edtrack)!important;border-radius:5px!important}
#ed #edMusicLane button,#ed #edVoiceLane button{background:var(--edsound)!important;border-color:var(--edaccent)!important}
#ed #edMusicLane canvas,#ed #edVoiceLane canvas{filter:drop-shadow(0 0 1px var(--edaccent))}
#ed #edTrack .edclip{background:var(--edcard)!important;border:1px solid var(--edline)!important;border-radius:6px!important;position:relative}
#ed #edTrack .edclip[aria-pressed=true]{outline:2px solid var(--edtext);outline-offset:-2px}
#ed #edTrack .edclip img{height:100%;position:absolute;inset:0;object-fit:cover!important;opacity:.9}
#ed #edTrack .edclip small{position:relative;background:#25272bc9!important;color:white!important;padding:2px 4px;border-radius:3px;align-self:end;z-index:1}
#ed .edtimelinezoom{display:none!important}
#ed .edaudiolabel{margin:3px 0!important}
#ed .edaudiolabel small{font-size:10px}
#ed .edtools{position:sticky;bottom:0;z-index:6;background:var(--edbg);border:1px solid var(--edline);border-radius:12px;padding:5px!important;gap:3px;display:flex;overflow-x:auto}
#ed .edtools button{flex:1 0 53px;min-width:53px!important;min-height:49px!important;padding:4px!important;border-radius:9px!important}
#ed .edtools button span{font-size:21px}
#ed .edtools button small{font-size:10px;margin:2px 0}
#ed .edtools button[aria-pressed=true]{background:var(--edcard)!important;border-color:var(--edline)!important}
#ed .edpanel{background:var(--edpanel);border-color:var(--edline);border-radius:10px;padding:8px}
#ed .edpanel .edrow button{min-height:34px!important}
#ed button:focus-visible,#ed a:focus-visible{outline:2px solid var(--edtext);outline-offset:2px}
@media(prefers-color-scheme:light){
#ed{--edbg:#edeef0;--edcard:#fff;--edtext:#23252a;--edmuted:#575b63;--edline:#b7bac1;--edpanel:#e2e4e8;--edtrack:#d5d8de;--edaccent:#8272aa;--edsound:#ded7ee}
#ed .edpreview{background:radial-gradient(ellipse at center,#e6e8ec,#cdd0d6)!important}
#ed #edExport{background:#303237!important;color:white!important}
}
@media(max-width:350px){#ed .edbrandmark{display:none}#ed .edhead strong.edbrand{font-size:12px}#ed .edhead{gap:3px}#ed .edhead button,#ed .edhead .edbtn{padding:4px!important}}
</style>
"""
_DK411_JS += r"""
(()=>{
 const play=document.getElementById('edPlay'),center=document.getElementById('edCenterPlay'),ratio=document.getElementById('edRatioBadge');
 if(!play||!center)return;
 center.addEventListener('click',()=>play.click());
 const sync=()=>{center.disabled=play.disabled;center.textContent=play.textContent.includes('Duraklat')?'Ⅱ':'▶';center.setAttribute('aria-label',center.textContent==='Ⅱ'?'Duraklat':'Oynat');if(ratio)ratio.textContent=document.querySelector('#edRatios [aria-pressed=true]')?.dataset.ratio||'9:16'};
 new MutationObserver(sync).observe(play,{attributes:true,childList:true,subtree:true});
 const ratios=document.getElementById('edRatios');if(ratios)new MutationObserver(sync).observe(ratios,{attributes:true,subtree:true});
 for(const [head,original] of [['edZoomOutHead','edZoomOut'],['edZoomInHead','edZoomIn']]){
  const h=document.getElementById(head),o=document.getElementById(original);if(!h||!o)continue;
  h.onclick=()=>o.click();const update=()=>{h.disabled=o.disabled};new MutationObserver(update).observe(o,{attributes:true,attributeFilter:['disabled']});update();
 }
 sync();
})();
"""


# Studio approved reference: compact workspace, two tool rows and contextual controls.
_DK411_HTML += r"""
<style>
#ed{--edbg:#202226;--edcard:#303238;--edpanel:#27292e;--edline:#50535a;padding:6px 8px 10px!important;min-height:0!important}
#ed .edhead{position:static;border:0;background:var(--edbg)!important;border-radius:10px;padding:4px 3px 8px!important}
#ed .edhead strong.edbrand{font-size:13px;line-height:1.15}
#ed #edExport:disabled{opacity:.7}
#ed .edpreviewgroup{border-radius:13px;background:var(--edpanel);padding:5px;margin:3px 0 8px}
#ed .edpreviewgroup .edpreview{margin:0!important;height:clamp(180px,35dvh,430px);border:0;background:var(--edpanel)!important}
#ed #edCanvas{border-radius:9px!important}
#ed .edpreviewgroup .edtransport{background:transparent;margin:0!important;padding:5px 3px 0}
#ed #edExpand{position:absolute;z-index:2;min-height:29px!important;width:29px;padding:3px!important;font-size:17px!important;background:#292c32df!important;color:white!important}
#ed #edCenterPlay{background:transparent!important;border:0!important;box-shadow:none!important;font-size:32px;color:white!important;text-shadow:0 2px 8px #0009}
#ed .edratioBadge{z-index:2;font-size:10px}
#ed .edworkspace{background:var(--edpanel);border-radius:12px;padding:7px 5px 5px}
#ed .edtrackhead{margin:0 0 4px!important;padding:0 2px}
#ed .edtrackhead>span{font-size:13px}
#ed .edtrackhead button{min-width:30px;min-height:29px!important;padding:2px 6px!important}
#ed .edtimelineshell{display:flex;align-items:flex-start;gap:6px}
#ed #edAdd{flex:0 0 49px;width:49px;min-height:58px!important;padding:4px!important;margin-top:25px!important;display:flex;align-items:center;justify-content:center;flex-direction:column;font-size:10px;line-height:1.2}
#ed #edAdd span{font-size:23px;line-height:1}
#ed .edtimeline{flex:1;min-width:0;background:transparent;border:0;border-radius:0}
#ed #edTrack{background:transparent;height:48px;min-height:48px!important}
#ed #edRuler{background:transparent;height:24px}
#ed #edRuler span{font-size:9px}
#ed .edlane{border:0;background:transparent;height:25px}
#ed .edlane:empty{display:none}
#ed .edlane button{top:1px;height:22px;min-height:22px!important}
#ed #edMusicLane button,#ed #edVoiceLane button{background:#423653!important;border-color:#766397!important}
#ed #edMusicLane canvas,#ed #edVoiceLane canvas{filter:brightness(.85) sepia(.5) hue-rotate(215deg) saturate(2)}
#ed #edPlayhead{background:#f1f1f2;border-radius:2px;z-index:3}
#ed #edPlayhead:before{content:'';position:absolute;top:1px;left:-2px;width:6px;height:6px;background:#f1f1f2;border-radius:50%}
#ed .edquick{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:4px;margin:8px 0}
#ed .edquick button,#ed .edtools button{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;min-width:0!important;min-height:43px!important;padding:4px 1px!important;font-size:10px;border-radius:8px!important;white-space:nowrap}
#ed .edquick svg,#ed .edtools svg,#ed .edhead svg{width:19px;height:19px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round;flex:none}
#ed .edquick button small,#ed .edtools button small{font-size:9px;line-height:1.1;margin:0!important;color:inherit!important}
#ed .edtools{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));overflow:visible;position:static;padding:4px!important;margin:0;background:var(--edbg);border-radius:12px;gap:3px}
#ed .edtools button[aria-pressed=true]{background:#51545c!important;color:#fff!important}
#ed .edtools button{min-height:48px!important}
#ed .edsettingswrap{max-height:35dvh;overflow:auto;overscroll-behavior:contain}
#ed:not(.ed-controls-open) .edsettingswrap{display:none}
#ed .edsettingswrap .edpanel{margin:3px 0;padding:8px}
#ed .edsettingswrap .edpanel label{font-size:11px}
#ed .edsettingswrap .edpanel input,#ed .edsettingswrap .edpanel select{min-height:32px!important;padding:5px!important}
#ed .edclosepanel{width:100%;min-height:30px!important;margin:4px 0!important}
#ed .edaudiolabel,#ed .edbar,#ed #edQuota,#ed .edfoot{display:none}
#ed #edStatus{font-size:10px;margin:2px 0;min-height:0}
#ed .edstatusidle{display:none!important}
#ed .edpreviewgroup:has(#edCenterPlay:disabled) #edCanvas{outline-color:#666}
#ed .edpreviewgroup:has(#edCenterPlay:disabled) .edpreview{cursor:pointer}
#ed .edclip .edfilm{display:flex;position:absolute;inset:0;overflow:hidden;pointer-events:none}
#ed .edclip .edfilm img{position:static!important;flex:1 0 33%;width:33%!important;height:100%!important;object-fit:cover!important}
#ed .edclip small{pointer-events:none}
#ed .edhead .edbtn{display:grid;place-items:center}
@media(prefers-color-scheme:light){#ed{--edbg:#eef0f2;--edcard:#fff;--edpanel:#e1e3e7;--edline:#b8bcc3}#ed .edtools button[aria-pressed=true]{background:#555962!important}}
@media(max-height:650px){#ed .edpreviewgroup .edpreview{height:clamp(150px,30dvh,300px)}#ed .edquick button{min-height:39px!important}#ed .edtools button{min-height:42px!important}}
</style>
"""
_DK411_JS += r"""
(()=>{
 const root=document.getElementById('ed');if(!root)return;
 const $=id=>document.getElementById(id);
 const paths={
 cut:'<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="m8 8 13 13M8 16 13 11m2-2 6-6"/>',
 split:'<rect x="3" y="5" width="7" height="14" rx="2"/><rect x="14" y="5" width="7" height="14" rx="2"/><path d="M12 2v20"/>',
 sound:'<path d="M9 18V5l12-2v13M9 8l12-2"/><ellipse cx="6" cy="18" rx="3" ry="2.5"/><ellipse cx="18" cy="16" rx="3" ry="2.5"/>',
 text:'<path d="M4 5h16M12 5v15m-4 0h8"/>',
 fx:'<path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3ZM20 2v4m-2-2h4"/>',
 filter:'<circle cx="9" cy="9" r="5"/><circle cx="15" cy="9" r="5"/><circle cx="12" cy="15" r="5"/>',
 settings:'<path d="M3 6h18M3 12h18M3 18h18"/><circle cx="8" cy="6" r="2" fill="var(--edcard)"/><circle cx="16" cy="12" r="2" fill="var(--edcard)"/><circle cx="10" cy="18" r="2" fill="var(--edcard)"/>',
 media:'<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8" cy="9" r="1.5"/><path d="m4 17 5-5 4 4 3-3 5 5"/>',
 overlay:'<path d="m12 3 10 5-10 5L2 8 12 3Zm-10 9 10 5 10-5M2 16l10 5 10-5"/>',
 format:'<path d="M9 3H3v6m12-6h6v6M3 15v6h6m12-6v6h-6"/>'
 };
 function face(b,icon,label){b.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true">'+paths[icon]+'</svg><small>'+label+'</small>';b.setAttribute('aria-label',label)}
 const preview=$('edViewport'),transport=root.querySelector('.edtransport'),expand=$('edExpand'),canvas=$('edCanvas');
 const pg=document.createElement('div');pg.className='edpreviewgroup';preview.before(pg);pg.append(preview,transport);preview.append(expand);
 function positionBadges(){const w=canvas.offsetWidth,h=canvas.offsetHeight,x=(preview.clientWidth-w)/2,y=(preview.clientHeight-h)/2;$('edRatioBadge').style.left=Math.max(7,x+7)+'px';$('edRatioBadge').style.top=Math.max(7,y+7)+'px';expand.style.right=Math.max(7,x+7)+'px';expand.style.top=Math.max(7,y+7)+'px'}
 if(window.ResizeObserver)new ResizeObserver(positionBadges).observe(canvas);window.addEventListener('resize',positionBadges);positionBadges();
 preview.addEventListener('click',e=>{if((e.target===preview||e.target===canvas)&&$('edPlay').disabled&&!$('edAdd').disabled)$('edAdd').click()});
 const head=root.querySelector('.edtrackhead'),timeline=$('edTimeline'),add=$('edAdd');
 const workspace=document.createElement('div');workspace.className='edworkspace';head.before(workspace);workspace.append(head);
 const shell=document.createElement('div');shell.className='edtimelineshell';workspace.append(shell);shell.append(add,timeline);
 add.innerHTML='<span>＋</span>Medya<br>ekle';add.setAttribute('aria-label','Medya ekle');
 const zoomFull=document.createElement('button');zoomFull.type='button';zoomFull.textContent='⛶';zoomFull.setAttribute('aria-label','Tüm zaman çizelgesini göster');head.append(zoomFull);zoomFull.onclick=()=>{for(let i=0;i<6;i++)$('edZoomOut').click()};
 const tools=$('edTools'),wrap=document.createElement('div');wrap.className='edsettingswrap';tools.before(wrap);
 const close=document.createElement('button');close.type='button';close.className='edclosepanel';close.textContent='Ayarları kapat  ×';close.onclick=()=>root.classList.remove('ed-controls-open');wrap.append(close);
 for(const p of root.querySelectorAll('[data-panel]'))wrap.append(p);
 const quick=document.createElement('div');quick.className='edquick';tools.before(quick);
 function open(tab){const b=root.querySelector('[data-tab="'+tab+'"]');if(b)b.click()}
 const quickItems=[['cut','Kes',()=>{open('clip');$('edStart').focus()}],['split','Böl',()=>$('edSplit').click()],['sound','Ses',()=>open('sound')],['text','Metin',()=>open('text')],['fx','Efekt',()=>{open('fx');$('edFade').focus()}],['filter','Filtre',()=>{open('fx');$('edFilter').focus()}],['settings','Ayarlar',()=>open('settings')]];
 for(const [icon,label,action] of quickItems){const b=document.createElement('button');b.type='button';face(b,icon,label);b.onclick=action;quick.append(b)}
 for(const b of tools.querySelectorAll('[data-tab]'))b.addEventListener('click',()=>root.classList.add('ed-controls-open'));
 const tabs=[['clip','cut','Düzenle'],['overlay','overlay','Bindirme'],['text','text','Metin'],['sound','sound','Ses'],['settings','format','Format']];
 const media=document.createElement('button');media.type='button';face(media,'media','Medya');media.onclick=()=>add.click();
 for(const [tab,icon,label] of tabs){const b=tools.querySelector('[data-tab="'+tab+'"]');face(b,icon,label);tools.append(b);if(tab==='clip')tools.append(media)}
 const fx=tools.querySelector('[data-tab=fx]'),ai=tools.querySelector('[data-tab=ai]');
 // Preserve effect and AI panels without adding extra permanent buttons.
 fx.hidden=true;ai.hidden=true;
 const aiShortcut=document.createElement('button');aiShortcut.type='button';aiShortcut.textContent='AI görsel';aiShortcut.onclick=()=>open('ai');// AI insertion is accessible directly from the lower toolbar.
 const status=$('edStatus');const idle=()=>status.classList.toggle('edstatusidle',status.textContent==='Fotoğraf veya video ekleyerek başla.');new MutationObserver(idle).observe(status,{childList:true,subtree:true});idle();
 const syncTools=()=>{quick.children[0].disabled=$('edStart').disabled;quick.children[1].disabled=$('edSplit').disabled;media.disabled=add.disabled};
 for(const id of ['edStart','edSplit','edAdd'])new MutationObserver(syncTools).observe($(id),{attributes:true,attributeFilter:['disabled']});syncTools();
 // Expand a contextual panel when an existing audio/text/overlay lane selects it.
 for(const id of ['edMusicLane','edVoiceLane','edOverlayLane','edTextLane'])$(id).addEventListener('click',e=>{if(e.target.closest('button'))root.classList.add('ed-controls-open')});
 const track=$('edTrack');new MutationObserver(()=>{if(!track.children.length)return;for(const b of track.querySelectorAll('.edclip')){const im=b.querySelector('img');if(im&&!b.querySelector('.edfilm')){const f=document.createElement('div');f.className='edfilm';for(let i=0;i<3;i++)f.append(im.cloneNode());im.replaceWith(f)}}}).observe(track,{childList:true});
})();
"""

_DK411_JS = _DK411_JS.replace("else img.textContent='▶ Video';",r"""else{img.textContent='▶ Video';const cacheKey=c.start.toFixed(2)+':'+c.end.toFixed(2);a.filmCache??=new Map();if(!a.filmCache.has(cacheKey)){a.filmCache.set(cacheKey,(async()=>{const v=document.createElement('video');v.muted=true;v.playsInline=true;v.preload='auto';v.src=a.url;try{if(v.readyState<2)await waitEvent(v,'loadeddata');const out=[],thumb=document.createElement('canvas');thumb.width=120;thumb.height=80;const tc=thumb.getContext('2d');for(let j=0;j<3;j++){const target=Math.min(v.duration-.04,c.start+dur(c)*(j+.5)/3);await seekMedia(v,Math.max(0,target));const scale=Math.max(120/v.videoWidth,80/v.videoHeight),dw=v.videoWidth*scale,dh=v.videoHeight*scale;tc.drawImage(v,(120-dw)/2,(80-dh)/2,dw,dh);out.push(thumb.toDataURL('image/jpeg',.7))}return out}catch{return []}finally{v.removeAttribute('src');v.load()}})())}a.filmCache.get(cacheKey).then(frames=>{if(!b.isConnected||!frames.length)return;const film=document.createElement('div');film.className='edfilm';for(const src of frames){const frame=document.createElement('img');frame.src=src;frame.alt='';film.append(frame)}img.replaceWith(film)})}""",1)



# Two distinct editor toolbars: editing actions above, media and composition below.
_DK411_HTML += r"""
<style>
#ed .edquick{display:grid!important;grid-template-columns:repeat(7,minmax(0,1fr));gap:4px;margin:8px 0}
#ed .edtools{display:grid!important;grid-template-columns:repeat(4,minmax(0,1fr));position:sticky;bottom:0;z-index:6;padding:4px!important;gap:4px}
#ed .edtools button[hidden],#ed .edquick button[hidden]{display:none!important}
#ed .edquick button,#ed .edtools button{min-width:0!important;flex:initial!important}
#ed .edtools button{min-height:48px!important}
</style>
"""
_DK411_JS += r"""
(()=>{
 const root=document.getElementById('ed'),tools=document.getElementById('edTools'),quick=root?.querySelector('.edquick');
 if(!tools||!quick)return;
 const q=[...quick.children],tab=t=>tools.querySelector('[data-tab="'+t+'"]');
 const media=[...tools.children].find(b=>b.getAttribute('aria-label')==='Medya');
 const sound=tab('sound'),text=tab('text'),overlay=tab('overlay'),ai=tab('ai'),clip=tab('clip'),settings=tab('settings'),fx=tab('fx');
 // Keep original tab controls accessible to both the editor engine and tests.
 q[2].replaceWith(sound);q[3].replaceWith(text);
 const kadraj=document.createElement('button');kadraj.type='button';kadraj.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3v15a1 1 0 0 0 1 1h14M3 6h15a1 1 0 0 1 1 1v14"/></svg><small>Kadraj</small>';kadraj.setAttribute('aria-label','Kadraj');kadraj.onclick=()=>{clip.click();document.getElementById('edFit').focus()};
 ai.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3ZM20 2v4m-2-2h4"/></svg><small>AI görsel ekle</small>';ai.setAttribute('aria-label','AI görsel ekle');
 for(const b of [media,overlay,kadraj,ai]){b.hidden=false;tools.append(b)}
 for(const b of [clip,settings,fx])b.hidden=true;
 // Keep the original quick controls connected: their callbacks resolve the original tab.
 // Sound and text are now represented only by their original tabs in the upper row.
})();
"""

# Differentiate standalone AI creation from project-local insertion.
_DK411_HTML = _DK411_HTML.replace('<section class="edpanel" data-panel="ai" hidden><label','<section class="edpanel" data-panel="ai" hidden><strong>Projeye AI görsel ekle</strong><p>Oluşturulan görsel açık projenin zaman çizelgesine eklenir.</p><label',1).replace('id="edImageGo">Görsel oluştur ve ekle','id="edImageGo">Oluştur ve projeye ekle',1)
_DK411_HTML += r"""
<style>
#ed #edTools [data-tab=ai] small{white-space:normal;max-width:100%;line-height:1.15}
#ed [data-panel=ai]>strong{display:block;font-size:14px;margin-bottom:6px}
#ed [data-panel=ai]>p{font-size:11px;margin:5px 0}
</style>
"""


# Approved purple visual identity; keep the existing dual toolbar layout and media engine.
_DK411_HTML += r"""
<style>
#ed{--edbg:#15141c;--edcard:#22212b;--edpanel:#1b1a22;--edline:#45414f;--edtext:#f7f5fc;--edmuted:#bcb8ca;--edaccent:#b396ff;--edsound:#47315f;background:radial-gradient(ellipse at 0 0,#302045 0,transparent 24%),var(--edbg)!important;color:var(--edtext)}
#ed .edhead{background:transparent!important}
#ed .edbrandmark{color:#b58cff;text-shadow:0 0 10px #a878ff66;font-weight:800}
#ed #edExport{background:linear-gradient(165deg,#ede4ff,#b797fb 70%,#a781f1)!important;color:#171022!important;border-color:#c6aaff!important}
#ed #edExport:disabled{opacity:.8}
#ed .edpreviewgroup,#ed .edpreviewgroup .edpreview{background:transparent!important}
#ed #edCanvas{outline:1px solid #b69af7!important;outline-offset:-1px;box-shadow:0 0 12px #9970e51f}
#ed .edpreviewgroup:has(#edCenterPlay:disabled) #edCanvas{outline-color:#b69af7!important}
#ed .edpreview{position:relative}
#ed .edemptybrand{position:absolute;display:none;overflow:hidden;isolation:isolate;border-radius:9px;background:#08070c;color:white;align-items:center;justify-content:center;flex-direction:column;gap:3px;cursor:pointer}
#ed .edemptybrand:before{content:'';position:absolute;z-index:-1;width:150%;height:45%;left:-18%;bottom:-19%;border-radius:50%;transform:rotate(-30deg);background:linear-gradient(170deg,transparent 15%,#3a216a 49%,#8c56dd 51%,#1a102d 58%,#08070c 70%);box-shadow:0 -8px 24px #6035ab55}
#ed .edemptybrand svg{width:42px;height:42px;fill:none;stroke:#b48aff;stroke-width:4;stroke-linejoin:round}
#ed .edemptybrand strong{font-size:19px;line-height:1.1}
#ed .edemptybrand small{font-size:13px;color:#c8c2d2;font-weight:600}
#ed .edemptybrand[aria-hidden=false]{display:flex}
#ed .edratioBadge,#ed #edExpand{background:#24222cda!important;border-color:#524b61!important}
#ed #edSeek{accent-color:#bc9bff!important}
#ed .edworkspace{background:linear-gradient(155deg,#201f28,#191820)!important;border:1px solid #35313f}
#ed .edquick,#ed .edtools{background:linear-gradient(150deg,#22212b,#191820)!important;border:1px solid #46414f;border-radius:12px;padding:4px!important}
#ed .edquick button,#ed .edtools button{background:transparent!important;border-color:transparent!important;color:#f4f2f9!important}
#ed .edquick button:disabled,#ed .edtools button:disabled{opacity:.42}
#ed .edquick button[aria-pressed=true],#ed .edtools button[aria-pressed=true],#ed .edquick button.edactive,#ed .edtools button.edactive{background:linear-gradient(145deg,#503878,#241936 65%,#52377f)!important;border:1px solid #b28aff!important;box-shadow:inset 0 0 8px #ad7aff44,0 0 8px #9761ee33}
#ed .edtools{box-shadow:0 5px 12px -7px #b487ffb3}
#ed .edpanel{background:#22202b!important;border-color:#524860!important}
#ed button:focus-visible,#ed a:focus-visible{outline-color:#c6acff}
@media(prefers-color-scheme:light){
#ed{--edbg:#f2eef8;--edcard:#fff;--edpanel:#e9e3f1;--edline:#cec3dc;--edtext:#252030;--edmuted:#62576e;background:radial-gradient(ellipse at 0 0,#e1d4fa,transparent 30%),var(--edbg)!important}
#ed .edworkspace,#ed .edquick,#ed .edtools{background:#ebe5f4!important;border-color:#cec3dc}
#ed .edquick button,#ed .edtools button{color:#30263e!important}
#ed .edquick button.edactive,#ed .edtools button.edactive,#ed .edquick button[aria-pressed=true],#ed .edtools button[aria-pressed=true]{color:white!important}
#ed .edpanel{background:#f7f3fb!important;border-color:#cec3dc!important}
}
</style>
"""
_DK411_JS += r"""
(()=>{
 const root=document.getElementById('ed'),canvas=document.getElementById('edCanvas'),preview=document.getElementById('edViewport'),track=document.getElementById('edTrack'),add=document.getElementById('edAdd');
 if(!root||!canvas||!preview||!track||!add)return;
 const mark=root.querySelector('.edbrandmark');if(mark){mark.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true" style="width:25px;height:25px;stroke:#b58cff;stroke-width:3;fill:none;stroke-linejoin:round"><path d="M5 4Q5 2 7 3L21 11Q23 12 21 13L7 21Q5 22 5 20Z"/><path d="m10 9 5 3-5 3Z"/></svg>'}
 const brand=document.createElement('div');brand.className='edemptybrand';brand.setAttribute('aria-hidden','true');brand.innerHTML='<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M6 5Q6 2 9 4L28 14Q31 16 28 18L9 28Q6 30 6 27Z"/><path d="m13 11 8 5-8 5Z"/></svg><strong>DKVideo</strong><small>Stüdyo</small>';preview.insertBefore(brand,canvas.nextSibling);
 brand.onclick=()=>{if(!add.disabled)add.click()};
 function sync(){const empty=!track.querySelector('.edclip');brand.setAttribute('aria-hidden',String(!empty));brand.style.width=canvas.offsetWidth+'px';brand.style.height=canvas.offsetHeight+'px';const cr=canvas.getBoundingClientRect(),pr=preview.getBoundingClientRect();brand.style.left=(cr.left-pr.left-preview.clientLeft)+'px';brand.style.top=(cr.top-pr.top-preview.clientTop)+'px'}
 // UI-only overlay: never paint branding onto the exported video canvas.
 new MutationObserver(sync).observe(track,{childList:true});if(window.ResizeObserver)new ResizeObserver(sync).observe(canvas);window.addEventListener('resize',sync);sync();
 const bars=[...root.querySelectorAll('.edquick button,#edTools button')];
 for(const b of bars)b.addEventListener('click',()=>{if(b.hidden)return;for(const other of bars)other.classList.remove('edactive');b.classList.add('edactive')});
 root.querySelector('.edclosepanel')?.addEventListener('click',()=>{for(const b of bars)b.classList.remove('edactive')});
})();
"""


# Exact reference navigation: six media controls and six editing categories.
_DK411_HTML += r"""
<style>
#ed{--edbg:#141319;--edcard:#222127;--edpanel:#1b1a20;--edline:#39363f}
#ed .edpreviewgroup .edpreview{height:clamp(180px,38dvh,440px)}
#ed .edquick,#ed .edtools{display:grid!important;grid-template-columns:repeat(6,minmax(0,1fr));gap:3px;padding:6px!important}
#ed .edquick button,#ed .edtools button{min-height:49px!important;font-size:10px}
#ed .edtools{position:relative;bottom:auto;margin-top:12px;padding:8px 5px!important;box-shadow:0 8px 15px -10px #b48aff}
#ed .edtools:after{content:'';position:absolute;bottom:-1px;left:18%;right:18%;height:2px;background:linear-gradient(90deg,transparent,#9b69ec,#e1caff,#9b69ec,transparent);box-shadow:0 0 12px #a775ff;pointer-events:none}
#ed .edtools button.edactive:after,#ed .edtools button.eddefault:after{content:'';width:23px;height:2px;border-radius:4px;background:#eee5ff;box-shadow:0 0 7px #bd8dff;margin-top:3px}
#ed .edtools button.eddefault{background:linear-gradient(145deg,#503878,#241936 65%,#52377f)!important;border:1px solid #b28aff!important;color:#fff!important}
#ed .edtools button small{white-space:nowrap;font-size:9px}
#ed .edtools button:disabled{opacity:.45}
#ed .edemptybrand strong{font-size:clamp(17px,4.6vw,25px)}
#ed .edemptybrand svg{width:clamp(34px,10vw,54px);height:auto}
#ed .edemptybrand:before{height:40%;bottom:-12%;transform:rotate(-33deg)}
@media(max-height:650px){#ed .edpreviewgroup .edpreview{height:clamp(150px,32dvh,300px)}}
</style>
"""
_DK411_JS += r"""
(()=>{
 const root=document.getElementById('ed'),tools=document.getElementById('edTools'),quick=root?.querySelector('.edquick');if(!tools||!quick)return;
 const q=[...quick.children],tab=t=>root.querySelector('[data-tab="'+t+'"]'),media=[...tools.children].find(b=>b.getAttribute('aria-label')==='Medya'),kadraj=[...tools.children].find(b=>b.getAttribute('aria-label')==='Kadraj');
 const clip=tab('clip'),fx=tab('fx'),ai=tab('ai'),format=tab('settings'),overlay=tab('overlay'),sound=tab('sound'),text=tab('text');
 const face=(b,path,label)=>{b.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true">'+path+'</svg><small>'+label+'</small>';b.setAttribute('aria-label',label)};
 const make=(path,label,action)=>{const b=document.createElement('button');b.type='button';face(b,path,label);b.onclick=action;return b};
 const open=(b,id)=>{b.click();if(id)document.getElementById(id)?.focus()};
 const animation=make('<path d="M5 4l15 8-15 8z"/>','Animasyon',()=>open(fx,'edMotion'));
 const caption=make('<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M6 11h12M6 15h5m2 0h5"/>','Altyazı',()=>{const status=document.getElementById('edStatus');status.textContent='Otomatik altyazı henüz aktif değil. Metin aracından manuel yazı ekleyebilirsin.';open(text,'edText')});
 face(clip,'<path d="M3 6h18M3 12h18M3 18h18"/><circle cx="8" cy="6" r="2" fill="var(--edcard)"/><circle cx="16" cy="12" r="2" fill="var(--edcard)"/><circle cx="10" cy="18" r="2" fill="var(--edcard)"/>','Düzenle');
 face(fx,'<path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3ZM20 2v4m-2-2h4"/>','Efekt');
 face(ai,'<rect x="5" y="5" width="14" height="14" rx="2"/><path d="M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3"/><path d="m8 15 2.5-6 2.5 6m-4-2h3m3-4v6"/>','AI Araç');
 for(const b of [media,q[0],q[1],overlay,text,sound]){b.hidden=false;quick.append(b)}
 for(const b of [q[4],q[5],q[6],kadraj])if(b)b.hidden=true;
 for(const b of [clip,animation,fx,ai,caption,format]){b.hidden=false;tools.append(b)}
 clip.classList.add('eddefault');
 const all=[...root.querySelectorAll('.edquick button,#edTools button')];
 for(const b of all)b.addEventListener('click',()=>{if(b.hidden)return;for(const other of all){other.classList.remove('edactive','eddefault')}b.classList.add('edactive')});
 root.querySelector('.edclosepanel')?.addEventListener('click',()=>{for(const b of all)b.classList.remove('edactive');clip.classList.add('eddefault')});
 // Existing filter and framing remain available in their contextual panels.
})();
"""


# Reference metallic finish: layered highlights and reflective edges across the studio.
_DK411_HTML += r"""
<style>
#ed{background:radial-gradient(ellipse at 5% -6%,#55317b80,transparent 23%),linear-gradient(145deg,#1b1823 0%,#121116 40%,#111015 100%)!important}
#ed .edbrandmark svg{filter:drop-shadow(0 1px 1px #a679fa80) drop-shadow(0 0 4px #9262df60)}
#ed .edhead button,#ed .edhead a.edbtn,#ed #edPlay,#ed #edAdd,#ed .edtrackhead button,#ed #edExpand,#ed .edratioBadge{background:linear-gradient(155deg,#34333b 0%,#24232a 26%,#19181e 55%,#24232a 100%)!important;border:1px solid #55525c!important;box-shadow:inset 0 1px 1px #ffffff22,inset 0 -1px 1px #ffffff12,0 3px 6px #0006;border-radius:9px!important}
#ed #edExport{background:linear-gradient(177deg,#faf2ff 0%,#ddc8ff 24%,#ba95f3 67%,#9e70e4 100%)!important;border:1px solid #d6b8ff!important;box-shadow:inset 0 1px 3px #fff9,inset 0 -2px 4px #8055c944,0 3px 10px #8b5ad42e;color:#171022!important}
#ed .edworkspace,#ed .edquick,#ed .edtools,#ed .edpanel{background:linear-gradient(145deg,#2c2a32 0%,#1e1d24 15%,#17161c 62%,#222027 100%)!important;border:1px solid #45424c!important;box-shadow:inset 0 1px 1px #ffffff13,0 5px 12px #0005}
#ed .edquick button,#ed .edtools button{color:#f5f2fa!important;text-shadow:0 1px 2px #0009;box-shadow:none}
#ed .edquick button svg,#ed .edtools button svg{filter:drop-shadow(0 1px 1px #0009)}
#ed .edtools button:not([hidden])+button:not([hidden]){border-left-color:#ffffff08!important}
#ed .edtools button.eddefault,#ed .edtools button.edactive,#ed .edquick button.edactive,#ed .edquick button[aria-pressed=true],#ed .edtools button[aria-pressed=true]{
background:radial-gradient(ellipse at 50% 110%,#c194ff 0%,#7a42d4 18%,transparent 46%),linear-gradient(150deg,#6945a0 0%,#3d255c 24%,#21172f 62%,#57388a 100%)!important;border:1px solid #b17aff!important;box-shadow:inset 0 1px 2px #dcc0ff88,inset 0 -3px 9px #b37aff88,inset 3px 0 7px #b37aff30,0 0 9px #9656eb35!important;color:#fff!important}
#ed .edtools button.edactive:after,#ed .edtools button.eddefault:after{height:2px;background:#faf2ff;box-shadow:0 0 4px 1px #e7c5ff,0 0 12px 3px #aa62ff}
#ed .edtools:after{left:5%;right:5%;height:2px;background:linear-gradient(90deg,#6c5285,transparent 15%,#8d62c7 36%,#ecd4ff 50%,#9667d6 64%,transparent 85%,#6c5285);box-shadow:0 2px 8px #ac72ff88}
#ed #edCanvas{outline:0!important;box-shadow:0 0 0 1px #bc97f6,0 0 0 2px #71549b55,0 0 12px #bc97f622!important}
#ed .edemptybrand:before{width:160%;height:46%;left:-21%;bottom:-20%;transform:rotate(-32deg);background:linear-gradient(170deg,transparent 12%,#160d2b 29%,#382060 44%,#7945c4 49%,#d2a8ff 50%,#4c267e 52%,#120a20 65%,#08070c 78%);box-shadow:0 -5px 22px #6035ab44}
#ed #edSeek::-webkit-slider-thumb{border:2px solid #ba97fb;box-shadow:0 0 5px #ab79f577}
#ed #edSeek::-moz-range-thumb{border:2px solid #ba97fb;box-shadow:0 0 5px #ab79f577}
@media(prefers-color-scheme:light){
#ed{background:radial-gradient(ellipse at top left,#ded0f5,transparent 30%),linear-gradient(140deg,#f7f4fa,#e9e5ef)!important}
#ed .edworkspace,#ed .edquick,#ed .edtools,#ed .edpanel{background:linear-gradient(150deg,#fff,#ece7f2 50%,#e2dce9)!important;border-color:#c9bed6!important}
#ed .edquick button,#ed .edtools button{color:#34283e!important;text-shadow:none}
#ed .edquick button.edactive,#ed .edtools button.edactive,#ed .edtools button.eddefault,#ed .edquick button[aria-pressed=true],#ed .edtools button[aria-pressed=true]{color:#fff!important}
}
</style>
"""


# Physical Android viewport correction: decorative layer must share canvas bounds.
_DK411_HTML += r"""
<style>
#ed .edpreview .edemptybrand{margin:0!important;transform:none!important;max-width:100%;max-height:100%;box-sizing:border-box;z-index:1}
#ed .edpreview{overflow:hidden!important;position:relative!important}
#ed .edratioBadge,#ed #edExpand{z-index:3!important}
#ed #edCenterPlay{z-index:4!important}
@media(max-width:600px){
#ed .edpreviewgroup .edpreview{height:clamp(145px,33dvh,330px)!important}
#ed .edhead{min-height:42px;padding-bottom:5px!important}
#ed .edpreviewgroup{margin-bottom:5px!important;padding:3px!important}
#ed .edworkspace{padding:5px!important}
#ed .edquick{margin:5px 0!important;padding:3px!important}
#ed .edtools{margin-top:6px!important;padding:4px!important}
#ed .edquick button,#ed .edtools button{min-height:42px!important}
}
@media(max-width:600px) and (max-height:690px){
#ed .edpreviewgroup .edpreview{height:clamp(130px,29dvh,250px)!important}
}
</style>
"""


# Android import reliability: wait for decoded frames, preserve first clip preview,
# handle each selected file independently and keep the existing 30-second quota.
_DK411_JS = _DK411_JS.replace("function waitEvent(el,ev,ms=8000)", "function waitEvent(el,ev,ms=15000)",1).replace(
"el.preload='auto';el.playsInline=true;const ready=waitEvent(el,'loadeddata');el.src=url;$('edMedia').append(el);await ready;",
"el.preload='auto';el.playsInline=true;el.setAttribute('playsinline','');el.setAttribute('webkit-playsinline','');$('edMedia').append(el);const ready=waitEvent(el,'loadedmetadata');el.src=url;el.load();await ready;if(el.readyState<2)await waitEvent(el,'loadeddata');",1
).replace(
"async function seekMedia(el,t){if(Math.abs(el.currentTime-t)<.045)return;const p=waitEvent(el,'seeked');el.currentTime=t;await p}",
"async function seekMedia(el,t){if(el.readyState<1)await waitEvent(el,'loadedmetadata');const target=Math.max(0,Math.min(t,Math.max(0,el.duration-.04)));if(Math.abs(el.currentTime-target)>=.045||el.seeking){const p=waitEvent(el,'seeked');el.currentTime=target;await p}if(el.readyState<2)await waitEvent(el,'loadeddata')}",1
).replace(
"$('edFiles').onchange=async()=>{const files=[...$('edFiles').files];$('edFiles').value='';if(!files.length)return;loading=true;refresh();try{for(const f of files){if(clips.length>=10||total()>=29.75)throw Error('Proje sınırına ulaşıldı.');const kind=f.type.startsWith('image/')?'image':f.type.startsWith('video/')?'video':null;if(!kind)throw Error('Desteklenmeyen dosya türü.');addClip(await asset(f,kind))}status('Medya eklendi.');await scrub(time)}catch(e){status(e.message)}finally{loading=false;refresh()}};",
r"""$('edFiles').onchange=async()=>{const files=Array.from($('edFiles').files||[]);$('edFiles').value='';if(!files.length||loading||busy||playing)return;const first=clips.length;let count=0;const failures=[];loading=true;refresh();try{for(const f of files){if(clips.length>=10||total()>=29.75){failures.push(f.name+': 30 saniyelik proje sınırı doldu.');continue}const kind=f.type.startsWith('image/')||(!f.type&&/\.(jpg|jpeg|png|webp)$/i.test(f.name))?'image':f.type.startsWith('video/')||(!f.type&&/\.(mp4|webm|mov|m4v|3gp)$/i.test(f.name))?'video':null;if(!kind){failures.push(f.name+': desteklenmeyen dosya türü.');continue}try{const id=await asset(f,kind);addClip(id);count++}catch(e){failures.push(f.name+': '+e.message)}}if(count){selected=first;time=startOf(first);await scrub(time);$('edTimeline').scrollLeft=Math.max(0,time*pixelsPerSecond-10)}}finally{loading=false;refresh();root.classList.remove('ed-controls-open');status((count?count+' medya eklendi. ':'')+(failures.length?failures.join(' · '):''));if(count)requestAnimationFrame(()=>{draw(time);clock()})}};""",1
)
# Capture a reliable first frame from the already decoded source; optional filmstrip
# decoding remains separate and is not allowed to prevent import or preview.
_DK411_JS = _DK411_JS.replace("const id=String(++serial);assets.set(id,{id,kind,el,url,name:file.name||'AI medya',file});return id",
r"""const id=String(++serial);let poster='';if(kind==='video'){try{const c=document.createElement('canvas');c.width=160;c.height=90;const x=c.getContext('2d');const scale=Math.max(160/el.videoWidth,90/el.videoHeight),w=el.videoWidth*scale,h=el.videoHeight*scale;x.drawImage(el,(160-w)/2,(90-h)/2,w,h);poster=c.toDataURL('image/jpeg',.75)}catch{}}assets.set(id,{id,kind,el,url,name:file.name||'AI medya',file,poster});return id""",1)
_DK411_JS = _DK411_JS.replace("img.textContent='▶ Video';const cacheKey=", "if(a.poster){img.style.backgroundImage='url('+a.poster+')';img.classList.add('edposter')}else img.textContent='▶ Video';const cacheKey=",1).replace("v.src=a.url;try{if(v.readyState<2)await waitEvent(v,'loadeddata');","try{const ready=waitEvent(v,'loadeddata');v.src=a.url;v.load();await ready;",1)
# Do not start several hardware video decoders just to render thumbnails on a phone.
_DK411_JS = _DK411_JS.replace("if(!a.filmCache.has(cacheKey)){a.filmCache.set(cacheKey,(async()=>{","if(!a.filmCache.has(cacheKey)){a.filmCache.set(cacheKey,(async()=>{if(a.poster&&/Android/i.test(navigator.userAgent))return [a.poster,a.poster,a.poster];",1)
_DK411_HTML += r"""
<style>
#ed .edclip .edposter{position:absolute;inset:0;background-position:center;background-size:cover;background-repeat:no-repeat}
#ed .edclip .edfilm img{min-width:0}
</style>
"""


# Mobile decoder lifecycle: only keep the active video source loaded.
_DK411_JS = _DK411_JS.replace(
"function waitEvent(el,ev,ms=15000)",
"function waitEvent(el,ev,ms=15000)",1
).replace(
"async function asset(file,kind){",
r"""let decodedVideo=null;
function releaseVideo(a){if(!a||a.kind!=='video')return;a.el.pause();a.el.removeAttribute('src');a.el.load();if(decodedVideo===a)decodedVideo=null}
async function ensureVideo(a){if(a.kind!=='video')return;if(decodedVideo===a&&a.el.readyState>=2&&!a.el.error)return;if(decodedVideo&&decodedVideo!==a&&decodedVideo.id!==settings.overlay)releaseVideo(decodedVideo);if(!a.el.getAttribute('src')||a.el.error){const ready=waitEvent(a.el,'loadedmetadata');a.el.src=a.url;a.el.load();await ready}if(a.el.readyState<2)await waitEvent(a.el,'loadeddata');decodedVideo=a}
async function sampleFrame(el){if(el.readyState<2)await waitEvent(el,'loadeddata');const t=Math.min(.35,Math.max(0,el.duration/2));if(t>0.045)await seekMedia(el,t);await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));const c=document.createElement('canvas');c.width=160;c.height=90;const x=c.getContext('2d');const scale=Math.max(160/el.videoWidth,90/el.videoHeight),w=el.videoWidth*scale,h=el.videoHeight*scale;x.drawImage(el,(160-w)/2,(90-h)/2,w,h);return c.toDataURL('image/jpeg',.8)}
async function asset(file,kind){if(kind==='video'&&decodedVideo&&decodedVideo.id!==settings.overlay)releaseVideo(decodedVideo);""",1
).replace(
"const id=String(++serial);let poster='';if(kind==='video'){try{const c=document.createElement('canvas');c.width=160;c.height=90;const x=c.getContext('2d');const scale=Math.max(160/el.videoWidth,90/el.videoHeight),w=el.videoWidth*scale,h=el.videoHeight*scale;x.drawImage(el,(160-w)/2,(90-h)/2,w,h);poster=c.toDataURL('image/jpeg',.75)}catch{}}assets.set(id,{id,kind,el,url,name:file.name||'AI medya',file,poster});return id",
r"""const id=String(++serial),duration=kind==='image'?3:el.duration;let poster='';if(kind==='video'){try{poster=await sampleFrame(el)}catch{}}
const a={id,kind,el,url,name:file.name||'AI medya',file,poster,duration};assets.set(id,a);if(kind==='video')decodedVideo=a;return id""",1
).replace(
"a.kind==='image'?3:a.el.duration","a.kind==='image'?3:a.duration",1
).replace(
"max=a.kind==='image'?30:a.el.duration","max=a.kind==='image'?30:a.duration",1
).replace(
"try{await seekMedia(a.el,p.c.start+p.local)}catch(e){status(e.message)}",
"try{await ensureVideo(a);await seekMedia(a.el,p.c.start+p.local)}catch(e){status(e.message)}",1
).replace(
"if(a.kind==='video'){await seekMedia(a.el,p.c.start+p.local);a.gain.gain.value",
"if(a.kind==='video'){await ensureVideo(a);await seekMedia(a.el,p.c.start+p.local);a.gain.gain.value",1
).replace(
"if(a.poster&&/Android/i.test(navigator.userAgent))return [a.poster,a.poster,a.poster];",
"if(/Android/i.test(navigator.userAgent))return a.poster?[a.poster,a.poster,a.poster]:[];",1
)
# Video source is visible to the compositor but stays behind the editor, not display:none.
_DK411_HTML += r"""
<style>
#ed .edmedia{position:fixed!important;left:0;top:0;width:160px!important;height:90px!important;opacity:.001!important;overflow:hidden!important;pointer-events:none!important;z-index:-1!important}
#ed .edmedia video{display:block!important;width:160px!important;height:90px!important;max-width:none!important;max-height:none!important}
</style>
"""


# Preserve source aspect ratio in timeline thumbnails and tile at native display scale.
_DK411_JS = _DK411_JS.replace(
"c.width=160;c.height=90;const x=c.getContext('2d');const scale=Math.max(160/el.videoWidth,90/el.videoHeight),w=el.videoWidth*scale,h=el.videoHeight*scale;x.drawImage(el,(160-w)/2,(90-h)/2,w,h);return c.toDataURL('image/jpeg',.8)",
"const scale=Math.min(1,320/Math.max(el.videoWidth,el.videoHeight));c.width=Math.max(1,Math.round(el.videoWidth*scale));c.height=Math.max(1,Math.round(el.videoHeight*scale));const x=c.getContext('2d');x.drawImage(el,0,0,c.width,c.height);return c.toDataURL('image/jpeg',.92)",1
).replace(
"img.style.backgroundImage='url('+a.poster+')';img.classList.add('edposter')",
"img.style.backgroundImage='url('+a.poster+')';img.classList.add('edposter')",1
).replace(
"for(const src of frames){const frame=document.createElement('img');frame.src=src;frame.alt='';film.append(frame)}img.replaceWith(film)",
"const count=Math.max(1,Math.ceil(parseFloat(b.style.width)/48));for(let j=0;j<count;j++){const frame=document.createElement('img');frame.src=frames[Math.min(frames.length-1,Math.floor(j*frames.length/count))];frame.alt='';film.append(frame)}img.replaceWith(film)",1
)
_DK411_HTML += r"""
<style>
#ed .edclip .edfilm{display:flex!important;align-items:stretch;gap:1px;background:#141319!important}
#ed .edclip .edfilm img{flex:0 0 48px!important;width:48px!important;height:100%!important;min-width:0!important;max-width:48px!important;object-fit:contain!important;opacity:1!important;background:#141319!important}
#ed .edclip .edposter{background-size:auto 100%!important;background-repeat:repeat-x!important;background-position:left center!important}
</style>
"""


# Real timeline samples from the existing decoder, before releasing the imported asset.
_DK411_JS = _DK411_JS.replace(
"async function sampleFrame(el){if(el.readyState<2)await waitEvent(el,'loadeddata');const t=Math.min(.35,Math.max(0,el.duration/2));",
"async function sampleFrame(el,at=.35){if(el.readyState<2)await waitEvent(el,'loadeddata');const t=Math.min(at,Math.max(0,el.duration-.08));",1
).replace(
"if(t>0.045)await seekMedia(el,t);await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));",
"await seekMedia(el,t);await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));",1
).replace(
"const id=String(++serial),duration=kind==='image'?3:el.duration;let poster='';if(kind==='video'){try{poster=await sampleFrame(el)}catch{}}\nconst a={id,kind,el,url,name:file.name||'AI medya',file,poster,duration};",
r"""const id=String(++serial),duration=kind==='image'?3:el.duration;let poster='',samples=[];
if(kind==='video'){try{poster=await sampleFrame(el);if(poster)samples.push({t:Math.min(.35,Math.max(0,duration-.08)),src:poster})}catch{}
const limit=Math.min(duration,30),count=Math.min(12,Math.max(2,Math.ceil(limit/2.5)));
for(let j=0;j<count;j++){const t=Math.min(Math.max(0,duration-.08),limit*(j+.5)/count);if(samples.some(f=>Math.abs(f.t-t)<.08))continue;try{const src=await sampleFrame(el,t);if(src)samples.push({t,src})}catch{break}}
samples.sort((a,b)=>a.t-b.t);if(!poster&&samples.length)poster=samples[0].src;try{await seekMedia(el,0)}catch{}}
const a={id,kind,el,url,name:file.name||'AI medya',file,poster,duration,samples};""",1
).replace(
"if(/Android/i.test(navigator.userAgent))return a.poster?[a.poster,a.poster,a.poster]:[];",
"if(a.samples?.length){const count=Math.min(60,Math.max(1,Math.ceil(dur(c)/.6)));return Array.from({length:count},(_,j)=>{const t=c.start+dur(c)*(j+.5)/count;return a.samples.reduce((best,f)=>Math.abs(f.t-t)<Math.abs(best.t-t)?f:best).src})}if(/Android/i.test(navigator.userAgent))return a.poster?[a.poster]:[];",1
)
_DK411_HTML += r"""
<style>
#ed .edclip .edfilm{gap:0!important}
#ed .edclip .edfilm img{object-fit:contain!important;object-position:center!important;border-right:1px solid #ffffff14;box-sizing:border-box}
</style>
"""

# Timeline controls: share the actual project clock and scale; keep imported media intact.
_DK411_JS = _DK411_JS.replace(
 "function timelineClock(){const h=$('edPlayhead');if(h)h.style.left=(time*pixelsPerSecond)+'px'}",
 r"""function timelineClock(){const h=$('edPlayhead'),view=$('edTimeline');if(!h||!view)return;const x=time*pixelsPerSecond;h.style.setProperty('left',x+'px','important');if(playing&&(x<view.scrollLeft||x>view.scrollLeft+view.clientWidth-16))view.scrollLeft=Math.max(0,x-view.clientWidth*.35)}
function timelineMinScale(){return Math.min(20,Math.max(1,($('edTimeline').clientWidth-2)/Math.max(1,total())))}
function timelineZoom(next){if(busy||loading||!clips.length)return;const view=$('edTimeline'),anchor=time*pixelsPerSecond-view.scrollLeft;pixelsPerSecond=clamp(next,timelineMinScale(),160);refresh();view.scrollLeft=Math.max(0,time*pixelsPerSecond-anchor)}
function timelineFit(){if(busy||loading||!clips.length)return;pixelsPerSecond=timelineMinScale();refresh();$('edTimeline').scrollLeft=0}
""",1
).replace(
 "$('edZoomIn').disabled=pixelsPerSecond>=100||busy||playing||loading;",
 "$('edZoomIn').disabled=pixelsPerSecond>=160||busy||loading||!clips.length;",1
).replace(
 "$('edZoomOut').disabled=pixelsPerSecond<=20||busy||playing||loading;",
 "$('edZoomOut').disabled=pixelsPerSecond<=timelineMinScale()+.001||busy||loading||!clips.length;",1
).replace(
 "$('edZoomIn').onclick=()=>{if(busy||playing||loading)return;pixelsPerSecond=Math.min(100,pixelsPerSecond*1.4);refresh()};",
 "$('edZoomIn').onclick=()=>timelineZoom(pixelsPerSecond*1.4);",1
).replace(
 "$('edZoomOut').onclick=()=>{if(busy||playing||loading)return;pixelsPerSecond=Math.max(20,pixelsPerSecond/1.4);refresh()};",
 "$('edZoomOut').onclick=()=>timelineZoom(pixelsPerSecond/1.4);",1
).replace(
 "$('edRuler').addEventListener('click',e=>{if(busy||playing||loading)return;scrub((e.clientX-$('edRuler').getBoundingClientRect().left)/pixelsPerSecond)});",
 r"""const rulerDrag=$('edRuler');let seekPointer=null;
function timelineSeek(e){if(busy||loading||playing||!clips.length)return;const t=clamp((e.clientX-rulerDrag.getBoundingClientRect().left)/pixelsPerSecond,0,total());time=t;clock();return t}
rulerDrag.addEventListener('pointerdown',e=>{if(busy||loading||playing||!clips.length||e.button!==0)return;seekPointer=e.pointerId;rulerDrag.setPointerCapture(e.pointerId);timelineSeek(e)});
rulerDrag.addEventListener('pointermove',e=>{if(e.pointerId===seekPointer)timelineSeek(e)});
rulerDrag.addEventListener('pointerup',e=>{if(e.pointerId!==seekPointer)return;seekPointer=null;const t=timelineSeek(e);if(t!==undefined)scrub(t)});
rulerDrag.addEventListener('pointercancel',()=>{seekPointer=null;if(!playing&&!busy)scrub(time)});
""",1
).replace(
 "zoomFull.onclick=()=>{for(let i=0;i<6;i++)$('edZoomOut').click()};",
 "zoomFull.onclick=()=>$('edTimeline').dispatchEvent(new Event('dk-timeline-fit'));",1
).replace(
 "const frameFields=",
 "$('edTimeline').addEventListener('dk-timeline-fit',timelineFit);const frameFields=",1
)
_DK411_HTML += r"""
<style>
#ed #edTimelineInner{position:relative!important;flex:none!important}
#ed #edTrack{display:flex!important;flex-wrap:nowrap!important;justify-content:flex-start!important}
#ed #edTrack .edclip{flex:0 0 auto!important;max-width:none!important;min-width:0!important}
#ed #edPlayhead{position:absolute!important;right:auto!important;transform:none!important;pointer-events:none!important}
#ed #edRuler{touch-action:none!important}
</style>
"""

# Mobile timeline: continuous pinch zoom, one unbroken preview per clip, live playhead.
_DK411_JS = _DK411_JS.replace(
 "function clock(){",
 "function clock(){timelineClock();",1
).replace(
 "const x=time*pixelsPerSecond;h.style.setProperty('left',x+'px','important');",
 "const x=time*pixelsPerSecond;h.style.setProperty('left','0px','important');h.style.setProperty('transform','translate3d('+x+'px,0,0)','important');",1
).replace(
 "function timelineMinScale(){return Math.min(20,Math.max(1,($('edTimeline').clientWidth-2)/Math.max(1,total())))}",
 "function timelineMinScale(){return Math.min(160,Math.max(1,($('edTimeline').clientWidth-2)/Math.max(.25,total())))}",1
).replace(
 "const count=Math.max(1,Math.ceil(parseFloat(b.style.width)/48));for(let j=0;j<count;j++){const frame=document.createElement('img');frame.src=frames[Math.min(frames.length-1,Math.floor(j*frames.length/count))];frame.alt='';film.append(frame)}img.replaceWith(film)",
 "const frame=document.createElement('img');frame.src=frames[0];frame.alt='';film.append(frame);img.replaceWith(film)",1
).replace(
 "for(let i=0;i<3;i++)f.append(im.cloneNode());",
 "f.append(im.cloneNode());",1
).replace(
 "$('edTimeline').addEventListener('dk-timeline-fit',timelineFit);",
 r"""const pinchView=$('edTimeline');let pinch=null,pinchFrame=0,pinchTarget=null,pinchSuppress=0;
function pinchDistance(t){return Math.hypot(t[0].clientX-t[1].clientX,t[0].clientY-t[1].clientY)}
function pinchCenter(t){return (t[0].clientX+t[1].clientX)/2-pinchView.getBoundingClientRect().left}
function applyPinch(){pinchFrame=0;if(!pinchTarget)return;const p=pinchTarget;pinchTarget=null;pixelsPerSecond=p.scale;refresh();pinchView.scrollLeft=Math.max(0,p.anchor*p.scale-p.center)}
pinchView.addEventListener('touchstart',e=>{if(e.touches.length!==2||busy||loading||!clips.length)return;e.preventDefault();seekPointer=null;const center=pinchCenter(e.touches);pinch={distance:Math.max(1,pinchDistance(e.touches)),scale:pixelsPerSecond,anchor:(pinchView.scrollLeft+center)/pixelsPerSecond};pinchSuppress=performance.now()+400},{passive:false});
pinchView.addEventListener('touchmove',e=>{if(!pinch||e.touches.length!==2)return;e.preventDefault();pinchTarget={scale:clamp(pinch.scale*pinchDistance(e.touches)/pinch.distance,timelineMinScale(),160),anchor:pinch.anchor,center:pinchCenter(e.touches)};if(!pinchFrame)pinchFrame=requestAnimationFrame(applyPinch)},{passive:false});
function endPinch(e){if(!pinch)return;if(e.touches.length<2){pinch=null;pinchSuppress=performance.now()+400;if(pinchFrame){cancelAnimationFrame(pinchFrame);applyPinch()}}}
pinchView.addEventListener('touchend',endPinch);pinchView.addEventListener('touchcancel',endPinch);
pinchView.addEventListener('click',e=>{if(performance.now()<pinchSuppress){e.preventDefault();e.stopImmediatePropagation()}},true);
$('edTimeline').addEventListener('dk-timeline-fit',timelineFit);""",1
)
_DK411_HTML += r"""
<style>
#ed #edZoomInHead,#ed #edZoomOutHead{display:none!important}
#ed #edTimeline{touch-action:pan-x!important}
#ed #edPlayhead{will-change:transform;z-index:12!important;background:#fff!important;transition:none!important}
#ed #edTrack .edclip .edfilm{display:block!important;background:#141319!important}
#ed #edTrack .edclip .edfilm img{display:block!important;width:100%!important;max-width:none!important;height:100%!important;object-fit:contain!important;border:0!important;opacity:1!important}
#ed #edTrack .edclip .edposter{background-repeat:no-repeat!important;background-size:contain!important;background-position:center!important}
</style>
"""

# Timeline interaction v3: stable pointer capture, seeking during playback, seamless filmstrip.
_DK411_JS = _DK411_JS.replace(
 "let seekSerial=0;",
 "let playbackSeek=null;let seekSerial=0;",1
).replace(
 "const delta=Math.max(0,now-last)/1000;last=now;",
 "if(!exporting&&playbackSeek!==null){offset=clamp(playbackSeek,0,total());playbackSeek=null;pauseAll();current=-1;time=offset;last=now}const delta=Math.max(0,now-last)/1000;last=now;",1
).replace(
 "stopRequested=false;await audioInit();",
 "stopRequested=false;playbackSeek=null;await audioInit();",1
).replace(
 "$('edSeek').disabled=busy||playing||loading;",
 "$('edSeek').disabled=busy||loading||!clips.length;",1
).replace(
 "$('edSeek').oninput=()=>{scrub(Number($('edSeek').value))};",
 "$('edSeek').oninput=()=>{const t=Number($('edSeek').value);if(playing){playbackSeek=t;time=t;clock()}else scrub(t)};",1
).replace(
 "if(busy||loading||playing||!clips.length)return;const t=clamp((e.clientX-rulerDrag.getBoundingClientRect().left)/pixelsPerSecond,0,total());time=t;clock();return t",
 "if(busy||loading||!clips.length)return;const t=clamp((e.clientX-rulerDrag.getBoundingClientRect().left)/pixelsPerSecond,0,total());time=t;if(playing)playbackSeek=t;clock();return t",1
).replace(
 "if(busy||loading||playing||!clips.length||e.button!==0)return;seekPointer=e.pointerId;",
 "if(e.pointerType==='touch'||busy||loading||!clips.length||e.button!==0)return;seekPointer=e.pointerId;",1
).replace(
 "if(t!==undefined)scrub(t)",
 "if(t!==undefined&&!playing)scrub(t)",1
).replace(
 "const frame=document.createElement('img');frame.src=frames[0];frame.alt='';film.append(frame);img.replaceWith(film)",
 r"""const aspect=a.el.videoWidth&&a.el.videoHeight?a.el.videoWidth/a.el.videoHeight:((a.samples?.length&&a.poster)?9/16:16/9);const count=Math.max(1,Math.round(parseFloat(b.style.width)/(48*aspect)));for(let j=0;j<count;j++){const frame=document.createElement('img');frame.src=frames[Math.min(frames.length-1,Math.floor(j*frames.length/count))];frame.alt='';film.append(frame)}img.replaceWith(film)""",1
).replace(
 "const pinchView=$('edTimeline');let pinch=null,pinchFrame=0,pinchTarget=null,pinchSuppress=0;",
 r"""const pinchView=$('edTimeline');let pinch=null,pinchFrame=0,pinchTarget=null,pinchSuppress=0;
const fingers=new Map();let gesture=null;
function touchSeek(x){const t=clamp((x-rulerDrag.getBoundingClientRect().left)/pixelsPerSecond,0,total());time=t;if(playing)playbackSeek=t;clock();return t}
pinchView.addEventListener('pointerdown',e=>{if(e.pointerType!=='touch'||busy||loading||!clips.length)return;e.preventDefault();e.stopPropagation();pinchView.setPointerCapture(e.pointerId);fingers.set(e.pointerId,{x:e.clientX,y:e.clientY});if(fingers.size===1){gesture={x:e.clientX,scroll:pinchView.scrollLeft,seek:!!e.target.closest('#edRuler'),clip:e.target.closest('.edclip'),moved:false};if(gesture.seek)touchSeek(e.clientX)}else if(fingers.size===2){const [a,b]=fingers.values(),center=(a.x+b.x)/2-pinchView.getBoundingClientRect().left;gesture={pinch:true,distance:Math.max(1,Math.hypot(a.x-b.x,a.y-b.y)),scale:pixelsPerSecond,anchor:(pinchView.scrollLeft+center)/pixelsPerSecond}}},true);
pinchView.addEventListener('pointermove',e=>{if(!fingers.has(e.pointerId)||!gesture)return;e.preventDefault();fingers.set(e.pointerId,{x:e.clientX,y:e.clientY});if(gesture.pinch&&fingers.size===2){const [a,b]=fingers.values(),center=(a.x+b.x)/2-pinchView.getBoundingClientRect().left;pixelsPerSecond=clamp(gesture.scale*Math.hypot(a.x-b.x,a.y-b.y)/gesture.distance,timelineMinScale(),160);refresh();pinchView.scrollLeft=Math.max(0,gesture.anchor*pixelsPerSecond-center)}else if(!gesture.pinch&&fingers.size===1){if(Math.abs(e.clientX-gesture.x)>4)gesture.moved=true;if(gesture.seek)touchSeek(e.clientX);else pinchView.scrollLeft=gesture.scroll+gesture.x-e.clientX}},true);
function finishFinger(e){if(!fingers.has(e.pointerId))return;fingers.delete(e.pointerId);if(fingers.size)return;const g=gesture;gesture=null;if(!g)return;pinchSuppress=performance.now()+400;if(!g.pinch&&g.seek&&!playing&&e.type==='pointerup')scrub(touchSeek(e.clientX));else if(!g.pinch&&!g.moved&&g.clip&&e.type==='pointerup'){pinchSuppress=0;g.clip.click();pinchSuppress=performance.now()+400}}
pinchView.addEventListener('pointerup',finishFinger,true);pinchView.addEventListener('pointercancel',finishFinger,true);
""",1
).replace(
 "if(e.touches.length!==2||busy||loading||!clips.length)return;",
 "if(window.PointerEvent||e.touches.length!==2||busy||loading||!clips.length)return;",1
)
_DK411_HTML += r"""
<style>
#ed #edTimeline,#ed #edTimeline *{touch-action:none!important}
#ed #edTrack .edclip .edfilm{display:flex!important;gap:0!important;background:#141319!important}
#ed #edTrack .edclip .edfilm img{flex:1 1 0!important;width:0!important;min-width:0!important;max-width:none!important;height:100%!important;object-fit:contain!important;border:0!important}
#ed #edTrack .edclip .edposter{background-repeat:repeat-x!important;background-size:auto 100%!important;background-position:left center!important}
</style>
"""


# Stage 3: contextual editing controls; stop playback before mutating clips.
_DK411_JS = _DK411_JS.replace(
"let playbackSeek=null;let seekSerial=0;",
"let pendingEdit=null;let playbackSeek=null;let seekSerial=0;",1
).replace(
"finally{playing=false;refresh()}",
"finally{playing=false;refresh();const action=pendingEdit;pendingEdit=null;if(action)action()}",1
).replace(
"$('edSplit').onclick=()=>{",
r"""function requestClipEdit(action){if(busy||loading||!clips.length)return;const target=time;const perform=()=>{time=clamp(target,0,total());const p=locate(time);if(!p)return;selected=p.i;refresh();if(action==='split')$('edSplit').click();else{root.classList.remove('ed-controls-open');const c=p.c,local=p.local,d=dur(c);if(local<.25||d-local<.25){status('Kesmek için imleci klibin içine getir.');return}const cutAt=c.start+local;mutate(()=>{if(local<=d/2){c.start=cutAt;time=startOf(p.i)}else{c.end=cutAt;time=Math.min(total(),startOf(p.i)+dur(c))}});scrub(time);status('Video imleçten kesildi.')}};if(playing){pendingEdit=perform;stopRequested=true}else perform()}
root.addEventListener('dk-cut',()=>requestClipEdit('cut'));
root.addEventListener('dk-split',()=>requestClipEdit('split'));
$('edSplit').onclick=()=>{""",1
).replace(
"selected=p.i+1})};",
"selected=p.i+1;time=startOf(selected);scrub(time)})};",1
).replace(
"['cut','Kes',()=>{open('clip');$('edStart').focus()}],['split','Böl',()=>$('edSplit').click()]",
"['cut','Kes',()=>root.dispatchEvent(new Event('dk-cut'))],['split','Böl',()=>root.dispatchEvent(new Event('dk-split'))]",1
).replace(
"quick.children[0].disabled=$('edStart').disabled;quick.children[1].disabled=$('edSplit').disabled;",
"quick.children[0].disabled=$('edPlay').disabled;quick.children[1].disabled=$('edPlay').disabled;",1
).replace(
"['edStart','edSplit','edAdd'])new MutationObserver(syncTools)",
"['edStart','edSplit','edAdd','edPlay'])new MutationObserver(syncTools)",1
)


# Stage 3 correction: toolbar children are reordered after initialization.
_DK411_JS = _DK411_JS.replace(
"const syncTools=()=>{quick.children[0].disabled=$('edPlay').disabled;quick.children[1].disabled=$('edPlay').disabled;media.disabled=add.disabled};",
"const cutButton=quick.children[0],splitButton=quick.children[1];const syncTools=()=>{cutButton.disabled=$('edPlay').disabled;splitButton.disabled=$('edPlay').disabled;media.disabled=add.disabled};",1
)
_DK411_JS += r"""
(()=>{
 const root=document.getElementById('ed'),quick=root.querySelector('.edquick'),play=document.getElementById('edPlay');
 const cut=quick.querySelector('[aria-label="Kes"]'),split=quick.querySelector('[aria-label="Böl"]');
 const sync=()=>{if(cut)cut.disabled=play.disabled;if(split)split.disabled=play.disabled};
 new MutationObserver(sync).observe(play,{attributes:true,attributeFilter:['disabled']});
 new MutationObserver(sync).observe(document.getElementById('edTrack'),{childList:true});sync();
})();
"""
_DK411_HTML += r"""
<style>
#ed .edsettingswrap{max-height:none!important;overflow:visible!important;overscroll-behavior:auto!important}
#ed.ed-controls-open{height:auto!important;max-height:none!important;overflow:visible!important;padding-bottom:calc(24px + env(safe-area-inset-bottom))!important}
#ed .edsettingswrap .edpanel{box-sizing:border-box;max-width:100%;min-width:0}
#ed .edsettingswrap input,#ed .edsettingswrap select{max-width:100%;box-sizing:border-box}
</style>
"""


# Stage 3 final: replace redundant trim shortcut with direct selected-clip deletion.
_DK411_JS = _DK411_JS.replace(
"['cut','Kes',()=>root.dispatchEvent(new Event('dk-cut'))]",
"['trash','Sil',()=>root.dispatchEvent(new Event('dk-delete'))]",1
).replace(
"const paths={\n cut:",
"""const paths={
 trash:'<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7"/>',
 cut:""",1
).replace(
"root.addEventListener('dk-cut',()=>requestClipEdit('cut'));",
r"""root.addEventListener('dk-delete',()=>{if(busy||loading||!clips.length||selected<0)return;const index=selected;const perform=()=>{if(!clips[index])return;selected=index;root.classList.remove('ed-controls-open');refresh();$('edDelete').click();status('Seçilen parça silindi.')};if(playing){pendingEdit=perform;stopRequested=true}else perform()});""",1
).replace(
"quick.querySelector('[aria-label=\x22Kes\x22]')",
"quick.querySelector('[aria-label=\x22Sil\x22]')",1
)



# Stage 4: live gain controls and independently selected music segments.
_DK411_JS = _DK411_JS.replace("function refresh(){const c=clips[selected];", "let editLane='media',musicSelected=0,musicPlayingPart=null;function refresh(){const c=clips[selected];", 1)
_DK411_JS = _DK411_JS.replace("String(i===selected)", "String(i===selected&&editLane==='media')", 1)
_DK411_JS = _DK411_JS.replace("selected=i;refresh();scrub(startOf(i))", "editLane='media';selected=i;refresh();scrub(startOf(i))", 1)
_DK411_JS = _DK411_JS.replace("selected=clips.length-1;time=startOf(selected)", "editLane='media';selected=clips.length-1;time=startOf(selected)", 1)
_DK411_JS = _DK411_JS.replace("$(id).disabled=busy||playing||loading;for(const b of $('edRatios')", "$(id).disabled=busy||loading||(playing&&!['edMusicVolume','edOriginal'].includes(id));for(const b of $('edRatios')", 1)
_DK411_JS = _DK411_JS.replace("settings.music=id;settings.musicAt=0;", "settings.music=id;settings.musicAt=0;settings.musicParts=null;musicSelected=0;editLane='music';", 1)
_DK411_JS = _DK411_JS.replace("function layerStart(key){", "function musicParts(){if(!settings.music)return [];return settings.musicParts??[{at:layerStart('music'),length:Math.max(0,total()-layerStart('music')),source:0}]}function layerStart(key){", 1)
_DK411_JS = _DK411_JS.replace("const local=key==='music'?u%data.duration:u;", "const local=key==='music'?((Number(button.dataset.source)||0)+u)%data.duration:u;", 1)
_DK411_JS = _DK411_JS.replace("lane.replaceChildren();if(!label||!duration)continue;", "lane.replaceChildren();if(!label||!duration)continue;if(key==='music'){musicParts().forEach((p,i)=>{const n=Math.min(p.length,total()-p.at);if(n<=0)return;const b=document.createElement('button');b.type='button';b.className='edmusicpart';b.dataset.source=p.source;b.style.width=Math.max(1,n*pixelsPerSecond)+'px';b.style.left=p.at*pixelsPerSecond+'px';b.disabled=busy||loading;b.setAttribute('aria-pressed',String(editLane==='music'&&musicSelected===i));b.onclick=()=>{editLane='music';musicSelected=i;selectTab('sound');refresh()};if(settings.musicParts==null)bindLayerDrag(b,key);lane.append(b);renderWaveform(b,key,n,label)});continue}", 1)
_DK411_JS = _DK411_JS.replace("clip:e.target.closest('.edclip')", "clip:e.target.closest('.edclip,.edmusicpart')", 1)
_DK411_JS = _DK411_JS.replace("function pauseAll(){", "function pauseAll(){musicPlayingPart=null;", 1)
_DK411_JS = _DK411_JS.replace("const id=settings[key];if(!id)continue;const a=assets.get(id),local=t-layerStart(key),length=layerDuration(key);", "const id=settings[key];if(!id)continue;const a=assets.get(id);if(key==='music'){const p=musicParts().find(p=>t>=p.at&&t<p.at+p.length);a.gain.gain.value=settings.musicVolume;a.el.loop=true;if(!p){a.el.pause();musicPlayingPart=null;continue}const token=p.at+':'+p.source;if(a.el.paused||musicPlayingPart!==token){await seekMedia(a.el,(p.source+t-p.at)%a.el.duration);await a.el.play();musicPlayingPart=token}continue}const local=t-layerStart(key),length=layerDuration(key);", 1)
_DK411_JS = _DK411_JS.replace("function requestClipEdit(action){", "function requestMusicEdit(action){if(busy||loading||!settings.music)return;const target=time,index=musicSelected;const perform=()=>{const parts=musicParts().map(p=>({...p})),p=parts[index];if(!p)return;if(action==='split'&&(target-p.at<.25||p.at+p.length-target<.25))return status('Bölmek için imleci seçili müzik parçasının içine getir.');mutate(()=>{if(action==='split'){const d=target-p.at;parts.splice(index,1,{...p,length:d},{at:target,length:p.length-d,source:p.source+d});musicSelected=index+1}else{parts.splice(index,1);musicSelected=Math.max(0,index-1)}settings.musicParts=parts;if(!parts.length){settings.music=null;editLane='media'}});status(action==='split'?'Müzik bölündü.':'Müzik parçası silindi.')};if(playing){pendingEdit=perform;stopRequested=true}else perform()}function requestClipEdit(action){if(editLane==='music')return requestMusicEdit(action);", 1)
_DK411_JS = _DK411_JS.replace("root.addEventListener('dk-delete',()=>{if(busy", "root.addEventListener('dk-delete',()=>{if(editLane==='music')return requestMusicEdit('delete');if(busy", 1)
_DK411_JS = _DK411_JS.replace("const p=locate(time);if(!p)return;selected=p.i;refresh();if(action==='split')", "const p=locate(time);if(!p||p.i!==selected)return status('İmleci seçili video parçasının içine getir.');refresh();if(action==='split')", 1)
_DK411_JS = _DK411_JS.replace("$('edCancel').onclick=()=>{stopRequested=true};", "for(const [id,key] of [['edOriginal','original'],['edMusicVolume','musicVolume']]){let before=null;$(id).oninput=()=>{if(busy||loading)return;if(before===null)before=snap();settings[key]=Number($(id).value);if(key==='original'&&active?.gain)active.gain.gain.value=settings.original;if(key==='music'&&settings.music){const a=assets.get(settings.music);if(a?.gain)a.gain.gain.value=settings.musicVolume}};$(id).onchange=()=>{if(before!==null){past.push(before);if(past.length>25)past.shift();future=[];before=null}if(!playing)refresh()}} $('edCancel').onclick=()=>{stopRequested=true};", 1)
_DK411_HTML += '<style>#ed .edmusicpart[aria-pressed=true]{outline:2px solid #fff!important;outline-offset:-2px}</style>'

# Stage 4 final: native sound duration and direct timeline trim handles.
_DK411_JS = _DK411_JS.replace("length:Math.max(0,total()-layerStart('music')),source:0", "length:assets.get(settings.music).el.duration,source:0", 1)
_DK411_JS = _DK411_JS.replace("a.el.loop=true;if(!p)", "a.el.loop=false;if(!p)", 1)
_DK411_JS = _DK411_JS.replace("(p.source+t-p.at)%a.el.duration", "Math.min(a.el.duration-.001,p.source+t-p.at)", 1)
_DK411_JS = _DK411_JS.replace("function layerDuration(key){const remaining", "function layerDuration(key){if(key==='music'&&settings.music)return assets.get(settings.music).el.duration;const remaining", 1)
_DK411_JS = _DK411_JS.replace("const n=Math.min(p.length,total()-p.at);", "const n=p.length;", 1)
_DK411_JS = _DK411_JS.replace("Math.ceil(length*pixelsPerSecond)+2", "Math.ceil(Math.max(length,...musicParts().map(p=>p.at+p.length),settings.voice?layerStart('voice')+assets.get(settings.voice).el.duration:0)*pixelsPerSecond)+2", 1)
_DK411_JS = _DK411_JS.replace("return key==='voice'&&settings.voice?Math.min(remaining,assets.get(settings.voice).el.duration):remaining", "return key==='voice'&&settings.voice?Math.max(0,settings.voiceLength??assets.get(settings.voice).el.duration):remaining", 1)
_DK411_JS = _DK411_JS.replace("settings.voice=id;", "settings.voice=id;settings.voiceLength=null;settings.voiceSource=0;", 1)
_DK411_JS = _DK411_JS.replace("await seekMedia(a.el,key==='music'?local%a.el.duration:local)", "await seekMedia(a.el,local+(key==='voice'?(settings.voiceSource||0):0))", 1)
_DK411_JS = _DK411_JS.replace("const local=key==='music'?((Number(button.dataset.source)||0)+u)%data.duration:u;", "const local=(Number(button.dataset.source)||0)+u;", 1)
_DK411_JS = _DK411_JS.replace("clip:e.target.closest('.edclip,.edmusicpart')", "clip:e.target.closest('.edclip,.edmusicpart,#edVoiceLane button')", 1)
_DK411_JS = _DK411_JS.replace("b.onclick=()=>selectTab(tab);bindLayerDrag(b,key);", "b.onclick=()=>{if(key==='voice'){editLane='voice';selectTab(tab);refresh()}else selectTab(tab)};if(key==='voice'){b.dataset.source=settings.voiceSource||0;b.setAttribute('aria-pressed',String(editLane==='voice'))}bindLayerDrag(b,key);", 1)
_DK411_JS = _DK411_JS.replace("if(editLane==='music')return requestMusicEdit(action);", "if(editLane==='voice')return status('Seslendirmeyi uçlarından kısaltabilirsin.');if(editLane==='music')return requestMusicEdit(action);", 1)
_DK411_JS = _DK411_JS.replace("if(editLane==='music')return requestMusicEdit('delete');", "if(editLane==='voice'){if(playing||busy||loading)return;mutate(()=>{settings.voice=null;editLane='media'});return}if(editLane==='music')return requestMusicEdit('delete');", 1)
_DK411_JS = _DK411_JS.replace("const fingers=new Map();let gesture=null;", "const fingers=new Map();let gesture=null;let trimDrag=null;\nfunction beginTrim(e){const handle=e.target.closest('.edtrim');if(!handle||busy||loading||playing)return;const b=handle.parentElement,key=b.dataset.trimKey,index=Number(b.dataset.trimIndex),side=handle.dataset.side;const p=key==='media'?clips[index]:key==='music'?musicParts()[index]:{at:layerStart('voice'),length:layerDuration('voice'),source:settings.voiceSource||0};if(!p)return;e.preventDefault();e.stopImmediatePropagation();pinchView.setPointerCapture(e.pointerId);trimDrag={id:e.pointerId,x:e.clientX,key,index,side,p:{...p},b,width:b.getBoundingClientRect().width,left:parseFloat(b.style.left)||0,delta:0};}\nfunction moveTrim(e){const g=trimDrag;if(!g||g.id!==e.pointerId)return;e.preventDefault();e.stopImmediatePropagation();const len=g.key==='media'?dur(g.p):g.p.length;g.delta=clamp((e.clientX-g.x)/pixelsPerSecond*(g.side==='left'?1:-1),0,Math.max(0,len-.25));g.b.style.width=Math.max(1,g.width-g.delta*pixelsPerSecond)+'px';if(g.side==='left'&&g.key!=='media')g.b.style.left=(g.left+g.delta*pixelsPerSecond)+'px';}\nfunction endTrim(e){const g=trimDrag;if(!g||g.id!==e.pointerId)return;e.preventDefault();e.stopImmediatePropagation();trimDrag=null;pinchSuppress=performance.now()+400;if(e.type==='pointercancel'||g.delta<.01){refresh();return}mutate(()=>{const d=g.delta;if(g.key==='media'){const c=clips[g.index];if(g.side==='left')c.start+=d;else c.end-=d;time=clamp(time,startOf(g.index),startOf(g.index)+dur(c))}else if(g.key==='music'){const parts=musicParts().map(p=>({...p})),p=parts[g.index];if(g.side==='left'){p.at+=d;p.source+=d}p.length-=d;settings.musicParts=parts}else{if(g.side==='left'){settings.voiceAt=g.p.at+d;settings.voiceSource=g.p.source+d}settings.voiceLength=g.p.length-d}});scrub(time);}\npinchView.addEventListener('pointerdown',beginTrim,true);pinchView.addEventListener('pointermove',moveTrim,true);pinchView.addEventListener('pointerup',endTrim,true);pinchView.addEventListener('pointercancel',endTrim,true);", 1)
_DK411_JS = _DK411_JS.replace("timelineClock();\n}\nconst rulerDrag", "addTrimHandles();timelineClock();\n}\nconst rulerDrag", 1)
_DK411_JS = _DK411_JS.replace("function timelineRefresh(){", "function addTrimHandles(){for(const [key,selector] of [['media','#edTrack .edclip'],['music','#edMusicLane .edmusicpart'],['voice','#edVoiceLane button']]){[...root.querySelectorAll(selector)].forEach((b,i)=>{b.querySelectorAll('.edtrim').forEach(h=>h.remove());if(editLane!==key||key==='media'&&i!==selected||key==='music'&&i!==musicSelected)return;b.dataset.trimKey=key;b.dataset.trimIndex=i;for(const side of ['left','right']){const h=document.createElement('span');h.className='edtrim edtrim-'+side;h.dataset.side=side;h.setAttribute('aria-label',side==='left'?'Başlangıçtan kısalt':'Bitişten kısalt');b.append(h)}})}}function timelineRefresh(){", 1)
_DK411_HTML += r'''<style>#ed .edtrim{position:absolute!important;top:0;bottom:0;width:12px!important;background:#fff!important;z-index:20;cursor:ew-resize;touch-action:none!important;pointer-events:auto!important;border-radius:3px}#ed .edtrim-left{left:0}#ed .edtrim-right{right:0}#ed #edTrack .edclip{position:relative}#ed #edStart,#ed #edEnd,#ed label[for=edStart],#ed label[for=edEnd]{display:none!important}#ed .edgrid:has(#edStart){display:none!important}#ed #edVoiceLane button[aria-pressed=true]{outline:2px solid #fff!important}</style>'''

# Stage 4: bidirectional trim within source bounds and project duration.
_DK411_JS = _DK411_JS.replace("g.delta=clamp((e.clientX-g.x)/pixelsPerSecond*(g.side==='left'?1:-1),0,Math.max(0,len-.25));", "let extend=0;if(g.key==='media'){const a=assets.get(g.p.id),cap=Math.max(0,30-total());extend=Math.min(cap,g.side==='left'?g.p.start:Math.max(0,(a.kind==='image'?30:a.el.duration)-g.p.end))}else{const a=assets.get(settings[g.key]);if(g.side==='left'){extend=Math.min(g.p.source,g.p.at);if(g.key==='music'){const prev=musicParts().filter((p,i)=>i!==g.index&&p.at+p.length<=g.p.at+.001);extend=Math.min(extend,Math.max(0,g.p.at-Math.max(0,...prev.map(p=>p.at+p.length))))}}else{extend=Math.max(0,a.el.duration-g.p.source-g.p.length);if(g.key==='music'){const next=musicParts().filter((p,i)=>i!==g.index&&p.at>=g.p.at+g.p.length-.001);if(next.length)extend=Math.min(extend,Math.max(0,Math.min(...next.map(p=>p.at))-g.p.at-g.p.length))}}}g.delta=clamp((e.clientX-g.x)/pixelsPerSecond*(g.side==='left'?1:-1),-extend,Math.max(0,len-.25));", 1)
_DK411_JS = _DK411_JS.replace("e.type==='pointercancel'||g.delta<.01", "e.type==='pointercancel'||Math.abs(g.delta)<.01", 1)
_DK411_JS = _DK411_JS.replace("side==='left'?'Başlangıçtan kısalt':'Bitişten kısalt'", "side==='left'?'Başlangıcı kısalt veya uzat':'Bitişi kısalt veya uzat'", 1)

# Stage 4: stable source-scale filmstrip and waveform; monochrome full-range volume controls.
_DK411_JS = _DK411_JS.replace("const aspect=a.el.videoWidth&&a.el.videoHeight?a.el.videoWidth/a.el.videoHeight:((a.samples?.length&&a.poster)?9/16:16/9);const count=Math.max(1,Math.round(parseFloat(b.style.width)/(48*aspect)));for(let j=0;j<count;j++){const frame=document.createElement('img');frame.src=frames[Math.min(frames.length-1,Math.floor(j*frames.length/count))];frame.alt='';film.append(frame)}img.replaceWith(film)", "film.dataset.fixedStrip='1';img.replaceWith(film);paintFilm(b,c.start,dur(c),a,frames)", 1)
_DK411_JS = _DK411_JS.replace("function addTrimHandles(){", "function paintFilm(b,source,length,a,frames=[]){const film=b.querySelector('.edfilm');if(!film)return;const aspect=a.el.videoWidth&&a.el.videoHeight?a.el.videoWidth/a.el.videoHeight:9/16;const tile=Math.max(22,Math.round((b.clientHeight||48)*aspect));const scale=pixelsPerSecond,start=source*scale;const first=Math.floor(start/tile),offset=start-first*tile,count=Math.max(1,Math.ceil((length*scale+offset)/tile));const fallback=frames[0]||a.poster||a.url;if(!fallback&&!a.samples?.length)return;film.style.setProperty('--ed-tile',tile+'px');film.style.setProperty('transform','translateX('+(-offset)+'px)','important');film.replaceChildren();for(let j=0;j<count;j++){const t=(first+j+.5)*tile/scale;const frame=document.createElement('img');frame.src=a.samples?.length?a.samples.reduce((best,f)=>Math.abs(f.t-t)<Math.abs(best.t-t)?f:best).src:fallback;frame.alt='';film.append(frame)}}\nfunction paintWave(button,data,source,length){const wave=button.querySelector('canvas');if(!wave||!data)return;const w=Math.max(1,Math.min(48000,Math.round(length*pixelsPerSecond))),h=Math.max(1,button.clientHeight);wave.width=w;wave.height=h;wave.style.setProperty('width',w+'px','important');wave.style.setProperty('height',h+'px','important');const c=wave.getContext('2d');c.fillStyle='#eee';const start=source*pixelsPerSecond,offset=((start%3)+3)%3;for(let x=-offset;x<w;x+=3){let peak=0;const from=Math.max(0,source+x/pixelsPerSecond),to=Math.min(data.duration,source+(x+3)/pixelsPerSecond);for(let i=Math.floor(from*100);i<Math.ceil(to*100);i++)peak=Math.max(peak,data.peaks[i]||0);const half=peak*Math.max(0,h/2-1);c.fillRect(x,h/2-half,1.5,Math.max(1,2*half))}}\nfunction addTrimHandles(){", 1)
_DK411_JS = _DK411_JS.replace("const w=Math.max(1,Math.min(4096,Math.round(button.clientWidth))),h=Math.max(1,button.clientHeight);wave.width=w;wave.height=h;const c=wave.getContext('2d');c.fillStyle='#eee';for(let x=0;x<w;x+=3){let peak=0;const t=x/w*duration,end=Math.min(duration,(x+3)/w*duration);for(let u=t;u<end;u+=.01){const local=(Number(button.dataset.source)||0)+u;if(local>=data.duration)continue;peak=Math.max(peak,data.peaks[Math.min(data.peaks.length-1,Math.floor(local*100))]||0)}const half=peak*(h/2-1);c.fillRect(x,h/2-half,1.5,Math.max(1,2*half))}", "button._waveData=data;paintWave(button,data,Number(button.dataset.source)||0,duration)", 1)
_DK411_JS = _DK411_JS.replace("if(g.side==='left'&&g.key!=='media')g.b.style.left=(g.left+g.delta*pixelsPerSecond)+'px';", "if(g.side==='left'&&g.key!=='media')g.b.style.left=(g.left+g.delta*pixelsPerSecond)+'px';const source=(g.key==='media'?g.p.start:g.p.source)+(g.side==='left'?g.delta:0),length=len-g.delta;if(g.key==='media'){const a=assets.get(g.p.id);paintFilm(g.b,source,length,a)}else if(g.b._waveData)paintWave(g.b,g.b._waveData,source,length);", 1)
_DK411_JS = _DK411_JS.replace("settings[key]=Number($(id).value);if(key==='original'", "settings[key]=clamp(Number($(id).value)||0,0,1);$(id).style.setProperty('--ed-volume-fill',(settings[key]*100)+'%');if(key==='original'", 1)
_DK411_JS = _DK411_JS.replace("$('edOriginal').value=settings.original;", "$('edOriginal').value=settings.original;for(const id of ['edOriginal','edMusicVolume'])$(id).style.setProperty('--ed-volume-fill',(Number($(id).value)*100)+'%');", 1)
_DK411_HTML += "<style>\n#ed #edTrack .edclip .edfilm[data-fixed-strip]{display:flex!important;position:absolute!important;inset:0 auto 0 0!important;width:max-content!important;max-width:none!important;gap:0!important;overflow:visible!important;pointer-events:none!important}\n#ed #edTrack .edclip .edfilm[data-fixed-strip] img{flex:0 0 var(--ed-tile)!important;width:var(--ed-tile)!important;min-width:var(--ed-tile)!important;max-width:var(--ed-tile)!important;height:100%!important;object-fit:contain!important}\n#ed #edMusicLane button,#ed #edVoiceLane button{overflow:hidden!important}\n#ed input#edOriginal,#ed input#edMusicVolume{-webkit-appearance:none!important;appearance:none!important;display:block!important;width:100%!important;box-sizing:border-box!important;padding:0!important;border:0!important;min-height:32px!important;height:32px!important;background:transparent!important;accent-color:#eee!important;touch-action:pan-y}\n#ed input#edOriginal::-webkit-slider-runnable-track,#ed input#edMusicVolume::-webkit-slider-runnable-track{height:6px;border:0;border-radius:6px;background:linear-gradient(to right,#ddd 0%,#ddd var(--ed-volume-fill,0%),#606060 var(--ed-volume-fill,0%),#606060 100%)}\n#ed input#edOriginal::-webkit-slider-thumb,#ed input#edMusicVolume::-webkit-slider-thumb{-webkit-appearance:none;appearance:none;width:20px;height:20px;border-radius:50%;background:#eee;border:1px solid #777;margin-top:-7px}\n#ed input#edOriginal::-moz-range-track,#ed input#edMusicVolume::-moz-range-track{height:6px;background:#606060;border-radius:6px}\n#ed input#edOriginal::-moz-range-progress,#ed input#edMusicVolume::-moz-range-progress{height:6px;background:#ddd;border-radius:6px}\n#ed input#edOriginal::-moz-range-thumb,#ed input#edMusicVolume::-moz-range-thumb{width:18px;height:18px;background:#eee;border:1px solid #777;border-radius:50%}\n</style>"

# Stage 4: live duration feedback while dragging trim handles.
_DK411_JS = _DK411_JS.replace("else if(g.b._waveData)paintWave(g.b,g.b._waveData,source,length);", "else if(g.b._waveData)paintWave(g.b,g.b._waveData,source,length);const label=g.b.querySelector('small,.ed-duration');if(label)label.textContent=length.toFixed(1)+' sn';", 1)


# Stage 5: move sound segments without modifying their source or duration.
_DK411_JS = _DK411_JS.replace("if(settings.musicParts==null)bindLayerDrag(b,key);", "", 1)
_DK411_JS = _DK411_JS.replace("bindLayerDrag(b,key);lane.append(b);if(key!=='text')", "if(key==='text')bindLayerDrag(b,key);lane.append(b);if(key!=='text')", 1)
_DK411_JS = _DK411_JS.replace("let trimDrag=null;", r"""let trimDrag=null;
let soundMove=null;
function soundTarget(b){const key=b.closest('#edMusicLane')?'music':'voice',index=key==='music'?[...$('edMusicLane').querySelectorAll('.edmusicpart')].indexOf(b):0;const p=key==='music'?musicParts()[index]:{at:layerStart('voice'),length:layerDuration('voice'),source:settings.voiceSource||0};return p?{key,index,p:{...p}}:null}
function soundPosition(g,delta){let lo=0,hi=Math.max(g.p.at, total()-.25);if(g.key==='music'){for(const [i,p] of musicParts().entries()){if(i===g.index)continue;if(p.at+p.length<=g.p.at+.001)lo=Math.max(lo,p.at+p.length);else if(p.at>=g.p.at+g.p.length-.001)hi=Math.min(hi,p.at-g.p.length)}}return clamp(g.p.at+delta,Math.min(lo,g.p.at),Math.max(g.p.at,hi))}
function soundBegin(e){if(busy||loading||playing||e.button!==0||soundMove||e.target.closest('.edtrim'))return;const b=e.target.closest('#edMusicLane .edmusicpart,#edVoiceLane button');if(!b||b.disabled)return;const target=soundTarget(b);if(!target)return;e.preventDefault();e.stopImmediatePropagation();pinchView.setPointerCapture(e.pointerId);soundMove={...target,b,id:e.pointerId,x:e.clientX,scroll:pinchView.scrollLeft,moved:false,at:target.p.at}}
function soundDrag(e){const g=soundMove;if(!g||g.id!==e.pointerId)return;e.preventDefault();e.stopImmediatePropagation();const dx=e.clientX-g.x+pinchView.scrollLeft-g.scroll;if(Math.abs(dx)>4)g.moved=true;if(!g.moved)return;g.at=soundPosition(g,dx/pixelsPerSecond);g.b.style.left=(g.at*pixelsPerSecond)+'px'}
function soundEnd(e){const g=soundMove;if(!g||g.id!==e.pointerId)return;e.preventDefault();e.stopImmediatePropagation();soundMove=null;pinchSuppress=performance.now()+400;if(e.type!=='pointerup'){refresh();return}if(!g.moved){g.b.click();return}editLane=g.key;if(g.key==='music')musicSelected=g.index;mutate(()=>{if(g.key==='music'){const parts=musicParts().map(p=>({...p}));if(parts[g.index])parts[g.index].at=g.at;settings.musicParts=parts}else settings.voiceAt=g.at});scrub(time)}
pinchView.addEventListener('pointerdown',soundBegin,true);pinchView.addEventListener('pointermove',soundDrag,true);pinchView.addEventListener('pointerup',soundEnd,true);pinchView.addEventListener('pointercancel',soundEnd,true);
""",1)
_DK411_HTML += '<style>#ed #edMusicLane button,#ed #edVoiceLane button{touch-action:none!important;cursor:grab}#ed #edMusicLane button:active,#ed #edVoiceLane button:active{cursor:grabbing}</style>'


# Original checklist: mobile clip reorder and larger audio lanes.
_DK411_JS = _DK411_JS.replace(
 "moved:false};if(gesture.seek)touchSeek(e.clientX)",
 "moved:false,heldAt:performance.now(),reorder:false,target:-1,from:[...$('edTrack').children].indexOf(e.target.closest('.edclip'))};if(gesture.seek)touchSeek(e.clientX)",1)
_DK411_JS = _DK411_JS.replace(
 "if(Math.abs(e.clientX-gesture.x)>4)gesture.moved=true;if(gesture.seek)touchSeek(e.clientX);else pinchView.scrollLeft=gesture.scroll+gesture.x-e.clientX",
 r"""const dx=e.clientX-gesture.x;if(Math.abs(dx)>4){if(!gesture.moved&&gesture.from>=0&&!playing&&performance.now()-gesture.heldAt>=300)gesture.reorder=true;gesture.moved=true}if(gesture.reorder){const nodes=[...$('edTrack').children];const pos=e.clientX;let target=nodes.findIndex(b=>pos<b.getBoundingClientRect().right);if(target<0)target=nodes.length-1;gesture.target=target;nodes.forEach((b,i)=>{b.style.opacity=i===gesture.from?'.5':'';b.style.boxShadow=i===target?'inset 0 0 0 2px #aaa':''})}else if(gesture.seek)touchSeek(e.clientX);else pinchView.scrollLeft=gesture.scroll+gesture.x-e.clientX""",1)
_DK411_JS = _DK411_JS.replace(
 "const g=gesture;gesture=null;if(!g)return;pinchSuppress=performance.now()+400;",
 r"""const g=gesture;gesture=null;if(!g)return;pinchSuppress=performance.now()+400;if(g.reorder){if(e.type==='pointerup'&&!playing&&!busy&&!loading&&g.target>=0&&g.from!==g.target&&clips[g.from]&&clips[g.target]){editLane='media';mutate(()=>{const [clip]=clips.splice(g.from,1);clips.splice(g.target,0,clip);selected=g.target;time=startOf(selected)});scrub(time)}else refresh();return}""",1)
_DK411_JS = _DK411_JS.replace(
 "else if(fingers.size===2){const [a,b]=fingers.values(),center=",
 "else if(fingers.size===2){if(gesture?.reorder)refresh();const [a,b]=fingers.values(),center=",1)
_DK411_HTML += r"""<style>
#ed #edMusicLane:not(:empty),#ed #edVoiceLane:not(:empty){height:44px!important;min-height:44px!important}
#ed #edMusicLane button,#ed #edVoiceLane button{height:40px!important;min-height:40px!important;top:2px!important}
#ed #edMusicLane canvas,#ed #edVoiceLane canvas{opacity:.85!important}
#ed #edTrack .edclip{cursor:grab}
</style>"""


# Shared transport clock, visible long-press reorder, and waveform contrast.
_DK411_JS = _DK411_JS.replace("time=clamp(t,0,total());const p=locate(time);","time=clamp(t,0,total());clock();const p=locate(time);",1)
_DK411_JS = _DK411_JS.replace("if(playing&&(x<view.scrollLeft||x>view.scrollLeft+view.clientWidth-16))","if(!gesture?.pinch&&!gesture?.reorder&&(x<view.scrollLeft||x>view.scrollLeft+view.clientWidth-16))",1)
# Do not refer to gesture before its declaration during initialization.
_DK411_JS = _DK411_JS.replace("if(!gesture?.pinch&&!gesture?.reorder&&(x<view.scrollLeft||x>view.scrollLeft+view.clientWidth-16))","if((x<view.scrollLeft||x>view.scrollLeft+view.clientWidth-16)&&!view.classList.contains('ed-reordering'))",1)
_DK411_JS = _DK411_JS.replace("function clock(){timelineClock();","function clock(){timelineClock();",1)
_DK411_JS = _DK411_JS.replace("const half=peak*Math.max(0,h/2-1);c.fillRect(x,h/2-half,1.5,Math.max(1,2*half))","const half=Math.min(1,Math.pow(peak,.55)*1.5)*Math.max(0,h/2-2);c.fillRect(x,h/2-half,2,Math.max(2,2*half))",1)
_DK411_JS = _DK411_JS.replace("if(gesture.seek)touchSeek(e.clientX)}else if(fingers.size===2)","if(gesture.seek)touchSeek(e.clientX);const g=gesture;if(g.from>=0&&!playing&&clips.length>1)g.timer=setTimeout(()=>{if(gesture===g&&!g.moved&&fingers.size===1){g.reorder=true;g.target=g.from;g.nodes=[...$('edTrack').children];g.rects=g.nodes.map(b=>b.getBoundingClientRect());g.nodes[g.from].classList.add('ed-lifted');pinchView.classList.add('ed-reordering')}},300)}else if(fingers.size===2)",1)
_DK411_JS = _DK411_JS.replace("if(gesture?.reorder)refresh();const [a,b]=fingers.values()","if(gesture?.timer)clearTimeout(gesture.timer);if(gesture?.reorder){pinchView.classList.remove('ed-reordering');refresh()}const [a,b]=fingers.values()",1)
_DK411_JS = _DK411_JS.replace(
 "const dx=e.clientX-gesture.x;if(Math.abs(dx)>4){if(!gesture.moved&&gesture.from>=0&&!playing&&performance.now()-gesture.heldAt>=300)gesture.reorder=true;gesture.moved=true}if(gesture.reorder){const nodes=[...$('edTrack').children];const pos=e.clientX;let target=nodes.findIndex(b=>pos<b.getBoundingClientRect().right);if(target<0)target=nodes.length-1;gesture.target=target;nodes.forEach((b,i)=>{b.style.opacity=i===gesture.from?'.5':'';b.style.boxShadow=i===target?'inset 0 0 0 2px #aaa':''})}",
 r"""const dx=e.clientX-gesture.x;if(Math.abs(dx)>4){gesture.moved=true;if(gesture.timer&&!gesture.reorder)clearTimeout(gesture.timer)}if(gesture.reorder){const g=gesture,nodes=g.nodes,rects=g.rects;if(!nodes||!rects)return;const pos=e.clientX;let target=rects.findIndex(r=>pos<r.left+r.width/2);if(target<0)target=nodes.length;target=clamp(target>g.from?target-1:target,0,nodes.length-1);g.target=target;nodes.forEach((b,i)=>{const shift=i===g.from?dx:g.from<target&&i>g.from&&i<=target?-rects[g.from].width:g.from>target&&i>=target&&i<g.from?rects[g.from].width:0;b.style.setProperty('transform','translateX('+shift+'px)'+(i===g.from?' translateY(-3px)':''),'important')})}""",1)
_DK411_JS = _DK411_JS.replace("if(g.reorder){if(e.type==='pointerup'","if(g.timer)clearTimeout(g.timer);if(g.reorder){pinchView.classList.remove('ed-reordering');if(e.type==='pointerup'",1)
_DK411_JS = _DK411_JS.replace("selected=g.target;time=startOf(selected)});scrub(time)","selected=g.target;time=startOf(selected)});scrub(time);status('Klip '+(g.target+1)+'. sıraya taşındı.')",1)
_DK411_HTML += r"""<style>
#ed #edMusicLane canvas,#ed #edVoiceLane canvas{opacity:1!important}
#ed #edTrack .edclip{transition:transform .12s ease}
#ed #edTrack .edclip.ed-lifted{z-index:5!important;outline:2px solid #fff!important;opacity:.9!important;transform:translateY(-3px);transition:none!important;box-shadow:0 2px 8px #0009}
</style>"""


# Larger mobile editing preview; preserve canvas aspect ratio and fullscreen mode.
_DK411_HTML += r"""<style>
@media(max-width:600px) and (orientation:portrait){
#ed .edpreviewgroup .edpreview:not(:fullscreen){height:clamp(240px,48dvh,480px)!important}
}
</style>"""

# Stage 5 compact approved mobile layout and immediate text editing.
_DK411_JS = _DK411_JS.replace("selectTab('clip');", "selectTab('clip');",1)
_DK411_JS = _DK411_JS.replace("for(const b of $('edRatios').querySelectorAll('button'))b.onclick=", r"""let textBefore=null;
$('edText').oninput=()=>{if(busy||playing||loading)return;if(textBefore===null)textBefore=snap();settings.text=$('edText').value;draw(time);timelineRefresh()};
$('edText').onchange=()=>{if(textBefore!==null){past.push(textBefore);if(past.length>25)past.shift();future=[];textBefore=null;refresh();draw(time)}};
for(const b of $('edRatios').querySelectorAll('button'))b.onclick=""",1)
_DK411_HTML += r"""<style>
#ed .edtransport #edExpand{position:static!important;flex:0 0 32px;min-width:32px!important;width:32px!important;height:32px!important;min-height:32px!important}
#ed .edtrackhead>span{display:none!important}
#ed .edtrackhead{justify-content:flex-end;margin:0!important}
#ed .edquick{display:none!important}
#ed #edTools{display:flex!important;flex-wrap:nowrap!important;overflow-x:auto!important;overflow-y:hidden!important;justify-content:flex-start!important;scrollbar-width:none;touch-action:pan-x}
#ed #edTools::-webkit-scrollbar{display:none}
#ed #edTools button{flex:0 0 58px!important;min-width:58px!important;max-width:58px!important}
#ed #edMusicLane:not(:empty),#ed #edVoiceLane:not(:empty){height:49px!important;min-height:49px!important}
#ed #edMusicLane button,#ed #edVoiceLane button{height:45px!important;min-height:45px!important;background:#34244e!important}
#ed #edTextLane:not(:empty){height:30px!important}
#ed #edTextLane button{background:#51357a!important;color:#fff!important;height:27px!important}
@media(max-width:600px) and (orientation:portrait){
#ed,#ed.ed-controls-open{height:100dvh!important;min-height:0!important;max-height:100dvh!important;overflow:hidden!important;display:flex!important;flex-direction:column;gap:3px;padding:4px 7px calc(5px + env(safe-area-inset-bottom))!important}
#ed .edhead,#ed .edworkspace,#ed #edTools{flex:0 0 auto}
#ed .edpreviewgroup{flex:1 1 0;min-height:85px;display:flex;flex-direction:column;margin:0!important;padding:0!important}
#ed .edpreviewgroup .edpreview{flex:1 1 0;height:auto!important;min-height:0!important}
#ed .edtransport{flex:0 0 auto}
#ed #edStatus{min-height:0;margin:0;font-size:10px;max-height:24px;overflow:auto}
#ed .edsettingswrap{flex:0 1 auto;max-height:25dvh!important;overflow:auto!important;overscroll-behavior:contain!important}
#ed .edsettingswrap .edpanel{margin:0!important;padding:5px!important}
#ed .edclosepanel{min-height:28px!important;padding:2px!important}
#ed #edTools{margin:0!important;padding:3px!important;position:relative!important;bottom:auto!important}
#ed .edfoot{display:none}
#ed.ed-expanded .edworkspace,#ed.ed-expanded #edTools,#ed.ed-expanded .edsettingswrap{display:none!important}
#ed #edResultPanel:not([hidden]){position:absolute;inset:10% 8px auto;max-height:80dvh;overflow:auto;z-index:30}
}
</style>"""
_DK411_JS += r"""
(()=>{
 const root=document.getElementById('ed'),tools=document.getElementById('edTools'),quick=root?.querySelector('.edquick'),expand=document.getElementById('edExpand'),transport=root?.querySelector('.edtransport');
 if(!tools||!quick||!expand||!transport)return;
 transport.append(expand);
 const buttons=[...quick.querySelectorAll('button'),...tools.querySelectorAll('button')];
 const used=new Set();
 for(const label of ['Böl','Sil','Metin','Ses','Efekt','Animasyon','Medya','Bindirme','Düzenle','Altyazı','AI Araç','Format']){
 const b=buttons.find(x=>!used.has(x)&&!x.hidden&&(x.getAttribute('aria-label')===label||x.textContent.trim()===label));
 if(b){used.add(b);tools.append(b);if(b.dataset.tab)b.addEventListener('click',()=>root.classList.add('ed-controls-open'))}
 }
 for(const b of buttons)if(!used.has(b)&&!b.hidden){tools.append(b)}
 // Keep the isolated preview banner from consuming editor space.
 const banner=root.previousElementSibling;if(banner?.tagName==='P'&&banner.textContent.includes('bağımsız editör'))banner.hidden=true;
})();
"""

# Stage 5: text transforms and timed animations in the shared preview/export renderer.
_DK411_HTML = _DK411_HTML.replace('</select></div></div><p>Metnin başlangıcını zaman çizelgesinde taşıyabilirsin.</p>', '</select></div></div><p>Metnin başlangıcını zaman çizelgesinde taşıyabilirsin.</p>',1)
_DK411_JS = _DK411_JS.replace("if(settings.text&&t>=layerStart('text')){const y=settings.pos==='top'?h*.12:settings.pos==='center'?h*.5:h*.87,fs=Math.round(w*settings.size);ctx.font=`bold ${fs}px system-ui`;ctx.textAlign='center';ctx.textBaseline='middle';ctx.lineWidth=Math.max(2,fs*.12);ctx.strokeStyle='#000';ctx.fillStyle='#fff';ctx.strokeText(settings.text,w/2,y,w*.9);ctx.fillText(settings.text,w/2,y,w*.9)}",r"""if(settings.text&&t>=layerStart('text')&&t<=layerStart('text')+layerDuration('text')){const local=t-layerStart('text'),remaining=layerDuration('text')-local,span=Math.min(.6,layerDuration('text')/2),enter=clamp(local/Math.max(.01,span),0,1),exit=clamp(remaining/Math.max(.01,span),0,1);let x=(settings.textX??.5)*w,y=(settings.textY??(settings.pos==='top'?.12:settings.pos==='center'?.5:.87))*h,scale=1,alpha=1;const anim=settings.textAnim||'none',out=settings.textOut||'none';if(anim==='fade')alpha*=enter;if(anim==='slide')y+=(1-enter)*h*.15;if(anim==='zoom')scale*=.5+.5*enter;if(anim==='pulse')scale*=1+.08*Math.sin(local*8);if(out==='fade')alpha*=exit;if(out==='slide')y-=(1-exit)*h*.15;if(out==='zoom')scale*=.5+.5*exit;const fs=Math.max(1,Math.round(w*settings.size*scale));ctx.save();ctx.globalAlpha=alpha;ctx.font=`bold ${fs}px system-ui`;ctx.textAlign='center';ctx.textBaseline='middle';ctx.lineWidth=Math.max(2,fs*.12);ctx.strokeStyle='#000';ctx.fillStyle='#fff';ctx.strokeText(settings.text,x,y,w*.9);ctx.fillText(settings.text,x,y,w*.9);ctx.restore()}""",1)
_DK411_JS = _DK411_JS.replace("function layerDuration(key){if(key==='music'", "function layerDuration(key){if(key==='text')return Math.max(0,Math.min(total()-layerStart('text'),settings.textLength??total()));if(key==='music'",1)
_DK411_JS = _DK411_JS.replace("settings.text=$('edText').value;draw(time);timelineRefresh()", "settings.text=$('edText').value;if(settings.text&&(time<layerStart('text')||time>layerStart('text')+layerDuration('text')))time=layerStart('text');draw(time);timelineRefresh();clock()",1)
_DK411_JS = _DK411_JS.replace("settings[key]=num?Number(v):v;if(key==='quality')", "settings[key]=num?Number(v):v;if(key==='pos')delete settings.textY;if(key==='quality')",1)
_DK411_JS = _DK411_JS.replace("function selectTab(tab){",r"""function selectTab(tab){root.dataset.edTab=tab;""",1)
_DK411_JS = _DK411_JS.replace("function selectTab(tab){root.dataset.edTab=tab;",r"""function selectTab(tab){root.dataset.edTab=tab;""",1)
_DK411_JS = _DK411_JS.replace("let textBefore=null;",r"""let textBefore=null;
const textPanel=root.querySelector('[data-panel=text]');
const textExtra=document.createElement('div');textExtra.innerHTML='<div class="edgrid"><div><label for="edTextAnim">Giriş / hareket</label><select id="edTextAnim"><option value="none">Yok</option><option value="fade">Belirme</option><option value="slide">Kayma</option><option value="zoom">Yakınlaşma</option><option value="pulse">Nabız</option></select></div><div><label for="edTextOut">Çıkış</label><select id="edTextOut"><option value="none">Yok</option><option value="fade">Solma</option><option value="slide">Kayma</option><option value="zoom">Küçülme</option></select></div></div><label for="edTextLength">Metin süresi (sn)</label><input id="edTextLength" type="number" min=".25" max="30" step=".25" placeholder="Video sonuna kadar">';
textPanel.append(textExtra);
for(const [id,key] of [['edTextAnim','textAnim'],['edTextOut','textOut'],['edTextLength','textLength']])$(id).onchange=()=>{mutate(()=>{settings[key]=id==='edTextLength'?($(id).value?clamp(Number($(id).value)||.25,.25,30):null):$(id).value});};
const textPointers=new Map();let textGesture=null;
function textCenter(){return {x:settings.textX??.5,y:settings.textY??(settings.pos==='top'?.12:settings.pos==='center'?.5:.87)}}
function textDistance(){const [a,b]=textPointers.values();return a&&b?Math.max(1,Math.hypot(a.x-b.x,a.y-b.y)):1}
cv.addEventListener('pointerdown',e=>{if(root.dataset.edTab!=='text'||!settings.text||busy||playing||loading||!clips.length||time<layerStart('text')||time>layerStart('text')+layerDuration('text'))return;const r=cv.getBoundingClientRect(),p=textCenter();if(!textGesture){const fs=settings.size*r.width;ctx.save();ctx.font='bold '+Math.round(cv.width*settings.size)+'px system-ui';const tw=Math.min(r.width*.9,ctx.measureText(settings.text).width*r.width/cv.width);ctx.restore();if(Math.abs(e.clientX-r.left-p.x*r.width)>tw/2+24||Math.abs(e.clientY-r.top-p.y*r.height)>fs/2+24)return;textGesture={before:snap(),x:e.clientX,y:e.clientY,center:p,size:settings.size,moved:false}}e.preventDefault();cv.setPointerCapture(e.pointerId);textPointers.set(e.pointerId,{x:e.clientX,y:e.clientY});if(textPointers.size===2){textGesture.distance=textDistance();textGesture.size=settings.size}},true);
cv.addEventListener('pointermove',e=>{if(!textGesture||!textPointers.has(e.pointerId))return;e.preventDefault();textPointers.set(e.pointerId,{x:e.clientX,y:e.clientY});const g=textGesture,r=cv.getBoundingClientRect();if(textPointers.size===2){settings.size=clamp(g.size*textDistance()/g.distance,.02,.3);g.moved=true}else if(textPointers.size===1){settings.textX=clamp(g.center.x+(e.clientX-g.x)/r.width,.05,.95);settings.textY=clamp(g.center.y+(e.clientY-g.y)/r.height,.05,.95);g.moved=true}draw(time)},true);
function endTextGesture(e){if(!textGesture||!textPointers.has(e.pointerId))return;textPointers.delete(e.pointerId);const g=textGesture;if(textPointers.size){const p=textPointers.values().next().value;g.x=p.x;g.y=p.y;g.center=textCenter();g.size=settings.size;return}textGesture=null;if(g.moved){past.push(g.before);if(past.length>25)past.shift();future=[];refresh();draw(time)}}
cv.addEventListener('pointerup',endTextGesture,true);cv.addEventListener('pointercancel',endTextGesture,true);
""",1)
_DK411_JS = _DK411_JS.replace("$('edTextSize').value=settings.size;",r"""if(![...$('edTextSize').options].some(o=>Number(o.value)===settings.size)){const custom=$('edTextSize').querySelector('option[data-custom]')||document.createElement('option');custom.dataset.custom='1';custom.value=String(settings.size);custom.textContent='Özel';$('edTextSize').append(custom)}$('edTextSize').value=settings.size;for(const [id,key,def] of [['edTextAnim','textAnim','none'],['edTextOut','textOut','none'],['edTextLength','textLength','']]){const el=$(id);if(el){el.value=settings[key]??def;el.disabled=busy||playing||loading}}""",1)
_DK411_HTML += '<style>#ed[data-ed-tab=text] #edCanvas{touch-action:none!important;cursor:move}#ed #edTextLane button{touch-action:none!important}</style>'

# Stage 5: direct text removal handle, UI-only (never exported).
_DK411_JS = _DK411_JS.replace("function textDistance(){",r"""const textRemove=document.createElement('button');textRemove.type='button';textRemove.id='edTextRemoveHandle';textRemove.textContent='×';textRemove.setAttribute('aria-label','Seçili metni sil');textRemove.hidden=true;cv.parentElement.append(textRemove);
function syncTextRemove(){const visible=root.dataset.edTab==='text'&&root.classList.contains('ed-controls-open')&&!!settings.text&&!!clips.length&&!busy&&!playing&&!loading&&time>=layerStart('text')&&time<=layerStart('text')+layerDuration('text');textRemove.hidden=!visible;if(!visible)return;const r=cv.getBoundingClientRect(),v=cv.parentElement.getBoundingClientRect(),p=textCenter(),fs=settings.size*r.width;ctx.save();ctx.font='bold '+Math.round(cv.width*settings.size)+'px system-ui';const tw=Math.min(r.width*.9,ctx.measureText(settings.text).width*r.width/cv.width);ctx.restore();textRemove.style.left=clamp(r.left-v.left+p.x*r.width+tw/2+4,r.left-v.left+12,r.right-v.left-12)+'px';textRemove.style.top=clamp(r.top-v.top+p.y*r.height-fs/2-6,r.top-v.top+12,r.bottom-v.top-12)+'px'}
textRemove.addEventListener('pointerdown',e=>e.stopPropagation());textRemove.onclick=e=>{e.stopPropagation();if(busy||playing||loading)return;textBefore=null;mutate(()=>{settings.text='';settings.textAt=0;settings.textLength=null;delete settings.textX;delete settings.textY});syncTextRemove()};
new MutationObserver(syncTextRemove).observe(root,{attributes:true,attributeFilter:['class','data-ed-tab']});if(window.ResizeObserver)new ResizeObserver(syncTextRemove).observe(cv);
function textDistance(){""",1)
_DK411_JS = _DK411_JS.replace("function draw(t){", "function draw(t){queueMicrotask(syncTextRemove);",1)
_DK411_HTML += '<style>#ed #edTextRemoveHandle{position:absolute!important;z-index:8!important;transform:translate(-50%,-50%);width:25px!important;height:25px!important;min-height:25px!important;padding:0!important;border-radius:50%!important;background:#202025!important;border:1px solid #eee!important;color:#fff!important;font-size:20px;line-height:21px;touch-action:manipulation}</style>'

# Stage 5 correction: single fullscreen control and reliable two-finger text gestures.
_DK411_HTML += r"""<style>
#ed .edtrackhead{display:none!important}
#ed[data-ed-tab=text] #edViewport,#ed[data-ed-tab=text] #edCanvas{touch-action:none!important}
</style>"""
_DK411_JS = _DK411_JS.replace("cv.addEventListener('pointerdown',e=>{if(root.dataset.edTab", "cv.parentElement.addEventListener('pointerdown',e=>{if(e.target.closest('button')||root.dataset.edTab",1)
_DK411_JS = _DK411_JS.replace("if(Math.abs(e.clientX-r.left-p.x*r.width)>tw/2+24||Math.abs(e.clientY-r.top-p.y*r.height)>fs/2+24)return;", "if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)return;",1)
_DK411_JS = _DK411_JS.replace("e.preventDefault();cv.setPointerCapture(e.pointerId);textPointers.set", "e.preventDefault();e.stopPropagation();cv.parentElement.setPointerCapture(e.pointerId);textPointers.set",1)
_DK411_JS = _DK411_JS.replace("cv.addEventListener('pointermove',e=>{if(!textGesture", "cv.parentElement.addEventListener('pointermove',e=>{if(!textGesture",1)
_DK411_JS = _DK411_JS.replace("cv.addEventListener('pointerup',endTextGesture,true);cv.addEventListener('pointercancel',endTextGesture,true);", "cv.parentElement.addEventListener('pointerup',endTextGesture,true);cv.parentElement.addEventListener('pointercancel',endTextGesture,true);",1)

# Stage 5: visible selection bounds and unobstructed text editing.
_DK411_JS = _DK411_JS.replace("function syncTextRemove(){",r"""const textOutline=document.createElement('div');textOutline.id='edTextOutline';textOutline.hidden=true;cv.parentElement.insertBefore(textOutline,textRemove);
function syncTextRemove(){""",1)
_DK411_JS = _DK411_JS.replace("textRemove.hidden=!visible;if(!visible)return;", "textRemove.hidden=!visible;textOutline.hidden=!visible;if(!visible)return;",1)
_DK411_JS = _DK411_JS.replace("ctx.restore();textRemove.style.left=",r"""ctx.restore();const left=r.left-v.left+p.x*r.width,top=r.top-v.top+p.y*r.height;Object.assign(textOutline.style,{left:left+'px',top:top+'px',width:Math.max(24,tw+12)+'px',height:Math.max(22,fs+12)+'px'});textRemove.style.left=""",1)
_DK411_HTML += r"""<style>
#ed #edTextOutline{position:absolute;z-index:6;pointer-events:none;transform:translate(-50%,-50%);border:1px dashed #e5caff;box-shadow:0 0 2px #151019;box-sizing:border-box}
#ed[data-ed-tab=text].ed-controls-open #edCenterPlay{display:none!important}
@media(max-width:600px) and (orientation:portrait){
#ed .edpreviewgroup{flex:1 0 0;min-height:calc(37dvh + 34px)!important}
#ed .edworkspace{flex:0 1 auto;min-height:0;overflow-y:auto}
#ed .edsettingswrap{flex:0 1 auto;min-height:0;max-height:22dvh!important}
#ed .edsettingswrap textarea#edText{height:40px!important;min-height:40px!important}
#ed .edsettingswrap .edpanel label{margin:2px 0!important}
#ed.ed-expanded .edpreviewgroup{min-height:0!important}
}
</style>"""

# Approved reference plan: fixed preview, contextual single toolbar, compact text panel,
# selection handles, independent text segments, styles, templates, animation and export.
# This increment implements the panel, styles, rotation and contextual text toolbar.
_DK411_JS = _DK411_JS.replace("ctx.globalAlpha=alpha;ctx.font=`bold ${fs}px system-ui`;ctx.textAlign='center';ctx.textBaseline='middle';ctx.lineWidth=Math.max(2,fs*.12);ctx.strokeStyle='#000';ctx.fillStyle='#fff';ctx.strokeText(settings.text,x,y,w*.9);ctx.fillText(settings.text,x,y,w*.9);",r"""ctx.globalAlpha=alpha;ctx.translate(x,y);ctx.rotate((settings.textRotation||0)*Math.PI/180);ctx.font=(settings.textWeight||'bold')+' '+fs+'px '+(settings.textFont||'system-ui');ctx.textAlign='center';ctx.textBaseline='middle';ctx.lineWidth=Math.max(1,fs*.12);ctx.strokeStyle=settings.textStroke||'#000';ctx.fillStyle=settings.textColor||'#fff';if(settings.textEffect==='glow'){ctx.shadowColor=settings.textColor||'#fff';ctx.shadowBlur=fs*.35}else if(settings.textEffect==='shadow'){ctx.shadowColor='#000';ctx.shadowBlur=fs*.15;ctx.shadowOffsetY=fs*.12}if(settings.textEffect!=='plain')ctx.strokeText(settings.text,0,0,w*.9);ctx.fillText(settings.text,0,0,w*.9);""",1)
_DK411_JS = _DK411_JS.replace("textPanel.append(textExtra);",r"""textPanel.append(textExtra);
const textOptions=document.createElement('div');textOptions.innerHTML='<div class="edTextTabs"><button type="button" data-text-tab="style">Stiller</button><button type="button" data-text-tab="font">Yazı tipleri</button><button type="button" data-text-tab="effect">Efektler</button><button type="button" data-text-tab="anim">Animasyon</button><button type="button" data-text-tab="timing">Süre</button></div><div data-text-page="style" class="edgrid"><div><label>Renk</label><input id="edTextColor" type="color" value="#ffffff"></div><div><label>Kalınlık</label><select id="edTextWeight"><option value="bold">Kalın</option><option value="normal">Normal</option></select></div></div><div data-text-page="font" hidden><select id="edTextFont"><option value="system-ui">Standart</option><option value="serif">Klasik</option><option value="monospace">Daktilo</option><option value="cursive">El yazısı</option></select></div><div data-text-page="effect" hidden><select id="edTextEffect"><option value="outline">Kenarlık</option><option value="plain">Sade</option><option value="shadow">Gölge</option><option value="glow">Parlama</option></select></div><div data-text-page="anim" hidden></div><div data-text-page="timing" hidden></div>';
textPanel.insertBefore(textOptions,textExtra);
textOptions.querySelector('[data-text-page=anim]').append(textExtra.firstElementChild);
while(textExtra.firstChild)textOptions.querySelector('[data-text-page=timing]').append(textExtra.firstChild);
textExtra.remove();
for(const b of textOptions.querySelectorAll('[data-text-tab]'))b.onclick=()=>{for(const p of textOptions.querySelectorAll('[data-text-page]'))p.hidden=p.dataset.textPage!==b.dataset.textTab;for(const x of textOptions.querySelectorAll('[data-text-tab]'))x.setAttribute('aria-pressed',String(x===b))};
for(const [id,key] of [['edTextColor','textColor'],['edTextWeight','textWeight'],['edTextFont','textFont'],['edTextEffect','textEffect']])$(id).onchange=()=>mutate(()=>{settings[key]=$(id).value});
const textConfirm=document.createElement('button');textConfirm.type='button';textConfirm.textContent='✓';textConfirm.id='edTextConfirm';textConfirm.setAttribute('aria-label','Metni onayla');$('edText').after(textConfirm);textConfirm.onclick=()=>{$('edText').blur();root.classList.remove('ed-controls-open');draw(time)};
""",1)
_DK411_JS = _DK411_JS.replace("function textDistance(){",r"""const textRotate=document.createElement('button');textRotate.type='button';textRotate.id='edTextRotate';textRotate.textContent='↻';textRotate.hidden=true;textRotate.setAttribute('aria-label','Metni döndür');cv.parentElement.append(textRotate);
let rotateDrag=null;
textRotate.addEventListener('pointerdown',e=>{if(busy||playing||loading)return;e.preventDefault();e.stopPropagation();const r=cv.getBoundingClientRect(),p=textCenter(),x=r.left+p.x*r.width,y=r.top+p.y*r.height;rotateDrag={id:e.pointerId,x,y,angle:Math.atan2(e.clientY-y,e.clientX-x),start:settings.textRotation||0,before:snap()};textRotate.setPointerCapture(e.pointerId)});
textRotate.addEventListener('pointermove',e=>{const g=rotateDrag;if(!g||g.id!==e.pointerId)return;settings.textRotation=Math.round((g.start+(Math.atan2(e.clientY-g.y,e.clientX-g.x)-g.angle)*180/Math.PI+540)%360-180);draw(time)});
function finishRotate(e){if(!rotateDrag||rotateDrag.id!==e.pointerId)return;past.push(rotateDrag.before);if(past.length>25)past.shift();future=[];rotateDrag=null;refresh();draw(time)}
textRotate.addEventListener('pointerup',finishRotate);textRotate.addEventListener('pointercancel',finishRotate);
function textDistance(){""",1)
_DK411_JS = _DK411_JS.replace("textOutline.hidden=!visible;if(!visible)return;", "textOutline.hidden=!visible;textRotate.hidden=!visible;if(!visible)return;",1)
_DK411_JS = _DK411_JS.replace("height:Math.max(22,fs+12)+'px'});textRemove.style.left=", "height:Math.max(22,fs+12)+'px',transform:'translate(-50%,-50%) rotate('+(settings.textRotation||0)+'deg)'});textRotate.style.left=clamp(left-tw/2-4,r.left-v.left+12,r.right-v.left-12)+'px';textRotate.style.top=clamp(top+fs/2+6,r.top-v.top+12,r.bottom-v.top-12)+'px';textRemove.style.left=",1)
_DK411_JS = _DK411_JS.replace("ctx.font='bold '+Math.round(cv.width*settings.size)+'px system-ui';", "ctx.font=(settings.textWeight||'bold')+' '+Math.round(cv.width*settings.size)+'px '+(settings.textFont||'system-ui');")
_DK411_HTML += r"""<style>
#ed #edCenterPlay{display:none!important}
#ed .edTextTabs{display:flex;overflow-x:auto;gap:4px;scrollbar-width:none}
#ed .edTextTabs button{flex:0 0 auto;white-space:nowrap;min-height:29px!important;font-size:11px;padding:4px 7px!important}
#ed .edTextTabs button[aria-pressed=true]{border-color:#b58cff!important}
#ed [data-panel=text]{position:relative}
#ed #edText{width:calc(100% - 39px)!important}
#ed #edTextConfirm{vertical-align:top;width:34px;min-height:34px!important;padding:3px!important;margin-left:3px!important}
#ed #edTextRotate{position:absolute!important;z-index:8!important;transform:translate(-50%,-50%);width:25px!important;height:25px!important;min-height:25px!important;padding:0!important;border-radius:50%!important;background:#202025!important;border:1px solid #eee!important;color:white!important;touch-action:none}
</style>"""

# Stage 5 follow-up: contextual toolbar, text templates, resize handle and alignment.
_DK411_JS = _DK411_JS.replace("const textPointers=new Map();",r"""const templatePage=document.createElement('div');templatePage.dataset.textPage='templates';templatePage.hidden=true;
const templateTab=document.createElement('button');templateTab.type='button';templateTab.textContent='Şablonlar';templateTab.dataset.textTab='templates';textOptions.querySelector('.edTextTabs').prepend(templateTab);textOptions.append(templatePage);
templateTab.onclick=()=>{for(const p of textOptions.querySelectorAll('[data-text-page]'))p.hidden=p!==templatePage;for(const x of textOptions.querySelectorAll('[data-text-tab]'))x.setAttribute('aria-pressed',String(x===templateTab))};
for(const [label,color,font,effect] of [['Klasik','#ffffff','serif','outline'],['Neon','#d4a8ff','system-ui','glow'],['Minimal','#ffffff','system-ui','plain'],['Altın','#ffd477','serif','shadow']]){const b=document.createElement('button');b.type='button';b.textContent=label;b.style.fontFamily=font;b.style.setProperty('color',color,'important');b.onclick=()=>mutate(()=>{settings.textColor=color;settings.textFont=font;settings.textEffect=effect});templatePage.append(b)}
const textPointers=new Map();""",1)
_DK411_JS = _DK411_JS.replace("function textDistance(){",r"""const textScale=document.createElement('button');textScale.type='button';textScale.id='edTextScale';textScale.textContent='⤢';textScale.hidden=true;textScale.setAttribute('aria-label','Metni köşeden boyutlandır');cv.parentElement.append(textScale);
let scaleDrag=null;
textScale.addEventListener('pointerdown',e=>{if(busy||playing||loading)return;e.preventDefault();e.stopPropagation();const r=cv.getBoundingClientRect(),p=textCenter(),x=r.left+p.x*r.width,y=r.top+p.y*r.height;scaleDrag={id:e.pointerId,x,y,d:Math.max(1,Math.hypot(e.clientX-x,e.clientY-y)),size:settings.size,before:snap()};textScale.setPointerCapture(e.pointerId)});
textScale.addEventListener('pointermove',e=>{const g=scaleDrag;if(!g||g.id!==e.pointerId)return;settings.size=clamp(g.size*Math.hypot(e.clientX-g.x,e.clientY-g.y)/g.d,.02,.3);draw(time)});
function finishScale(e){if(!scaleDrag||scaleDrag.id!==e.pointerId)return;past.push(scaleDrag.before);if(past.length>25)past.shift();future=[];scaleDrag=null;refresh();draw(time)}
textScale.addEventListener('pointerup',finishScale);textScale.addEventListener('pointercancel',finishScale);
function textDistance(){""",1)
_DK411_JS = _DK411_JS.replace("textRotate.hidden=!visible;if(!visible)return;", "textRotate.hidden=!visible;textScale.hidden=!visible;if(!visible)return;",1)
_DK411_JS = _DK411_JS.replace("textRemove.style.left=clamp(", "textScale.style.left=clamp(left+tw/2+4,r.left-v.left+12,r.right-v.left-12)+'px';textScale.style.top=clamp(top+fs/2+6,r.top-v.top+12,r.bottom-v.top-12)+'px';textRemove.style.left=clamp(",1)
_DK411_JS = _DK411_JS.replace("g.moved=true}draw(time)},true);", "g.moved=true;if(Math.abs(settings.textX-.5)<.025)settings.textX=.5;if(Math.abs(settings.textY-.5)<.025)settings.textY=.5}draw(time)},true);",1)
_DK411_HTML += r"""<style>
#ed #edTextScale{position:absolute!important;z-index:8!important;transform:translate(-50%,-50%);width:25px!important;height:25px!important;min-height:25px!important;padding:0!important;border-radius:50%!important;background:#202025!important;border:1px solid #eee!important;color:#fff!important;touch-action:none}
#ed [data-text-page=templates]:not([hidden]){display:flex;overflow-x:auto;gap:4px}
#ed #edTools[data-context=text] button:not([data-text-context]){display:none!important}
#ed #edTools:not([data-context=text]) button[data-text-context]{display:none!important}
</style>"""
_DK411_JS += r"""
(()=>{
const root=document.getElementById('ed'),tools=document.getElementById('edTools');if(!root||!tools)return;
const make=(label,action)=>{const b=document.createElement('button');b.type='button';b.dataset.textContext='1';b.textContent=label;b.onclick=action;tools.append(b)};
make('‹ Geri',()=>{root.classList.remove('ed-controls-open');root.dataset.edTab='clip';tools.dataset.context='';});
make('Metin',()=>{root.classList.add('ed-controls-open');document.getElementById('edText').focus()});
for(const [label,tab] of [['Stil','style'],['Yazı tipi','font'],['Efekt','effect'],['Animasyon','anim'],['Süre','timing'],['Şablon','templates']])make(label,()=>{root.classList.add('ed-controls-open');root.querySelector('[data-text-tab='+tab+']')?.click()});
const sync=()=>{tools.dataset.context=root.dataset.edTab==='text'?'text':''};
new MutationObserver(sync).observe(root,{attributes:true,attributeFilter:['data-ed-tab']});sync();
})();
"""

# Reference interaction: text editor replaces the lower workspace temporarily,
# confirmation returns to timeline with selected text controls intact.
_DK411_JS = _DK411_JS.replace("textConfirm.onclick=()=>{$('edText').blur();root.classList.remove('ed-controls-open');draw(time)}", "textConfirm.onclick=()=>{$('edText').blur();root.classList.remove('ed-controls-open');draw(time)}",1)
_DK411_JS = _DK411_JS.replace("root.dataset.edTab=tab;for(const p", "if(tab==='text'&&!clips.length){status('Önce medya ekle.');return}root.dataset.edTab=tab;for(const p",1)
_DK411_JS = _DK411_JS.replace("root.dataset.edTab==='text'&&root.classList.contains('ed-controls-open')&&!!settings.text", "root.dataset.edTab==='text'&&!!settings.text",1)
_DK411_HTML += r"""<style>
#ed .edclosepanel{display:none!important}
#ed[data-ed-tab=text] [data-panel=text]>label[for=edText],#ed[data-ed-tab=text] [data-panel=text]>p,#ed[data-ed-tab=text] [data-panel=text]>.edgrid{display:none!important}
#ed[data-ed-tab=text] .edsettingswrap{flex:0 1 auto;min-height:0}
#ed .edTextTabs{margin:5px 0}
#ed #edTools[data-context=text] button[data-text-context]{display:flex!important;flex-direction:column;align-items:center;justify-content:center;gap:3px}
#ed #edTools[data-context=text] button[data-text-context] svg{width:21px;height:21px}
#ed[data-ed-tab=text].ed-controls-open .edworkspace,#ed[data-ed-tab=text].ed-controls-open #edTools{display:none!important}
#ed[data-ed-tab=text].ed-controls-open .edsettingswrap{flex:0 1 40%;max-height:40dvh!important;overflow:auto!important}
#ed[data-ed-tab=text].ed-controls-open .edpreviewgroup{min-height:0!important;flex:1 1 0}
#ed[data-ed-tab=text] [data-text-page=templates]:not([hidden]){display:grid!important;grid-template-columns:repeat(3,minmax(0,1fr));gap:5px}
#ed[data-ed-tab=text] [data-text-page=templates] button{min-height:54px!important;font-size:15px}
</style>"""
_DK411_JS += r"""
(()=>{
const root=document.getElementById('ed'),tools=document.getElementById('edTools'),track=document.getElementById('edTrack'),panel=root?.querySelector('[data-panel=text]');if(!root||!tools||!track||!panel)return;
const input=document.getElementById('edText'),confirm=document.getElementById('edTextConfirm');
const icons=['M15 5l-7 7 7 7','M4 5h16M12 5v14M8 19h8','M4 18l6-12 6 12M7 13h6','M4 19l7-14 7 14M7 14h8','M12 3l2 6 6 3-6 2-2 7-2-7-7-2 7-3z','M6 4l14 8-14 8z','M12 6v6l4 2M12 2a10 10 0 1 0 0 20 10 10 0 1 0 0-20','M3 3h8v8H3zM13 3h8v8h-8zM3 13h8v8H3zM13 13h8v8h-8z'];
[...tools.querySelectorAll('[data-text-context]')].forEach((b,i)=>{const label=b.textContent;b.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="'+icons[i]+'"/></svg><small></small>';b.querySelector('small').textContent=label});
const sync=()=>{const empty=!track.querySelector('.edclip');const text=tools.querySelector('[data-tab=text]');if(text)text.disabled=empty;if(empty&&root.dataset.edTab==='text'){root.dataset.edTab='clip';root.classList.remove('ed-controls-open')}};
new MutationObserver(sync).observe(track,{childList:true});sync();
const activate=()=>{if(root.dataset.edTab==='text'&&root.classList.contains('ed-controls-open')){if(!input.value)panel.querySelector('[data-text-tab=templates]')?.click()}};
new MutationObserver(activate).observe(root,{attributes:true,attributeFilter:['class']});
root.addEventListener('click',e=>{const b=e.target.closest('#edTextLane button');if(b){root.classList.remove('ed-controls-open');root.dataset.edTab='text'}});
})();
"""

# Stage 5 test 26: capture text-lane drag before generic timeline gestures.
_DK411_JS = _DK411_JS.replace("function soundBegin(e){",r"""let textLaneDrag=null;
function textLaneBegin(e){const b=e.target.closest('#edTextLane button');if(!b||b.disabled||busy||loading||playing||textLaneDrag||e.button!==0)return;e.preventDefault();e.stopImmediatePropagation();pinchView.setPointerCapture(e.pointerId);textLaneDrag={id:e.pointerId,b,x:e.clientX,scroll:pinchView.scrollLeft,at:layerStart('text'),length:layerDuration('text'),next:layerStart('text'),moved:false}}
function textLaneMove(e){const g=textLaneDrag;if(!g||g.id!==e.pointerId)return;e.preventDefault();e.stopImmediatePropagation();const dx=e.clientX-g.x+pinchView.scrollLeft-g.scroll;if(Math.abs(dx)>4)g.moved=true;if(!g.moved)return;g.next=clamp(g.at+dx/pixelsPerSecond,0,Math.max(0,total()-g.length));g.b.style.left=(g.next*pixelsPerSecond)+'px'}
function textLaneEnd(e){const g=textLaneDrag;if(!g||g.id!==e.pointerId)return;e.preventDefault();e.stopImmediatePropagation();textLaneDrag=null;pinchSuppress=performance.now()+400;if(e.type!=='pointerup'){refresh();return}if(!g.moved){g.b.click();return}mutate(()=>{settings.textAt=g.next;settings.textLength=g.length});scrub(time)}
pinchView.addEventListener('pointerdown',textLaneBegin,true);pinchView.addEventListener('pointermove',textLaneMove,true);pinchView.addEventListener('pointerup',textLaneEnd,true);pinchView.addEventListener('pointercancel',textLaneEnd,true);
function soundBegin(e){""",1)
# A newly inserted text defaults to a movable three-second segment.
_DK411_JS = _DK411_JS.replace("settings.text=$('edText').value;if(settings.text", "const wasEmpty=!settings.text;settings.text=$('edText').value;if(wasEmpty&&settings.text){settings.textAt=clamp(time,0,Math.max(0,total()-.25));settings.textLength=Math.min(3,total()-settings.textAt)}if(settings.text",1)
_DK411_HTML += '<style>#ed #edTextLane button{cursor:grab;touch-action:none!important}#ed #edTextLane button:active{cursor:grabbing}</style>'

# Text editor: cancel on the left, confirm on the right, centered new text.
_DK411_JS = _DK411_JS.replace("if(wasEmpty&&settings.text){settings.textAt=", "if(wasEmpty&&settings.text){settings.pos='center';settings.textX=.5;settings.textY=.5;settings.textAt=",1)
_DK411_JS = _DK411_JS.replace("const textConfirm=document.createElement('button');",r"""let textSession=null;
const textCancel=document.createElement('button');textCancel.type='button';textCancel.id='edTextCancel';textCancel.textContent='×';textCancel.setAttribute('aria-label','Metin düzenlemesini iptal et');$('edText').before(textCancel);
new MutationObserver(()=>{const open=root.dataset.edTab==='text'&&root.classList.contains('ed-controls-open');if(open&&textSession===null)textSession={snapshot:snap(),past:past.slice(),future:future.slice()};else if(!open)textSession=null}).observe(root,{attributes:true,attributeFilter:['class','data-ed-tab']});
textCancel.onclick=()=>{const s=textSession;textBefore=null;$('edText').blur();root.classList.remove('ed-controls-open');if(s){past=s.past;future=s.future;restore(s.snapshot);scrub(time)}textSession=null};
const textConfirm=document.createElement('button');""",1)
_DK411_HTML += r"""<style>
#ed #edText{width:calc(100% - 80px)!important;vertical-align:top}
#ed #edTextCancel,#ed #edTextConfirm{width:34px!important;min-width:34px!important;height:36px!important;min-height:36px!important;padding:2px!important;vertical-align:top;font-size:21px!important}
#ed #edTextCancel{margin-right:3px!important}
</style>"""

# Compact inline dropdowns in the text editor; keep the native selects as state controls.
_DK411_HTML += r"""<style>
#ed .ed-inline-choice{position:relative;width:100%;min-width:0}
#ed .ed-inline-choice>button{width:100%;display:flex;align-items:center;justify-content:space-between;text-align:left;min-height:34px!important;padding:6px 9px!important}
#ed .ed-inline-options{max-height:min(116px,16dvh);overflow-y:auto;overscroll-behavior:contain;touch-action:pan-y;border:1px solid var(--edline);border-radius:7px;background:var(--edcard);margin-top:3px;scrollbar-width:thin}
#ed .ed-inline-options>button{display:flex;width:100%;align-items:center;justify-content:space-between;text-align:left;min-height:32px!important;padding:5px 9px!important;border:0!important;border-radius:0!important;background:transparent!important}
#ed .ed-inline-options>button[aria-selected=true]{background:#513579!important;color:#fff!important}
#ed .ed-inline-choice select{display:none!important}
</style>"""
_DK411_JS += r"""
(()=>{
 const root=document.getElementById('ed'),panel=root?.querySelector('[data-panel=text]');if(!panel)return;
 const widgets=[];
 function closeAll(except){for(const w of widgets)if(w!==except){w.list.hidden=true;w.trigger.setAttribute('aria-expanded','false')}}
 for(const sel of panel.querySelectorAll('select')){
 const wrap=document.createElement('div');wrap.className='ed-inline-choice';sel.before(wrap);wrap.append(sel);
 const trigger=document.createElement('button');trigger.type='button';trigger.setAttribute('aria-expanded','false');trigger.setAttribute('aria-haspopup','listbox');
 const list=document.createElement('div');list.className='ed-inline-options';list.setAttribute('role','listbox');list.hidden=true;
 wrap.append(trigger,list);const w={trigger,list};widgets.push(w);
 const sync=()=>{trigger.textContent=(sel.selectedOptions[0]?.textContent||'Seç')+'  ⌄';trigger.disabled=sel.disabled;for(const b of list.children)b.setAttribute('aria-selected',String(b.dataset.value===sel.value))};
 const populate=()=>{list.replaceChildren();for(const option of sel.options){const b=document.createElement('button');b.type='button';b.dataset.value=option.value;b.setAttribute('role','option');b.textContent=option.textContent;b.disabled=option.disabled;if(sel.id==='edTextFont')b.style.fontFamily=option.value;b.onclick=()=>{sel.value=option.value;sel.dispatchEvent(new Event('change',{bubbles:true}));closeAll();sync()};list.append(b)}sync()};
 trigger.onclick=()=>{const open=list.hidden;closeAll(w);populate();list.hidden=!open;trigger.setAttribute('aria-expanded',String(open));if(open)requestAnimationFrame(()=>{const sc=root.querySelector('.edsettingswrap');if(sc){const bottom=list.getBoundingClientRect().bottom-sc.getBoundingClientRect().bottom;if(bottom>0)sc.scrollTop+=bottom}})};
 sel.addEventListener('change',sync);new MutationObserver(populate).observe(sel,{attributes:true,childList:true,subtree:true});populate();
 }
 panel.addEventListener('click',e=>{if(e.target.closest('[data-text-tab]'))closeAll()});
 new MutationObserver(()=>{if(!root.classList.contains('ed-controls-open'))closeAll();for(const w of widgets){const sel=w.trigger.parentElement.querySelector('select');w.trigger.textContent=(sel.selectedOptions[0]?.textContent||'Seç')+'  ⌄';w.trigger.disabled=sel.disabled}}).observe(root,{attributes:true,attributeFilter:['class','data-ed-tab']});
})();
"""

# Compact typography and a practical collection of text presets.
_DK411_JS = _DK411_JS.replace("['Altın','#ffd477','serif','shadow']]", "['Altın','#ffd477','serif','shadow'],['Retro','#ffb984','monospace','outline'],['Pastel','#f9c6df','system-ui','plain'],['Daktilo','#ffffff','monospace','plain'],['El yazısı','#f5e2ff','cursive','shadow'],['Gece','#a9bcff','system-ui','glow'],['Sinematik','#fff1c9','serif','shadow'],['Kırmızı','#ff6464','system-ui','outline'],['Buz','#a8eaff','system-ui','glow']]",1)
_DK411_JS = _DK411_JS.replace('<option value="cursive">El yazısı</option>', '<option value="cursive">El yazısı</option><option value="sans-serif">Sade</option><option value="Georgia, serif">Zarif</option><option value="Arial, sans-serif">Modern</option><option value="Courier New, monospace">Retro</option><option value="Times New Roman, serif">Geleneksel</option>',1)
_DK411_HTML += r"""<style>
#ed [data-panel=text]{font-size:12px!important;padding:7px!important}
#ed #edText{font-size:13px!important;min-height:36px!important;height:36px!important;line-height:1.3;padding:6px!important}
#ed .edTextTabs{gap:4px;margin:4px 0!important}
#ed .edTextTabs button{font-size:11px!important;min-height:30px!important;padding:4px 7px!important;font-weight:500}
#ed[data-ed-tab=text] [data-text-page=templates]:not([hidden]){grid-template-columns:repeat(4,minmax(0,1fr));gap:4px;max-height:145px;overflow-y:auto;overscroll-behavior:contain;touch-action:pan-y}
#ed[data-ed-tab=text] [data-text-page=templates] button{min-height:38px!important;height:38px!important;font-size:12px!important;padding:3px!important;font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#ed [data-panel=text] .ed-inline-choice>button,#ed [data-panel=text] .ed-inline-options>button{font-size:12px!important}
</style>"""

# Test 26: prioritize text gestures on the timeline before the generic capture handler.
_DK411_JS = _DK411_JS.replace("pinchView.addEventListener('pointerdown',e=>{if(e.pointerType", "pinchView.addEventListener('pointerdown',e=>{if(e.target.closest('#edTextLane button'))return;if(e.pointerType",1)
_DK411_JS = _DK411_JS.replace("textLaneDrag={id:e.pointerId,b,x:e.clientX", "editLane='text';root.dataset.edTab='text';root.classList.remove('ed-controls-open');b.setAttribute('aria-pressed','true');textLaneDrag={id:e.pointerId,b,x:e.clientX",1)
_DK411_JS = _DK411_JS.replace("if(!g.moved){g.b.click();return}mutate(()=>{settings.textAt=g.next;settings.textLength=g.length});scrub(time)", "if(!g.moved){refresh();draw(time);return}mutate(()=>{settings.textAt=g.next;settings.textLength=g.length});scrub(time)",1)
_DK411_JS = _DK411_JS.replace("const lane=$(id);lane.replaceChildren();", "const lane=$(id);lane.replaceChildren();",1)
_DK411_JS = _DK411_JS.replace("b.textContent=label;b.style.width", "b.textContent=label;if(key==='text')b.setAttribute('aria-pressed',String(editLane==='text'));b.style.width",1)
_DK411_HTML += r"""<style>
#ed #edTextLane button[aria-pressed=true]{outline:2px solid #fff!important;outline-offset:-2px!important;border-color:#fff!important}
#ed #edTextLane button{pointer-events:auto!important;touch-action:none!important}
</style>"""

# Stage 5 completion: selected text remains in the existing editable settings;
# other independent text layers are stored with the project and included in undo/export.
_DK411_JS = _DK411_JS.replace("function draw(t){queueMicrotask(syncTextRemove);", "function draw(t){queueMicrotask(syncTextRemove);",1)
_DK411_JS = _DK411_JS.replace("if(settings.text&&t>=layerStart('text')&&t<=layerStart('text')+layerDuration('text')){", "for(const layer of allTextLayers()){drawTextLayer(layer,t,w,h)} } function drawTextLayer(layer,t,w,h){const settings=layer;const at=clamp(Number(layer.textAt)||0,0,Math.max(0,total()-.25)),length=Math.max(0,Math.min(total()-at,layer.textLength??total()));if(settings.text&&t>=at&&t<=at+length){",1)
_DK411_JS = _DK411_JS.replace("const local=t-layerStart('text'),remaining=layerDuration('text')-local,span=Math.min(.6,layerDuration('text')/2)", "const local=t-at,remaining=length-local,span=Math.min(.6,length/2)",1)
# Remove the original draw function's closing brace only if necessary: the two
# closing braces now close the conditional and the extracted drawTextLayer.
_DK411_JS = _DK411_JS.replace("let textBefore=null;",r"""let textBefore=null;
function textKeys(s){return Object.fromEntries(Object.entries(s).filter(([k])=>k==='text'||k==='pos'||k==='size'||(k.startsWith('text')&&k!=='textOthers'&&k!=='textId')))}
function allTextLayers(){return [...(settings.textOthers||[]),...(settings.text?[{...textKeys(settings),textId:settings.textId||'current'}]:[])]}
function setCurrentText(layer){for(const k of Object.keys(textKeys(settings)))delete settings[k];Object.assign(settings,{text:'',pos:'center',size:.055,textAt:0,textLength:null},textKeys(layer));settings.textId=layer.textId||String(Date.now())+'-'+Math.random().toString(36).slice(2)}
function chooseTextLayer(id){if(id===(settings.textId||'current'))return;const others=settings.textOthers||[],next=others.find(p=>p.textId===id);if(!next)return;settings.textOthers=others.filter(p=>p.textId!==id);if(settings.text)settings.textOthers.push({...textKeys(settings),textId:settings.textId||'current'});setCurrentText(next)}
function textAdd(){if(busy||playing||loading||!clips.length)return;mutate(()=>{if(settings.text)(settings.textOthers??=[]).push({...textKeys(settings),textId:settings.textId||'current'});setCurrentText({textId:String(Date.now())+'-'+Math.random().toString(36).slice(2),pos:'center',size:.055})});editLane='text';selectTab('text');root.classList.add('ed-controls-open');$('edText').focus()}
function textDuplicate(){if(!settings.text||busy||playing||loading)return;mutate(()=>{const copy={...textKeys(settings),textId:String(Date.now())+'-'+Math.random().toString(36).slice(2)};(settings.textOthers??=[]).push({...textKeys(settings),textId:settings.textId||'current'});setCurrentText(copy);settings.textX=clamp((settings.textX??.5)+.04,.05,.95);settings.textY=clamp((settings.textY??.5)+.04,.05,.95)});editLane='text'}
function textSplit(){if(!settings.text||busy||playing||loading)return;const at=layerStart('text'),len=layerDuration('text'),cut=time-at;if(cut<.25||len-cut<.25)return status('İmleci metin katmanının içine getir.');mutate(()=>{const next={...textKeys(settings),textId:String(Date.now())+'-'+Math.random().toString(36).slice(2),textAt:time,textLength:len-cut};settings.textLength=cut;(settings.textOthers??=[]).push({...textKeys(settings),textId:settings.textId||'current'});setCurrentText(next)});editLane='text'}
root.addEventListener('dk-text-add',textAdd);root.addEventListener('dk-text-copy',textDuplicate);root.addEventListener('dk-text-split',textSplit);
""",1)
# Replace only the text row after its existing refresh routine has built the lanes.
_DK411_JS = _DK411_JS.replace("addTrimHandles();timelineClock();",r"""renderTextLayers();addTrimHandles();timelineClock();""",1)
_DK411_JS = _DK411_JS.replace("function textLaneBegin(e){",r"""function renderTextLayers(){const lane=$('edTextLane');if(!lane)return;lane.replaceChildren();const layers=allTextLayers().sort((a,b)=>(a.textAt||0)-(b.textAt||0)),rows=[];for(const p of layers){const at=clamp(Number(p.textAt)||0,0,Math.max(0,total()-.25)),len=Math.max(0,Math.min(total()-at,p.textLength??total()));if(!len)continue;let row=rows.findIndex(end=>end<=at+.001);if(row<0)row=rows.length;rows[row]=at+len;const b=document.createElement('button');b.type='button';b.dataset.textId=p.textId;b.textContent=p.text;b.style.left=at*pixelsPerSecond+'px';b.style.width=Math.max(1,len*pixelsPerSecond)+'px';b.style.setProperty('top',(row*29+1)+'px','important');b.disabled=busy||playing||loading;const selected=editLane==='text'&&p.textId===(settings.textId||'current');b.setAttribute('aria-pressed',String(selected));if(selected){for(const side of ['left','right']){const h=document.createElement('span');h.className='edTextTrim';h.dataset.side=side;b.append(h)}}lane.append(b)}lane.style.setProperty('height',Math.max(30,rows.length*29)+'px','important')}
function textLaneBegin(e){""",1)
_DK411_JS = _DK411_JS.replace("editLane='text';root.dataset.edTab='text';root.classList.remove('ed-controls-open');b.setAttribute('aria-pressed','true');textLaneDrag=", "chooseTextLayer(b.dataset.textId||settings.textId||'current');editLane='text';root.dataset.edTab='text';root.classList.remove('ed-controls-open');for(const x of $('edTextLane').children)x.setAttribute('aria-pressed',String(x===b));textLaneDrag=",1)
_DK411_JS = _DK411_JS.replace("textLaneDrag={id:e.pointerId,b,x:e.clientX", "textLaneDrag={side:e.target.closest('.edTextTrim')?.dataset.side,id:e.pointerId,b,x:e.clientX",1)
_DK411_JS = _DK411_JS.replace("g.next=clamp(g.at+dx/pixelsPerSecond,0,Math.max(0,total()-g.length));g.b.style.left=(g.next*pixelsPerSecond)+'px'", "if(g.side==='left'){g.next=clamp(g.at+dx/pixelsPerSecond,0,g.at+g.length-.25);g.newLength=g.at+g.length-g.next}else if(g.side==='right'){g.next=g.at;g.newLength=clamp(g.length+dx/pixelsPerSecond,.25,total()-g.at)}else g.next=clamp(g.at+dx/pixelsPerSecond,0,Math.max(0,total()-g.length));g.b.style.left=(g.next*pixelsPerSecond)+'px';if(g.newLength!=null)g.b.style.width=g.newLength*pixelsPerSecond+'px'",1)
_DK411_JS = _DK411_JS.replace("settings.textAt=g.next;settings.textLength=g.length", "settings.textAt=g.next;settings.textLength=g.newLength??g.length",1)
_DK411_JS = _DK411_JS.replace("textRemove.hidden=!visible;textOutline.hidden=!visible;", "textRemove.hidden=!visible;textOutline.hidden=!visible;root.classList.toggle('ed-text-guides',visible);",1)
# Guides are DOM-only and must not be included in the video canvas.
_DK411_HTML += r"""<style>
#ed #edTextLane button .edTextTrim{position:absolute;top:0;bottom:0;width:10px;background:#fff;border-radius:2px;z-index:4;touch-action:none}
#ed #edTextLane button .edTextTrim[data-side=left]{left:0}
#ed #edTextLane button .edTextTrim[data-side=right]{right:0}
#ed .edTextGuides{position:absolute;pointer-events:none;z-index:4;display:none;border:1px dashed #ffffff60;box-sizing:border-box}
#ed.ed-text-guides .edTextGuides{display:block}
#ed .edTextGuides:before,#ed .edTextGuides:after{content:'';position:absolute;border-color:#ffffff45;border-style:dashed}
#ed .edTextGuides:before{left:50%;top:0;bottom:0;border-width:0 0 0 1px}
#ed .edTextGuides:after{top:50%;left:0;right:0;border-width:1px 0 0}
</style>"""
_DK411_JS += r"""
(()=>{const root=document.getElementById('ed'),tools=document.getElementById('edTools'),cv=document.getElementById('edCanvas');if(!root||!tools||!cv)return;
for(const [label,event] of [['＋ Metin','dk-text-add'],['Çoğalt','dk-text-copy'],['Böl','dk-text-split']]){const b=document.createElement('button');b.type='button';b.dataset.textContext='1';b.textContent=label;b.onclick=()=>root.dispatchEvent(new Event(event));tools.append(b)}
const guide=document.createElement('div');guide.className='edTextGuides';cv.parentElement.append(guide);const sync=()=>{const r=cv.getBoundingClientRect(),v=cv.parentElement.getBoundingClientRect();Object.assign(guide.style,{left:(r.left-v.left+r.width*.07)+'px',top:(r.top-v.top+r.height*.07)+'px',width:r.width*.86+'px',height:r.height*.86+'px'})};if(window.ResizeObserver)new ResizeObserver(sync).observe(cv);sync();
})();
"""

# Stage 5 correction: explicit add versus edit and unified contextual actions.
_DK411_JS = _DK411_JS.replace("function requestClipEdit(action){", "function requestClipEdit(action){if(editLane==='text'||root.dataset.edTab==='text'){if(action==='split')textSplit();return} ",1)
_DK411_JS = _DK411_JS.replace("function textAdd(){if(busy||playing||loading||!clips.length)return;mutate", "function textAdd(){if(busy||playing||loading||!clips.length)return;$('edText').blur();textSession={snapshot:snap(),past:past.slice(),future:future.slice()};editLane='text';mutate",1)
_DK411_JS = _DK411_JS.replace("selectTab('text');root.classList.add('ed-controls-open');$('edText').focus()", "selectTab('text');$('edText').value='';root.classList.add('ed-controls-open');$('edText').focus()",1)
_DK411_JS = _DK411_JS.replace("textConfirm.onclick=()=>{$('edText').blur();root.classList.remove('ed-controls-open');draw(time)}", "textConfirm.onclick=()=>{$('edText').blur();editLane='text';root.classList.remove('ed-controls-open');refresh();draw(time)}",1)
_DK411_JS = _DK411_JS.replace("root.addEventListener('dk-text-add',textAdd);", "root.addEventListener('dk-text-edit',()=>{if(!settings.text)return textAdd();editLane='text';selectTab('text');root.classList.add('ed-controls-open');$('edText').focus()});root.addEventListener('dk-text-add',textAdd);",1)
_DK411_JS = _DK411_JS.replace("make('Metin',()=>{root.classList.add('ed-controls-open');document.getElementById('edText').focus()});", "make('Yeni metin',()=>root.dispatchEvent(new Event('dk-text-add')));make('Düzenle',()=>root.dispatchEvent(new Event('dk-text-edit')));make('Çoğalt',()=>root.dispatchEvent(new Event('dk-text-copy')));make('Böl',()=>root.dispatchEvent(new Event('dk-text-split')));",1)
_DK411_JS = _DK411_JS.replace("for(const [label,event] of [['＋ Metin','dk-text-add'],['Çoğalt','dk-text-copy'],['Böl','dk-text-split']])", "for(const [label,event] of [])",1)
_DK411_JS = _DK411_JS.replace("make('‹ Geri',()=>{root.classList.remove('ed-controls-open');root.dataset.edTab='clip';tools.dataset.context='';});", "make('‹ Geri',()=>{root.dispatchEvent(new Event('dk-text-back'));root.classList.remove('ed-controls-open');root.dataset.edTab='clip';tools.dataset.context='';});",1)
_DK411_JS = _DK411_JS.replace("root.addEventListener('dk-text-copy',textDuplicate);", "root.addEventListener('dk-text-back',()=>{editLane='media';refresh()});root.addEventListener('dk-text-copy',textDuplicate);",1)
_DK411_JS += r"""
(()=>{const root=document.getElementById('ed');if(!root)return;
root.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;
if(b.dataset.tab==='text'&&!root.classList.contains('ed-controls-open')){e.preventDefault();e.stopImmediatePropagation();root.dispatchEvent(new Event('dk-text-add'));return}
if(root.dataset.edTab==='text'&&(b.getAttribute('aria-label')==='Böl'||b.id==='edSplit')&&!b.dataset.textContext){e.preventDefault();e.stopImmediatePropagation();root.dispatchEvent(new Event('dk-text-split'))}
},true);
})();
"""


# Stage 6: independent overlay lane, direct preview gestures and compact controls.
_DK411_JS = _DK411_JS.replace("settings.overlay=id;settings.overlayAt=0;await syncOverlay(time,false);","settings.overlay=id;settings.overlayAt=clamp(time,0,Math.max(0,total()-.25));settings.overlaySize=.45;settings.overlayX=.5;settings.overlayY=.5;settings.overlayAlpha=1;settings.overlayVolume=0;editLane='overlay';selectTab('overlay');root.classList.remove('ed-controls-open');await syncOverlay(time,false);",1)
_DK411_JS = _DK411_JS.replace("if(e.target.closest('#edTextLane button'))return;if(e.pointerType","if(e.target.closest('#edTextLane button,#edOverlayLane button'))return;if(e.pointerType",1)
_DK411_JS = _DK411_JS.replace("function soundBegin(e){",r"""let overlayDrag=null;
function overlayLaneBegin(e){const b=e.target.closest('#edOverlayLane button');if(!b||b.disabled||busy||loading||playing||overlayDrag||e.button!==0)return;e.preventDefault();e.stopImmediatePropagation();pinchView.setPointerCapture(e.pointerId);overlayDrag={id:e.pointerId,b,x:e.clientX,scroll:pinchView.scrollLeft,at:layerStart('overlay'),length:layerDuration('overlay'),next:layerStart('overlay'),moved:false};editLane='overlay';selectTab('overlay');root.classList.remove('ed-controls-open');b.setAttribute('aria-pressed','true')}
function overlayLaneMove(e){const g=overlayDrag;if(!g||g.id!==e.pointerId)return;e.preventDefault();e.stopImmediatePropagation();const dx=e.clientX-g.x+pinchView.scrollLeft-g.scroll;if(Math.abs(dx)>4)g.moved=true;if(!g.moved)return;g.next=clamp(g.at+dx/pixelsPerSecond,0,Math.max(0,total()-Math.min(g.length,.25)));g.b.style.left=g.next*pixelsPerSecond+'px'}
function overlayLaneEnd(e){const g=overlayDrag;if(!g||g.id!==e.pointerId)return;e.preventDefault();e.stopImmediatePropagation();overlayDrag=null;pinchSuppress=performance.now()+400;if(e.type!=='pointerup'){refresh();return}if(g.moved)mutate(()=>{settings.overlayAt=g.next});else refresh();scrub(time)}
pinchView.addEventListener('pointerdown',overlayLaneBegin,true);pinchView.addEventListener('pointermove',overlayLaneMove,true);pinchView.addEventListener('pointerup',overlayLaneEnd,true);pinchView.addEventListener('pointercancel',overlayLaneEnd,true);
function soundBegin(e){""",1)
_DK411_JS = _DK411_JS.replace("renderTextLayers();addTrimHandles();timelineClock();","renderTextLayers();renderOverlayLane();addTrimHandles();timelineClock();",1)
_DK411_JS = _DK411_JS.replace("function renderTextLayers(){",r"""function renderOverlayLane(){const b=$('edOverlayLane').querySelector('button'),a=assets.get(settings.overlay);if(!b||!a)return;b.setAttribute('aria-pressed',String(editLane==='overlay'));b.title=a.name;const src=a.poster||a.samples?.[0]?.src;if(src){b.style.backgroundImage='url("'+src+'")';b.style.backgroundSize='auto 100%';b.style.backgroundRepeat='repeat-x';b.textContent='';const caption=document.createElement('small');caption.textContent=layerDuration('overlay').toFixed(1)+' sn';b.append(caption)}}
function renderTextLayers(){""",1)
_DK411_JS = _DK411_JS.replace("function drawOverlay(t){",r"""let overlayGesture=null;const overlayPointers=new Map();
function overlayRect(){const el=assets.get(settings.overlay)?.el;if(!el?.videoWidth||!el.videoHeight)return null;const r=cv.getBoundingClientRect(),scale=Math.min(cv.width/el.videoWidth,cv.height/el.videoHeight)*(settings.overlaySize??.45),w=el.videoWidth*scale*r.width/cv.width,h=el.videoHeight*scale*r.height/cv.height;return {r,w,h,x:r.left+(r.width-w)*(settings.overlayX??.5),y:r.top+(r.height-h)*(settings.overlayY??.5)}}
function overlayDistance(){const [a,b]=overlayPointers.values();return a&&b?Math.max(1,Math.hypot(a.x-b.x,a.y-b.y)):1}
cv.addEventListener('pointerdown',e=>{if(root.dataset.edTab!=='overlay'||busy||loading||playing||!overlayAt(time))return;const q=overlayRect();if(!q)return;if(!overlayGesture&&(e.clientX<q.x-12||e.clientX>q.x+q.w+12||e.clientY<q.y-12||e.clientY>q.y+q.h+12))return;e.preventDefault();e.stopImmediatePropagation();cv.setPointerCapture(e.pointerId);overlayPointers.set(e.pointerId,{x:e.clientX,y:e.clientY});if(!overlayGesture)overlayGesture={before:snap(),x:e.clientX,y:e.clientY,baseX:settings.overlayX??.5,baseY:settings.overlayY??.5,size:settings.overlaySize??.45,moved:false};if(overlayPointers.size===2){overlayGesture.distance=overlayDistance();overlayGesture.size=settings.overlaySize??.45}},true);
cv.addEventListener('pointermove',e=>{const g=overlayGesture;if(!g||!overlayPointers.has(e.pointerId))return;e.preventDefault();e.stopImmediatePropagation();overlayPointers.set(e.pointerId,{x:e.clientX,y:e.clientY});const q=overlayRect();if(!q)return;if(overlayPointers.size===2)settings.overlaySize=clamp(g.size*overlayDistance()/g.distance,.2,1);else{settings.overlayX=clamp(g.baseX+(e.clientX-g.x)/Math.max(1,q.r.width-q.w),0,1);settings.overlayY=clamp(g.baseY+(e.clientY-g.y)/Math.max(1,q.r.height-q.h),0,1)}g.moved=true;draw(time)},true);
function finishOverlayGesture(e){const g=overlayGesture;if(!g||!overlayPointers.has(e.pointerId))return;e.stopImmediatePropagation();overlayPointers.delete(e.pointerId);if(overlayPointers.size){const p=overlayPointers.values().next().value;g.x=p.x;g.y=p.y;g.baseX=settings.overlayX;g.baseY=settings.overlayY;return}overlayGesture=null;if(g.moved){past.push(g.before);if(past.length>25)past.shift();future=[];refresh();draw(time)}}
cv.addEventListener('pointerup',finishOverlayGesture,true);cv.addEventListener('pointercancel',finishOverlayGesture,true);
function drawOverlay(t){""",1)
_DK411_JS = _DK411_JS.replace("function requestClipEdit(action){","function requestClipEdit(action){if(editLane==='overlay')return status('Bindirme ayarlarını kullan.');",1)
_DK411_JS += r"""
(()=>{const root=document.getElementById('ed'),panel=root?.querySelector('[data-panel=overlay]'),add=document.getElementById('edOverlayAdd'),remove=document.getElementById('edOverlayRemove'),file=document.getElementById('edOverlayFile'),lane=document.getElementById('edOverlayLane');if(!panel||!add||!remove||!file||!lane)return;
add.textContent='＋ Bindirme ekle';remove.textContent='Sil';for(const id of ['edOverlaySize','edOverlayX','edOverlayY']){const input=document.getElementById(id);panel.querySelector('label[for='+id+']').hidden=true;input.hidden=true}
const hint=document.createElement('small');hint.textContent='Önizlemede sürükle · iki parmakla boyutlandır';panel.querySelector('.edrow').after(hint);
root.addEventListener('click',e=>{const b=e.target.closest('[data-tab=overlay]');if(!b)return;if(!lane.querySelector('button')){e.preventDefault();e.stopImmediatePropagation();if(!add.disabled)file.click()}},true);
})();
"""
_DK411_HTML += r"""<style>
#ed[data-ed-tab=overlay] #edCanvas{touch-action:none!important;cursor:move}
#ed #edOverlayLane:not(:empty){height:48px!important;min-height:48px!important}
#ed #edOverlayLane button{height:44px!important;min-height:44px!important;top:2px!important;touch-action:none!important;cursor:grab;background-color:#35284d!important}
#ed #edOverlayLane button[aria-pressed=true]{outline:2px solid white!important;outline-offset:-2px}
#ed #edOverlayLane small{background:#000a;color:white;padding:2px 4px;position:absolute;right:2px;bottom:2px}
#ed [data-panel=overlay]{font-size:12px!important;padding:6px!important;gap:3px!important}
#ed [data-panel=overlay] [hidden]{display:none!important}
#ed [data-panel=overlay] label{margin:3px 0!important}
#ed [data-panel=overlay] input[type=range]:not([hidden]){height:24px!important;min-height:24px!important;padding:0!important}
#ed[data-ed-tab=overlay] .edsettingswrap{max-height:28dvh!important}
</style>"""


# Stage 6 correction: preserve both video decoders and apply selected-layer controls live.
_DK411_JS = _DK411_JS.replace("if(kind==='video'&&decodedVideo&&decodedVideo.id!==settings.overlay)releaseVideo(decodedVideo);","if(kind==='video'&&decodedVideo&&decodedVideo.id!==settings.overlay&&!overlayImporting)releaseVideo(decodedVideo);",1)
_DK411_JS = _DK411_JS.replace("const overlayFields=","let overlayImporting=false;const overlayFields=",1)
_DK411_JS = _DK411_JS.replace("loading=true;refresh();try{const id=await asset(f,'video');remember();settings.overlay=id;","loading=true;overlayImporting=true;refresh();try{const id=await asset(f,'video');remember();assets.get(settings.overlay)?.el.pause();settings.overlay=id;",1)
_DK411_JS = _DK411_JS.replace("status('Bindirme eklendi.')}catch(e){status(e.message)}finally{loading=false;refresh();draw(time)}","status('Bindirme eklendi.')}catch(e){status(e.message)}finally{overlayImporting=false;loading=false;refresh();await scrub(time)}",1)
_DK411_JS = _DK411_JS.replace("async function ensureVideo(a){if(a.kind!=='video')return;","async function ensureVideo(a){if(a.kind!=='video')return;",1)
_DK411_JS = _DK411_JS.replace("if(!play||a.el.paused||Math.abs(a.el.currentTime-p.local)>.25)await seekMedia(a.el,p.local);if(play){a.gain.gain.value=settings.overlayVolume??0;if(a.el.paused)await a.el.play()}","if(!a.el.getAttribute('src')||a.el.error){const ready=waitEvent(a.el,'loadedmetadata');a.el.src=a.url;a.el.load();await ready}if(!play||a.el.paused||Math.abs(a.el.currentTime-p.local)>.25)await seekMedia(a.el,p.local);if(play){if(a.gain)a.gain.gain.value=settings.overlayVolume??0;if(a.el.paused)await a.el.play()}",1)
_DK411_JS = _DK411_JS.replace("for(const [id,key,def] of overlayFields)$(id).onchange=()=>{const v=Number($(id).value);mutate(()=>{settings[key]=v})};",r"""const overlayBefore=new Map();
function overlayReadout(id){const el=$(id),out=root.querySelector('[data-overlay-value='+id+']');if(out)out.textContent=Math.round(Number(el.value)*100)+'%';el.style.setProperty('--overlay-fill',Math.min(100,Number(el.value)/Number(el.max)*100)+'%')}
for(const [id,key,def] of overlayFields){const el=$(id);el.oninput=()=>{if(busy||loading||!settings.overlay)return;if(!overlayBefore.has(id))overlayBefore.set(id,snap());settings[key]=Number(el.value);if(key==='overlayVolume'){const a=assets.get(settings.overlay);if(a?.gain)a.gain.gain.value=settings[key]}overlayReadout(id);if(!playing)draw(time)};el.onchange=()=>{if(overlayBefore.has(id)){past.push(overlayBefore.get(id));if(past.length>25)past.shift();future=[];overlayBefore.delete(id)}overlayReadout(id);if(!playing){refresh();draw(time)}}}""",1)
_DK411_JS = _DK411_JS.replace("$(id).disabled=locked||!settings.overlay;$(id).value=settings[key]??def","$(id).disabled=busy||loading||!settings.overlay;$(id).value=settings[key]??def;overlayReadout(id)",1)
_DK411_JS = _DK411_JS.replace("settings.overlayAlpha=1;settings.overlayVolume=0;","settings.overlayAlpha=1;settings.overlayVolume=1;",1)
_DK411_JS = _DK411_JS.replace("['edOverlayVolume','overlayVolume',0]","['edOverlayVolume','overlayVolume',1]",1)
_DK411_JS = _DK411_JS.replace("settings.overlayVolume??0","settings.overlayVolume??1")
_DK411_HTML = _DK411_HTML.replace('id="edOverlayAlpha" type="range" min=".1" max="1" step=".05"','id="edOverlayAlpha" type="range" min="0" max="1" step=".01"',1)
_DK411_HTML = _DK411_HTML.replace('id="edOverlayVolume" type="range" min="0" max="1" step=".05"','id="edOverlayVolume" type="range" min="0" max="2" step=".01"',1)
_DK411_JS += r"""
(()=>{const root=document.getElementById('ed'),panel=root?.querySelector('[data-panel=overlay]');if(!panel)return;
for(const [id,label] of [['edOverlayAlpha','Şeffaflık'],['edOverlayVolume','Bindirme sesi']]){const el=document.getElementById(id),l=panel.querySelector('label[for='+id+']');if(!el||!l)continue;l.textContent=label;const out=document.createElement('output');out.dataset.overlayValue=id;out.textContent=Math.round(Number(el.value)*100)+'%';l.append(out);el.style.setProperty('--overlay-fill',Math.min(100,Number(el.value)/Number(el.max)*100)+'%')}
const track=document.getElementById('edTrack');track?.addEventListener('click',e=>{if(e.target.closest('.edclip')&&root.dataset.edTab==='overlay')root.classList.remove('ed-controls-open')},true);
})();
"""
_DK411_HTML += r"""<style>
#ed [data-panel=overlay] label:not([hidden]){display:flex!important;justify-content:space-between;align-items:center;font-size:12px!important}
#ed [data-panel=overlay] output{font-variant-numeric:tabular-nums;color:#eee}
#ed [data-panel=overlay] input[type=range]:not([hidden]){-webkit-appearance:none!important;appearance:none!important;display:block!important;width:100%!important;background:transparent!important;border:0!important;box-shadow:none!important;height:34px!important;min-height:34px!important;touch-action:pan-y}
#ed [data-panel=overlay] input[type=range]::-webkit-slider-runnable-track{height:6px;border-radius:6px;background:linear-gradient(to right,#eee var(--overlay-fill,0%),#555 var(--overlay-fill,0%))}
#ed [data-panel=overlay] input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:20px;height:20px;border:1px solid #999;border-radius:50%;background:#eee;margin-top:-7px}
#ed[data-ed-tab=overlay] .edsettingswrap{max-height:32dvh!important}
</style>"""


# Stage 6: independent overlay layers, contextual tools and selection guides.
_DK411_JS = _DK411_JS.replace("let overlayImporting=false;",r"""let overlayImporting=false;
const overlayKeys=['overlay','overlayAt','overlaySize','overlayX','overlayY','overlayAlpha','overlayVolume','overlayLength','overlaySource','overlayId'];
function currentOverlay(){return Object.fromEntries(overlayKeys.map(k=>[k,settings[k]]))}
function overlayLayers(){return [...(settings.overlayOthers||[]),...(settings.overlay?[currentOverlay()]:[])]}
function loadOverlay(p){for(const k of overlayKeys)delete settings[k];if(p)Object.assign(settings,p)}
function chooseOverlay(id){if(id===settings.overlayId)return;const others=settings.overlayOthers||[],p=others.find(x=>x.overlayId===id);if(!p)return;settings.overlayOthers=others.filter(x=>x!==p);if(settings.overlay)settings.overlayOthers.push(currentOverlay());loadOverlay(p)}
function overlayStart(p){return clamp(Number(p.overlayAt)||0,0,Math.max(0,total()-.25))}
function overlayLength(p){const a=assets.get(p.overlay);return Math.max(0,Math.min(total()-overlayStart(p),p.overlayLength??Math.max(0,(a?.duration||a?.el.duration||0)-(p.overlaySource||0))))}
function overlayActive(p,t){return t>=overlayStart(p)&&t<overlayStart(p)+overlayLength(p)}
function overlayAsset(id){return overlayLayers().some(p=>p.overlay===id)}
function overlayRemoveSelected(){if(busy||loading||playing||!settings.overlay)return;mutate(()=>{assets.get(settings.overlay)?.el.pause();const others=settings.overlayOthers||[];loadOverlay(others.pop());settings.overlayOthers=others;if(!settings.overlay){editLane='media';selectTab('clip');root.classList.remove('ed-controls-open')}});scrub(time)}
function overlaySplit(){if(busy||loading||playing||!settings.overlay)return;const p=currentOverlay(),d=time-overlayStart(p),len=overlayLength(p);if(d<.25||len-d<.25)return status('İmleci seçili bindirmenin içine getir.');mutate(()=>{const first={...p,overlayLength:d};(settings.overlayOthers??=[]).push(first);loadOverlay({...p,overlayId:'o'+(++serial),overlayAt:time,overlaySource:(p.overlaySource||0)+d,overlayLength:len-d})});scrub(time)}
async function overlayDuplicate(){if(busy||loading||playing||!settings.overlay)return;const p=currentOverlay(),a=assets.get(p.overlay);loading=true;overlayImporting=true;refresh();try{const id=await asset(a.file,'video');remember();(settings.overlayOthers??=[]).push(p);loadOverlay({...p,overlay:id,overlayId:'o'+(++serial),overlayX:clamp((p.overlayX??.5)+.06,0,1),overlayY:clamp((p.overlayY??.5)+.06,0,1)})}catch(e){status(e.message)}finally{loading=false;overlayImporting=false;refresh();await scrub(time)}}
""",1)
_DK411_JS = _DK411_JS.replace("assets.get(settings.overlay)?.el.pause();settings.overlay=id;","if(settings.overlay)(settings.overlayOthers??=[]).push(currentOverlay());loadOverlay({overlay:id,overlayId:'o'+(++serial)});",1)
_DK411_JS = _DK411_JS.replace("decodedVideo.id!==settings.overlay","!overlayAsset(decodedVideo.id)")
_DK411_JS = _DK411_JS.replace("function overlayAt(t){const a=assets.get(settings.overlay),local=t-layerStart('overlay');return a&&local>=0&&local<layerDuration('overlay')?{a,local}:null}","function overlayAt(t){const p=currentOverlay(),a=assets.get(p.overlay);return a&&overlayActive(p,t)?{a,local:t-overlayStart(p)+(p.overlaySource||0)}:null}",1)
_DK411_JS = _DK411_JS.replace("function layerDuration(key){","function layerDuration(key){if(key==='overlay')return overlayLength(currentOverlay());",1)
# Draw and synchronize every layer in stable creation order, independently of selection.
import re as _dk_overlay_re
_DK411_JS = __import__('re').sub(r"function drawOverlay\(t\)\{[^\n]*\}\nasync function syncOverlay\(t,play\)\{[^\n]*\}",r"""function drawOverlay(t){for(const p of overlayLayers().sort((a,b)=>Number(a.overlayId?.slice(1)||0)-Number(b.overlayId?.slice(1)||0))){if(!overlayActive(p,t))continue;const el=assets.get(p.overlay)?.el,w=cv.width,h=cv.height;if(!el?.videoWidth||!el.videoHeight||el.readyState<2)continue;const scale=Math.min(w/el.videoWidth,h/el.videoHeight)*(p.overlaySize??.45),dw=el.videoWidth*scale,dh=el.videoHeight*scale;ctx.save();ctx.globalAlpha=p.overlayAlpha??1;try{ctx.drawImage(el,(w-dw)*(p.overlayX??.5),(h-dh)*(p.overlayY??.5),dw,dh)}finally{ctx.restore()}}}
async function syncOverlay(t,play){const layers=overlayLayers(),activeLayers=new Map();for(const p of layers)if(overlayActive(p,t))activeLayers.set(p.overlay,p);for(const id of new Set(layers.map(p=>p.overlay))){const a=assets.get(id),p=activeLayers.get(id);if(!a)continue;if(!p){a.el.pause();continue}const local=t-overlayStart(p)+(p.overlaySource||0);if(!a.el.getAttribute('src')||a.el.error){const ready=waitEvent(a.el,'loadedmetadata');a.el.src=a.url;a.el.load();await ready}if(!play||a.el.paused||Math.abs(a.el.currentTime-local)>.25)await seekMedia(a.el,local);if(a.gain)a.gain.gain.value=p.overlayVolume??1;if(play&&a.el.paused)await a.el.play();if(!play)a.el.pause()}}""",_DK411_JS,count=1)
_DK411_JS = _DK411_JS.replace("(settings.overlay&&(settings.overlayVolume??1)>0)","overlayLayers().some(p=>(p.overlayVolume??1)>0)",1)
_DK411_JS = _DK411_JS.replace("$('edOverlayRemove').onclick=()=>mutate(()=>{assets.get(settings.overlay)?.el.pause();settings.overlay=null});","$('edOverlayRemove').onclick=overlayRemoveSelected;",1)
_DK411_JS = _DK411_JS.replace("if(editLane==='overlay')return status('Bindirme ayarlarını kullan.');","if(editLane==='overlay'){if(action==='split')overlaySplit();return}",1)
_DK411_JS = _DK411_JS.replace("root.addEventListener('dk-delete',()=>{","root.addEventListener('dk-delete',()=>{if(editLane==='overlay')return overlayRemoveSelected();",1)
_DK411_JS = _DK411_JS.replace("$('edDelete').onclick=()=>mutate(()=>{","$('edDelete').onclick=()=>{if(editLane==='overlay')return overlayRemoveSelected();mutate(()=>{",1).replace("scrub(time)});for(const [id,delta]","scrub(time)})};for(const [id,delta]",1)
_DK411_JS = _DK411_JS.replace("editLane='media';selected=i;refresh();scrub(startOf(i))","editLane='media';selectTab('clip');root.classList.remove('ed-controls-open');selected=i;refresh();scrub(clamp(time,startOf(i),Math.max(startOf(i),startOf(i)+dur(clips[i])-.01)))",1)
_DK411_JS = _DK411_JS.replace("String(i===selected)","String(editLane==='media'&&i===selected)",1)
_DK411_JS = _DK411_JS.replace("pinchView.setPointerCapture(e.pointerId);overlayDrag=","pinchView.setPointerCapture(e.pointerId);chooseOverlay(b.dataset.overlayId);overlayDrag=",1)
_DK411_JS = _DK411_JS.replace("b.setAttribute('aria-pressed','true')}\nfunction overlayLaneMove","for(const x of $('edOverlayLane').children)x.setAttribute('aria-pressed',String(x===b));for(const x of $('edTrack').children)x.setAttribute('aria-pressed','false');syncLayerUI()}\nfunction overlayLaneMove",1)
_DK411_JS = _DK411_JS.replace("else refresh();scrub(time)}\npinchView.addEventListener('pointerdown',overlayLaneBegin","else{time=clamp(time,layerStart('overlay'),Math.max(layerStart('overlay'),layerStart('overlay')+layerDuration('overlay')-.01));refresh()}scrub(time)}\npinchView.addEventListener('pointerdown',overlayLaneBegin",1)
_DK411_JS = __import__('re').sub(r"function renderOverlayLane\(\)\{[^\n]*\}",r"""function renderOverlayLane(){const lane=$('edOverlayLane');lane.replaceChildren();const layers=overlayLayers().sort((a,b)=>overlayStart(a)-overlayStart(b)),rows=[];for(const p of layers){const a=assets.get(p.overlay),at=overlayStart(p),len=overlayLength(p);if(!a||!len)continue;let row=rows.findIndex(end=>end<=at+.001);if(row<0)row=rows.length;rows[row]=at+len;const b=document.createElement('button');b.type='button';b.dataset.overlayId=p.overlayId;b.style.left=at*pixelsPerSecond+'px';b.style.width=Math.max(1,len*pixelsPerSecond)+'px';b.style.setProperty('top',(row*48+2)+'px','important');b.disabled=busy||playing||loading;b.setAttribute('aria-pressed',String(editLane==='overlay'&&p.overlayId===settings.overlayId));b.title=a.name;const src=a.poster||a.samples?.[0]?.src;if(src){b.style.backgroundImage='url("'+src+'")';b.style.backgroundSize='auto 100%';b.style.backgroundRepeat='repeat-x'}const caption=document.createElement('small');caption.textContent=len.toFixed(1)+' sn';b.append(caption);lane.append(b)}lane.style.setProperty('height',Math.max(0,rows.length*48)+'px','important');lane.style.setProperty('min-height',Math.max(0,rows.length*48)+'px','important');syncLayerUI()}""",_DK411_JS,count=1)
_DK411_JS = _DK411_JS.replace("function renderTextLayers(){",r"""function syncLayerUI(){root.dataset.layerContext=editLane==='overlay'&&settings.overlay?'overlay':editLane==='media'&&clips.length?'media':'';queueMicrotask(syncLayerFrame)}
function syncLayerFrame(){const frame=root.querySelector('.ed-layer-frame');if(!frame)return;const r=cv.getBoundingClientRect(),v=cv.parentElement.getBoundingClientRect();const q=editLane==='overlay'?overlayRect():{x:r.left,y:r.top,w:r.width,h:r.height};frame.hidden=busy||playing||!clips.length||!q||!['media','overlay'].includes(editLane)||(editLane==='overlay'&&!overlayAt(time));if(!frame.hidden)Object.assign(frame.style,{left:(q.x-v.left)+'px',top:(q.y-v.top)+'px',width:q.w+'px',height:q.h+'px'})}
function renderTextLayers(){""",1)
_DK411_JS = _DK411_JS.replace("function draw(t){queueMicrotask(syncTextRemove);","function draw(t){queueMicrotask(syncTextRemove);queueMicrotask(syncLayerFrame);",1)
_DK411_JS = _DK411_JS.replace("function overlayReadout(id){","function overlayReadout(id){",1)
_DK411_JS = _DK411_JS.replace("if(!playing)draw(time)};el.onchange","draw(time)};el.onchange",1)
_DK411_JS = _DK411_JS.replace("g.moved=true;draw(time)},true);\nfunction finishOverlayGesture","g.moved=true;draw(time);syncLayerFrame()},true);\nfunction finishOverlayGesture",1)
# Wire context-specific actions inside the project closure; no UI-only simulated edits.
_DK411_JS = _DK411_JS.replace("function renderOverlayLane(){",r"""root.addEventListener('dk-overlay-add',()=>$('edOverlayFile').click());
root.addEventListener('dk-overlay-delete',overlayRemoveSelected);
root.addEventListener('dk-overlay-split',overlaySplit);
root.addEventListener('dk-overlay-copy',overlayDuplicate);
root.addEventListener('dk-layer-back',()=>{editLane='media';selectTab('clip');root.classList.remove('ed-controls-open');root.dataset.layerContext='';syncLayerFrame()});
root.addEventListener('dk-overlay-panel',e=>{if(!settings.overlay)return;editLane='overlay';selectTab('overlay');root.dataset.overlayControl=e.detail;root.classList.add('ed-controls-open');refresh()});
function renderOverlayLane(){""",1)
_DK411_JS += r"""
(()=>{const root=document.getElementById('ed'),tools=document.getElementById('edTools'),cv=document.getElementById('edCanvas');if(!root||!tools||!cv)return;
const frame=document.createElement('div');frame.className='ed-layer-frame';frame.hidden=true;cv.parentElement.append(frame);
const icons={back:'M15 5l-7 7 7 7',add:'M12 5v14M5 12h14',split:'M6 6l12 12M6 18L18 6',sound:'M3 9h4l5-4v14l-5-4H3zM16 9q4 3 0 6',alpha:'M12 3a9 9 0 1 0 0 18z',del:'M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13',copy:'M8 8h12v12H8zM4 16V4h12',fx:'M12 3l2 6 7 3-7 2-2 7-2-7-7-2 7-3z',play:'M7 4l14 8-14 8z',crop:'M6 3v15h15M3 6h15v15',rotate:'M4 10a8 8 0 1 1 3 8M4 4v6h6'};
function make(label,icon,action,ctx){const b=document.createElement('button');b.type='button';b.dataset.layerTool=ctx;b.setAttribute('aria-label',label);b.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="'+icons[icon]+'"/></svg><small></small>';b.querySelector('small').textContent=label;b.onclick=action;tools.append(b)}
const emit=(name,detail)=>root.dispatchEvent(new CustomEvent(name,{detail}));
for(const [label,icon,event] of [['Geri','back','dk-layer-back'],['Bindirme ekle','add','dk-overlay-add'],['Böl','split','dk-overlay-split'],['Sil','del','dk-overlay-delete'],['Çoğalt','copy','dk-overlay-copy']])make(label,icon,()=>emit(event),'overlay');
make('Ses','sound',()=>emit('dk-overlay-panel','volume'),'overlay');make('Şeffaflık','alpha',()=>emit('dk-overlay-panel','alpha'),'overlay');
const close=root.querySelector('.edclosepanel');if(close){close.textContent='✓';close.setAttribute('aria-label','Ayarları onayla')}
})();
"""
_DK411_HTML += r"""<style>
#ed .ed-layer-frame{position:absolute;pointer-events:none;border:1px solid #fff;z-index:7;box-sizing:border-box}
#ed .ed-layer-frame[hidden]{display:none!important}
#ed .ed-layer-frame:before,#ed .ed-layer-frame:after{content:'';position:absolute;width:7px;height:7px;border:1px solid white;background:#333;top:-4px}
#ed .ed-layer-frame:before{left:-4px}#ed .ed-layer-frame:after{right:-4px}
#ed #edTools button[data-layer-tool]{display:none!important}
#ed[data-layer-context=overlay] #edTools button:not([data-layer-tool=overlay]){display:none!important}
#ed[data-layer-context=overlay] #edTools button[data-layer-tool=overlay]{display:flex!important;flex-direction:column;align-items:center;justify-content:center;gap:3px}
#ed #edTools button[data-layer-tool] svg{width:21px;height:21px}
#ed #edTools button[data-layer-tool] small{font-size:10px;white-space:normal}
#ed[data-overlay-control=volume] [data-panel=overlay] label[for=edOverlayAlpha],#ed[data-overlay-control=volume] #edOverlayAlpha,#ed[data-overlay-control=alpha] [data-panel=overlay] label[for=edOverlayVolume],#ed[data-overlay-control=alpha] #edOverlayVolume{display:none!important}
#ed[data-layer-context=overlay] [data-panel=overlay]>.edrow,#ed[data-layer-context=overlay] [data-panel=overlay]>small{display:none!important}
#ed[data-layer-context=overlay] .edclosepanel{width:36px!important;align-self:flex-end}
#ed #edOverlayLane{overflow:hidden!important}
</style>"""


# Stage 6 follow-up: single authoritative layer focus, resilient decoder scheduling and compact controls.
_DK411_JS = _DK411_JS.replace("const overlayKeys=['overlay'","const overlayKeys=['overlayFilter','overlayAnim','overlayOut','overlay'",1)
_DK411_JS = _DK411_JS.replace("function syncLayerUI(){root.dataset.layerContext=", "function syncLayerUI(){root.dataset.layerContext=",1)
_DK411_JS = _DK411_JS.replace("function renderOverlayLane(){const lane=$('edOverlayLane');", "function renderOverlayLane(){const lane=$('edOverlayLane');",1)
_DK411_JS = _DK411_JS.replace("clips.splice(selected,1);selected=", "clips.splice(selected,1);if(!clips.length){for(const p of overlayLayers())assets.get(p.overlay)?.el.pause();settings.overlayOthers=[];loadOverlay(null);editLane='media';root.classList.remove('ed-controls-open')}selected=",1)
_DK411_JS = _DK411_JS.replace("selected=first;time=startOf(first);", "editLane='media';selectTab('clip');root.classList.remove('ed-controls-open');selected=first;time=startOf(first);",1)
_DK411_JS = _DK411_JS.replace("b.onclick=()=>{if(busy||playing)return;editLane='media';", "b.onclick=()=>{if(busy||playing)return;editLane='media';",1)
# Capture genuine main-clip taps before legacy panel handlers; preserve dragging and trimming.
_DK411_JS = _DK411_JS.replace("function renderOverlayLane(){const lane=",r"""function focusMain(i){if(busy||loading||playing||!clips[i])return;editLane='media';selected=i;selectTab('clip');root.classList.remove('ed-controls-open');delete root.dataset.overlayControl;time=clamp(time,startOf(i),Math.max(startOf(i),startOf(i)+dur(clips[i])-.01));refresh();scrub(time)}
root.addEventListener('dk-main-focus',e=>focusMain(e.detail));
root.addEventListener('dk-main-copy',()=>{if(busy||loading||playing||!clips[selected])return;const c=clips[selected],d=Math.min(dur(c),30-total());if(d<.25||clips.length>=10)return status('Proje sınırı doldu.');mutate(()=>{clips.splice(selected+1,0,{...c,end:c.start+d});selected++;time=startOf(selected)});scrub(time)});
root.addEventListener('dk-panel-confirm',()=>{root.classList.remove('ed-controls-open');delete root.dataset.overlayControl;syncLayerUI();draw(time)});
root.addEventListener('dk-main-panel',e=>{if(!clips[selected])return;editLane='media';selectTab(e.detail);root.classList.add('ed-controls-open');syncLayerUI()});
root.addEventListener('dk-overlay-style',e=>{if(!settings.overlay)return;mutate(()=>{settings[e.detail.key]=e.detail.value});draw(time)});
function renderOverlayLane(){const lane=""",1)
# Single queued seek: stale asynchronous seeks cannot overwrite the latest requested frame.
_DK411_JS = _DK411_JS.replace("async function scrub(t){",r"""let scrubChain=Promise.resolve(),scrubWanted=0;
function scrub(t){const ticket=++scrubWanted;const target=clamp(t,0,total());time=target;clock();scrubChain=scrubChain.catch(()=>{}).then(()=>{if(ticket!==scrubWanted)return;return performScrub(target)});return scrubChain}
async function performScrub(t){""",1)
_DK411_JS = _DK411_JS.replace("if(!play||a.el.paused||Math.abs(a.el.currentTime-local)>.25)await seekMedia(a.el,local);", "if(!play||a.el.paused||Math.abs(a.el.currentTime-local)>.65)await seekMedia(a.el,local);",1)
# Reuse uploaded blob for copies; avoid expensive thumbnail regeneration and a second file-picker import.
_DK411_JS = __import__('re').sub(r"async function overlayDuplicate\(\)\{[^\n]*\}",r"""async function overlayDuplicate(){if(busy||loading||playing||!settings.overlay)return;const p=currentOverlay(),a=assets.get(p.overlay);if(!a)return;const at=overlayStart(p)+overlayLength(p),length=overlayLength(p);if(length<.25||at+length>total()+.001)return status('Bindirmeyi çoğaltmak için ana videoda yeterli süre olmalı.');loading=true;refresh();let el=null;try{el=document.createElement('video');el.playsInline=true;el.preload='metadata';const ready=waitEvent(el,'loadedmetadata');el.src=a.url;$('edMedia').append(el);await ready;const id=String(++serial);assets.set(id,{...a,id,el,gain:null});remember();(settings.overlayOthers??=[]).push(p);loadOverlay({...p,overlay:id,overlayId:'o'+(++serial),overlayAt:at,overlayLength:length});time=at;status('Bindirme çoğaltıldı.')}catch(e){el?.remove();status(e.message)}finally{loading=false;refresh();await scrub(time)}}""",_DK411_JS,count=1)
_DK411_JS = _DK411_JS.replace("overlayLength:len-d})});scrub(time)}","overlayLength:len-d})});status('Bindirme bölündü.');scrub(time)}",1)
# Timed filter and animation apply to both preview and export.
_DK411_JS = _DK411_JS.replace("const scale=Math.min(w/el.videoWidth,h/el.videoHeight)*(p.overlaySize??.45),dw=el.videoWidth*scale,dh=el.videoHeight*scale;ctx.save();ctx.globalAlpha=p.overlayAlpha??1;try{ctx.drawImage(el,(w-dw)*(p.overlayX??.5),(h-dh)*(p.overlayY??.5),dw,dh)}",r"""const local=t-overlayStart(p),span=Math.min(.5,overlayLength(p)/2),enter=clamp(local/Math.max(.01,span),0,1),exit=clamp((overlayLength(p)-local)/Math.max(.01,span),0,1);let z=1,alpha=p.overlayAlpha??1,dy=0;if(p.overlayAnim==='fade')alpha*=enter;if(p.overlayAnim==='zoom')z=.5+.5*enter;if(p.overlayAnim==='slide')dy=(1-enter)*h*.25;if(p.overlayOut==='fade')alpha*=exit;if(p.overlayOut==='zoom')z*=.5+.5*exit;const scale=Math.min(w/el.videoWidth,h/el.videoHeight)*(p.overlaySize??.45)*z,dw=el.videoWidth*scale,dh=el.videoHeight*scale;ctx.save();ctx.globalAlpha=alpha;ctx.filter=p.overlayFilter||'none';try{ctx.drawImage(el,(w-dw)*(p.overlayX??.5),(h-dh)*(p.overlayY??.5)+dy,dw,dh)}""",1)
_DK411_JS = _DK411_JS.replace("function syncLayerFrame(){const frame=", "function syncLayerFrame(){const frame=",1)
_DK411_JS = _DK411_JS.replace("g.moved=true;draw(time);syncLayerFrame()", "g.moved=true;const nearX=Math.abs((settings.overlayX??.5)-.5)<.025,nearY=Math.abs((settings.overlayY??.5)-.5)<.025;if(nearX)settings.overlayX=.5;if(nearY)settings.overlayY=.5;root.classList.toggle('ed-align-x',nearX);root.classList.toggle('ed-align-y',nearY);draw(time);syncLayerFrame()",1)
_DK411_JS = _DK411_JS.replace("overlayGesture=null;if(g.moved)", "overlayGesture=null;root.classList.remove('ed-align-x','ed-align-y');if(g.moved)",1)
_DK411_JS = _DK411_JS.replace("root.dataset.overlayControl=e.detail;root.classList.add('ed-controls-open');refresh()", "root.dataset.overlayControl=e.detail;root.classList.add('ed-controls-open');refresh();for(const b of root.querySelectorAll('[data-ov-key]'))b.setAttribute('aria-pressed',String((settings[b.dataset.ovKey]||'none')===b.dataset.ovValue))",1)
_DK411_JS += r"""
(()=>{const root=document.getElementById('ed'),tools=document.getElementById('edTools'),track=document.getElementById('edTrack'),cv=document.getElementById('edCanvas');if(!root||!tools||!track||!cv)return;
const emit=(name,detail)=>root.dispatchEvent(new CustomEvent(name,{detail}));
let tap=null;
track.addEventListener('pointerdown',e=>{const b=e.target.closest('.edclip');if(!b||e.target.closest('.edtrim'))return;tap={id:e.pointerId,x:e.clientX,y:e.clientY,i:[...track.querySelectorAll('.edclip')].indexOf(b)}},true);
document.addEventListener('pointerup',e=>{const t=tap;tap=null;if(!t||t.id!==e.pointerId||Math.hypot(e.clientX-t.x,e.clientY-t.y)>8)return;queueMicrotask(()=>emit('dk-main-focus',t.i))},true);
track.addEventListener('click',e=>{const b=e.target.closest('.edclip');if(!b||e.target.closest('.edtrim'))return;const i=[...track.querySelectorAll('.edclip')].indexOf(b);e.stopImmediatePropagation();emit('dk-main-focus',i)},true);
const wrap=root.querySelector('.edsettingswrap'),panel=root.querySelector('[data-panel=overlay]');
const head=document.createElement('div');head.className='ed-panel-head';const label=document.createElement('span');label.textContent='Ayarlar';const ok=document.createElement('button');ok.type='button';ok.textContent='✓';ok.setAttribute('aria-label','Ayarları onayla');ok.onclick=()=>emit('dk-panel-confirm');head.append(label,ok);wrap?.prepend(head);
const paths={back:'M15 5l-7 7 7 7',split:'M5 5l14 14M5 19L19 5',sound:'M3 9h4l5-4v14l-5-4H3zM16 9q4 3 0 6',fx:'M12 3l2 6 7 3-7 2-2 7-2-7-7-2 7-3z',play:'M7 4l14 8-14 8z',del:'M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13',copy:'M8 8h12v12H8zM4 16V4h12',crop:'M6 3v15h15M3 6h15v15',rotate:'M4 10a8 8 0 1 1 3 8M4 4v6h6'};
function button(title,icon,ctx,fn){const b=document.createElement('button');b.type='button';b.dataset.layerTool=ctx;b.setAttribute('aria-label',title);b.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[icon]+'"/></svg><small></small>';b.querySelector('small').textContent=title;b.onclick=fn;tools.append(b);return b}
for(const [name,icon,action] of [['Geri','back',()=>{root.dataset.layerContext='';emit('dk-panel-confirm');root.dataset.layerContext='home'}],['Böl','split',()=>emit('dk-split')],['Ses düzeyi','sound',()=>emit('dk-main-panel','sound')],['Animasyon','play',()=>emit('dk-main-panel','fx')],['Efektler','fx',()=>emit('dk-main-panel','fx')],['Sil','del',()=>emit('dk-delete')],['Çoğalt','copy',()=>emit('dk-main-copy')],['Kırp','crop',()=>emit('dk-main-panel','clip')],['Döndür','rotate',()=>emit('dk-main-panel','clip')]])button(name,icon,'media',action);
button('Animasyon','play','overlay',()=>emit('dk-overlay-panel','animation'));button('Efektler','fx','overlay',()=>emit('dk-overlay-panel','effect'));
for(const [kind,groups] of [['effect',[['overlayFilter',[['Yok','none'],['Siyah beyaz','grayscale(1)'],['Sıcak','sepia(.65)'],['Canlı','saturate(1.5)'],['Kontrast','contrast(1.3)']]]]],['animation',[['overlayAnim',[['Yok','none'],['Belirme','fade'],['Yakınlaşma','zoom'],['Kayma','slide']]],['overlayOut',[['Yok','none'],['Solma','fade'],['Küçülme','zoom']]]]]]){const box=document.createElement('div');box.dataset.ovPanel=kind;for(const [key,opts] of groups){const title=document.createElement('small');title.textContent=key==='overlayOut'?'Çıkış':key==='overlayAnim'?'Giriş':'Filtre';box.append(title);const row=document.createElement('div');row.className='ed-ov-options';for(const [name,value] of opts){const b=document.createElement('button');b.type='button';b.textContent=name;b.dataset.ovKey=key;b.dataset.ovValue=value;b.onclick=()=>{emit('dk-overlay-style',{key,value});for(const x of row.children)x.setAttribute('aria-pressed',String(x===b))};row.append(b)}box.append(row)}panel?.append(box)}
for(const axis of ['x','y']){const line=document.createElement('div');line.className='ed-align-line ed-align-'+axis;cv.parentElement.append(line)}
const sync=()=>{const c=root.dataset.overlayControl,t=root.dataset.edTab;const text=t==='text';head.hidden=text;label.textContent=c==='volume'?'Ses düzeyi':c==='alpha'?'Şeffaflık':c==='effect'?'Efektler':c==='animation'?'Animasyon':t==='sound'?'Ses':t==='fx'?'Efekt / animasyon':t==='clip'?'Düzenle':'Ayarlar';for(const b of tools.querySelectorAll('button')){const selected=root.classList.contains('ed-controls-open')&&b.dataset.tab===t&&!b.dataset.layerTool;if(b.getAttribute('aria-pressed')!==String(selected))b.setAttribute('aria-pressed',String(selected));b.classList.remove('edactive','eddefault')}};
new MutationObserver(sync).observe(root,{attributes:true,attributeFilter:['class','data-ed-tab','data-overlay-control','data-layer-context']});sync();
})();
"""
_DK411_HTML += r"""<style>
#ed #edTools{display:flex!important;overflow-x:auto!important;gap:4px!important;justify-content:flex-start!important;scrollbar-width:none;background:#181818!important;border:0!important}
#ed #edTools button{flex:0 0 56px!important;min-width:56px!important;min-height:48px!important;border:0!important;background:transparent!important;box-shadow:none!important;color:#eee!important}
#ed #edTools button[aria-pressed=true]{background:#333!important}
#ed[data-layer-context=media] #edTools button:not([data-layer-tool=media]){display:none!important}
#ed[data-layer-context=media] #edTools button[data-layer-tool=media]{display:flex!important;flex-direction:column;align-items:center;justify-content:center;gap:3px}
#ed[data-layer-context=overlay] #edTools button[data-layer-tool=overlay]{display:flex!important}
#ed .ed-panel-head{display:flex;align-items:center;justify-content:space-between;padding:3px 8px;color:#eee;font-size:12px;border-bottom:1px solid #333}
#ed .ed-panel-head[hidden]{display:none!important}
#ed .ed-panel-head button{border:0!important;background:transparent!important;color:#fff!important;font-size:19px;min-height:32px!important;width:36px!important}
#ed:not(.ed-controls-open) .edsettingswrap{display:none!important}
#ed.ed-controls-open:not([data-ed-tab=text]) #edTools{display:none!important}
#ed .edsettingswrap{background:#202020!important;border:0!important}
#ed [data-ov-panel]{display:none}
#ed[data-overlay-control=effect] [data-ov-panel=effect],#ed[data-overlay-control=animation] [data-ov-panel=animation]{display:block}
#ed[data-overlay-control=effect] [data-panel=overlay]>label,#ed[data-overlay-control=effect] [data-panel=overlay]>input,#ed[data-overlay-control=animation] [data-panel=overlay]>label,#ed[data-overlay-control=animation] [data-panel=overlay]>input{display:none!important}
#ed .ed-ov-options{display:flex;gap:6px;overflow-x:auto;margin:5px 0}
#ed .ed-ov-options button{flex:0 0 auto;min-height:42px!important;background:#292929!important;border:1px solid #555!important}
#ed .ed-ov-options button[aria-pressed=true]{border-color:white!important}
#ed .ed-align-line{position:absolute;pointer-events:none;z-index:8;background:#ddd;display:none}
#ed .ed-align-x{height:100%;width:1px;left:50%;top:0}
#ed .ed-align-y{width:100%;height:1px;top:50%;left:0}
#ed.ed-align-x .ed-align-line.ed-align-x,#ed.ed-align-y .ed-align-line.ed-align-y{display:block}
#ed .ed-layer-frame{border-color:#eee!important}
</style>"""


# Stage 6: isolate each bottom tool's controls; no mixed legacy settings panels.
_DK411_JS += r"""
(()=>{const root=document.getElementById('ed'),tools=document.getElementById('edTools'),wrap=root?.querySelector('.edsettingswrap');if(!root||!tools||!wrap)return;
const emit=(name,detail)=>root.dispatchEvent(new CustomEvent(name,{detail}));
const panel=root.querySelector('[data-panel=overlay]');
for(const [id,kind,title] of [['edOverlayAlpha','alpha','Şeffaflık'],['edOverlayVolume','volume','Ses düzeyi']]){
 const input=document.getElementById(id),label=panel?.querySelector('label[for='+id+']');if(!input||!label)continue;
 const box=document.createElement('div');box.dataset.ovControl=kind;box.className='dk-single-slider';label.hidden=false;input.hidden=false;const titleNode=document.createElement('span');titleNode.textContent=title;const out=label.querySelector('output')||document.createElement('output');out.dataset.overlayValue=id;label.replaceChildren(titleNode,out);box.append(label,input);const scale=document.createElement('div');scale.className='dk-slider-scale';scale.innerHTML='<span>0</span><span>'+ (kind==='alpha'?'100':'200') +'</span>';box.append(scale);panel.append(box);
 const update=()=>out.textContent=Math.round(Number(input.value)*100)+'%';input.addEventListener('input',update);input.addEventListener('change',update);update();
}
const head=wrap.querySelector('.ed-panel-head');
const groups={sound:{'Ses düzeyi':['edOriginal'],'Müzik':['edMusicVolume','edMusicFile','edMusicAdd','edMusicRemove'],'Seslendirme':[]},clip:{'Kırp':['edStart','edEnd','edFit','edZoom','edPanX','edPanY','edFrameReset'],'Döndür':['edRotate']},fx:{'Animasyon':['edMotion','edFade'],'Efektler':['edFilter']}};
let chosen='';
function showSubset(section,ids){for(const child of section.children){const nodes=[child,...child.querySelectorAll('[id],label[for]')];child.toggleAttribute('data-dk-hide',!nodes.some(n=>ids.includes(n.id)||ids.includes(n.htmlFor)));if(child.classList.contains('edgrid')||child.classList.contains('edframe'))for(const n of child.children){const ns=[n,...n.querySelectorAll('[id],label[for]')];n.toggleAttribute('data-dk-hide',!ns.some(x=>ids.includes(x.id)||ids.includes(x.htmlFor)))}else child.querySelectorAll('input,select,textarea,button,label').forEach(n=>n.toggleAttribute('data-dk-hide',!ids.includes(n.id)&&!ids.includes(n.htmlFor)&&!ids.includes(n.parentElement?.querySelector('select')?.id)))}}
tools.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;chosen=b.getAttribute('aria-label')||b.textContent.trim();root.dataset.dkTool=chosen;queueMicrotask(sync)},true);
root.addEventListener('dk-main-focus',()=>{chosen='';delete root.dataset.dkTool;root.classList.remove('ed-controls-open')});
function sync(){const tab=root.dataset.edTab,open=root.classList.contains('ed-controls-open');for(const section of wrap.querySelectorAll('[data-panel]')){section.querySelectorAll('[data-dk-hide]').forEach(n=>n.removeAttribute('data-dk-hide'));section.querySelectorAll(':scope > [data-dk-hide]').forEach(n=>n.removeAttribute('data-dk-hide'));if(section.dataset.panel!==tab)continue;const ids=groups[tab]?.[chosen];if(ids?.length)showSubset(section,ids)}
 if(head){const span=head.querySelector('span');if(span&&open&&chosen&&tab!=='overlay'&&tab!=='text')span.textContent=chosen}
}
new MutationObserver(sync).observe(root,{attributes:true,attributeFilter:['class','data-ed-tab','data-overlay-control','data-layer-context']});
sync();
})();
"""
_DK411_HTML += r"""<style>
#ed .edsettingswrap [data-dk-hide]{display:none!important}
#ed .edsettingswrap [data-panel][hidden]{display:none!important}
#ed [data-panel=overlay] > :not([data-ov-panel]):not([data-ov-control]){display:none!important}
#ed [data-panel=overlay] [data-ov-control],#ed [data-panel=overlay] [data-ov-panel]{display:none!important}
#ed[data-overlay-control=alpha] [data-panel=overlay] [data-ov-control=alpha],#ed[data-overlay-control=volume] [data-panel=overlay] [data-ov-control=volume],#ed[data-overlay-control=effect] [data-panel=overlay] [data-ov-panel=effect],#ed[data-overlay-control=animation] [data-panel=overlay] [data-ov-panel=animation]{display:block!important}
#ed .dk-single-slider{padding:8px 12px 10px}
#ed .dk-single-slider label{display:flex!important;justify-content:space-between!important;align-items:center;font-size:12px!important;margin:0!important}
#ed .dk-single-slider input{display:block!important;margin:4px 0!important}
#ed .dk-slider-scale{display:flex;justify-content:space-between;color:#aaa;font-size:10px}
#ed.ed-controls-open .edpreviewgroup{flex:1 1 0!important;min-height:90px!important}
#ed.ed-controls-open .edworkspace{flex:0 1 26dvh!important;min-height:60px!important;overflow:auto!important}
#ed.ed-controls-open .edsettingswrap{flex:0 0 auto!important;max-height:32dvh!important;min-height:0!important;overflow:auto!important;overscroll-behavior:contain!important;border-radius:0!important;padding:0!important}
#ed .edsettingswrap .edpanel{margin:0!important;padding:6px 8px!important;border:0!important;border-radius:0!important;background:#202020!important}
#ed .edsettingswrap .ed-panel-head{position:sticky;top:0;z-index:10;background:#202020!important;padding:2px 10px!important}
#ed .edsettingswrap .ed-panel-head button{min-height:30px!important;height:30px!important;padding:0!important}
#ed .edsettingswrap .edgrid{gap:6px!important}
#ed .edsettingswrap input:not([type=range]),#ed .edsettingswrap select,#ed .edsettingswrap textarea{min-height:32px!important;padding:5px!important;font-size:12px!important}
#ed .edsettingswrap .edrow button{min-height:30px!important;font-size:12px!important;padding:5px!important}
#ed .edsettingswrap p{font-size:10px!important;line-height:1.3}
#ed [data-ov-panel] .ed-ov-options button{min-height:32px!important;padding:6px 10px!important;font-size:12px!important;border-radius:6px!important}
#ed [data-ov-panel] small{font-size:11px!important}
#ed .edclosepanel{display:none!important}
#ed .ed-layer-frame{max-width:100%;max-height:100%;overflow:hidden}
</style>"""


# Stage 6: independent duplicated-layer selection, single contextual gain and free canvas transforms.
_DK411_JS = _DK411_JS.replace("function focusMain(i){",r"""function focusOverlay(id){if(busy||loading||playing||!overlayLayers().some(p=>p.overlayId===id))return;chooseOverlay(id);editLane='overlay';selectTab('overlay');root.classList.remove('ed-controls-open');delete root.dataset.overlayControl;time=clamp(time,overlayStart(currentOverlay()),Math.max(overlayStart(currentOverlay()),overlayStart(currentOverlay())+overlayLength(currentOverlay())-.01));refresh();scrub(time)}
root.addEventListener('dk-overlay-focus',e=>focusOverlay(e.detail));
function focusMain(i){""",1)
_DK411_JS = _DK411_JS.replace("b.dataset.overlayId=p.overlayId;b.style.left", "b.dataset.overlayId=p.overlayId;b.setAttribute('aria-label','Bindirme '+p.overlayId);b.onclick=()=>focusOverlay(p.overlayId);b.style.left",1)
_DK411_JS = _DK411_JS.replace("const src=a.poster||a.samples?.[0]?.src;if(src){b.style.backgroundImage", "const src=a.poster||a.samples?.[0]?.src||a.samples?.[0];if(typeof src==='string'&&src){b.style.backgroundImage")
_DK411_JS = _DK411_JS.replace("clamp(g.size*overlayDistance()/g.distance,.2,1)", "clamp(g.size*overlayDistance()/g.distance,.1,5)",1)
_DK411_JS = _DK411_JS.replace("Math.max(1,q.r.width-q.w),0,1", "(Math.abs(q.r.width-q.w)<1?1:q.r.width-q.w),-4,5",1).replace("Math.max(1,q.r.height-q.h),0,1", "(Math.abs(q.r.height-q.h)<1?1:q.r.height-q.h),-4,5",1)
# Use the rendered asset geometry rather than the canvas bounds for the selected main layer.
_DK411_JS = _DK411_JS.replace("function syncLayerFrame(){",r"""function mainLayerRect(){const c=clips[selected],a=c&&assets.get(c.id),el=a?.el,r=cv.getBoundingClientRect();if(!el)return null;const iw=a.kind==='image'?el.naturalWidth:el.videoWidth,ih=a.kind==='image'?el.naturalHeight:el.videoHeight;if(!iw||!ih)return {x:r.left,y:r.top,w:r.width,h:r.height};const rotated=c.rotate%180!==0,rw=rotated?ih:iw,rh=rotated?iw:ih,s=(c.fit==='cover'?Math.max(cv.width/rw,cv.height/rh):Math.min(cv.width/rw,cv.height/rh))*(c.zoom||1),w=rw*s*r.width/cv.width,h=rh*s*r.height/cv.height;return {x:r.left+r.width/2+(c.panX||0)*r.width/100-w/2,y:r.top+r.height/2+(c.panY||0)*r.height/100-h/2,w,h}}
function syncLayerFrame(){""",1)
_DK411_JS = _DK411_JS.replace("editLane==='overlay'?overlayRect():{x:r.left,y:r.top,w:r.width,h:r.height}", "editLane==='overlay'?overlayRect():mainLayerRect()",1)
_DK411_JS = _DK411_JS.replace("clamp(Number(c.zoom)||1,.5,3)", "clamp(Number(c.zoom)||1,.1,5)",1).replace("clamp(Number(c.panX)||0,-100,100)", "clamp(Number(c.panX)||0,-250,250)",1).replace("clamp(Number(c.panY)||0,-100,100)", "clamp(Number(c.panY)||0,-250,250)",1)
# Unified pointer gesture handles both main and overlay; capture at document before older canvas handlers.
_DK411_JS = _DK411_JS.replace("function mainLayerRect(){",r"""const freePointers=new Map();let freeGesture=null;
function freeDistance(){const [a,b]=freePointers.values();return a&&b?Math.max(1,Math.hypot(a.x-b.x,a.y-b.y)):1}
function freeBaseline(){const p=freePointers.values().next().value,c=clips[selected],g=freeGesture;if(!p||!g)return;g.x=p.x;g.y=p.y;g.zoom=g.lane==='overlay'?(settings.overlaySize??.45):(c.zoom||1);g.px=g.lane==='overlay'?(settings.overlayX??.5):(c.panX||0);g.py=g.lane==='overlay'?(settings.overlayY??.5):(c.panY||0);g.distance=freeDistance()}
document.addEventListener('pointerdown',e=>{if(!e.target.closest('.edpreview')||e.target.closest('button')||busy||loading||playing||!clips[selected]||!['media','overlay'].includes(editLane)||editLane==='overlay'&&!overlayAt(time))return;const q=editLane==='overlay'?overlayRect():mainLayerRect();if(!q)return;if(!freeGesture&&(e.clientX<q.x-12||e.clientX>q.x+q.w+12||e.clientY<q.y-12||e.clientY>q.y+q.h+12))return;e.preventDefault();e.stopImmediatePropagation();try{cv.setPointerCapture(e.pointerId)}catch{}freePointers.set(e.pointerId,{x:e.clientX,y:e.clientY});if(!freeGesture)freeGesture={lane:editLane,before:snap(),changed:false};freeBaseline()},true);
document.addEventListener('pointermove',e=>{const g=freeGesture;if(!g||!freePointers.has(e.pointerId))return;e.preventDefault();e.stopImmediatePropagation();freePointers.set(e.pointerId,{x:e.clientX,y:e.clientY});const r=cv.getBoundingClientRect(),c=clips[selected];if(!r.width||!r.height)return;if(freePointers.size>=2){const z=clamp(g.zoom*freeDistance()/g.distance,.1,5);if(g.lane==='overlay')settings.overlaySize=z;else c.zoom=z}else if(g.lane==='overlay'){const q=overlayRect();if(!q)return;const dx=r.width-q.w,dy=r.height-q.h;settings.overlayX=clamp(g.px+(e.clientX-g.x)/(Math.abs(dx)<1?1:dx),-4,5);settings.overlayY=clamp(g.py+(e.clientY-g.y)/(Math.abs(dy)<1?1:dy),-4,5)}else{c.panX=clamp(g.px+(e.clientX-g.x)*100/r.width,-250,250);c.panY=clamp(g.py+(e.clientY-g.y)*100/r.height,-250,250)}g.changed=true;draw(time);syncLayerFrame()},true);
function freeEnd(e){const g=freeGesture;if(!g||!freePointers.has(e.pointerId))return;e.stopImmediatePropagation();freePointers.delete(e.pointerId);if(freePointers.size){freeBaseline();return}freeGesture=null;if(g.changed){past.push(g.before);if(past.length>25)past.shift();future=[];refresh();draw(time)}}
document.addEventListener('pointerup',freeEnd,true);document.addEventListener('pointercancel',freeEnd,true);
root.addEventListener('dk-context-volume',e=>{const key=editLane==='music'?'musicVolume':editLane==='overlay'?'overlayVolume':editLane==='voice'?'voiceVolume':'original';if(e.detail.commit){if(contextGainBefore!==null){past.push(contextGainBefore);if(past.length>25)past.shift();future=[];contextGainBefore=null}return}if(busy||loading)return;if(contextGainBefore===null)contextGainBefore=snap();const value=clamp(Number(e.detail.value),0,2);if(key==='original'&&clips[selected])clips[selected].volume=value;else settings[key]=value;const a=key==='overlayVolume'?assets.get(settings.overlay):key==='musicVolume'?assets.get(settings.music):key==='voiceVolume'?assets.get(settings.voice):assets.get(clips[selected]?.id);if(a?.gain)a.gain.gain.value=value});
let contextGainBefore=null;
root.addEventListener('dk-context-volume-open',()=>{const key=editLane==='music'?'musicVolume':editLane==='overlay'?'overlayVolume':editLane==='voice'?'voiceVolume':'original';const value=key==='original'?(clips[selected]?.volume??settings.original??1):(settings[key]??1);root.dispatchEvent(new CustomEvent('dk-context-volume-value',{detail:value}));root.classList.add('dk-volume-open')});
function mainLayerRect(){""",1)
_DK411_JS = _DK411_JS.replace("a.gain.gain.value=settings.original;", "a.gain.gain.value=p.c.volume??settings.original;",1)
_DK411_JS = _DK411_JS.replace("key==='music'?settings.musicVolume:1", "key==='music'?settings.musicVolume:(settings.voiceVolume??1)")
# New UI lives outside legacy panels; a single slider is opened for the selected layer.
_DK411_JS += r"""
(()=>{const root=document.getElementById('ed'),tools=document.getElementById('edTools'),lane=document.getElementById('edOverlayLane');if(!root||!tools||!lane)return;const emit=(n,d)=>root.dispatchEvent(new CustomEvent(n,{detail:d}));
let tap=null;document.addEventListener('pointerdown',e=>{const b=e.target.closest('#edOverlayLane button[data-overlay-id]');tap=b?{id:e.pointerId,key:b.dataset.overlayId,x:e.clientX,y:e.clientY}:null},true);
document.addEventListener('pointerup',e=>{const t=tap;tap=null;if(t&&t.id===e.pointerId&&Math.hypot(e.clientX-t.x,e.clientY-t.y)<8)queueMicrotask(()=>emit('dk-overlay-focus',t.key))},true);
const panel=document.createElement('div');panel.className='dk-context-volume';panel.innerHTML='<div class="dk-volume-head"><span>Ses düzeyi</span><button type="button" aria-label="Onayla">✓</button></div><div class="dk-volume-read"><output>100%</output></div><input type="range" min="0" max="2" step=".01" value="1" aria-label="Ses düzeyi"><div class="dk-slider-scale"><span>0</span><span>200</span></div>';root.append(panel);const slider=panel.querySelector('input'),out=panel.querySelector('output');const update=()=>{out.textContent=Math.round(Number(slider.value)*100)+'%';slider.style.setProperty('--fill',Number(slider.value)*50+'%')};
root.addEventListener('dk-context-volume-value',e=>{slider.value=e.detail;update()});slider.oninput=()=>{update();emit('dk-context-volume',{value:slider.value})};slider.onchange=()=>emit('dk-context-volume',{commit:true});panel.querySelector('button').onclick=()=>{emit('dk-context-volume',{commit:true});root.classList.remove('dk-volume-open','ed-controls-open')};
root.addEventListener('click',e=>{const b=e.target.closest('#edTools button');if(!b)return;const label=b.getAttribute('aria-label')||b.textContent.trim();if((b.dataset.layerTool==='media'||b.dataset.layerTool==='overlay')&&/^Ses( düzeyi)?$/i.test(label)){e.preventDefault();e.stopImmediatePropagation();root.classList.remove('ed-controls-open');emit('dk-context-volume-open')}},true);
root.addEventListener('dk-main-focus',()=>root.classList.remove('dk-volume-open'));root.addEventListener('dk-overlay-focus',()=>root.classList.remove('dk-volume-open'));
for(const id of ['edMusicLane','edVoiceLane'])document.getElementById(id)?.addEventListener('click',()=>{root.classList.remove('ed-controls-open');emit('dk-context-volume-open')});
})();
"""
_DK411_HTML += r"""<style>
#ed #edOverlayLane{flex-shrink:0!important;overflow:visible!important}
#ed #edOverlayLane button[data-overlay-id]{position:absolute!important;z-index:2;pointer-events:auto!important;min-width:1px!important;background-size:auto 100%!important;background-repeat:repeat-x!important}
#ed #edOverlayLane button[data-overlay-id][aria-pressed=true]{z-index:3;outline:2px solid #fff!important}
#ed .ed-layer-frame{max-width:none!important;max-height:none!important;overflow:visible!important}
#ed .edpreview{touch-action:none!important}
#ed .dk-context-volume{display:none;background:#202020;color:#eee;padding:6px 12px 10px;flex:0 0 auto;z-index:12}
#ed.dk-volume-open .dk-context-volume{display:block}
#ed.dk-volume-open #edTools,#ed.dk-volume-open .edsettingswrap{display:none!important}
#ed .dk-volume-head{display:flex;align-items:center;justify-content:space-between;font-size:13px}
#ed .dk-volume-head button{border:0!important;background:transparent!important;min-height:30px!important;width:35px!important;padding:0!important;font-size:19px}
#ed .dk-volume-read{text-align:center;font-size:13px}
#ed .dk-context-volume input{-webkit-appearance:none!important;appearance:none!important;background:transparent!important;border:0!important;padding:0!important;min-height:32px!important;touch-action:none}
#ed .dk-context-volume input::-webkit-slider-runnable-track{height:5px;border-radius:5px;background:linear-gradient(to right,#ddd var(--fill,50%),#555 var(--fill,50%))}
#ed .dk-context-volume input::-webkit-slider-thumb{-webkit-appearance:none;width:18px;height:18px;border-radius:50%;background:#eee;margin-top:-6.5px}
</style>"""


# Stage 6 final polish: timeline pinch priority, exact frame guides and sequential duplication.
_DK411_JS = _DK411_JS.replace("const step=pixelsPerSecond>=70?1:pixelsPerSecond>=35?2:5;", "const step=pixelsPerSecond>=130?.5:pixelsPerSecond>=65?1:pixelsPerSecond>=32?2:5;",1)
_DK411_JS = _DK411_JS.replace("function overlayStart(p){return clamp(Number(p.overlayAt)||0,0,Math.max(0,total()-.25))}", "function overlayStart(p){return Math.max(0,Number(p.overlayAt)||0)}",1)
_DK411_JS = _DK411_JS.replace("const at=overlayStart(p)+overlayLength(p),length=overlayLength(p);if(length<.25||at+length>total()+.001)return status('Bindirmeyi çoğaltmak için ana videoda yeterli süre olmalı.');", "const at=overlayStart(p)+overlayLength(p),length=overlayLength(p);if(length<.25||at+length>total()+.001)return status('Bindirme kopyası için ana videoya yeterli süre ekle.');",1)
_DK411_JS = _DK411_JS.replace("loadOverlay({...p,overlay:id,overlayId:'o'+(++serial),overlayAt:at,overlayLength:length});time=at;", "loadOverlay({...p,overlay:id,overlayId:'o'+(++serial),overlayAt:at,overlayLength:length});editLane='overlay';time=at;root.classList.remove('ed-controls-open');",1)
_DK411_JS = _DK411_JS.replace("function overlayLength(p){", "function overlayLength(p){",1)
_DK411_JS = _DK411_JS.replace("function fitPreview(){const rect=viewport.getBoundingClientRect();if(!rect.width||!rect.height)return;const scale=Math.min(rect.width/cv.width,rect.height/cv.height);", "function fitPreview(){const rect=viewport.getBoundingClientRect();if(!rect.width||!rect.height)return;const scale=Math.min(Math.max(1,rect.width-16)/cv.width,Math.max(1,rect.height-16)/cv.height);",1)
_DK411_JS = _DK411_JS.replace("if(!e.target.closest('.edpreview')||e.target.closest('button')", "if(e.target!==cv||e.target.closest('button')",1)
_DK411_JS = _DK411_JS.replace("const z=clamp(g.zoom*freeDistance()/g.distance,.1,5);if(g.lane==='overlay')settings.overlaySize=z;else c.zoom=z",r"""let z=clamp(g.zoom*freeDistance()/g.distance,.1,5);let target=1;if(g.lane==='overlay'){const a=assets.get(settings.overlay)?.el;if(a?.videoWidth&&a.videoHeight)target=Math.max(cv.width/a.videoWidth,cv.height/a.videoHeight)/Math.min(cv.width/a.videoWidth,cv.height/a.videoHeight)}else{const a=assets.get(c.id),el=a?.el,iw=a?.kind==='image'?el?.naturalWidth:el?.videoWidth,ih=a?.kind==='image'?el?.naturalHeight:el?.videoHeight;if(iw&&ih&&c.fit!=='cover'){const rw=c.rotate%180?ih:iw,rh=c.rotate%180?iw:ih;target=Math.max(cv.width/rw,cv.height/rh)/Math.min(cv.width/rw,cv.height/rh)}}const near=Math.abs(z-target)/target<.035;if(near)z=target;root.classList.toggle('dk-frame-snap',near);if(g.lane==='overlay')settings.overlaySize=z;else c.zoom=z""",1)
_DK411_JS = _DK411_JS.replace("freeGesture=null;if(g.changed)", "freeGesture=null;root.classList.remove('dk-frame-snap');if(g.changed)",1)
# A second finger takes priority over an in-progress single-finger timeline edit.
_DK411_JS = _DK411_JS.replace("function focusOverlay(id){",r"""const timelineTouches=new Map();let timelinePinch=null,timelinePinchRaf=0,timelinePinchNext=null;
function timelinePair(){const [a,b]=timelineTouches.values();return {dist:Math.max(1,Math.hypot(a.x-b.x,a.y-b.y)),center:(a.x+b.x)/2-pinchView.getBoundingClientRect().left}}
document.addEventListener('pointerdown',e=>{if(e.pointerType!=='touch'||!e.target.closest('#edTimeline')||busy||loading||!clips.length)return;timelineTouches.set(e.pointerId,{x:e.clientX,y:e.clientY});if(timelineTouches.size!==2)return;const q=timelinePair();timelinePinch={dist:q.dist,scale:pixelsPerSecond,anchor:(pinchView.scrollLeft+q.center)/pixelsPerSecond};gesture=null;fingers.clear();trimDrag=null;overlayDrag=null;seekPointer=null;pinchSuppress=performance.now()+500;for(const id of timelineTouches.keys()){try{pinchView.setPointerCapture(id)}catch{}}e.preventDefault();e.stopImmediatePropagation()},true);
document.addEventListener('pointermove',e=>{if(!timelineTouches.has(e.pointerId))return;timelineTouches.set(e.pointerId,{x:e.clientX,y:e.clientY});if(!timelinePinch)return;e.preventDefault();e.stopImmediatePropagation();if(timelineTouches.size!==2)return;const q=timelinePair();timelinePinchNext={scale:clamp(timelinePinch.scale*q.dist/timelinePinch.dist,Math.min(timelineMinScale(),160),240),center:q.center,anchor:timelinePinch.anchor};if(!timelinePinchRaf)timelinePinchRaf=requestAnimationFrame(()=>{timelinePinchRaf=0;const p=timelinePinchNext;if(!p)return;timelinePinchNext=null;pixelsPerSecond=p.scale;refresh();pinchView.scrollLeft=Math.max(0,p.anchor*p.scale-p.center)})},true);
function timelineTouchEnd(e){if(!timelineTouches.has(e.pointerId))return;timelineTouches.delete(e.pointerId);if(!timelinePinch)return;e.preventDefault();e.stopImmediatePropagation();pinchSuppress=performance.now()+450;if(!timelineTouches.size){timelinePinch=null;refresh()}}
document.addEventListener('pointerup',timelineTouchEnd,true);document.addEventListener('pointercancel',timelineTouchEnd,true);
function focusOverlay(id){""",1)
# The fixed output frame is separate from the selected media outline.
_DK411_JS += r"""
(()=>{const root=document.getElementById('ed'),cv=document.getElementById('edCanvas');if(!root||!cv)return;const frame=document.createElement('div');frame.className='dk-output-frame';cv.parentElement.append(frame);
const update=()=>{const r=cv.getBoundingClientRect(),p=cv.parentElement.getBoundingClientRect();Object.assign(frame.style,{left:(r.left-p.left)+'px',top:(r.top-p.top)+'px',width:r.width+'px',height:r.height+'px'})};
if(window.ResizeObserver){const ro=new ResizeObserver(update);ro.observe(cv);ro.observe(cv.parentElement)}update();
})();
"""
_DK411_HTML += r"""<style>
#ed #edPlayhead{width:1px!important;pointer-events:none!important}
#ed #edPlayhead:before{width:4px!important;height:4px!important;left:-1.5px!important;pointer-events:none!important}
#ed #edTimeline,#ed #edTimelineInner{touch-action:none!important}
#ed .edpreview{touch-action:pan-y!important}
#ed #edCanvas{touch-action:none!important}
#ed .dk-output-frame{position:absolute;pointer-events:none;z-index:6;box-sizing:border-box;border:1px solid #ddd;border-radius:0!important}
#ed.dk-frame-snap .dk-output-frame{border:2px solid #fff;box-shadow:0 0 4px #fff9}
#ed .ed-layer-frame{z-index:7}
@media(max-width:700px){#ed:not(.ed-controls-open):not(.dk-volume-open){height:auto!important;min-height:100dvh!important;max-height:none!important;overflow:visible!important}#ed:not(.ed-controls-open):not(.dk-volume-open) .edpreviewgroup{flex:0 0 auto!important;min-height:0!important}#ed:not(.ed-controls-open):not(.dk-volume-open) .edpreviewgroup .edpreview{height:38dvh!important;flex:none!important}#ed:not(.ed-controls-open):not(.dk-volume-open) .edworkspace{max-height:35dvh!important;overflow:auto!important}}
</style>"""


# Sequential copy must not silently fail when it reaches the end of the main track.
# Explicit overlay segments can extend the output, with a black background beyond main media.
_DK411_JS = _DK411_JS.replace("total=()=>clips.reduce((s,c)=>s+dur(c),0),startOf=", "mainTotal=()=>clips.reduce((s,c)=>s+dur(c),0),total=()=>Math.min(30,Math.max(mainTotal(),...overlayLayers().map(p=>p.overlayLength==null?0:overlayStart(p)+p.overlayLength))),startOf=",1)
_DK411_JS = _DK411_JS.replace("remaining=30-total()", "remaining=30-mainTotal()",1)
_DK411_JS = _DK411_JS.replace("clips.length>=10||total()>=29.75", "clips.length>=10||mainTotal()>=29.75",1)
_DK411_JS = _DK411_JS.replace("Math.min(dur(c),30-total())", "Math.min(dur(c),30-mainTotal())",1)
_DK411_JS = _DK411_JS.replace("function locate(t){let offset=0;", "function locate(t){if(mainTotal()<total()&&t>=mainTotal())return null;let offset=0;",1)
_DK411_JS = _DK411_JS.replace("if(!p){ctx.fillStyle='#aaa';ctx.font=", "if(!p&&clips.length){drawOverlay(t);for(const layer of allTextLayers())drawTextLayer(layer,t,w,h);return}if(!p){ctx.fillStyle='#aaa';ctx.font=",1)
_DK411_JS = _DK411_JS.replace("if(p&&p.i!==current){await activate(p);current=p.i;last=performance.now()}", "if(p&&p.i!==current){await activate(p);current=p.i;last=performance.now()}else if(!p&&current!==-2){await activate(null);current=-2;last=performance.now()}",1)
_DK411_JS = _DK411_JS.replace("const at=overlayStart(p)+overlayLength(p),length=overlayLength(p);if(length<.25||at+length>total()+.001)return status('Bindirme kopyası için ana videoya yeterli süre ekle.');", "const length=overlayLength(p),at=overlayStart(p)+length;if(length<.25||at+length>30+.001)return status('30 saniyelik proje sınırında kopya için yeterli yer yok.');p.overlayLength=length;",1)
_DK411_JS = _DK411_JS.replace("const overlayKeys=['overlayFilter'", "const overlayKeys=['overlayGroup','overlayFilter'",1)
_DK411_JS = _DK411_JS.replace("(settings.overlayOthers??=[]).push(p);loadOverlay({...p,overlay:id,overlayId:'o'+(++serial),overlayAt:at,overlayLength:length})", "p.overlayGroup=p.overlayGroup||p.overlayId;(settings.overlayOthers??=[]).push(p);loadOverlay({...p,overlay:id,overlayId:'o'+(++serial),overlayAt:at,overlayLength:length})",1)
_DK411_JS = _DK411_JS.replace("rows=[];for(const p of layers)", "rows=[],groups=new Map();for(const p of layers)",1)
_DK411_JS = _DK411_JS.replace("let row=rows.findIndex(end=>end<=at+.001);if(row<0)row=rows.length;rows[row]=at+len;", "const preferred=groups.get(p.overlayGroup);let row=preferred!==undefined&&rows[preferred]<=at+.001?preferred:rows.findIndex(end=>end<=at+.001);if(row<0)row=rows.length;rows[row]=at+len;if(p.overlayGroup)groups.set(p.overlayGroup,row);",1)
_DK411_JS = _DK411_JS.replace("tick.textContent=fmt(t);", "tick.textContent=step<1?fmt(t)+(t%1?',5':',0'):fmt(t);",1)
# Prevent a pinch from committing stale text/music drags.
_DK411_JS = _DK411_JS.replace("trimDrag=null;overlayDrag=null;seekPointer=null;", "trimDrag=null;overlayDrag=null;textLaneDrag=null;seekPointer=null;",1)


# Stage 6 final correction: sequential copies reuse the original decoder when not simultaneous.
_DK411_JS = __import__('re').sub(r"async function overlayDuplicate\(\)\{[^\n]*\}",r"""async function overlayDuplicate(){if(busy||loading||playing||!settings.overlay)return;const p=currentOverlay(),length=overlayLength(p),at=overlayStart(p)+length;if(length<.25||at+length>30+.001)return status('30 saniyelik proje sınırında kopya için yeterli yer yok.');remember();p.overlayLength=length;p.overlayGroup=p.overlayGroup||p.overlayId;(settings.overlayOthers??=[]).push(p);loadOverlay({...p,overlayId:'o'+(++serial),overlayAt:at,overlayLength:length});editLane='overlay';time=at;root.classList.remove('ed-controls-open');refresh();await scrub(at);status('Bindirme devamına çoğaltıldı.')}""",_DK411_JS,count=1)
_DK411_JS = _DK411_JS.replace("if(Math.abs(el.currentTime-target)>=.045||el.seeking)", "if(Math.abs(el.currentTime-target)>=.015||el.seeking)",1)
# Use a separate decoder only if moving a shared-source segment into an overlapping interval.
_DK411_JS = _DK411_JS.replace("const overlayKeys=['overlayGroup'", "const overlayKeys=['overlayRow','overlayGroup'",1)
_DK411_JS = _DK411_JS.replace("function focusOverlay(id){",r"""function detachOverlayIfOverlap(){const p=currentOverlay(),start=overlayStart(p),end=start+overlayLength(p);if(!settings.overlayOthers?.some(o=>o.overlay===p.overlay&&overlayStart(o)<end-.001&&overlayStart(o)+overlayLength(o)>start+.001))return;const a=assets.get(p.overlay);if(!a)return;const el=document.createElement('video');el.playsInline=true;el.preload='none';$('edMedia').append(el);const id=String(++serial);assets.set(id,{...a,id,el,gain:null});settings.overlay=id}
function layerOrder(p){return Number(p.overlayRow??0)}
let verticalHold=null;
function clearVerticalHold(){if(verticalHold){clearTimeout(verticalHold.timer);verticalHold.b.classList.remove('dk-layer-dragging');verticalHold.b.style.removeProperty('transform');verticalHold=null}root.classList.remove('dk-layer-moving')}
document.addEventListener('pointerdown',e=>{if(e.pointerType!=='touch'||busy||playing||loading||timelineTouches.size>1||e.target.closest('.edtrim'))return;const b=e.target.closest('#edTrack .edclip,#edOverlayLane button[data-overlay-id]');if(!b)return;clearVerticalHold();const g={id:e.pointerId,b,main:b.classList.contains('edclip'),index:[...$('edTrack').querySelectorAll('.edclip')].indexOf(b),key:b.dataset.overlayId,x:e.clientX,y:e.clientY,active:false};verticalHold=g;g.timer=setTimeout(()=>{if(verticalHold!==g||timelinePinch)return;g.active=true;gesture=null;fingers.clear();overlayDrag=null;g.b.classList.add('dk-layer-dragging');root.classList.add('dk-layer-moving');try{pinchView.setPointerCapture(g.id)}catch{}},330)},true);
document.addEventListener('pointermove',e=>{const g=verticalHold;if(!g||g.id!==e.pointerId)return;if(timelinePinch){clearVerticalHold();return}const dx=e.clientX-g.x,dy=e.clientY-g.y;if(!g.active){if(Math.hypot(dx,dy)>10)clearVerticalHold();return}e.preventDefault();e.stopImmediatePropagation();g.b.style.transform='translate('+dx+'px,'+dy+'px)'},true);
function finishVertical(e){const g=verticalHold;if(!g||g.id!==e.pointerId)return;const active=g.active,dx=e.clientX-g.x,dy=e.clientY-g.y;clearVerticalHold();if(!active)return;e.preventDefault();e.stopImmediatePropagation();pinchSuppress=performance.now()+450;gesture=null;fingers.clear();overlayDrag=null;if(e.type!=='pointerup'){refresh();return}if(g.main){const c=clips[g.index];if(!c)return;if(dy>35){if(clips.length<2)return status('En az bir ana video kalmalı.');if(assets.get(c.id)?.kind!=='video')return status('Bu sürümde yalnızca video bindirmeye taşınabilir.');mutate(()=>{const at=startOf(g.index),id='o'+(++serial);clips.splice(g.index,1);if(settings.overlay)(settings.overlayOthers??=[]).push(currentOverlay());loadOverlay({overlay:c.id,overlayId:id,overlayAt:at,overlayLength:dur(c),overlaySource:c.start,overlaySize:c.zoom||1,overlayX:.5,overlayY:.5,overlayAlpha:1,overlayVolume:c.volume??settings.original,overlayFilter:c.filter,overlayRow:Math.max(0,...overlayLayers().map(layerOrder))+1});selected=Math.min(g.index,clips.length-1);editLane='overlay';selectTab('overlay');time=at})}else if(Math.abs(dx)>12){const target=clamp(g.index+Math.round(dx/Math.max(30,g.b.offsetWidth)),0,clips.length-1);mutate(()=>{const [part]=clips.splice(g.index,1);clips.splice(target,0,part);selected=target;editLane='media';time=startOf(target)})}}else{chooseOverlay(g.key);const p=currentOverlay();if(!p.overlay)return;editLane='overlay';if(e.clientY<$('edTrack').getBoundingClientRect().bottom&&dy< -30){if(clips.length>=10||mainTotal()+overlayLength(p)>30)return status('Ana video sınırı doldu.');mutate(()=>{const length=overlayLength(p),at=overlayStart(p);let i=0;while(i<clips.length&&startOf(i)<at)i++;clips.splice(i,0,{id:p.overlay,start:p.overlaySource||0,end:(p.overlaySource||0)+length,fit:'contain',zoom:p.overlaySize??1,panX:0,panY:0,rotate:0,filter:p.overlayFilter||'none',motion:'none',fade:'none',volume:p.overlayVolume??1});const others=settings.overlayOthers||[];loadOverlay(others.pop());settings.overlayOthers=others;selected=i;editLane='media';selectTab('clip');time=startOf(i)})}else{mutate(()=>{settings.overlayLength=overlayLength(p);settings.overlayAt=clamp(overlayStart(p)+dx/pixelsPerSecond,0,30-settings.overlayLength);if(Math.abs(dy)>22){const row=Number(g.b.dataset.overlayRow)||0;settings.overlayRow=clamp(row+Math.round(dy/48),0,Math.max(0,overlayLayers().length-1));delete settings.overlayGroup}detachOverlayIfOverlap()})}}refresh();scrub(time)}
document.addEventListener('pointerup',finishVertical,true);document.addEventListener('pointercancel',finishVertical,true);
function focusOverlay(id){""",1)
_DK411_JS = _DK411_JS.replace("if(g.moved)mutate(()=>{settings.overlayAt=g.next});", "if(g.moved)mutate(()=>{settings.overlayAt=g.next;detachOverlayIfOverlap()});",1)
_DK411_JS = _DK411_JS.replace("const preferred=groups.get(p.overlayGroup);let row=preferred!==undefined&&rows[preferred]<=at+.001?preferred:rows.findIndex(end=>end<=at+.001);if(row<0)row=rows.length;rows[row]=at+len;", "const preferred=p.overlayRow??groups.get(p.overlayGroup);let row=preferred!==undefined&&(rows[preferred]??0)<=at+.001?preferred:rows.findIndex(end=>end<=at+.001);if(row<0)row=rows.length;while(rows.length<=row)rows.push(0);rows[row]=at+len;",1)
_DK411_JS = _DK411_JS.replace("b.dataset.overlayId=p.overlayId;b.setAttribute", "b.dataset.overlayId=p.overlayId;b.dataset.overlayRow=String(row);b.setAttribute",1)
_DK411_JS = _DK411_JS.replace("Number(a.overlayId?.slice(1)||0)-Number(b.overlayId?.slice(1)||0)", "layerOrder(a)-layerOrder(b)||Number(a.overlayId?.slice(1)||0)-Number(b.overlayId?.slice(1)||0)",1)
_DK411_JS = _DK411_JS.replace("if(a.gain)a.gain.gain.value=p.overlayVolume??1;if(play&&a.el.paused)", "if(play&&!a.gain&&ac){const source=ac.createMediaElementSource(a.el);a.gain=ac.createGain();source.connect(a.gain);a.gain.connect(master)}if(a.gain)a.gain.gain.value=p.overlayVolume??1;if(play&&a.el.paused)",1)
_DK411_HTML += r"""<style>
#ed .dk-output-frame{border:0!important;box-shadow:none!important}
#ed.dk-frame-snap .dk-output-frame{border:1px solid #ddd!important;box-shadow:0 0 3px #fff7!important}
#ed .ed-layer-frame{opacity:0}
#ed.dk-layer-moving .ed-layer-frame,#ed[data-layer-context=overlay] .ed-layer-frame{opacity:1}
#ed:not(.ed-expanded):not(.ed-controls-open):not(.dk-volume-open){height:auto!important;min-height:100dvh!important;max-height:none!important;overflow:visible!important;justify-content:flex-start!important}
#ed:not(.ed-expanded):not(.ed-controls-open):not(.dk-volume-open) .edpreviewgroup{flex:0 0 auto!important;min-height:0!important}
#ed:not(.ed-expanded):not(.ed-controls-open):not(.dk-volume-open) .edpreviewgroup .edpreview{height:clamp(180px,40dvh,410px)!important;flex:none!important}
#ed:not(.ed-expanded):not(.ed-controls-open):not(.dk-volume-open) .edworkspace{flex:0 0 auto!important;min-height:160px!important;max-height:42dvh!important;overflow:auto!important}
#ed:not(.ed-expanded):not(.ed-controls-open):not(.dk-volume-open) #edTimeline{min-height:130px!important;max-height:38dvh!important}
#ed #edTools{flex:0 0 auto!important;min-height:56px!important}
#ed .dk-layer-dragging{z-index:20!important;opacity:.8;outline:2px solid white!important;pointer-events:none!important}
</style>"""

# Full-screen reference layout before stage 7; retain the stage 1–6 editor engine.
_DK411_HTML += r"""<style>
#ed{--edbg:#151515;--edcard:#232323;--edtext:#eee;--edmuted:#aaa;--edline:#414141;background:#151515!important;color:#eee!important;box-sizing:border-box}
#ed .edhead{background:#151515!important;box-shadow:none!important;border:0!important;gap:7px!important}
#ed .edhead .edbtn{font-size:25px!important;background:transparent!important;border:0!important;box-shadow:none!important}
#ed .edhead .edbrand{flex:1 1 auto!important;font-size:13px!important;min-width:0!important}
#ed .edhead .edbrand small,#ed .edhead .edbrandmark{display:none!important}
#ed .edhead #edQuality{width:auto!important;max-width:90px!important;min-height:34px!important;padding:4px!important;background:#292929!important;color:#eee!important}
#ed .edhead #edExport{background:#eee!important;color:#111!important;white-space:nowrap!important}
#ed .edpreviewgroup,#ed .edpreviewgroup .edpreview{background:#151515!important;border:0!important;box-shadow:none!important;border-radius:0!important}
#ed #edRatioBadge,#ed #edCenterPlay{display:none!important}
#ed .edtransport{display:flex!important;align-items:center!important;justify-content:space-between!important;background:transparent!important;border:0!important;gap:5px!important}
#ed .edtransport button{border:0!important;background:transparent!important;box-shadow:none!important}
#ed .edtransport #edPlay{margin:auto!important;flex:0 0 44px!important;font-size:20px!important}
#ed .edtransport #edSeek{flex:1 1 30px!important;min-width:20px!important}
#ed .edtransport #edTime{font-size:10px!important}
#ed .edworkspace{background:#1d1d1d!important;border:0!important;border-radius:0!important;box-shadow:none!important;padding:4px 0!important}
#ed .edtimelineshell{gap:4px!important;align-items:flex-start!important}
#ed .dk-reference-rail{flex:0 0 65px;display:flex;flex-direction:column;gap:4px;padding-top:24px}
#ed .dk-reference-rail button{width:100%!important;min-height:34px!important;padding:3px!important;font-size:10px!important;line-height:1.15!important;background:#292929!important;color:#eee!important;border:0!important;box-shadow:none!important}
#ed .dk-reference-rail #edAdd{margin:0!important;min-height:48px!important;flex:none!important}
#ed #edMusicLane:empty,#ed #edTextLane:empty{display:block!important;height:32px!important;min-height:32px!important;background:#292929!important;cursor:pointer}
#ed #edMusicLane:empty::before,#ed #edTextLane:empty::before{display:block!important;color:#aaa!important;font-size:12px!important;padding:7px 12px!important}
#ed #edMusicLane:empty::before{content:'+ Ses ekle'!important}
#ed #edTextLane:empty::before{content:'+ Metin ekle'!important}
#ed #edPlayhead{width:1px!important;pointer-events:none!important}
#ed #edTools{background:#1d1d1d!important;border-top:1px solid #333!important;border-radius:0!important;box-shadow:none!important}
#ed #edTools button{background:transparent!important;color:#eee!important}
#ed #edTools button[aria-pressed=true]{background:#343434!important}
@media(max-width:900px) and (orientation:portrait){
#ed,#ed.ed-controls-open,#ed.dk-volume-open,#ed:not(.ed-expanded):not(.ed-controls-open):not(.dk-volume-open){display:flex!important;flex-direction:column!important;height:100dvh!important;min-height:0!important;max-height:100dvh!important;overflow:hidden!important;gap:0!important;padding:0 0 env(safe-area-inset-bottom,0px)!important;margin:0!important;width:100%!important}
#ed .edhead{flex:0 0 auto!important;position:relative!important;padding:5px 8px!important;min-height:42px!important}
#ed .edpreviewgroup,#ed:not(.ed-expanded):not(.ed-controls-open):not(.dk-volume-open) .edpreviewgroup{flex:1 1 0!important;display:flex!important;flex-direction:column!important;min-height:60px!important;margin:0!important;padding:0!important}
#ed .edpreviewgroup .edpreview,#ed:not(.ed-expanded):not(.ed-controls-open):not(.dk-volume-open) .edpreviewgroup .edpreview{flex:1 1 0!important;height:0!important;min-height:0!important;max-height:none!important}
#ed .edtransport{flex:0 0 34px!important;padding:0 6px!important}
#ed .edworkspace,#ed:not(.ed-expanded):not(.ed-controls-open):not(.dk-volume-open) .edworkspace{flex:0 1 28dvh!important;min-height:100px!important;max-height:32dvh!important;overflow-y:auto!important;overscroll-behavior:contain}
#ed #edTimeline,#ed:not(.ed-expanded):not(.ed-controls-open):not(.dk-volume-open) #edTimeline{min-height:120px!important;max-height:none!important;overflow-x:auto!important}
#ed #edTools{flex:0 0 56px!important;min-height:56px!important;margin:0!important;padding:0 4px!important;position:relative!important;bottom:auto!important}
#ed .edfoot,#ed .edquick{display:none!important}
#ed #edStatus{flex:0 0 auto!important;max-height:18px!important;min-height:0!important;margin:0 5px!important;font-size:10px!important;overflow:auto!important}
#ed.ed-controls-open .edworkspace,#ed.dk-volume-open .edworkspace{flex-basis:21dvh!important;min-height:65px!important}
#ed.ed-expanded .edworkspace,#ed.ed-expanded #edTools{display:none!important}
}
</style>"""
_DK411_JS = _DK411_JS.replace("let contextGainBefore=null;",r"""root.addEventListener('dk-reference-clip-volume',()=>{if(!clips.length||busy||loading)return;editLane='media';root.classList.remove('ed-controls-open');root.dispatchEvent(new CustomEvent('dk-context-volume-open'))});
let contextGainBefore=null;""",1)
_DK411_JS += r"""
(()=>{
 const root=document.getElementById('ed'),get=id=>document.getElementById(id);if(!root)return;
 const head=root.querySelector('.edhead'),transport=root.querySelector('.edtransport'),shell=root.querySelector('.edtimelineshell'),add=get('edAdd'),quality=get('edQuality'),tools=get('edTools');
 if(!head||!transport||!shell||!add||!tools)return;
 if(quality){head.insertBefore(quality,get('edExport'));quality.setAttribute('aria-label','Dışa aktarma kalitesi')}
 const undo=get('edUndo'),redo=get('edRedo'),expand=get('edExpand');if(expand)transport.prepend(expand);if(undo)transport.append(undo);if(redo)transport.append(redo);
 const back=head.querySelector('a.edbtn');if(back){back.textContent='×';back.setAttribute('aria-label','Editörü kapat')}
 const rail=document.createElement('div');rail.className='dk-reference-rail';shell.insertBefore(rail,add);rail.append(add);
 const make=(label,fn)=>{const b=document.createElement('button');b.type='button';b.textContent=label;b.addEventListener('click',fn);rail.append(b);return b};
 const volume=make('◖ Klip sesi',()=>root.dispatchEvent(new CustomEvent('dk-reference-clip-volume')));
 const music=make('♫ Ses ekle',()=>get('edMusicAdd')?.click());
 const text=make('T Metin ekle',()=>root.dispatchEvent(new CustomEvent('dk-text-add')));
 const track=get('edTrack'),sync=()=>{const empty=!track?.querySelector('.edclip');volume.disabled=empty||add.disabled;text.disabled=empty||add.disabled;music.disabled=add.disabled};
 if(track)new MutationObserver(sync).observe(track,{childList:true});new MutationObserver(sync).observe(add,{attributes:true,attributeFilter:['disabled']});sync();
 // Empty lane taps use the same existing actions as the rail. Nonempty lanes keep their drag handlers.
 for(const [id,action] of [['edMusicLane',()=>music.click()],['edTextLane',()=>text.click()]]){
 const lane=get(id);if(!lane)continue;let tap=null;
 document.addEventListener('pointerdown',e=>{if(e.target===lane&&!lane.children.length)tap={id:e.pointerId,x:e.clientX,y:e.clientY};else tap=null},true);
 document.addEventListener('pointerup',e=>{const p=tap;tap=null;if(p&&p.id===e.pointerId&&Math.hypot(e.clientX-p.x,e.clientY-p.y)<8&&e.target===lane&&!lane.children.length)action()},true);
 }
 const fx=tools.querySelector('[data-tab=fx]');if(fx)fx.hidden=false;
 const order=['clip','sound','text','fx','overlay','settings'];for(const tab of order){const b=tools.querySelector('[data-tab='+tab+']');if(b)tools.append(b)}
})();
"""

# Compact icon-only playback bar and viewport fit.
_DK411_HTML += r"""<style>
body:has(#ed){margin:0!important;padding:0!important;overflow:hidden!important}
body:has(#ed)>p{display:none!important}
#ed .edpreviewgroup .edtransport{display:grid!important;grid-template-columns:36px 1fr 44px 1fr 36px 36px!important;align-items:center!important;gap:2px!important;padding:0 6px!important;min-height:38px!important;flex:0 0 38px!important}
#ed .edtransport #edExpand{grid-column:1!important}
#ed .edtransport #edTime{grid-column:2!important;grid-row:1!important;white-space:nowrap!important;font-size:10px!important;justify-self:start}
#ed .edtransport #edPlay{grid-column:3!important;grid-row:1!important;position:relative!important;font-size:0!important;width:40px!important;min-width:0!important;height:36px!important;min-height:36px!important;padding:0!important}
#ed .edtransport #edPlay:after{content:'';display:block;margin:auto;width:0;height:0;border-top:7px solid transparent;border-bottom:7px solid transparent;border-left:11px solid currentColor}
#ed .edtransport #edPlay[data-playing=true]:after{width:10px;height:14px;border:0;border-left:3px solid currentColor;border-right:3px solid currentColor}
#ed .edtransport #edSeek{display:none!important}
#ed .edtransport #edUndo{grid-column:5!important;grid-row:1!important}
#ed .edtransport #edRedo{grid-column:6!important;grid-row:1!important}
#ed .edtransport :is(#edExpand,#edUndo,#edRedo){width:34px!important;min-width:0!important;max-width:34px!important;height:34px!important;min-height:34px!important;padding:0!important;display:grid!important;place-items:center!important;font-size:22px!important;color:#eee!important;background:transparent!important;border:0!important;box-shadow:none!important}
#ed .edtransport :is(#edUndo,#edRedo) svg{width:20px!important;height:20px!important}
#ed .edtransport button:disabled{opacity:.4!important}
#ed .edhead a.edbtn{border:0!important;box-shadow:none!important;background:transparent!important}
#ed .dk-reference-rail{gap:3px!important;padding-top:20px!important}
#ed .dk-reference-rail button{min-height:28px!important}
#ed .dk-reference-rail button:nth-child(n+3){display:none!important}
#ed #edTimeline{scrollbar-width:none!important}
#ed #edTimeline::-webkit-scrollbar{display:none!important}
@media(max-width:900px) and (orientation:portrait){
body:has(#ed){height:100dvh!important}
#ed,#ed.ed-controls-open,#ed.dk-volume-open,#ed:not(.ed-expanded):not(.ed-controls-open):not(.dk-volume-open){height:var(--dk-visible-height,100dvh)!important;max-height:var(--dk-visible-height,100dvh)!important;min-height:0!important;overflow:hidden!important}
#ed .edworkspace,#ed:not(.ed-expanded):not(.ed-controls-open):not(.dk-volume-open) .edworkspace{flex:0 1 24dvh!important;min-height:85px!important}
#ed #edTools{flex:0 0 56px!important;min-height:56px!important;max-height:56px!important}
}
</style>"""
_DK411_JS += r"""
(()=>{const root=document.getElementById('ed'),play=document.getElementById('edPlay');if(!root||!play)return;
const update=()=>{const t=play.textContent||'';const p=/duraklat|pause|⏸|Ⅱ/i.test(t);play.dataset.playing=String(p);play.setAttribute('aria-label',p?'Duraklat':'Oynat')};
new MutationObserver(update).observe(play,{childList:true,subtree:true,characterData:true});update();
const fit=()=>root.style.setProperty('--dk-visible-height',Math.floor(window.visualViewport?.height||window.innerHeight)+'px');fit();window.addEventListener('resize',fit);window.visualViewport?.addEventListener('resize',fit);
})();
"""

# Stage 7 entry: compact transport and independent filter shortcut.
_DK411_HTML += r"""<style>
#ed .edpreviewgroup .edtransport{grid-template-columns:30px minmax(45px,1fr) auto 30px 30px 30px!important;gap:4px!important}
#ed .edtransport #edPlay{grid-column:1!important;width:30px!important;height:34px!important;min-height:34px!important}
#ed .edtransport #edPlay:after{border-top-width:5px;border-bottom-width:5px;border-left-width:8px}
#ed .edtransport #edPlay[data-playing=true]:after{width:8px;height:11px;border:0;border-left:2px solid currentColor;border-right:2px solid currentColor}
#ed .edtransport #edSeek{display:block!important;grid-column:2!important;grid-row:1!important;width:100%!important;min-width:0!important;height:28px!important;min-height:28px!important;padding:0!important;margin:0!important;appearance:none!important;-webkit-appearance:none!important;background:transparent!important;border:0!important;box-shadow:none!important;touch-action:pan-x}
#ed #edSeek::-webkit-slider-runnable-track{height:2px;background:#777;border-radius:2px}
#ed #edSeek::-webkit-slider-thumb{-webkit-appearance:none;width:8px;height:8px;border-radius:50%;background:#eee;margin-top:-3px}
#ed #edSeek::-moz-range-track{height:2px;background:#777;border-radius:2px}
#ed #edSeek::-moz-range-thumb{width:8px;height:8px;border:0;background:#eee;border-radius:50%}
#ed .edtransport #edTime{grid-column:3!important;font-size:10px!important}
#ed .edtransport #edExpand{grid-column:4!important;grid-row:1!important}
#ed .edtransport :is(#edExpand,#edUndo,#edRedo){width:30px!important;max-width:30px!important;font-size:18px!important}
#ed #edTools button.dk-filter-shortcut{display:none!important}
#ed:not([data-layer-context=overlay]):not([data-layer-context=text]) #edTools:not([data-context=text]) button.dk-filter-main{display:flex!important;flex-direction:column;align-items:center;justify-content:center;gap:3px}
#ed[data-layer-context=overlay] #edTools button.dk-filter-overlay{display:flex!important;flex-direction:column;align-items:center;justify-content:center;gap:3px}
#ed .dk-filter-shortcut svg{width:20px;height:20px}
#ed[data-dk-tool=Filtre] [data-panel=fx] > :not(#edFilter):not(label[for=edFilter]){display:none!important}
</style>"""
_DK411_JS = _DK411_JS.replace("'Efektler':['edFilter']", "'Efektler':['edFilter'],'Filtre':['edFilter']",1)
_DK411_JS += r"""
(()=>{const root=document.getElementById('ed'),tools=document.getElementById('edTools');if(!root||!tools)return;
const emit=(n,d)=>root.dispatchEvent(new CustomEvent(n,{detail:d}));
for(const overlay of [false,true]){
const b=document.createElement('button');b.type='button';b.className='dk-filter-shortcut '+(overlay?'dk-filter-overlay':'dk-filter-main');b.setAttribute('aria-label','Filtre');b.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="9" cy="9" r="5"/><circle cx="15" cy="9" r="5"/><circle cx="12" cy="15" r="5"/></svg><small>Filtre</small>';
b.onclick=()=>{if(!document.querySelector('#edTrack .edclip'))return;if(overlay){emit('dk-overlay-panel','effect')}else{emit('dk-main-panel','fx');root.dataset.dkTool='Filtre'}};
const target=[...tools.querySelectorAll('button')].find(x=>overlay?x.dataset.layerTool==='overlay'&&x.getAttribute('aria-label')==='Efektler':x.dataset.layerTool==='media'&&x.getAttribute('aria-label')==='Efektler');if(target)target.after(b);else tools.append(b);
}
})();
"""

# Stage 7: independent color presets, adjustments, timed clip effects and transitions.
_DK411_JS = _DK411_JS.replace("function draw(t){",r"""function dk7Preset(p){const k=p.dk7Filter;if(!k)return p.filter||p.overlayFilter||'none';const n=(p.dk7Intensity??100)/100;switch(k){case 'mono':return 'grayscale('+n+')';case 'warm':return 'sepia('+(.45*n)+') saturate('+(1+.35*n)+')';case 'cool':return 'sepia('+(.2*n)+') hue-rotate('+(185*n)+'deg) saturate('+(1-.15*n)+')';case 'cinema':return 'contrast('+(1+.28*n)+') saturate('+(1-.3*n)+')';case 'vintage':return 'sepia('+(.75*n)+') contrast('+(1-.18*n)+')';case 'vivid':return 'saturate('+(1+.65*n)+')';default:return 'none'}}
function dk7Active(p,t,length){const e=p.dk7Effect;if(!e||e.kind==='none')return null;const a=Math.max(0,e.start||0),b=Math.min(length,a+(e.duration??length));return t>=a&&t<b?e:null}
function dk7Filter(p,t,length){const a=p.dk7Adjust||{},e=dk7Active(p,t,length),f=[dk7Preset(p)];if(a.brightness)f.push('brightness('+(1+a.brightness/125)+')');if(a.contrast)f.push('contrast('+(1+a.contrast/125)+')');if(a.saturation)f.push('saturate('+(1+a.saturation/100)+')');if(a.temperature>0)f.push('sepia('+(a.temperature/220)+')');if(a.temperature<0)f.push('sepia('+(-a.temperature/350)+') hue-rotate('+(a.temperature*-1.8)+'deg)');if(a.exposure)f.push('brightness('+Math.pow(2,a.exposure/100)+')');if(e){const n=(e.intensity??50)/100;if(e.kind==='blur')f.push('blur('+(n*12)+'px)');if(e.kind==='glow')f.push('brightness('+(1+n*.65)+') saturate('+(1+n*.4)+')');if(e.kind==='glitch')f.push('hue-rotate('+(Math.sin(t*38)*n*100)+'deg)');if(e.kind==='film')f.push('sepia('+(.5*n)+') contrast('+(1+n*.35)+') brightness('+(1+Math.sin(t*41)*.07*n)+')');if(e.kind==='neon')f.push('saturate('+(1+n*2)+') contrast('+(1+n*.5)+')');if(e.kind==='flash')f.push('brightness('+(1+Math.pow((1+Math.sin(t*15))/2,8)*n*2)+')')}return f.filter(x=>x&&x!=='none').join(' ')||'none'}
function dk7Transform(p,t,length,w,h){const e=dk7Active(p,t,length);if(!e)return;const n=(e.intensity??50)/100;if(e.kind==='shake'||e.kind==='glitch')ctx.translate(Math.sin(t*47)*w*.035*n,Math.cos(t*39)*h*.018*n);if(e.kind==='mirror')ctx.scale(-1,1)}
function dk7Transition(c,local,length,w,h){const tr=c.dk7Transition;if(!tr||tr.kind==='none')return;const span=Math.min(length,Math.max(.1,tr.duration||.35)),p=Math.max(0,Math.min(1,local/span));if(p>=1)return;if(tr.kind==='fade'||tr.kind==='white'){ctx.fillStyle=tr.kind==='white'?'rgba(255,255,255,'+(1-p)+')':'rgba(0,0,0,'+(1-p)+')';ctx.fillRect(0,0,w,h)}}
function dk7TransitionTransform(c,local,length,w,h){const tr=c.dk7Transition;if(!tr)return;const p=Math.max(0,Math.min(1,local/Math.min(length,Math.max(.1,tr.duration||.35))));if(p>=1)return;if(tr.kind==='slide')ctx.translate((1-p)*w,0);if(tr.kind==='zoom')ctx.scale(.5+.5*p,.5+.5*p);if(tr.kind==='rotate')ctx.rotate((1-p)*Math.PI/2)}
function draw(t){""",1)
_DK411_JS = _DK411_JS.replace("ctx.rotate(c.rotate*Math.PI/180);ctx.filter=c.filter;", "ctx.rotate(c.rotate*Math.PI/180);dk7TransitionTransform(c,local,dur(c),w,h);dk7Transform(c,local,dur(c),w,h);if(c.dk7Mirror)ctx.scale(-1,1);ctx.filter=dk7Filter(c,local,dur(c));",1)
_DK411_JS = _DK411_JS.replace("ctx.restore();if(c.fade==='fade')", "ctx.restore();dk7Transition(c,local,dur(c),w,h);if(c.fade==='fade'&&!c.dk7Transition)",1)
_DK411_JS = _DK411_JS.replace("const overlayKeys=['overlayRow'", "const overlayKeys=['dk7Filter','dk7Intensity','dk7Adjust','dk7Effect','overlayRow'",1)
_DK411_JS = _DK411_JS.replace("ctx.filter=p.overlayFilter||'none';try{ctx.drawImage", "ctx.filter=dk7Filter(p,local,overlayLength(p));const eff=dk7Active(p,local,overlayLength(p));if(eff?.kind==='shake'||eff?.kind==='glitch')ctx.translate(Math.sin(local*47)*w*.02,Math.cos(local*39)*h*.01);try{ctx.drawImage",1)
_DK411_JS = _DK411_JS.replace("else if(settings.ratio==='16:9')w=Math.round(s*16/9/2)*2;", "else if(settings.ratio==='16:9')w=Math.round(s*16/9/2)*2;else if(settings.ratio==='4:5')h=Math.round(s*5/4/2)*2;",1)
_DK411_HTML = _DK411_HTML.replace('<button data-ratio="1:1">1:1</button>','<button data-ratio="1:1">1:1</button><button data-ratio="4:5">4:5</button>',1)
_DK411_JS = _DK411_JS.replace("let contextGainBefore=null;",r"""let dk7Before=null;
function dk7Target(){return editLane==='overlay'&&settings.overlay?settings:clips[selected]}
function dk7Length(){return editLane==='overlay'&&settings.overlay?overlayLength(currentOverlay()):clips[selected]?dur(clips[selected]):0}
function dk7Publish(){const p=dk7Target();root.dispatchEvent(new CustomEvent('dk7-state',{detail:p?{filter:p.dk7Filter||'original',intensity:p.dk7Intensity??100,adjust:p.dk7Adjust||{},effect:p.dk7Effect||{kind:'none',start:0,duration:dk7Length(),intensity:50},transition:p.dk7Transition||{kind:'none',duration:.35},length:dk7Length(),mirror:!!p.dk7Mirror,overlay:editLane==='overlay'}:null}))}
root.addEventListener('dk7-open',e=>{if(busy||playing||loading||!clips[selected])return;if(e.detail==='transition'||e.detail==='format')editLane='media';root.classList.remove('dk-volume-open');selectTab(e.detail==='format'?'settings':'fx');root.dataset.dk7=e.detail;root.classList.add('ed-controls-open');dk7Publish()});
root.addEventListener('dk7-change',e=>{const p=dk7Target(),d=e.detail;if(!p||busy||playing||loading)return;if(d.phase==='commit'){if(dk7Before!==null){past.push(dk7Before);if(past.length>25)past.shift();future=[];dk7Before=null;refresh();draw(time)}return}
if(d.phase==='live'){if(dk7Before===null)dk7Before=snap()}else remember();
if(d.key==='adjust'){p.dk7Adjust={...(p.dk7Adjust||{}),[d.field]:d.value}}else if(d.key==='effect'){p.dk7Effect={kind:'none',start:0,duration:dk7Length(),intensity:50,...p.dk7Effect,[d.field]:d.value}}else if(d.key==='transition'){p.dk7Transition={kind:'none',duration:.35,...p.dk7Transition,[d.field]:d.value}}else if(d.key==='resetAdjust'){p.dk7Adjust={}}else p[d.key]=d.value;
if(editLane==='overlay'){if(!overlayActive(currentOverlay(),time))time=overlayStart(currentOverlay())}else if(locate(time)?.i!==selected)time=startOf(selected);
if(d.key==='effect'&&d.field==='start')time=editLane==='overlay'?overlayStart(currentOverlay())+d.value:startOf(selected)+d.value;
if(d.phase!=='live'){refresh();scrub(time);dk7Publish()}else{draw(time);clock()}});
root.addEventListener('dk7-read',dk7Publish);
let contextGainBefore=null;""",1)
_DK411_HTML += r"""<style>
#ed #edTools .dk7-tool{display:none!important}
#ed:not([data-layer-context=overlay]) #edTools:not([data-context=text]) .dk7-main,#ed[data-layer-context=overlay] #edTools .dk7-overlay{display:flex!important;flex-direction:column;align-items:center;justify-content:center;gap:3px}
#ed #edTools .dk7-tool svg{width:21px;height:21px}
#ed #edTools .dk-filter-shortcut,#ed #edTools [data-tab=fx],#ed #edTools button[aria-label="Efektler"]{display:none!important}
#ed .dk7-panel{display:none;padding:7px 10px 10px;background:#202020;color:#eee}
#ed[data-dk7].ed-controls-open .dk7-panel{display:block}
#ed[data-dk7].ed-controls-open .edsettingswrap>[data-panel],#ed[data-dk7].ed-controls-open .edsettingswrap>.ed-panel-head{display:none!important}
#ed[data-dk7="format"].ed-controls-open .edsettingswrap>[data-panel=settings]{display:block!important}
#ed .dk7-head{display:flex;align-items:center;justify-content:space-between;margin-bottom:7px;font-size:13px}
#ed .dk7-head button{min-height:30px!important;border:0!important;background:transparent!important;padding:3px 9px!important}
#ed .dk7-options{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none;padding:3px 0 8px}
#ed .dk7-options button{flex:0 0 auto;min-height:34px!important;font-size:11px!important;padding:6px 10px!important}
#ed .dk7-options button[aria-pressed=true]{background:#eee!important;color:#111!important}
#ed .dk7-row{display:grid;grid-template-columns:90px minmax(0,1fr) 43px;align-items:center;gap:6px;min-height:32px;font-size:11px}
#ed .dk7-row input{min-height:26px!important;height:26px!important;background:transparent!important;border:0!important;padding:0!important;accent-color:#ddd}
#ed .dk7-row output{text-align:right;font-variant-numeric:tabular-nums}
#ed .dk7-note{font-size:10px;color:#aaa}
</style>"""
_DK411_JS += r"""
(()=>{const root=document.getElementById('ed'),tools=document.getElementById('edTools'),wrap=root?.querySelector('.edsettingswrap');if(!root||!tools||!wrap)return;
const emit=(n,d)=>root.dispatchEvent(new CustomEvent(n,{detail:d}));let state=null,mode='';
const panel=document.createElement('section');panel.className='dk7-panel';wrap.append(panel);
const names={filter:'Filtreler',effect:'Efektler',adjust:'Ayarla',transition:'Geçişler',format:'Format'};
const shapes={filter:'M9 4a5 5 0 1 0 0 10M15 4a5 5 0 1 1 0 10M7 15a5 5 0 1 0 10 0',effect:'M12 2l3 7 7 3-7 3-3 7-3-7-7-3 7-3z',adjust:'M3 6h18M3 12h18M3 18h18M7 3v6M16 9v6M10 15v6',transition:'M3 8h17l-4-4m4 12H3l4 4',format:'M3 8V3h5m8 0h5v5M3 16v5h5m8 0h5v-5'};
function tool(kind,overlay){const b=document.createElement('button');b.type='button';b.className='dk7-tool '+(overlay?'dk7-overlay':'dk7-main');b.setAttribute('aria-label',names[kind]);b.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="'+shapes[kind]+'"/></svg><small>'+names[kind]+'</small>';b.onclick=()=>{mode=kind;emit('dk7-open',kind)};const anchor=[...tools.children].find(x=>overlay?x.dataset.layerTool==='overlay'&&x.getAttribute('aria-label')==='Efektler':x.dataset.layerTool==='media'&&x.getAttribute('aria-label')==='Efektler');if(anchor)anchor.before(b);else tools.append(b)}
for(const kind of ['filter','effect','adjust','transition','format'])tool(kind,false);for(const kind of ['filter','effect','adjust'])tool(kind,true);
function change(key,value,field,phase){emit('dk7-change',{key,value,field,phase})}
function choices(items,selected,fn){const row=document.createElement('div');row.className='dk7-options';for(const [label,value] of items){const b=document.createElement('button');b.type='button';b.textContent=label;b.setAttribute('aria-pressed',String(value===selected));b.onclick=()=>fn(value);row.append(b)}panel.append(row)}
function slider(label,key,field,value,min,max,step,unit){const row=document.createElement('label');row.className='dk7-row';const name=document.createElement('span');name.textContent=label;const input=document.createElement('input');input.type='range';input.min=min;input.max=max;input.step=step;input.value=value;input.setAttribute('aria-label',label);const out=document.createElement('output');const read=()=>out.textContent=(step<1?Number(input.value).toFixed(1):input.value)+unit;read();input.oninput=()=>{read();change(key,Number(input.value),field,'live')};input.onchange=()=>change(key,Number(input.value),field,'commit');row.append(name,input,out);panel.append(row)}
function render(){if(!state||!mode)return;panel.replaceChildren();const head=document.createElement('div');head.className='dk7-head';const title=document.createElement('strong');title.textContent=names[mode];const close=document.createElement('button');close.type='button';close.textContent='✓';close.setAttribute('aria-label','Onayla');close.onclick=()=>{change('',0,'','commit');delete root.dataset.dk7;mode='';emit('dk-panel-confirm')};head.append(title,close);panel.append(head);
if(mode==='filter'){choices([['Orijinal','original'],['Siyah beyaz','mono'],['Sıcak','warm'],['Soğuk','cool'],['Sinematik','cinema'],['Vintage','vintage'],['Canlı','vivid']],state.filter,v=>change('dk7Filter',v));slider('Yoğunluk','dk7Intensity',null,state.intensity,0,100,1,'%')}
if(mode==='adjust'){for(const [label,k] of [['Parlaklık','brightness'],['Kontrast','contrast'],['Doygunluk','saturation'],['Renk sıcaklığı','temperature'],['Pozlama','exposure']])slider(label,'adjust',k,state.adjust[k]||0,-100,100,1,'');const reset=document.createElement('button');reset.type='button';reset.textContent='Sıfırla';reset.onclick=()=>change('resetAdjust',0);panel.append(reset)}
if(mode==='effect'){const e=state.effect;choices([['Yok','none'],['Bulanıklık','blur'],['Titreme','shake'],['Parlama','glow'],['Glitch','glitch'],['Eski film','film'],['Neon','neon'],['Flaş','flash'],...(!state.overlay?[['Ayna','mirror']]:[])],e.kind,v=>change('effect',v,'kind'));slider('Yoğunluk','effect','intensity',e.intensity??50,0,100,1,'%');slider('Başlangıç','effect','start',e.start||0,0,Math.max(0,state.length-.25),.1,' sn');slider('Süre','effect','duration',Math.min(e.duration??state.length,state.length-(e.start||0)),.25,Math.max(.25,state.length-(e.start||0)),.1,' sn')}
if(mode==='transition'){choices([['Yok','none'],['Kararma','fade'],['Beyaz flaş','white'],['Kaydırma','slide'],['Yakınlaşma','zoom'],['Dönme','rotate']],state.transition.kind,v=>change('transition',v,'kind'));slider('Geçiş süresi','transition','duration',state.transition.duration,.1,Math.max(.1,Math.min(2,state.length)),.1,' sn');const note=document.createElement('p');note.className='dk7-note';note.textContent='Seçili klibin girişine uygulanır.';panel.append(note)}
if(mode==='format')choices([['Normal',false],['Aynala',true]],state.mirror,v=>change('dk7Mirror',v))}
root.addEventListener('dk7-state',e=>{state=e.detail;render()});new MutationObserver(()=>{if(!root.classList.contains('ed-controls-open')&&root.dataset.dk7){delete root.dataset.dk7;mode=''}}).observe(root,{attributes:true,attributeFilter:['class']});
})();
"""

# Stage 7 completion: real pixel processing and independently editable effect lane.
_DK411_JS = _DK411_JS.replace("function dk7Transform(p,t,length,w,h){",r"""const dk7Work=document.createElement('canvas'),dk7Pixels=document.createElement('canvas'),dk7WorkCtx=dk7Work.getContext('2d',{willReadFrequently:true}),dk7PixelCtx=dk7Pixels.getContext('2d');
function dk7Media(p,el,t,length,iw,ih){
 const a=p.dk7Adjust||{},e=dk7Active(p,t,length),sharp=Number(a.sharpness)||0,shadow=Number(a.shadows)||0,pixel=e?.kind==='pixel'?(e.intensity??50)/100:0;
 if(!sharp&&!shadow&&!pixel)return el;
 const cap=sharp||shadow?Math.min(720,Math.max(cv.width,cv.height)):Math.max(iw,ih);
 const scale=Math.min(1,cap/Math.max(iw,ih)),w=Math.max(1,Math.round(iw*scale)),h=Math.max(1,Math.round(ih*scale));
 if(dk7Work.width!==w||dk7Work.height!==h){dk7Work.width=w;dk7Work.height=h}
 const k=dk7WorkCtx;k.clearRect(0,0,w,h);k.imageSmoothingEnabled=true;k.drawImage(el,0,0,w,h);
 if(sharp||shadow){const im=k.getImageData(0,0,w,h),d=im.data,src=sharp?new Uint8ClampedArray(d):d,amount=sharp/100*.65;
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=(y*w+x)*4,lum=(src[i]*.2126+src[i+1]*.7152+src[i+2]*.0722)/255,weight=Math.pow(1-lum,2)*shadow*1.25;
 for(let c=0;c<3;c++){let v=src[i+c];if(sharp&&x>0&&x<w-1&&y>0&&y<h-1)v+=amount*(4*v-src[i-4+c]-src[i+4+c]-src[i-w*4+c]-src[i+w*4+c]);d[i+c]=v+weight}}k.putImageData(im,0,0)}
 if(pixel){const block=1+Math.round(pixel*45),pw=Math.max(1,Math.round(w/block)),ph=Math.max(1,Math.round(h/block));dk7Pixels.width=pw;dk7Pixels.height=ph;dk7PixelCtx.imageSmoothingEnabled=true;dk7PixelCtx.drawImage(dk7Work,0,0,pw,ph);k.clearRect(0,0,w,h);k.imageSmoothingEnabled=false;k.drawImage(dk7Pixels,0,0,w,h)}
 return dk7Work;
}
function dk7Transform(p,t,length,w,h){""",1)
_DK411_JS = _DK411_JS.replace("ctx.filter=dk7Filter(c,local,dur(c));try{ctx.drawImage(el,-iw*scale/2,-ih*scale/2,iw*scale,ih*scale)}", "ctx.filter=dk7Filter(c,local,dur(c));try{const source=dk7Media(c,el,local,dur(c),iw,ih);if(dk7Active(c,local,dur(c))?.kind==='pixel')ctx.imageSmoothingEnabled=false;ctx.drawImage(source,-iw*scale/2,-ih*scale/2,iw*scale,ih*scale)}",1)
_DK411_JS = _DK411_JS.replace("try{ctx.drawImage(el,(w-dw)*(p.overlayX??.5),(h-dh)*(p.overlayY??.5)+dy,dw,dh)}", "try{const source=dk7Media(p,el,local,overlayLength(p),el.videoWidth,el.videoHeight);if(eff?.kind==='pixel')ctx.imageSmoothingEnabled=false;ctx.drawImage(source,(w-dw)*(p.overlayX??.5),(h-dh)*(p.overlayY??.5)+dy,dw,dh)}",1)
_DK411_JS = _DK411_JS.replace("['Pozlama','exposure']])slider", "['Pozlama','exposure'],['Keskinlik','sharpness'],['Gölgeler','shadows']])slider",1)
_DK411_JS = _DK411_JS.replace("['Neon','neon'],['Flaş','flash']", "['Neon','neon'],['Piksel','pixel'],['Flaş','flash']",1)
# Effect lane is rendered in project coordinates, separate from the media and text tracks.
_DK411_JS = _DK411_JS.replace("renderTextLayers();renderOverlayLane();addTrimHandles();timelineClock();","renderTextLayers();renderOverlayLane();dk7RenderLane();addTrimHandles();timelineClock();",1)
_DK411_JS = _DK411_JS.replace("let dk7Before=null;",r"""const dk7Names={blur:'Bulanıklık',shake:'Titreme',glow:'Parlama',glitch:'Glitch',film:'Eski film',neon:'Neon',pixel:'Piksel',flash:'Flaş',mirror:'Ayna'};
let dk7Drag=null;
function dk7Entries(){return [...clips.map((p,i)=>({p,i,base:startOf(i),length:dur(p),key:'m'+i})),...overlayLayers().map(p=>({p,base:overlayStart(p),length:overlayLength(p),key:'o'+p.overlayId}))].filter(q=>q.p.dk7Effect&&q.p.dk7Effect.kind!=='none'&&q.length>=.25)}
function dk7Bounds(q){const e=q.p.dk7Effect,start=clamp(Number(e.start)||0,0,Math.max(0,q.length-.25)),length=clamp(Number(e.duration??q.length),.25,Math.max(.25,q.length-start));return {start,length}}
function dk7RenderLane(){const inner=$('edTimelineInner');if(!inner)return;let lane=$('edEffectLane');if(!lane){lane=document.createElement('div');lane.id='edEffectLane';lane.className='edlane';lane.setAttribute('aria-label','Efektler');inner.insertBefore(lane,$('edPlayhead'))}lane.replaceChildren();const rows=[];for(const q of dk7Entries()){const {start,length}=dk7Bounds(q),at=q.base+start;let row=rows.findIndex(x=>x<=at+.001);if(row<0)row=rows.length;rows[row]=at+length;const b=document.createElement('button');b.type='button';b.dataset.dk7Key=q.key;b.textContent=dk7Names[q.p.dk7Effect.kind]||'Efekt';b.style.left=at*pixelsPerSecond+'px';b.style.width=Math.max(1,length*pixelsPerSecond)+'px';b.style.top=(row*30+1)+'px';b.disabled=busy||loading||playing;for(const side of ['left','right']){const h=document.createElement('span');h.className='dk7-edge';h.dataset.side=side;b.append(h)}lane.append(b)}lane.style.height=Math.max(0,rows.length*30)+'px';lane.hidden=!rows.length}
function dk7Focus(q){if(q.i!==undefined){selected=q.i;editLane='media'}else{chooseOverlay(q.p.overlayId);editLane='overlay'}selectTab('fx');root.dataset.dk7='effect';root.classList.add('ed-controls-open');dk7Publish()}
window.addEventListener('pointerdown',e=>{const b=e.target.closest?.('#edEffectLane button');if(!b||b.disabled||e.button!==0||dk7Drag)return;const q=dk7Entries().find(q=>q.key===b.dataset.dk7Key);if(!q)return;e.preventDefault();e.stopImmediatePropagation();const bounds=dk7Bounds(q);dk7Drag={q,b,id:e.pointerId,x:e.clientX,scroll:$('edTimeline').scrollLeft,side:e.target.dataset.side||'move',...bounds,next:bounds.start,nextLength:bounds.length,moved:false};try{b.setPointerCapture(e.pointerId)}catch{}},true);
window.addEventListener('pointermove',e=>{const g=dk7Drag;if(!g||e.pointerId!==g.id)return;e.preventDefault();e.stopImmediatePropagation();const dx=(e.clientX-g.x+$('edTimeline').scrollLeft-g.scroll)/pixelsPerSecond;if(Math.abs(e.clientX-g.x)>4)g.moved=true;if(g.side==='left'){g.next=clamp(g.start+dx,0,g.start+g.length-.25);g.nextLength=g.start+g.length-g.next}else if(g.side==='right'){g.nextLength=clamp(g.length+dx,.25,g.q.length-g.start)}else g.next=clamp(g.start+dx,0,g.q.length-g.length);g.b.style.left=(g.q.base+g.next)*pixelsPerSecond+'px';g.b.style.width=Math.max(1,g.nextLength*pixelsPerSecond)+'px';},true);
function dk7DragEnd(e){const g=dk7Drag;if(!g||e.pointerId!==g.id)return;dk7Drag=null;e.preventDefault();e.stopImmediatePropagation();if(e.type==='pointercancel'){dk7RenderLane();return}if(g.moved){remember();if(g.q.i===undefined){chooseOverlay(g.q.p.overlayId);editLane='overlay'}else{selected=g.q.i;editLane='media'}const p=dk7Target();p.dk7Effect={...p.dk7Effect,start:g.next,duration:g.nextLength};time=g.q.base+g.next;refresh();scrub(time)}else{time=g.q.base+g.start;dk7Focus(g.q);scrub(time)}}
window.addEventListener('pointerup',dk7DragEnd,true);window.addEventListener('pointercancel',dk7DragEnd,true);
let dk7Before=null;""",1)
# Synchronize panel opening from the independent lane and update slider bounds after commit.
_DK411_JS = _DK411_JS.replace("dk7Before=null;refresh();draw(time)}return}", "dk7Before=null;refresh();draw(time);dk7Publish()}return}",1)
_DK411_JS = _DK411_JS.replace("root.addEventListener('dk7-state',e=>{state=e.detail;render()});", "root.addEventListener('dk7-state',e=>{state=e.detail;mode=root.dataset.dk7||mode;render()});",1)
_DK411_JS = _DK411_JS.replace("if(d.key==='effect'&&d.field==='start')time=", "if(d.key==='effect'){const e=p.dk7Effect;e.start=clamp(e.start||0,0,Math.max(0,dk7Length()-.25));e.duration=clamp(e.duration??dk7Length(),.25,Math.max(.25,dk7Length()-e.start))}if(d.key==='effect'&&d.field==='start')time=",1)
# Keep single effect selection in a standalone timeline row; no changes to existing media gestures.
_DK411_HTML += r"""<style>
#ed #edEffectLane{position:relative!important;display:block!important;min-height:0!important;flex-shrink:0!important;overflow:visible!important;background:transparent!important}
#ed #edEffectLane[hidden]{display:none!important}
#ed #edEffectLane button{position:absolute!important;min-width:1px!important;min-height:27px!important;height:27px!important;background:#555!important;color:#fff!important;border:1px solid #888!important;border-radius:4px!important;padding:0 9px!important;font-size:10px!important;overflow:hidden;white-space:nowrap;touch-action:none!important;cursor:grab}
#ed #edEffectLane .dk7-edge{position:absolute;top:0;bottom:0;width:7px;background:#ddd;cursor:ew-resize}
#ed #edEffectLane .dk7-edge[data-side=left]{left:0}
#ed #edEffectLane .dk7-edge[data-side=right]{right:0}
#ed #edTimelineInner{padding-bottom:4px!important}
#ed #edTools .dk7-main[aria-label=Efektler],#ed[data-layer-context=overlay] #edTools .dk7-overlay[aria-label=Efektler]{display:flex!important}
#ed[data-layer-context=overlay] #edTools .dk7-main[aria-label=Efektler],#ed:not([data-layer-context=overlay]) #edTools .dk7-overlay[aria-label=Efektler],#ed #edTools[data-context=text] .dk7-tool{display:none!important}
</style>"""

# Stage 7 regression fix: panel transactions and decoder-safe color transitions.
_DK411_JS = _DK411_JS.replace("function selectTab(tab){root.dataset.edTab=tab;",r"""function selectTab(tab){root.dispatchEvent(new CustomEvent('dk-panel-tab',{detail:tab}));root.dataset.edTab=tab;""",1)
_DK411_JS = _DK411_JS.replace("root.addEventListener('dk-panel-confirm',()=>{",r"""var dkPanelTxn=null;
function dkPanelBegin(){if(dkPanelTxn||busy||loading||playing||!clips.length)return;dkPanelTxn={snapshot:snap(),past:past.slice(),future:future.slice(),time,lane:editLane}}
function dkPanelFinish(cancel){const q=dkPanelTxn;dkPanelTxn=null;if(!q)return;dk7Before=null;if(cancel){past.splice(0,past.length,...q.past);future.splice(0,future.length,...q.future);editLane=q.lane;time=q.time;restore(q.snapshot);scrub(time)}else if(q.snapshot!==snap()){past.splice(0,past.length,...q.past,q.snapshot);if(past.length>25)past.shift();future.splice(0,future.length);refresh()} }
root.addEventListener('dk-panel-begin',dkPanelBegin);
root.addEventListener('dk-panel-cancel',()=>{dkPanelFinish(true);root.classList.remove('ed-controls-open');delete root.dataset.dk7;delete root.dataset.overlayControl;syncLayerUI()});
root.addEventListener('dk-panel-confirm',()=>{dkPanelFinish(false);""",1)
_DK411_JS = _DK411_JS.replace("root.addEventListener('dk7-open',e=>{if(busy||playing||loading||!clips[selected])return;", "root.addEventListener('dk7-open',e=>{if(busy||playing||loading||!clips[selected])return;dkPanelFinish(false);dkPanelBegin();",1)
_DK411_JS = _DK411_JS.replace("root.addEventListener('dk-main-panel',e=>{if(!clips[selected])return;", "root.addEventListener('dk-main-panel',e=>{if(!clips[selected])return;dkPanelFinish(false);dkPanelBegin();",1)
_DK411_JS = _DK411_JS.replace("function dk7Focus(q){if(q.i!==undefined)", "function dk7Focus(q){dkPanelFinish(false);if(q.i!==undefined)",1)
_DK411_JS = _DK411_JS.replace("selectTab('fx');root.dataset.dk7='effect';root.classList.add('ed-controls-open');dk7Publish()", "dkPanelBegin();selectTab('fx');root.dataset.dk7='effect';root.classList.add('ed-controls-open');dk7Publish()",1)
_DK411_JS = _DK411_JS.replace("head.append(label,ok);wrap?.prepend(head);", "const cancel=document.createElement('button');cancel.type='button';cancel.textContent='×';cancel.setAttribute('aria-label','İptal');cancel.onclick=()=>emit('dk-panel-cancel');head.append(cancel,label,ok);wrap?.prepend(head);",1)
_DK411_JS = _DK411_JS.replace("head.append(title,close);panel.append(head);", "const cancel=document.createElement('button');cancel.type='button';cancel.textContent='×';cancel.setAttribute('aria-label','İptal');cancel.onclick=()=>{emit('dk-panel-cancel');mode=''};head.append(cancel,title,close);panel.append(head);",1)
# Legacy animation selector only changes canvas settings, never seeks/reloads the decoder.
_DK411_JS = _DK411_JS.replace("c[key]=id==='edRotate'?Number($(id).value):$(id).value;frameTime();scrub(time)", "c[key]=id==='edRotate'?Number($(id).value):$(id).value;if(key==='fade'||key==='motion'||key==='filter'){draw(time);return}frameTime();scrub(time)",1)
_DK411_JS = _DK411_JS.replace("ctx.restore();dk7Transition(c,local,dur(c),w,h);if(c.fade==='fade'&&!c.dk7Transition)", "ctx.restore();dk7Transition(c,local,dur(c),w,h);if(c.fade==='fade'&&(!c.dk7Transition||c.dk7Transition.kind==='none'))",1)
_DK411_JS = _DK411_JS.replace("async function seekMedia(el,t){if(el.readyState<1)await waitEvent(el,'loadedmetadata');const target=Math.max(0,Math.min(t,Math.max(0,el.duration-.04)));if(Math.abs(el.currentTime-target)>=.045||el.seeking){const p=waitEvent(el,'seeked');el.currentTime=target;await p}if(el.readyState<2)await waitEvent(el,'loadeddata')}",r"""async function seekMedia(el,t){
 const attempt=async()=>{if(el.readyState<1)await waitEvent(el,'loadedmetadata');const target=Math.max(0,Math.min(t,Math.max(0,el.duration-.04)));if(el.seeking){await waitEvent(el,'seeked')}if(Math.abs(el.currentTime-target)>=.045){const p=waitEvent(el,'seeked');el.currentTime=target;await p}if(el.readyState<2)await waitEvent(el,'loadeddata')};
 try{await attempt()}catch(err){if(!el.error||!el.src||!el.src.startsWith('blob:'))throw err;const ready=waitEvent(el,'loadedmetadata');el.load();await ready;await attempt()}
}""",1)
# Do not seek for color/transition-only controls when the current frame is already selected.
_DK411_JS = _DK411_JS.replace("if(d.phase!=='live'){refresh();scrub(time);dk7Publish()}else{draw(time);clock()}", "if(d.phase!=='live'){refresh();if(d.key==='effect'&&d.field==='start')scrub(time);else draw(time);dk7Publish()}else{draw(time);clock()}",1)
_DK411_HTML += r"""<style>
#ed .ed-panel-head,#ed .dk7-head{display:grid!important;grid-template-columns:34px 1fr 34px!important;align-items:center;text-align:center;gap:6px}
#ed .ed-panel-head button,#ed .dk7-head button{width:34px!important;height:32px!important;min-height:32px!important;font-size:22px!important;line-height:1!important;color:#eee!important;background:transparent!important;border:0!important;box-shadow:none!important}
#ed .ed-panel-head[hidden]{display:none!important}
</style>"""
_DK411_JS += r"""
(()=>{const root=document.getElementById('ed');if(!root)return;let open=false;new MutationObserver(()=>{const now=root.classList.contains('ed-controls-open');if(now&&!open)root.dispatchEvent(new Event('dk-panel-begin'));if(!now&&open)root.dispatchEvent(new Event('dk-panel-confirm'));open=now}).observe(root,{attributes:true,attributeFilter:['class']})})();
"""

# Result dialog close control; preserve the exported file and project.
_DK411_HTML += r"""<style>
#ed .edresulthead{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px}
#ed #edResultPanel .edresulthead strong{margin:0}
#ed #edResultClose{width:36px!important;height:36px!important;min-height:36px!important;padding:0!important;flex:0 0 36px;color:var(--edtext);background:transparent!important;border:0!important;box-shadow:none!important;font-size:26px!important;line-height:1!important}
</style>"""

# Stage 8: explicit export settings; keep the preview canvas lightweight.
_DK411_HTML = _DK411_HTML.replace('<option value="1080">1080p</option></select>', '<option value="1080">1080p</option><option value="1440">2K</option><option value="2160">4K</option></select>', 1)
_DK411_HTML += r"""<style>
#edExportOptions{box-sizing:border-box;width:min(310px,calc(100vw - 32px));max-height:85dvh;overflow:auto;background:#202020;color:#eee;border:1px solid #555;border-radius:12px;padding:14px;font:14px system-ui}
#edExportOptions::backdrop{background:#0009;backdrop-filter:blur(3px)}
#edExportOptions .dk8head{display:flex;align-items:center;justify-content:space-between;margin-bottom:12px}
#edExportOptions label{display:block;margin:10px 0 4px;color:#ccc}
#edExportOptions select{box-sizing:border-box;width:100%;height:36px;background:#303030;color:#eee;border:1px solid #666;border-radius:7px;padding:4px 8px}
#edExportOptions button{background:transparent;color:#eee;border:0;font-size:24px;min-width:36px;min-height:36px;cursor:pointer}
#edExportOptions #dk8Estimate{margin:14px 0 2px;font-size:13px}
#edExportOptions #dk8Support{font-size:12px;color:#ccc;margin:6px 0}
@media(prefers-color-scheme:light){#edExportOptions{background:#fff;color:#222;border-color:#ccc}#edExportOptions label,#edExportOptions #dk8Support{color:#444}#edExportOptions select{background:#eee;color:#222;border-color:#bbb}#edExportOptions button{color:#222}}
</style>"""
_DK411_JS = _DK411_JS.replace("const divisor=output?1:(s===1080?3:2);", "const divisor=output?1:Math.max(1,s/360);", 1)
_DK411_JS = _DK411_JS.replace("const mime=(withAudio?['video/mp4;codecs=avc1,mp4a.40.2','video/mp4','video/webm;codecs=vp8,opus','video/webm']:['video/mp4;codecs=avc1','video/mp4','video/webm;codecs=vp8','video/webm']).find(x=>MediaRecorder.isTypeSupported(x));if(!mime)throw Error('Video dışa aktarma desteklenmiyor.');", "const mime=dk8Mime(dk8Format,withAudio);if(!mime)throw Error(dk8Format.toUpperCase()+' bu cihazda desteklenmiyor. Başka format seç.');", 1)
_DK411_JS = _DK411_JS.replace("stream=cv.captureStream(30);", "stream=cv.captureStream(dk8Fps);", 1)
_DK411_JS = _DK411_JS.replace("videoBitsPerSecond:settings.quality==='1080'?5000000:2500000", "videoBitsPerSecond:dk8Bitrate(settings.quality,dk8Fps,dk8Quality),...(withAudio?{audioBitsPerSecond:128000}:{})", 1)
_DK411_JS = _DK411_JS.replace("if(!blob.size||stopRequested)throw Error('Dışa aktarma tamamlanmadı.');", "if(!blob.size||stopRequested)throw Error('Dışa aktarma tamamlanmadı.');if(!blob.type.toLowerCase().includes(dk8Format))throw Error('Seçilen formatta video oluşturulamadı.');await dk8Verify(blob,cv.width,cv.height);if(stopRequested)throw Error('Dışa aktarma iptal edildi.');", 1)
_DK411_JS = _DK411_JS.replace("${settings.quality}p · ${fmt(total())}", "${settings.quality==='1440'?'2K':settings.quality==='2160'?'4K':settings.quality+'p'} · ${dk8Fps} FPS (hedef) · ${fmt(total())}", 1)
_DK411_JS = _DK411_JS.replace("$('edExport').onclick=async()=>{", r"""let dk8Fps=30,dk8Format='mp4',dk8Quality='standard';
function dk8Bitrate(res,fps,quality){return Math.round(({480:1500000,720:2500000,1080:5000000,1440:10000000,2160:25000000}[res]||2500000)*(fps/30)*({low:.65,standard:1,high:1.5}[quality]||1))}
function dk8HasAudio(){return !!(settings.music||settings.voice||(settings.original>0&&clips.some(c=>assets.get(c.id).kind==='video')))}
function dk8Mime(format,audio){if(!window.MediaRecorder)return '';const list=format==='mp4'?(audio?['video/mp4;codecs=avc1,mp4a.40.2','video/mp4']:['video/mp4;codecs=avc1','video/mp4']):(audio?['video/webm;codecs=vp8,opus','video/webm']:['video/webm;codecs=vp8','video/webm']);return list.find(x=>MediaRecorder.isTypeSupported(x))||''}
function dk8Verify(blob,w,h){return new Promise((resolve,reject)=>{const v=document.createElement('video'),u=URL.createObjectURL(blob);let timer;const finish=err=>{clearTimeout(timer);v.onloadedmetadata=v.onerror=null;v.removeAttribute('src');URL.revokeObjectURL(u);err?reject(Error(err)):resolve()};v.preload='metadata';v.onloadedmetadata=()=>finish(v.videoWidth===w&&v.videoHeight===h?'':'Cihaz seçilen çözünürlüğü kaydedemedi. Daha düşük çözünürlük seç.');v.onerror=()=>finish('Oluşturulan video doğrulanamadı.');timer=setTimeout(()=>finish('Video doğrulaması zaman aşımına uğradı.'),10000);v.src=u})}
const dk8Dialog=document.createElement('dialog');dk8Dialog.id='edExportOptions';dk8Dialog.setAttribute('aria-label','Dışa aktarma ayarları');
dk8Dialog.innerHTML='<div class="dk8head"><button type="button" id="dk8Cancel" aria-label="İptal">×</button><strong>Dışa aktar</strong><button type="button" id="dk8Go" aria-label="Onayla">✓</button></div><label for="dk8Res">Çözünürlük</label><select id="dk8Res"><option value="480">480p</option><option value="720">720p</option><option value="1080">1080p</option><option value="1440">2K (1440p)</option><option value="2160">4K (2160p)</option></select><label for="dk8FPS">FPS</label><select id="dk8FPS"><option>24</option><option>30</option><option>60</option></select><label for="dk8Quality">Video kalitesi</label><select id="dk8Quality"><option value="low">Düşük</option><option value="standard">Standart</option><option value="high">Yüksek</option></select><label for="dk8Format">Format</label><select id="dk8Format"><option value="mp4">MP4</option><option value="webm">WebM</option></select><p id="dk8Estimate" aria-live="polite"></p><p id="dk8Support" aria-live="polite"></p>';
document.body.append(dk8Dialog);
function dk8Estimate(){const res=$('dk8Res').value,fps=Number($('dk8FPS').value),quality=$('dk8Quality').value,format=$('dk8Format').value,audio=dk8HasAudio(),supported=!!dk8Mime(format,audio);const mb=(dk8Bitrate(res,fps,quality)+(audio?128000:0))*total()/8000000;$('dk8Estimate').textContent='Tahmini dosya boyutu: '+mb.toFixed(1)+' MB';$('dk8Support').textContent=supported?'Gerçek boyut ve kare hızı cihazın kodlayıcısına göre değişebilir.':format.toUpperCase()+' bu cihazda desteklenmiyor; diğer formatı seç.';$('dk8Go').disabled=!supported}
for(const id of ['dk8Res','dk8FPS','dk8Quality','dk8Format'])$(id).addEventListener('change',dk8Estimate);
$('dk8Cancel').onclick=()=>dk8Dialog.close();
$('dk8Go').onclick=()=>{if($('dk8Go').disabled)return;dk8Fps=Number($('dk8FPS').value);dk8Format=$('dk8Format').value;dk8Quality=$('dk8Quality').value;settings.quality=$('dk8Res').value;$('edQuality').value=settings.quality;dk8Dialog.close();dk8Export()};
$('edExport').onclick=()=>{if(busy||playing||loading||!clips.length)return;$('dk8Res').value=settings.quality;$('dk8FPS').value=String(dk8Fps);$('dk8Quality').value=dk8Quality;$('dk8Format').value=dk8Format;dk8Estimate();dk8Dialog.showModal()};
const dk8Export=async()=>{""",1)


# Safe timeline spacing, independent of the experimental picker.
_DK411_HTML += r"""<style>
#ed #edTimelineInner > :is(#edTrack,#edMusicLane,#edVoiceLane,#edTextLane,#edOverlayLane,#edEffectLane):not([hidden]){margin-bottom:5px!important;border-radius:5px}
</style>"""

# Scoped professional controls: no editor layout changes or persistent observers.
_DK411_HTML += r"""<style>
#dkScopedPicker{box-sizing:border-box;width:min(310px,calc(100vw - 32px));max-height:78dvh;overflow:hidden;background:#202020;color:#eee;border:1px solid #555;border-radius:12px;padding:12px;font:13px system-ui}
#dkScopedPicker::backdrop{background:#0009;backdrop-filter:blur(3px)}
#dkScopedPicker header{display:grid;grid-template-columns:36px 1fr 36px;align-items:center;text-align:center;margin-bottom:8px}
#dkScopedPicker header button{background:none;border:0;color:inherit;font-size:23px;height:36px}
#dkScopedPicker .dk-list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px;max-height:58dvh;overflow:auto}
#dkScopedPicker .dk-opt{background:#292929;color:#eee;border:1px solid #555;border-radius:7px;min-height:40px;padding:7px;display:flex;flex-direction:column;align-items:center;gap:5px;font:inherit}
#dkScopedPicker .dk-opt[aria-selected=true]{border-color:#fff;background:#444}
#ed select.dk-scoped-source,#edExportOptions select.dk-scoped-source,#ed .ed-inline-choice.dk-scoped-wrap>.ed-inline-options,#ed .ed-inline-choice.dk-scoped-wrap>button:not(.dk-scoped-trigger){display:none!important}
#ed .dk-scoped-trigger,#edExportOptions .dk-scoped-trigger{min-height:34px;border:1px solid #555;border-radius:8px;background:#292929;color:#eee;padding:5px 8px;font-size:12px}
#ed .edhead .dk-scoped-trigger{width:auto;flex:0 0 auto;min-width:60px}
#ed .dk7-options button.dkpro-card{display:flex;flex-direction:column;gap:4px;align-items:center;min-width:70px;padding:4px!important;border-radius:7px!important}
.dk-mini{width:64px;height:40px;overflow:hidden;border-radius:4px;background:#161616;display:block;position:relative}
.dk-mini img{width:100%;height:100%;object-fit:cover}
@keyframes dkSlide{from{transform:translateX(-35%)}to{transform:translateX(0)}}@keyframes dkZoom{from{transform:scale(.65)}to{transform:scale(1.2)}}@keyframes dkFade{from{opacity:.15}to{opacity:1}}@keyframes dkRotate{from{transform:rotate(-35deg)}to{transform:rotate(0)}}
@media(prefers-color-scheme:light){#dkScopedPicker{background:#fff;color:#222;border-color:#ccc}#dkScopedPicker .dk-opt{background:#eee;color:#222;border-color:#bbb}#dkScopedPicker .dk-opt[aria-selected=true]{border-color:#222;background:#ddd}}
</style>"""

_DK411_JS = _DK411_JS.replace("case 'mono':", """case 'soft':return 'contrast('+(1-.2*n)+') brightness('+(1+.1*n)+')';case 'noir':return 'grayscale('+n+') contrast('+(1+.55*n)+')';case 'gold':return 'sepia('+(n*.65)+') saturate('+(1+n*.6)+')';case 'ice':return 'sepia('+(n*.3)+') hue-rotate('+(190*n)+'deg) brightness('+(1+n*.12)+')';case 'pastel':return 'saturate('+(1-n*.45)+') brightness('+(1+n*.18)+')';case 'matte':return 'contrast('+(1-n*.28)+') saturate('+(1-n*.25)+')';case 'forest':return 'hue-rotate('+(35*n)+'deg) saturate('+(1+n*.35)+')';case 'rose':return 'sepia('+(n*.35)+') hue-rotate('+(-35*n)+'deg)';case 'night':return 'brightness('+(1-n*.35)+') contrast('+(1+n*.2)+')';case 'silver':return 'grayscale('+(.7*n)+') brightness('+(1+.2*n)+')';case 'teal':return 'sepia('+(n*.25)+') hue-rotate('+(140*n)+'deg) contrast('+(1+.2*n)+')';case 'sunset':return 'sepia('+(n*.45)+') hue-rotate('+(-20*n)+'deg) saturate('+(1+.5*n)+')';case 'mono':""",1)
_DK411_JS = _DK411_JS.replace("if(e.kind==='blur')f.push", """if(e.kind==='dream')f.push('blur('+(n*3)+'px) brightness('+(1+n*.3)+')');if(e.kind==='invert')f.push('invert('+n+')');if(e.kind==='chroma')f.push('hue-rotate('+(Math.sin(t*3)*180*n)+'deg)');if(e.kind==='dark')f.push('brightness('+(1-.6*n)+')');if(e.kind==='poster')f.push('contrast('+(1+2*n)+') saturate('+(1+n)+')');if(e.kind==='ghost')f.push('opacity('+(1-.4*n)+')');if(e.kind==='blur')f.push""",1)
_DK411_JS = _DK411_JS.replace("if(tr.kind==='slide')ctx.translate", """if(tr.kind==='left')ctx.translate(-(1-p)*w,0);if(tr.kind==='up')ctx.translate(0,-(1-p)*h);if(tr.kind==='down')ctx.translate(0,(1-p)*h);if(tr.kind==='spin')ctx.rotate(-(1-p)*Math.PI);if(tr.kind==='stretch')ctx.scale(.1+.9*p,1);if(tr.kind==='drop')ctx.scale(1.6-.6*p,1.6-.6*p);if(tr.kind==='slide')ctx.translate""",1)
_DK411_JS = _DK411_JS.replace("dk7TransitionTransform(c,local,dur(c),w,h);dk7Transform", "dkproMotion(c,local,dur(c),w,h);dk7TransitionTransform(c,local,dur(c),w,h);dk7Transform",1)
_DK411_JS = _DK411_JS.replace("function dk7Preset(p){",r"""function dkproMotion(c,t,len,w,h){const p=Math.min(1,t/Math.max(.1,len)),q=Math.sin(p*Math.PI),k=c.motion;if(k==='push'){ctx.scale(1+.3*p,1+.3*p)}if(k==='pull'){ctx.scale(1.3-.3*p,1.3-.3*p)}if(k==='panleft')ctx.translate(-w*.12*p,0);if(k==='panright')ctx.translate(w*.12*p,0);if(k==='panup')ctx.translate(0,-h*.12*p);if(k==='pandown')ctx.translate(0,h*.12*p);if(k==='sway')ctx.rotate(Math.sin(p*Math.PI*2)*.12);if(k==='pulse')ctx.scale(1+.08*Math.sin(t*7),1+.08*Math.sin(t*7));if(k==='bounce')ctx.translate(0,-h*.08*Math.abs(Math.sin(t*5)));if(k==='tilt')ctx.rotate(.2*(1-p));if(k==='reveal')ctx.globalAlpha=Math.min(1,t/.5);if(k==='drift'){ctx.translate(w*.08*q,h*.06*q);ctx.scale(1+.1*q,1+.1*q)}}
function dk7Preset(p){""",1)
_DK411_JS = _DK411_JS.replace("if(anim==='pulse')scale*=1+.08*Math.sin(local*8);", """if(anim==='pulse')scale*=1+.08*Math.sin(local*8);if(anim==='left')x-=(1-enter)*w*.3;if(anim==='right')x+=(1-enter)*w*.3;if(anim==='drop')y-=(1-enter)*h*.2;if(anim==='bounce')y-=Math.abs(Math.sin(enter*Math.PI*3))*(1-enter)*h*.14;if(anim==='grow')scale*=.15+.85*enter;if(anim==='shrink')scale*=1.8-.8*enter;if(anim==='blink')alpha*=.5+.5*Math.abs(Math.sin(local*5));""",1)
_DK411_JS = _DK411_JS.replace("if(out==='zoom')scale*=.5+.5*exit;", """if(out==='zoom')scale*=.5+.5*exit;if(out==='left')x-=(1-exit)*w*.3;if(out==='right')x+=(1-exit)*w*.3;if(out==='drop')y+=(1-exit)*h*.2;if(out==='grow')scale*=1.8-.8*exit;if(out==='shrink')scale*=.15+.85*exit;""",1)
_DK411_JS = _DK411_JS.replace("['Canlı','vivid']],state.filter", "['Canlı','vivid'],['Yumuşak','soft'],['Noir','noir'],['Altın','gold'],['Buz','ice'],['Pastel','pastel'],['Mat','matte'],['Orman','forest'],['Gül','rose'],['Gece','night'],['Gümüş','silver'],['Turkuaz','teal'],['Gün batımı','sunset']],state.filter",1)
_DK411_JS = _DK411_JS.replace("['Piksel','pixel'],['Flaş','flash'],", "['Piksel','pixel'],['Flaş','flash'],['Rüya','dream'],['Negatif','invert'],['Renk dalgası','chroma'],['Karanlık','dark'],['Poster','poster'],['Hayalet','ghost'],",1)
_DK411_JS = _DK411_JS.replace("['Dönme','rotate']],state.transition", "['Dönme','rotate'],['Sola','left'],['Yukarı','up'],['Aşağı','down'],['Ters dönüş','spin'],['Açılma','stretch'],['Uzaklaşma','drop']],state.transition",1)
_DK411_JS = _DK411_JS.replace("function choices(items,selected,fn){const row=", "function choices(items,selected,fn){const row=",1)
_DK411_JS = _DK411_JS.replace("b.textContent=label;b.setAttribute('aria-pressed',String(value===selected));b.onclick=()=>fn(value);row.append(b)", "b.textContent=label;b.setAttribute('aria-pressed',String(value===selected));b.onclick=()=>fn(value);if(['filter','effect','transition'].includes(mode)){b.classList.add('dkpro-card');b.prepend(window.dkproThumbnail(mode,value))}row.append(b)",1)

_DK411_JS += r"""
(()=>{
const root=document.getElementById('ed');if(!root)return;
const $=id=>document.getElementById(id);
const addOptions=(id,items)=>{const s=$(id);if(!s)return;for(const [name,value] of items)if(![...s.options].some(o=>o.value===value))s.add(new Option(name,value))};
addOptions('edMotion',[['İleri yaklaş','push'],['Geri uzaklaş','pull'],['Sola kay','panleft'],['Sağa kay','panright'],['Yukarı kay','panup'],['Aşağı kay','pandown'],['Salınım','sway'],['Nabız','pulse'],['Zıplama','bounce'],['Eğilme','tilt'],['Belirme','reveal'],['Süzülme','drift']]);
const textMotion=[['Soldan','left'],['Sağdan','right'],['Düşüş','drop'],['Büyüme','grow'],['Küçülme','shrink']];
addOptions('edTextAnim',[...textMotion,['Zıplama','bounce'],['Yanıp sönme','blink']]);addOptions('edTextOut',textMotion);
const fonts=[['Roboto','Roboto, sans-serif'],['Noto Sans','Noto Sans, sans-serif'],['Noto Serif','Noto Serif, serif'],['Roboto Condensed','Roboto Condensed, sans-serif'],['Roboto Mono','Roboto Mono, monospace'],['Dancing Script','Dancing Script, cursive'],['Montserrat','Montserrat, sans-serif'],['Poppins','Poppins, sans-serif'],['Oswald','Oswald, sans-serif'],['Playfair Display','Playfair Display, serif'],['Lora','Lora, serif'],['Nunito','Nunito, sans-serif'],['Raleway','Raleway, sans-serif'],['Merriweather','Merriweather, serif'],['Bebas Neue','Bebas Neue, sans-serif'],['Ubuntu','Ubuntu, sans-serif']];
const link=document.createElement('link');link.rel='stylesheet';link.href='https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Dancing+Script&family=Lora&family=Merriweather&family=Montserrat&family=Noto+Sans&family=Noto+Serif&family=Nunito&family=Oswald&family=Playfair+Display&family=Poppins&family=Raleway&family=Roboto&family=Roboto+Condensed&family=Roboto+Mono&family=Ubuntu&display=swap';let dkproFontsLoaded=false;function loadFonts(){if(dkproFontsLoaded)return;dkproFontsLoaded=true;document.head.append(link)}
addOptions('edTextFont',fonts);

const dialog=document.createElement('dialog');dialog.id='dkScopedPicker';dialog.innerHTML='<header><button type="button" aria-label="İptal">×</button><strong></strong><button type="button" aria-label="Onayla">✓</button></header><div class="dk-list" role="listbox"></div>';document.body.append(dialog);
const list=dialog.querySelector('.dk-list'),title=dialog.querySelector('strong'),[cancel,ok]=dialog.querySelectorAll('header button');let active=null,draft='';
const labels={edQuality:'Çözünürlük',dk8Res:'Çözünürlük',dk8FPS:'Kare hızı',dk8Quality:'Video kalitesi',dk8Format:'Format',edTextFont:'Yazı tipleri',edMotion:'Animasyon',edTextAnim:'Giriş animasyonu',edTextOut:'Çıkış animasyonu',edFade:'Geçiş',edStyle:'Görsel stili'};
const animated=new Set(['edMotion','edTextAnim','edTextOut','edFade']);
let frame='',frameAt=0;
function thumbnail(mode,value){const box=document.createElement('span');box.className='dk-mini';const img=document.createElement('img');img.alt='';try{if(!frame||performance.now()-frameAt>500){const c=document.createElement('canvas');c.width=96;c.height=64;c.getContext('2d').drawImage($('edCanvas'),0,0,96,64);frame=c.toDataURL('image/jpeg',.65);frameAt=performance.now()}img.src=frame}catch{}const filters={mono:'grayscale(1)',noir:'grayscale(1) contrast(1.5)',warm:'sepia(.6)',vintage:'sepia(.8)',cool:'hue-rotate(160deg)',ice:'hue-rotate(190deg)',cinema:'contrast(1.3)',vivid:'saturate(1.7)',soft:'contrast(.8)',gold:'sepia(.8) saturate(1.6)',pastel:'saturate(.55) brightness(1.2)',matte:'contrast(.75)',forest:'hue-rotate(35deg)',rose:'hue-rotate(-35deg)',night:'brightness(.65)',silver:'grayscale(.7)',teal:'hue-rotate(140deg)',sunset:'sepia(.5) saturate(1.5)',blur:'blur(3px)',dream:'blur(2px)',invert:'invert(1)',neon:'saturate(2)',poster:'contrast(2)',film:'sepia(.6)',dark:'brightness(.5)',ghost:'opacity(.6)',glow:'brightness(1.5)',mirror:'none'};img.style.filter=filters[value]||'none';if(value==='mirror')img.style.transform='scaleX(-1)';if(mode!=='filter'&&!['none','original'].includes(value)){const anim=/rotate|spin|tilt|sway/.test(value)?'dkRotate':/zoom|push|pull|grow|shrink|pulse|stretch|drift/.test(value)?'dkZoom':/slide|left|right|up|down|bounce|shake/.test(value)?'dkSlide':'dkFade';img.style.animation=anim+' 1.5s ease-in-out infinite alternate'}box.append(img);return box}
window.dkproThumbnail=thumbnail;
function sync(s,b){b.textContent=(s.selectedOptions[0]?.textContent||'Seç')+'  ⌄';b.disabled=s.disabled}
function open(s,b){if(s.id==='edTextFont')loadFonts();active={s,b};draft=s.value;title.textContent=labels[s.id]||s.getAttribute('aria-label')||'Seçenekler';list.replaceChildren();for(const o of s.options){const item=document.createElement('button');item.type='button';item.className='dk-opt';item.setAttribute('role','option');item.setAttribute('aria-selected',String(o.value===draft));item.disabled=o.disabled;if(s.id==='edTextFont'){const sample=document.createElement('span');sample.textContent='Aa Ğşİ';sample.style.fontFamily=o.value;sample.style.fontSize='20px';item.append(sample)}if(animated.has(s.id))item.append(thumbnail('animation',o.value));item.append(document.createTextNode(o.textContent));item.onclick=()=>{draft=o.value;for(const x of list.children)x.setAttribute('aria-selected',String(x===item))};list.append(item)}dialog.showModal()}
cancel.onclick=()=>dialog.close();ok.onclick=()=>{if(!active)return;const {s,b}=active;s.value=draft;s.dispatchEvent(new Event('change',{bubbles:true}));sync(s,b);dialog.close()};dialog.addEventListener('close',()=>{active=null;list.replaceChildren()});
const pairs=new Map();
function setup(){for(const s of document.querySelectorAll('#ed select,#edExportOptions select')){if(pairs.has(s)){sync(s,pairs.get(s));continue}const wrap=s.closest('.ed-inline-choice');if(wrap)wrap.classList.add('dk-scoped-wrap');s.classList.add('dk-scoped-source');const b=document.createElement('button');b.type='button';b.className='dk-scoped-trigger';b.setAttribute('aria-haspopup','dialog');s.after(b);b.onclick=()=>{if(!s.disabled)open(s,b)};s.addEventListener('change',()=>sync(s,b));pairs.set(s,b);sync(s,b)}}
setup();document.addEventListener('click',e=>{if(e.target.closest('#ed,#edExportOptions'))queueMicrotask(setup)});document.addEventListener('change',e=>{if(e.target.closest('#ed,#edExportOptions'))queueMicrotask(setup)});
})();
"""

# Final feedback pass: scoped fixes, no changes to the main editor layout.
_DK411_HTML += r"""<style>
#ed,#ed *,#dkScopedPicker *,#edExportOptions *{-webkit-tap-highlight-color:transparent!important}
#ed button:focus-visible,#dkScopedPicker button:focus-visible,#edExportOptions button:focus-visible{outline:1px solid #eee!important;outline-offset:1px}
#ed #edTrack:empty{background:#292929!important;border-radius:5px}
#ed.ed-controls-open .edsettingswrap{max-height:42dvh!important;overflow-y:auto!important;min-height:0!important}
#ed[data-ed-tab=text].ed-controls-open .edsettingswrap{flex:0 1 auto!important;max-height:48dvh!important;overflow:auto!important;padding-bottom:8px!important}
#ed .edTextTabs{display:flex!important;flex-wrap:wrap!important;overflow:visible!important;gap:4px!important}
#ed .edTextTabs button{flex:1 1 auto!important;min-width:0!important;white-space:nowrap!important;font-size:10px!important;padding:4px 5px!important}
#ed [data-text-page]:not([hidden]){min-width:0!important;box-sizing:border-box!important;padding-bottom:6px!important}
#ed [data-text-page] input,#ed [data-text-page] .dk-scoped-trigger{max-width:100%!important;box-sizing:border-box!important}
#ed .dk-volume-head{display:grid!important;grid-template-columns:35px 1fr 35px;text-align:center;align-items:center}
#ed .dk7-head{position:sticky;top:0;z-index:3;background:#202020}
#ed .dk-mini,#dkScopedPicker .dk-mini{width:68px;height:48px}
#ed .dk-mini img,#dkScopedPicker .dk-mini img{object-fit:contain!important;image-rendering:auto}
#ed .dk-rotate-choices{display:flex;gap:6px;justify-content:center;width:100%}
#ed .dk-rotate-choices button{display:flex;flex-direction:column;align-items:center;gap:3px;flex:1;min-width:0!important;padding:5px!important}
#ed .dk-rotate-choices svg{width:24px;height:24px}
#ed .dk-rotate-choices button[aria-pressed=true]{border-color:#eee!important;background:#444!important}
#ed .dk-crop-frame{position:absolute;z-index:19;border:1px solid white;box-sizing:border-box;pointer-events:none;box-shadow:0 0 0 2000px #0006}
#ed .dk-crop-frame[hidden]{display:none!important}
#ed .dk-crop-frame i{position:absolute;width:20px;height:20px;pointer-events:auto;touch-action:none;border:3px solid white;box-sizing:border-box}
#ed .dk-crop-frame i[data-corner=tl]{left:-2px;top:-2px;border-right:0;border-bottom:0}
#ed .dk-crop-frame i[data-corner=tr]{right:-2px;top:-2px;border-left:0;border-bottom:0}
#ed .dk-crop-frame i[data-corner=bl]{left:-2px;bottom:-2px;border-right:0;border-top:0}
#ed .dk-crop-frame i[data-corner=br]{right:-2px;bottom:-2px;border-left:0;border-top:0}
#ed .dk-crop-frame:before,#ed .dk-crop-frame:after{content:'';position:absolute;inset:0;pointer-events:none}
#ed .dk-crop-frame:before{left:33.333%;right:33.333%;border-left:1px solid #ffffff80;border-right:1px solid #ffffff80}
#ed .dk-crop-frame:after{top:33.333%;bottom:33.333%;border-top:1px solid #ffffff80;border-bottom:1px solid #ffffff80}
#ed[data-dk-tool="Kırp"] .edframe{display:none!important}
#ed .dk-scoped-trigger[data-dk-hide]{display:none!important}
#ed[data-dk-tool="Animasyon"] [data-panel=fx] .dk-scoped-trigger:not([data-dk-hide]),#ed[data-dk-tool="Filtre"] [data-panel=fx] .dk-scoped-trigger:not([data-dk-hide]){display:block!important;width:100%}
</style>"""
# Keep the custom trigger tied to its source selector in contextual panels.
_DK411_JS = _DK411_JS.replace("!ids.includes(n.parentElement?.querySelector('select')?.id)", "!ids.includes(n.dataset.dkSource||n.parentElement?.querySelector('select')?.id)",1)
_DK411_JS = _DK411_JS.replace("b.className='dk-scoped-trigger';b.setAttribute", "b.className='dk-scoped-trigger';b.dataset.dkSource=s.id;b.setAttribute",1)
_DK411_JS = _DK411_JS.replace("const nodes=[child,...child.querySelectorAll('[id],label[for]')];", "const nodes=[child,...child.querySelectorAll('[id],label[for],[data-dk-source]')];",1)
_DK411_JS = _DK411_JS.replace("!nodes.some(n=>ids.includes(n.id)||ids.includes(n.htmlFor))", "!nodes.some(n=>ids.includes(n.id)||ids.includes(n.htmlFor)||ids.includes(n.dataset.dkSource))",1)
_DK411_JS = _DK411_JS.replace("!ns.some(x=>ids.includes(x.id)||ids.includes(x.htmlFor))", "!ns.some(x=>ids.includes(x.id)||ids.includes(x.htmlFor)||ids.includes(x.dataset.dkSource))",1)
# Snapshot source with aspect ratio preserved; one shared image per opening.
_DK411_JS = _DK411_JS.replace("c.width=96;c.height=64;c.getContext('2d').drawImage($('edCanvas'),0,0,96,64);frame=c.toDataURL('image/jpeg',.65);", "const src=$('edCanvas'),z=Math.min(1,360/Math.max(src.width,src.height));c.width=Math.max(1,Math.round(src.width*z));c.height=Math.max(1,Math.round(src.height*z));c.getContext('2d').drawImage(src,0,0,c.width,c.height);frame=c.toDataURL('image/png');",1)
_DK411_JS = _DK411_JS.replace("if(animated.has(s.id))item.append(thumbnail('animation',o.value));", "if(animated.has(s.id))item.append(thumbnail(s.id==='edTextAnim'||s.id==='edTextOut'?'text':'animation',o.value));",1)
_DK411_JS = _DK411_JS.replace("box.append(img);return box}", "if(mode==='text'){const t=document.createElement('span');t.textContent='Aa';t.style.cssText='position:absolute;inset:0;display:grid;place-items:center;color:#fff;background:#171717;font:bold 21px system-ui';t.style.animation=img.style.animation;box.append(t)}else box.append(img);return box}",1)
# Context volume cancellation uses a dedicated snapshot, not the slider release.
_DK411_JS = _DK411_JS.replace("let contextGainBefore=null;", "let contextGainBefore=null,dkFinalVolume=null;",1)
_DK411_JS = _DK411_JS.replace("root.addEventListener('dk-context-volume-open',()=>{const key=", "root.addEventListener('dk-context-volume-open',()=>{dkFinalVolume={snapshot:snap(),past:past.slice(),future:future.slice()};const key=",1)
_DK411_JS = _DK411_JS.replace("root.addEventListener('dk-context-volume',e=>{const key=", "root.addEventListener('dk-context-volume',e=>{if(e.detail.cancel){if(dkFinalVolume){const q=dkFinalVolume;dkFinalVolume=null;contextGainBefore=null;past.splice(0,past.length,...q.past);future.splice(0,future.length,...q.future);restore(q.snapshot);const c=clips[selected],a=editLane==='overlay'?assets.get(settings.overlay):editLane==='music'?assets.get(settings.music):editLane==='voice'?assets.get(settings.voice):assets.get(c?.id);const v=editLane==='overlay'?settings.overlayVolume:editLane==='music'?settings.musicVolume:editLane==='voice'?settings.voiceVolume:c?.volume??settings.original;if(a?.gain)a.gain.gain.value=v??1}return}const key=",1)
_DK411_JS = _DK411_JS.replace('<div class="dk-volume-head"><span>Ses düzeyi</span>', '<div class="dk-volume-head"><button type="button" aria-label="İptal">×</button><span>Ses düzeyi</span>',1)
_DK411_JS = _DK411_JS.replace("slider.onchange=()=>emit('dk-context-volume',{commit:true});panel.querySelector('button').onclick=", "slider.onchange=()=>{};panel.querySelector('[aria-label=İptal]').onclick=()=>{emit('dk-context-volume',{cancel:true});root.classList.remove('dk-volume-open','ed-controls-open')};panel.querySelector('[aria-label=Onayla]').onclick=",1)
# Actual crop rectangle is stored on the selected clip and used by the canvas renderer.
_DK411_JS = _DK411_JS.replace("ctx.drawImage(source,-iw*scale/2,-ih*scale/2,iw*scale,ih*scale)", "dkFinalDrawCrop(source,c,iw,ih,scale)",1)
_DK411_JS = _DK411_JS.replace("function dk7Preset(p){",r"""function dkFinalDrawCrop(source,c,iw,ih,scale){const q=c.dkCrop;if(!q){ctx.drawImage(source,-iw*scale/2,-ih*scale/2,iw*scale,ih*scale);return}const sw=source.videoWidth||source.naturalWidth||source.width,sh=source.videoHeight||source.naturalHeight||source.height;if(!sw||!sh)return;const rw=iw*q.w,rh=ih*q.h,z=Math.min(cv.width/(c.rotate%180?rh:rw),cv.height/(c.rotate%180?rw:rh));ctx.drawImage(source,q.x*sw,q.y*sh,q.w*sw,q.h*sh,-rw*z/2,-rh*z/2,rw*z,rh*z)}
let dkCropDraft=null;
root.addEventListener('dk-final-crop-read',()=>{const c=clips[selected];if(!c)return;dkCropDraft={...(c.dkCrop||{x:0,y:0,w:1,h:1})};root.dispatchEvent(new CustomEvent('dk-final-crop-value',{detail:dkCropDraft}))});
root.addEventListener('dk-final-crop-set',e=>{dkCropDraft={...e.detail}});
root.addEventListener('dk-final-crop-apply',()=>{if(!dkCropDraft||!clips[selected])return;const q=dkCropDraft;dkCropDraft=null;mutate(()=>{clips[selected].dkCrop=q});});
function dk7Preset(p){""",1)
_DK411_JS += r"""
(()=>{
const root=document.getElementById('ed'),cv=document.getElementById('edCanvas'),tools=document.getElementById('edTools');if(!root||!cv||!tools)return;
const $=id=>document.getElementById(id),emit=(n,d)=>root.dispatchEvent(new CustomEvent(n,{detail:d}));
const paths={'Animasyon':'M4 5h16v14H4zM10 8l6 4-6 4z','Süre':'M12 7v5l3 2M9 2h6M12 4a9 9 0 1 0 0 18a9 9 0 1 0 0-18','Şablon':'M3 4h18v16H3zM3 9h18M10 9v11'};
for(const b of tools.querySelectorAll('[data-text-context]')){const label=(b.getAttribute('aria-label')||b.textContent).trim();if(paths[label]){b.setAttribute('aria-label',label);b.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="'+paths[label]+'"/></svg><small>'+label+'</small>'}}
const pageMap={'Stil':'style','Yazı tipi':'font','Efekt':'effect','Animasyon':'anim','Süre':'timing','Şablon':'templates'};
tools.addEventListener('click',e=>{const b=e.target.closest('[data-text-context]');if(!b)return;const label=(b.getAttribute('aria-label')||b.textContent).trim(),page=pageMap[label];if(page)queueMicrotask(()=>{const p=root.querySelector('[data-text-tab="'+page+'"]');if(p)p.click()})},true);
const rotate=$('edRotate');if(rotate){const row=document.createElement('div');row.className='dk-rotate-choices';row.dataset.dkSource='edRotate';for(const o of rotate.options){const b=document.createElement('button');b.type='button';b.dataset.dkSource='edRotate';b.innerHTML='<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.5"><g transform="rotate('+Number(o.value)+' 16 16)"><rect x="10" y="4" width="12" height="24" rx="2"/><path d="M13 17l3-5 3 5z"/></g></svg><small>'+o.textContent+'</small>';b.onclick=()=>{rotate.value=o.value;rotate.dispatchEvent(new Event('change',{bubbles:true}));syncRotate()};row.append(b)}rotate.after(row);const trigger=rotate.parentElement.querySelector('.dk-scoped-trigger');if(trigger)trigger.style.setProperty('display','none','important');function syncRotate(){[...row.children].forEach((b,i)=>b.setAttribute('aria-pressed',String(rotate.options[i].value===rotate.value)))}rotate.addEventListener('change',syncRotate);tools.addEventListener('click',()=>queueMicrotask(syncRotate));syncRotate()}

})();
"""

# Dedicated crop workspace: original media coordinates, transactional confirmation.
_DK411_JS = _DK411_JS.replace("let dkCropDraft=null;",r"""let dkCropDraft=null;
root.addEventListener('dk-crop-open',async()=>{const c=clips[selected],a=c&&assets.get(c.id);if(!a||busy||playing||loading)return;const el=a.el;try{if(a.kind==='video'&&el.readyState<2)await seekMedia(el,c.start);const w=a.kind==='image'?el.naturalWidth:el.videoWidth,h=a.kind==='image'?el.naturalHeight:el.videoHeight;if(!w||!h)return status('Kırpma için medya hazır değil.');const shot=document.createElement('canvas'),z=Math.min(1,1600/Math.max(w,h));shot.width=Math.max(1,Math.round(w*z));shot.height=Math.max(1,Math.round(h*z));shot.getContext('2d').drawImage(el,0,0,shot.width,shot.height);root.dispatchEvent(new CustomEvent('dk-crop-ready',{detail:{src:shot.toDataURL('image/jpeg',.94),w,h,index:selected,id:c.id,q:c.dkCrop||{x:0,y:0,w:1,h:1}}}))}catch(e){status('Kırpma görüntüsü alınamadı.')}});
root.addEventListener('dk-crop-save',e=>{const d=e.detail,c=clips[d.index];if(!c||c.id!==d.id||busy||playing||loading)return;const q=d.q;if(!q||![q.x,q.y,q.w,q.h].every(Number.isFinite)||q.x<0||q.y<0||q.w<=0||q.h<=0||q.x+q.w>1.000001||q.y+q.h>1.000001)return;mutate(()=>{c.dkCrop={...q}});});
""",1)
_DK411_HTML += r"""<style>
#dkCropScreen{position:fixed;inset:0;margin:0;width:100%;height:100%;height:100dvh;max-width:none;max-height:none;box-sizing:border-box;border:0;padding:0;background:#151515;color:#eee;overflow:hidden;font:14px system-ui;-webkit-tap-highlight-color:transparent}
#dkCropScreen[open]{display:flex;flex-direction:column}
#dkCropScreen header{display:grid;grid-template-columns:48px 1fr 48px;align-items:center;text-align:center;min-height:48px;padding:0 6px;border-bottom:1px solid #303030}
#dkCropScreen button{font:inherit;color:inherit;background:transparent;border:0;cursor:pointer}
#dkCropScreen header button{font-size:27px;height:44px}
#dkCropScreen .dc-stage{flex:1;min-height:0;display:grid;place-items:center;padding:16px 20px;overflow:hidden;touch-action:none}
#dkCropScreen .dc-image{position:relative;overflow:hidden;touch-action:none;user-select:none}
#dkCropScreen .dc-image img{display:block;width:100%;height:100%;pointer-events:none}
#dkCropScreen .dc-box{position:absolute;border:1px solid #fff;box-sizing:border-box;box-shadow:0 0 0 3000px #0009;touch-action:none;cursor:move}
#dkCropScreen .dc-box:before,#dkCropScreen .dc-box:after{content:'';position:absolute;pointer-events:none;inset:0}
#dkCropScreen .dc-box:before{left:33.333%;right:33.333%;border-left:1px solid #ffffff8c;border-right:1px solid #ffffff8c}
#dkCropScreen .dc-box:after{top:33.333%;bottom:33.333%;border-top:1px solid #ffffff8c;border-bottom:1px solid #ffffff8c}
#dkCropScreen .dc-box i{position:absolute;width:28px;height:28px;z-index:2;touch-action:none;box-sizing:border-box}
#dkCropScreen .dc-box i:after{content:'';position:absolute;inset:4px;border:3px solid white}
#dkCropScreen i[data-h=tl]{left:-8px;top:-8px}#dkCropScreen i[data-h=tr]{right:-8px;top:-8px}#dkCropScreen i[data-h=bl]{left:-8px;bottom:-8px}#dkCropScreen i[data-h=br]{right:-8px;bottom:-8px}
#dkCropScreen i[data-h=tl]:after{border-right:0;border-bottom:0}#dkCropScreen i[data-h=tr]:after{border-left:0;border-bottom:0}#dkCropScreen i[data-h=bl]:after{border-right:0;border-top:0}#dkCropScreen i[data-h=br]:after{border-left:0;border-top:0}
#dkCropScreen i[data-h=t],#dkCropScreen i[data-h=b]{left:50%;transform:translateX(-50%)}#dkCropScreen i[data-h=t]{top:-12px}#dkCropScreen i[data-h=b]{bottom:-12px}
#dkCropScreen i[data-h=l],#dkCropScreen i[data-h=r]{top:50%;transform:translateY(-50%)}#dkCropScreen i[data-h=l]{left:-12px}#dkCropScreen i[data-h=r]{right:-12px}
#dkCropScreen i[data-h=t]:after,#dkCropScreen i[data-h=b]:after{border:0;border-top:3px solid #fff;top:12px}
#dkCropScreen i[data-h=l]:after,#dkCropScreen i[data-h=r]:after{border:0;border-left:3px solid #fff;left:12px}
#dkCropScreen nav{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:4px;padding:8px 8px max(12px,env(safe-area-inset-bottom));border-top:1px solid #303030}
#dkCropScreen nav button{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5px;min-height:54px;border:1px solid transparent;border-radius:8px;font-size:11px}
#dkCropScreen nav button[aria-pressed=true]{border-color:#b99aef;background:#292333}
#dkCropScreen nav svg{width:24px;height:24px}
</style>"""
_DK411_JS += r"""
(()=>{
const root=document.getElementById('ed'),tools=document.getElementById('edTools');if(!root||!tools)return;
const emit=(n,d)=>root.dispatchEvent(new CustomEvent(n,{detail:d}));
const dialog=document.createElement('dialog');dialog.id='dkCropScreen';dialog.setAttribute('aria-label','Kırp');dialog.innerHTML='<header><button type="button" aria-label="İptal">×</button><strong>Kırp</strong><button type="button" aria-label="Onayla">✓</button></header><div class="dc-stage"><div class="dc-image"><img alt="Kırpılacak medya"><div class="dc-box"></div></div></div><nav></nav>';document.body.append(dialog);
const stage=dialog.querySelector('.dc-stage'),surface=dialog.querySelector('.dc-image'),img=surface.querySelector('img'),box=surface.querySelector('.dc-box'),nav=dialog.querySelector('nav');let data=null,q=null,ratio=0,drag=null;
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
for(const h of ['tl','tr','bl','br','t','b','l','r']){const el=document.createElement('i');el.dataset.h=h;box.append(el)}
const ratios=[['Serbest',0,17,17],['9:16',9/16,12,21],['16:9',16/9,21,12],['1:1',1,17,17],['4:5',4/5,15,19]];
for(const [label,v,w,h] of ratios){const b=document.createElement('button');b.type='button';b.dataset.ratio=String(v);b.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">'+(v?'<rect x="'+(24-w)/2+'" y="'+(24-h)/2+'" width="'+w+'" height="'+h+'" rx="2"/>':'<path d="M7 2v15h15M2 7h15v15"/>')+'</svg><span>'+label+'</span>';b.onclick=()=>{ratio=v;if(v){const k=v*data.h/data.w;let w=Math.min(q.w,q.h*k),h=w/k;const cx=q.x+q.w/2,cy=q.y+q.h/2;q={x:clamp(cx-w/2,0,1-w),y:clamp(cy-h/2,0,1-h),w,h}}render()};nav.append(b)}
function render(){if(!q)return;Object.assign(box.style,{left:q.x*100+'%',top:q.y*100+'%',width:q.w*100+'%',height:q.h*100+'%'});for(const b of nav.children)b.setAttribute('aria-pressed',String(Number(b.dataset.ratio)===ratio))}
function fit(){if(!data||!dialog.open)return;const s=Math.min(Math.max(1,stage.clientWidth-40)/data.w,Math.max(1,stage.clientHeight-32)/data.h);surface.style.width=data.w*s+'px';surface.style.height=data.h*s+'px';render()}
root.addEventListener('dk-crop-ready',e=>{if(dialog.open)return;data=e.detail;q={...data.q};ratio=0;img.src=data.src;dialog.showModal();fit()});
dialog.querySelector('[aria-label=İptal]').onclick=()=>dialog.close();
dialog.querySelector('[aria-label=Onayla]').onclick=()=>{if(data&&q)emit('dk-crop-save',{index:data.index,id:data.id,q:{...q}});dialog.close()};
dialog.addEventListener('close',()=>{data=null;q=null;drag=null;img.removeAttribute('src')});
window.addEventListener('resize',fit);
tools.addEventListener('click',e=>{const b=e.target.closest('button');if(!b||((b.getAttribute('aria-label')||b.textContent).trim()!=='Kırp'))return;e.preventDefault();e.stopImmediatePropagation();emit('dk-crop-open')},true);
box.addEventListener('pointerdown',e=>{if(!q||drag)return;e.preventDefault();drag={id:e.pointerId,h:e.target.dataset.h||'move',x:e.clientX,y:e.clientY,q:{...q}};box.setPointerCapture(e.pointerId)});
box.addEventListener('pointermove',e=>{if(!drag||drag.id!==e.pointerId)return;const rect=surface.getBoundingClientRect(),dx=(e.clientX-drag.x)/rect.width,dy=(e.clientY-drag.y)/rect.height,a=drag.q,h=drag.h;if(h==='move'){q={...a,x:clamp(a.x+dx,0,1-a.w),y:clamp(a.y+dy,0,1-a.h)}}else{let l=a.x,t=a.y,r=a.x+a.w,b=a.y+a.h;if(h.includes('l'))l=clamp(l+dx,0,r-.05);if(h.includes('r'))r=clamp(r+dx,l+.05,1);if(h.includes('t'))t=clamp(t+dy,0,b-.05);if(h.includes('b'))b=clamp(b+dy,t+.05,1);if(ratio){const k=ratio*data.h/data.w,ow=r-l,oh=b-t;let w=h==='t'||h==='b'?oh*k:ow,hh=w/k;const ax=h.includes('l')?a.x+a.w:h.includes('r')?a.x:a.x+a.w/2,ay=h.includes('t')?a.y+a.h:h.includes('b')?a.y:a.y+a.h/2;const maxW=h.includes('l')?ax:h.includes('r')?1-ax:2*Math.min(ax,1-ax),maxH=h.includes('t')?ay:h.includes('b')?1-ay:2*Math.min(ay,1-ay);w=Math.min(w,maxW,maxH*k);hh=w/k;l=h.includes('l')?ax-w:h.includes('r')?ax:ax-w/2;t=h.includes('t')?ay-hh:h.includes('b')?ay:ay-hh/2;r=l+w;b=t+hh}q={x:clamp(l,0,1),y:clamp(t,0,1),w:r-l,h:b-t}}render()});
for(const name of ['pointerup','pointercancel','lostpointercapture'])box.addEventListener(name,()=>{drag=null});
})();
"""

# Visual text effects: same paint routine for preview and export.
_DK411_JS = _DK411_JS.replace("if(settings.textEffect==='glow'){ctx.shadowColor=settings.textColor||'#fff';ctx.shadowBlur=fs*.35}else if(settings.textEffect==='shadow'){ctx.shadowColor='#000';ctx.shadowBlur=fs*.15;ctx.shadowOffsetY=fs*.12}if(settings.textEffect!=='plain')ctx.strokeText(settings.text,0,0,w*.9);ctx.fillText(settings.text,0,0,w*.9);",r"""dkPaintText(ctx,settings.text,settings.textEffect,settings.textColor||'#fff',settings.textStroke||'#000',fs,w*.9);""",1)
_DK411_JS = _DK411_JS.replace("function dk7Preset(p){",r"""function dkPaintText(k,t,e,color,stroke,fs,max){k.save();k.fillStyle=color;k.strokeStyle=stroke;k.lineJoin='round';k.lineWidth=Math.max(1,fs*.12);if(e==='glow'||e==='neon'){k.shadowColor=e==='neon'?'#ad85ff':color;k.shadowBlur=fs*.35;if(e==='neon')k.fillStyle='#f4e5ff'}if(e==='shadow'){k.shadowColor='#000';k.shadowBlur=fs*.15;k.shadowOffsetY=fs*.12}if(e==='depth'||e==='retro'){k.fillStyle=e==='retro'?'#a34c35':'#666';for(let i=5;i>0;i--)k.fillText(t,i*fs*.025,i*fs*.035,max);k.fillStyle=e==='retro'?'#ffbd85':color}if(['gold','metal','ice','gradient'].includes(e)){const colors={gold:['#fff4b1','#d6a02e','#fff0aa'],metal:['#fff','#77838d','#e3edf4'],ice:['#efffff','#65b6ee','#d4f7ff'],gradient:['#ffc2e7','#ac8bfa','#8edcff']}[e];const g=k.createLinearGradient(0,-fs*.55,0,fs*.55);colors.forEach((c,i)=>g.addColorStop(i/2,c));k.fillStyle=g}if(e==='double'){k.lineWidth=fs*.22;k.strokeStyle='#999';k.strokeText(t,0,0,max);k.lineWidth=fs*.10;k.strokeStyle='#222'}if(e!=='plain')k.strokeText(t,0,0,max);k.fillText(t,0,0,max);k.restore()}
root.addEventListener('dk-text-effect-sample',e=>{const {canvas,value}=e.detail,k=canvas.getContext('2d');k.clearRect(0,0,canvas.width,canvas.height);k.save();k.translate(canvas.width/2,canvas.height/2);k.font='bold 48px system-ui';k.textAlign='center';k.textBaseline='middle';dkPaintText(k,'Aa',value,'#fff','#111',48,canvas.width-12);k.restore()});
function dk7Preset(p){""",1)
_DK411_HTML += r"""<style>
#ed [data-text-page=effect] .dk-text-effect-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;max-height:23dvh;overflow-y:auto;padding:2px 2px 8px;overscroll-behavior:contain}
#ed .dk-text-effect-grid button{display:flex;flex-direction:column;align-items:center;gap:2px;background:#292929!important;border:1px solid #555!important;border-radius:7px!important;color:#eee!important;padding:4px!important;min-width:0!important;font-size:10px!important}
#ed .dk-text-effect-grid button[aria-pressed=true]{border-color:#eee!important;background:#454545!important}
#ed .dk-text-effect-grid canvas{width:100%;height:37px;object-fit:contain;display:block}
#ed [data-text-page=effect] .dk-scoped-trigger,#ed [data-text-page=effect] .ed-inline-choice{display:none!important}
</style>"""
_DK411_JS += r"""
(()=>{
const root=document.getElementById('ed'),s=document.getElementById('edTextEffect');if(!root||!s)return;const page=s.closest('[data-text-page=effect]');if(!page)return;
const items=[['Sade','plain'],['Kenarlık','outline'],['Gölge','shadow'],['Parlama','glow'],['Neon','neon'],['3D','depth'],['Altın','gold'],['Retro','retro'],['Metalik','metal'],['Çift kenarlık','double'],['Buz','ice'],['Degrade','gradient']];
for(const [label,value] of items)if(![...s.options].some(o=>o.value===value))s.add(new Option(label,value));
const grid=document.createElement('div');grid.className='dk-text-effect-grid';page.append(grid);
function sync(){for(const b of grid.children)b.setAttribute('aria-pressed',String(b.dataset.effect===s.value))}
for(const [label,value] of items){const b=document.createElement('button');b.type='button';b.dataset.effect=value;const c=document.createElement('canvas');c.width=160;c.height=90;b.append(c,document.createTextNode(label));root.dispatchEvent(new CustomEvent('dk-text-effect-sample',{detail:{canvas:c,value}}));b.onclick=()=>{if(s.disabled)return;s.value=value;s.dispatchEvent(new Event('change',{bubbles:true}));sync()};grid.append(b)}
s.addEventListener('change',sync);root.addEventListener('click',e=>{if(e.target.closest('[data-text-tab],[data-text-context]'))queueMicrotask(sync)});sync();
})();
"""

# Route every filter shortcut to the actual Stage 7 filter panel.
_DK411_JS += r"""
(()=>{
const root=document.getElementById('ed'),tools=document.getElementById('edTools');if(!root||!tools)return;
tools.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b||b.classList.contains('dk7-tool'))return;
 const label=(b.getAttribute('aria-label')||b.textContent).trim();
 if(label!=='Filtre'&&label!=='Filtreler')return;
 const overlay=root.dataset.layerContext==='overlay';
 const target=tools.querySelector('.dk7-'+(overlay?'overlay':'main')+'[aria-label="Filtreler"]');
 if(!target)return;
 e.preventDefault();e.stopImmediatePropagation();target.click();
},true);
})();
"""
_DK411_HTML += r"""<style>
#ed[data-dk-tool=Filtre]:not([data-dk7]) [data-panel=fx] > .dk-scoped-trigger:not([data-dk-hide]){display:block!important;width:100%}
#ed[data-dk7=filter].ed-controls-open .dk7-panel{display:block!important;max-height:35dvh;overflow-y:auto}
</style>"""


# DKVideo monochrome visual identity — CSS only; media and editor logic unchanged.
_DK411_HTML += r"""<style>
#ed{--edbg:#151515;--edcard:#252525;--edpanel:#202020;--edline:#454545;--edtext:#f4f4f4;--edmuted:#b5b5b5;--edaccent:#dedede;--edsound:#424242;color-scheme:dark;background:radial-gradient(ellipse at 5% 0%,#303030,transparent 28%),linear-gradient(145deg,#202020,#151515 45%,#111)!important;color:var(--edtext)!important}
#ed .edhead,#ed .edpreviewgroup,#ed .edpreviewgroup .edpreview{background:transparent!important}
#ed .edbrandmark{color:#eee!important;text-shadow:0 0 8px #ffffff30}
#ed .edbrandmark svg,#ed .edemptybrand svg{stroke:#e8e8e8!important;filter:drop-shadow(0 1px 2px #ffffff28)!important}
#ed .edhead #edExport,#ed #edExport{background:linear-gradient(177deg,#fff,#e0e0e0 48%,#aaa)!important;color:#141414!important;border-color:#dedede!important;box-shadow:inset 0 1px 2px #fff9,0 2px 8px #0005!important}
#ed .edhead #edQuality,#ed .edhead button:not(#edExport),#ed .edhead a.edbtn,#ed .edtrackhead button,#ed #edAdd,#ed #edExpand,#ed .edratioBadge{background:linear-gradient(155deg,#363636,#252525 40%,#202020)!important;border-color:#555!important;color:#eee!important;box-shadow:inset 0 1px 1px #ffffff15!important}
#ed .edtransport button,#ed .edtransport #edPlay{background:transparent!important;box-shadow:none!important}
#ed .edworkspace,#ed .edquick,#ed .edtools,#ed #edTools{background:linear-gradient(145deg,#292929,#1e1e1e 50%,#191919)!important;border-color:#414141!important;box-shadow:none!important}
#ed .edpanel,#ed .edsettingswrap,#ed .edsettingswrap .edpanel{background:#202020!important;border-color:#414141!important}
#ed .edquick button,#ed .edtools button{color:#f2f2f2!important;text-shadow:none!important}
#ed #edTools button.eddefault,#ed #edTools button.edactive,#ed #edTools button[aria-pressed=true],#ed .edquick button.edactive,#ed .edquick button[aria-pressed=true]{background:linear-gradient(145deg,#565656,#343434 55%,#454545)!important;border-color:#aaa!important;color:#fff!important;box-shadow:inset 0 1px 2px #ffffff24!important}
#ed .edtools:after{background:linear-gradient(90deg,transparent,#777,#ddd,#777,transparent)!important;box-shadow:0 1px 6px #ffffff22!important}
#ed .edtools button.edactive:after,#ed .edtools button.eddefault:after{background:#eee!important;box-shadow:0 0 5px #ffffff40!important}
#ed #edCanvas,#ed .edpreviewgroup:has(#edCenterPlay:disabled) #edCanvas{outline-color:#aaa!important;box-shadow:0 0 0 1px #777!important}
#ed .edemptybrand{background:#111!important;color:#fff!important}
#ed .edemptybrand:before{background:linear-gradient(170deg,transparent 12%,#111 29%,#303030 44%,#777 49%,#eee 50%,#555 52%,#151515 65%,#080808 78%)!important;box-shadow:0 -5px 22px #ffffff15!important}
#ed .edemptybrand small{color:#bdbdbd!important}
#ed input,#ed select,#ed textarea{accent-color:#ddd!important}
#ed #edSeek::-webkit-slider-thumb{border-color:#ddd!important;box-shadow:0 0 4px #ffffff40!important}
#ed #edSeek::-moz-range-thumb{border-color:#ddd!important;box-shadow:0 0 4px #ffffff40!important}
#ed #edMusicLane button,#ed #edVoiceLane button,#ed #edOverlayLane button{background:#383838!important;border-color:#888!important}
#ed #edTextLane button{background:#545454!important;color:#fff!important}
#ed #edMusicLane canvas,#ed #edVoiceLane canvas{filter:grayscale(1)!important}
#ed #edTrack .edclip .edfilm,#ed .edclip .edfilm img{background:#151515!important}
#ed #edTextOutline{border-color:#ddd!important;box-shadow:0 0 2px #111!important}
#ed .edTextTabs button[aria-pressed=true],#ed .ed-inline-options>button[aria-selected=true]{border-color:#aaa!important;background:#444!important;color:#fff!important}
#ed button:focus-visible,#ed a:focus-visible{outline-color:#eee!important}
#dkCropScreen nav button[aria-pressed=true]{border-color:#bbb!important;background:#383838!important}
</style>"""


# Color accent limited to the empty preview brand, never applied to media.
_DK411_HTML += r"""<style>
#ed .edemptybrand svg{stroke:#8ce8db!important;filter:drop-shadow(0 0 6px #48cbbb55)!important}
#ed .edemptybrand strong{color:#fff!important;background:linear-gradient(105deg,#8ce8db 0%,#d9f6ff 40%,#8dbbff 72%,#f6ce8e 100%);background-clip:text;-webkit-background-clip:text;-webkit-text-fill-color:transparent}
#ed .edemptybrand small{color:#a5c9e5!important;letter-spacing:.5px}
</style>"""


# Media picker hotfix: preserve the editor's existing file import and project limits.
_DK411_HTML += r"""<style>
#ed #edFiles.dk-media-picker{position:fixed!important;left:0!important;top:0!important;width:1px!important;height:1px!important;min-width:0!important;min-height:0!important;padding:0!important;margin:0!important;border:0!important;opacity:0!important;pointer-events:none!important;display:block!important}
</style>"""
_DK411_JS = r"""
(()=>{
 const root=document.getElementById('ed'),file=document.getElementById('edFiles'),add=document.getElementById('edAdd');if(!root||!file||!add)return;
 root.append(file);file.hidden=false;file.classList.add('dk-media-picker');file.tabIndex=-1;
 add.type='button';
 function openPicker(){
   if(add.disabled)return;
   file.value='';
   // Synchronous user activation; use click for Android WebView compatibility.
   try{file.click()}catch(err){const s=document.getElementById('edStatus');if(s)s.textContent='Medya seçici açılamadı: '+err.message}
 }
 root.addEventListener('click',e=>{
   const target=e.target;if(!(target instanceof Element)||target===file)return;
   const button=target.closest('button');
   const mediaButton=button&&(button===add||/^(Medya|Medya ekle)$/i.test((button.getAttribute('aria-label')||button.textContent).trim()));
   const track=document.getElementById('edTrack'),emptyTrack=track&&!track.querySelector('.edclip');
   const emptyTap=emptyTrack&&(target===track||target.closest('.edemptybrand')||target.id==='edCanvas'||target.id==='edViewport');
   if(!mediaButton&&!emptyTap)return;
   if(button?.disabled||add.disabled)return;
   e.preventDefault();e.stopImmediatePropagation();openPicker();
 },true);
})();
""" + _DK411_JS


# Media import performance: cached local frames, no redundant frame waits or batch redraws.
_DK411_JS = _replace_once(_DK411_JS, "async function sampleFrame(el,at=.35){if(el.readyState<2)await waitEvent(el,'loadeddata');const t=Math.min(at,Math.max(0,el.duration-.08));await seekMedia(el,t);await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));const c=document.createElement('canvas');const scale=Math.min(1,320/Math.max(el.videoWidth,el.videoHeight));c.width=Math.max(1,Math.round(el.videoWidth*scale));c.height=Math.max(1,Math.round(el.videoHeight*scale));const x=c.getContext('2d');x.drawImage(el,0,0,c.width,c.height);return c.toDataURL('image/jpeg',.92)}", "async function sampleFrame(el,at,canvas){\n if(el.readyState<2)await waitEvent(el,'loadeddata');\n const t=Math.min(at,Math.max(0,el.duration-.08));\n // A completed seek with HAVE_CURRENT_DATA already exposes the decoded frame.\n // Avoid two animation-frame waits per thumbnail, which delay mobile imports.\n if(Math.abs(el.currentTime-t)>=.015||el.seeking)await seekMedia(el,t);\n const scale=Math.min(1,320/Math.max(el.videoWidth,el.videoHeight)),w=Math.max(1,Math.round(el.videoWidth*scale)),h=Math.max(1,Math.round(el.videoHeight*scale));\n if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}\n canvas.getContext('2d').drawImage(el,0,0,w,h);\n return canvas.toDataURL('image/jpeg',.92)\n}")
_DK411_JS = _replace_once(_DK411_JS, "if(kind==='video'){try{poster=await sampleFrame(el);if(poster)samples.push({t:Math.min(.35,Math.max(0,duration-.08)),src:poster})}catch{}", "if(kind==='video'){const thumbCanvas=document.createElement('canvas');try{poster=await sampleFrame(el,.35,thumbCanvas);if(poster)samples.push({t:Math.min(.35,Math.max(0,duration-.08)),src:poster})}catch{}")
_DK411_JS = _replace_once(_DK411_JS, 'const src=await sampleFrame(el,t);', 'const src=await sampleFrame(el,t,thumbCanvas);')
_DK411_JS = _replace_once(_DK411_JS, 'function addClip(id){', 'function addClip(id,deferRender=false){')
_DK411_JS = _replace_once(_DK411_JS, 'selected=clips.length-1;time=startOf(selected);refresh();draw(time)}', 'selected=clips.length-1;time=startOf(selected);if(!deferRender){refresh();draw(time)}}')
_DK411_JS = _replace_once(_DK411_JS, 'const id=await asset(f,kind);addClip(id);count++', 'const id=await asset(f,kind);addClip(id,count>0);count++')
_DK411_JS = _replace_once(_DK411_JS, 'function clock(){timelineClock(); ', 'function clock(){')


# Studio: keep option rails stable, and use only the modern filter/effect menus.
_DK411_JS = _replace_once(_DK411_JS, "['fx','Efekt',()=>{open('fx');$('edFade').focus()}],['filter','Filtre',()=>{open('fx');$('edFilter').focus()}]", "['fx','Efekt',()=>root.dispatchEvent(new CustomEvent('dk7-open',{detail:'effect'}))],['filter','Filtre',()=>root.dispatchEvent(new CustomEvent('dk7-open',{detail:'filter'}))]")
_DK411_JS = _replace_once(_DK411_JS, '(()=>{const root=document.getElementById(\'ed\'),tools=document.getElementById(\'edTools\');if(!root||!tools)return;\nconst emit=(n,d)=>root.dispatchEvent(new CustomEvent(n,{detail:d}));\nfor(const overlay of [false,true]){\nconst b=document.createElement(\'button\');b.type=\'button\';b.className=\'dk-filter-shortcut \'+(overlay?\'dk-filter-overlay\':\'dk-filter-main\');b.setAttribute(\'aria-label\',\'Filtre\');b.innerHTML=\'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="9" cy="9" r="5"/><circle cx="15" cy="9" r="5"/><circle cx="12" cy="15" r="5"/></svg><small>Filtre</small>\';\nb.onclick=()=>{if(!document.querySelector(\'#edTrack .edclip\'))return;if(overlay){emit(\'dk-overlay-panel\',\'effect\')}else{emit(\'dk-main-panel\',\'fx\');root.dataset.dkTool=\'Filtre\'}};\nconst target=[...tools.querySelectorAll(\'button\')].find(x=>overlay?x.dataset.layerTool===\'overlay\'&&x.getAttribute(\'aria-label\')===\'Efektler\':x.dataset.layerTool===\'media\'&&x.getAttribute(\'aria-label\')===\'Efektler\');if(target)target.after(b);else tools.append(b);\n}\n})();', '// The separate legacy filter shortcut is retired; the modern tool renders it.')
_DK411_JS = _replace_once(_DK411_JS, "for(const kind of ['filter','effect','adjust','transition','format'])tool(kind,false);for(const kind of ['filter','effect','adjust'])tool(kind,true);", 'for(const kind of [\'filter\',\'effect\',\'adjust\',\'transition\',\'format\'])tool(kind,false);for(const kind of [\'filter\',\'effect\',\'adjust\'])tool(kind,true);\n// Keep the modern entries once per context; the old fx/legacy filter controls remain\n// available internally for animation and existing project values, not as duplicate buttons.\nfor(const obsolete of tools.querySelectorAll(\'.dk-filter-shortcut,button[data-layer-tool][aria-label="Efektler"],button[data-tab="fx"]\'))obsolete.remove();\n')
_DK411_JS = _replace_once(_DK411_JS, "function choices(items,selected,fn){const row=document.createElement('div');row.className='dk7-options';for(const [label,value] of items){const b=document.createElement('button');b.type='button';b.textContent=label;b.setAttribute('aria-pressed',String(value===selected));b.onclick=()=>fn(value);if(['filter','effect','transition'].includes(mode)){b.classList.add('dkpro-card');b.prepend(window.dkproThumbnail(mode,value))}row.append(b)}panel.append(row)}", "function choices(items,selected,fn){\n const key=JSON.stringify(items);let row=panel.querySelector('.dk7-options');\n if(!row||row.dataset.optionMode!==mode||row.dataset.optionKeys!==key){\n  row?.remove();row=document.createElement('div');row.className='dk7-options';row.dataset.optionMode=mode;row.dataset.optionKeys=key;\n  for(const [label,value] of items){const b=document.createElement('button');b.type='button';b.textContent=label;if(['filter','effect','transition'].includes(mode)){b.classList.add('dkpro-card');b.prepend(window.dkproThumbnail(mode,value))}row.append(b)}\n  panel.append(row)\n }\n items.forEach(([label,value],i)=>{const b=row.children[i];b.setAttribute('aria-pressed',String(value===selected));b.onclick=()=>fn(value)})\n}")
_DK411_JS = _replace_once(_DK411_JS, "function render(){if(!state||!mode)return;panel.replaceChildren();const head=document.createElement('div');head.className='dk7-head';", "function render(){if(!state||!mode)return;\n const sameMode=panel.dataset.renderMode===mode;\n const retained=sameMode?panel.querySelector('.dk7-options'):null;\n const scrollLeft=retained?.scrollLeft||0,scrollTop=sameMode?panel.scrollTop:0;\n // Do not detach the option row: mobile browsers reset scroll and focus on replacement.\n if(retained){for(const child of [...panel.children])if(child!==retained)child.remove()}else panel.replaceChildren();\n panel.dataset.renderMode=mode;\n const head=document.createElement('div');head.className='dk7-head';")
_DK411_JS = _replace_once(_DK411_JS, 'head.append(cancel,title,close);panel.append(head);', 'head.append(cancel,title,close);panel.prepend(head);')
_DK411_JS = _replace_once(_DK411_JS, "if(mode==='format')choices([['Normal',false],['Aynala',true]],state.mirror,v=>change('dk7Mirror',v))}", "if(mode==='format')choices([['Normal',false],['Aynala',true]],state.mirror,v=>change('dk7Mirror',v));\n const row=panel.querySelector('.dk7-options');if(row&&sameMode)row.scrollLeft=scrollLeft;\n panel.scrollTop=scrollTop\n}")
_DK411_JS = _replace_once(_DK411_JS, "new MutationObserver(()=>{if(!root.classList.contains('ed-controls-open')&&root.dataset.dk7){delete root.dataset.dk7;mode=''}}).observe(root,{attributes:true,attributeFilter:['class']});", "new MutationObserver(()=>{if(!root.classList.contains('ed-controls-open')){delete root.dataset.dk7;delete panel.dataset.renderMode;mode=''}}).observe(root,{attributes:true,attributeFilter:['class']});")
_DK411_JS = _replace_once(_DK411_JS, "fx:{'Animasyon':['edMotion','edFade'],'Efektler':['edFilter'],'Filtre':['edFilter']}", "fx:{'Animasyon':['edMotion','edFade']}")
_DK411_HTML += r"""<style>
#ed #edTools .dk-filter-shortcut,#ed #edTools button[data-layer-tool][aria-label="Efektler"],#ed #edTools button[data-tab="fx"]{display:none!important}
#ed .dk7-options{scroll-behavior:auto!important;overscroll-behavior-x:contain}
</style>"""

# Own GPU text-to-video workspace. The existing paid pilot remains explicitly selectable.
# The public video editor, account gates and download engine are unchanged.
from dkvideo_local_video import register_local_video as _dk_local_register, LOCAL_HTML as _DK_LOCAL_HTML, LOCAL_JS as _DK_LOCAL_JS, LOCAL_CSS as _DK_LOCAL_CSS
_dk_local_register(app, _dk40114_owner, _beta_csrf_ok, _dk40105_record)
_DK409_CSS += _DK_LOCAL_CSS
_dk_local_previous_workspace = _b28_workspace
def _b28_workspace(tool):
    if tool != 'story' or request.args.get('motor') == 'magic':
        return _dk_local_previous_workspace(tool)
    if not _dk40114_owner():
        return _acct_redirect(_BETA,303)
    csrf = _beta_csrf()
    response = _beta_page(_DK_LOCAL_HTML.replace('__LOCAL_CSRF__', _acct_escape(csrf,quote=True)),script=_DK_LOCAL_JS,csrf=csrf)
    csp = response.headers.get('Content-Security-Policy','')
    response.headers['Content-Security-Policy'] = csp.replace('media-src blob:', "media-src blob: 'self'")
    return response
