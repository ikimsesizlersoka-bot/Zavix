"""ZAVIX Studio alpha: administrator-only browser-based slideshow with local audio and voice preview."""
from monitor import app, authorize, private_response
from flask import make_response, request, Response
import os, subprocess, tempfile, threading, time, sys
from pathlib import Path
import secrets

CSS = '''*{box-sizing:border-box}body{margin:0;background:#100d20;color:#f2edff;font:15px system-ui;line-height:1.5}main{max-width:760px;margin:auto;padding:20px 14px 50px}a{color:#d7c3ff}h1{font-size:32px;line-height:1.15;color:#c4adff;margin:12px 0}h2{font-size:19px;margin:0 0 12px}p{margin:8px 0 16px}small,.muted{color:#bfb5d2}.panel{background:#201831;border:1px solid #51416d;border-radius:16px;padding:16px;margin:16px 0}.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}label{display:block;margin:10px 0 5px;font-weight:600}input,select,textarea,button,.download{font:inherit;border-radius:10px;padding:10px;max-width:100%}input,select,textarea{width:100%;color:#f2edff;background:#141022;border:1px solid #67558b}textarea{resize:vertical}button,.download{background:#b69af9;color:#1b1034;border:0;font-weight:750;cursor:pointer;display:inline-block;text-decoration:none;margin:10px 6px 4px 0;min-height:44px}button.secondary{background:#35274c;color:#eee3ff}button:disabled{opacity:.45;cursor:not-allowed}canvas,video{display:block;max-width:100%;max-height:330px;width:auto;margin:12px auto;border-radius:10px;background:#100d20}progress{width:100%;accent-color:#b69af9}.tag{font-size:12px;color:#c4adff;letter-spacing:.08em}.future{padding:12px;border:1px solid #493a64;border-radius:12px;color:#c1b7d5}.future b{display:block;color:#f2edff}.status{overflow-wrap:anywhere} [hidden]{display:none!important}'''

BODY = '''<main><a href="/admin">← Yönetim paneli</a><div class="tag">ZAVIX / STUDIO · V13 ALFA</div><h1>Yaratıcılığını videoya dönüştür.</h1><p class="muted">Yöneticiye özel test sürümü. Fotoğrafların ve seçtiğin ses dosyaları cihazında işlenir. AI seslendirme metni ZAVIX sunucusuna gönderilir. Genel kullanıma henüz açılmadı.</p>
<section class="panel"><h2>Fotoğraflardan video oluştur</h2><label for="photos">1–5 fotoğraf seç</label><input id="photos" type="file" accept="image/jpeg,image/png,image/webp" multiple><div class="grid"><div><label for="ratio">Video boyutu</label><select id="ratio"><option value="portrait">9:16 · Reels / TikTok</option><option value="landscape">16:9 · Yatay</option><option value="square">1:1 · Kare</option></select></div><div><label for="duration">Fotoğraf başına</label><select id="duration"><option value="2">2 saniye</option><option value="3" selected>3 saniye</option><option value="5">5 saniye</option></select></div></div><label for="quality">Video kalitesi</label><select id="quality"><option value="1080" selected>1080p · Full HD</option><option value="720">720p · HD (daha hafif)</option></select><label for="caption">Video yazısı (isteğe bağlı)</label><input id="caption" maxlength="65" placeholder="Kısa bir başlık yaz"><label for="music">Müzik veya ses kaydı (isteğe bağlı)</label><input id="music" type="file" accept="audio/*,.mp3,.m4a,.wav,.ogg,.aac,.webm"><label for="volume">Ses seviyesi: <span id="volumevalue">80%</span></label><input id="volume" type="range" min="0" max="100" value="80"><label style="display:flex;align-items:center;gap:8px"><input id="repeat" type="checkbox" style="width:auto" checked> Ses kısa kalırsa tekrarla</label><p class="muted">HD / Full HD · MP4 veya WebM · İsteğe bağlı ses, en fazla 12 MB ve 3 dakika. Kullanım hakkın olan müzikleri seç.</p><button id="create">Video oluştur</button><button id="cancel" class="secondary" disabled>İptal</button><p id="status" class="status" role="status" aria-live="polite">Fotoğraflarını seçerek başla.</p><progress id="progress" max="1" value="0" hidden></progress><canvas id="canvas" hidden></canvas><video id="result" controls playsinline hidden></video><a id="save" class="download" hidden>Videoyu kaydet</a></section>
<section class="panel"><h2>AI seslendirme · Piper</h2><p class="muted">Türkçe kadın sesi (Antalia) · Yapay ses · Yönetici testi</p><label for="aitext">Seslendirilecek metin (en fazla 250 karakter)</label><textarea id="aitext" rows="3" maxlength="250" placeholder="Merhaba, ZAVIX Studio’ya hoş geldin."></textarea><label for="airate">Okuma hızı</label><select id="airate"><option value="0.85">Yavaş</option><option value="1" selected>Normal</option><option value="1.15">Hızlı</option></select><button id="aigen">Ses oluştur</button><p id="aistatus" class="muted" role="status">Metin sunucuda işlenir. Ses yapaydır; gerçek kişileri taklit etmek için kullanma.</p><audio id="aiaudio" controls hidden style="width:100%"></audio><a id="aisave" class="download" hidden>MP3 indir</a><button id="aiuse" class="secondary" hidden>Videoda kullan</button><p class="muted">Ses modeli: Antalia (Patientdesk.ai) / Özgür Güler, <a href="https://huggingface.co/ozgurguler/piper-tr-antalia-medium" target="_blank" rel="noopener noreferrer">model ve atıflar</a> · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener noreferrer">CC BY 4.0</a>. Motor: <a href="https://github.com/OHF-Voice/piper1-gpl" target="_blank" rel="noopener noreferrer">Piper (GPL-3.0)</a>. Hız ayarı ve MP3 dönüşümü ZAVIX tarafından uygulanır. Yanıltıcı olabilecek videolarda sesin yapay olduğunu belirt.</p></section><section class="panel"><h2>Seslendirme ön izlemesi</h2><label for="speech">Seslendirilecek metin</label><textarea id="speech" rows="3" maxlength="500" placeholder="Metnini yaz..."></textarea><label for="voice">Cihazdaki sesler</label><select id="voice"><option value="">Varsayılan Türkçe ses</option></select><label for="rate">Okuma hızı</label><select id="rate"><option value="0.85">Yavaş</option><option value="1" selected>Normal</option><option value="1.15">Hızlı</option></select><button id="speak">Dinle</button><button id="stopvoice" class="secondary">Durdur</button><p id="speechstatus" class="muted" role="status">Tarayıcının ses motorunu kullanır. Bu cihaz ön izlemesi kaydedilemez. MP3 için AI seslendirme bölümünü kullan. Bazı cihaz sesleri çevrim içi çalışabilir.</p></section>
<section class="panel"><h2>Sonraki geliştirmeler</h2><div class="grid"><div class="future"><b>Üyelik ve günlük kota</b>5 ücretsiz video / gün</div><div class="future"><b>ZAVIX PRO</b>Ücretli ek üretim</div><div class="future"><b>Video düzenleme</b>Kesme ve birleştirme</div><div class="future"><b>Ses ve müzik</b>Gelişmiş ses miksajı</div><div class="future"><b>Altyazı ve dublaj</b>Konuşmayı metne dönüştürme</div><div class="future"><b>AI video</b>Metinden ve görselden üretim</div></div><p class="muted">Bu özellikler henüz etkin değil. Ödeme alınmıyor.</p></section><a href="/">← Video indiriciye dön</a></main>'''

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
            response.set_data(html.replace('</main>', '<p><a href="/admin/studio">✦ ZAVIX Studio · Alfa test →</a></p></main>', 1))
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
    if (request.headers.get('X-Zavix-Studio') != '1' or
        request.headers.get('Sec-Fetch-Site') == 'cross-site' or
        request.headers.get('Origin') not in (None, 'https://zavix.onrender.com')):
        return voice_error('İstek reddedildi.', 403)
    if not request.is_json or request.content_length is None or request.content_length > 4096:
        return voice_error('Geçersiz metin isteği.', 400)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return voice_error('Geçersiz metin isteği.', 400)
    text, rate = data.get('text'), data.get('rate', 1)
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 250 or not any(c.isalpha() for c in text):
        return voice_error('1–250 karakterlik okunabilir metin yaz.', 400)
    if not isinstance(rate, (int, float)) or isinstance(rate, bool) or rate not in (0.85, 1, 1.15):
        return voice_error('Geçersiz okuma hızı.', 400)
    if not _voice_model.is_file():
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
            normalized = subprocess.run([sys.executable, '-c', child], input=text.strip(), text=True, encoding='utf-8', stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=8, check=True, env=env).stdout.strip()
            if not normalized or len(normalized) > 1500:
                return voice_error('Metin seslendirme için uygun değil.', 400)
            subprocess.run([sys.executable, '-m', 'piper', '--model', str(_voice_model), '--output_file', str(wav), '--length_scale', str(1/rate)], input=normalized+'\n', text=True, encoding='utf-8', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=75, check=True, env=env)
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
