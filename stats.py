# ZAVIX statistics layer. Keeps the existing PWA and download server intact.
from pwa import app
from flask import request, Response
from urllib.request import Request, urlopen
import json
import os
import threading
import hmac

REDIS_URL = os.environ.get('UPSTASH_REDIS_REST_URL', '').rstrip('/')
REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_REST_TOKEN', '')
KEYS = {'visits': 'zavix:stats:visits', 'downloads': 'zavix:stats:downloads'}
LOCAL = {'visits': 0, 'downloads': 0}
LOCK = threading.Lock()


def persistent():
    return bool(REDIS_URL and REDIS_TOKEN)


def redis(*args):
    if not REDIS_URL.startswith('https://'):
        raise ValueError('Redis HTTPS URL required')
    req = Request(REDIS_URL, data=json.dumps(list(args)).encode('utf-8'),
                  headers={'Authorization': 'Bearer ' + REDIS_TOKEN,
                           'Content-Type': 'application/json'}, method='POST')
    with urlopen(req, timeout=3) as response:
        data = json.load(response)
    if 'error' in data:
        raise RuntimeError('Redis command failed')
    return data['result']


def increment(name):
    try:
        if persistent():
            redis('INCR', KEYS[name])
        else:
            with LOCK:
                LOCAL[name] += 1
    except Exception:
        app.logger.warning('ZAVIX statistics update failed')


def protected_response(body, status=200, challenge=False):
    response = Response(body, status=status, mimetype='text/html')
    response.headers['Cache-Control'] = 'no-store, private'
    response.headers['X-Robots-Tag'] = 'noindex, nofollow'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Content-Security-Policy'] = "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
    if challenge:
        response.headers['WWW-Authenticate'] = 'Basic realm="ZAVIX Admin", charset="UTF-8"'
    return response


@app.get('/admin')
def admin():
    password = os.environ.get('ZAVIX_ADMIN_PASSWORD', '')
    if len(password) < 16:
        return protected_response('Not found', 404)
    auth = request.authorization
    if not auth or auth.type != 'basic' or not hmac.compare_digest((auth.username or '').encode(), b'admin') or not hmac.compare_digest((auth.password or '').encode(), password.encode()):
        return protected_response('Yetkili giriş gerekli.', 401, True)
    try:
        if persistent():
            values = redis('MGET', KEYS['visits'], KEYS['downloads'])
            result = {'visits': int(values[0] or 0), 'downloads': int(values[1] or 0)}
        else:
            with LOCK:
                result = dict(LOCAL)
    except Exception:
        return protected_response('Sayaçlar şu anda kullanılamıyor.', 503)
    note = 'Kalıcı sayaçlar' if persistent() else 'Deneme modu: Sunucu yeniden başlarsa sayaçlar sıfırlanabilir.'
    return protected_response(f'''<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZAVIX Admin</title><style>
    *{{box-sizing:border-box}}body{{background:#100d20;color:#f2edff;font:16px system-ui;margin:0;padding:24px}}main{{max-width:640px;margin:auto}}small{{color:#b9addc}}h1{{color:#c4adff}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}.item{{border:1px solid #554479;border-radius:16px;padding:18px;background:#201832;overflow-wrap:anywhere}}strong{{display:block;font-size:32px;color:#c4adff;margin:8px 0}}a{{color:#d0baff}}p{{line-height:1.5}}@media(max-width:380px){{.grid{{grid-template-columns:1fr}}}}
    </style><main><small>ÖZEL YÖNETİM PANELİ</small><h1>ZAVIX</h1><div class="grid"><div class="item">Sayfa ziyaretleri<strong>{result['visits']:,}</strong></div><div class="item">Hazırlanan indirmeler<strong>{result['downloads']:,}</strong></div></div><p>{note}</p><p>Ziyaretler tekil kullanıcı değildir. İndirmeler sunucuda başarıyla hazırlanan dosyaları sayar; cihazda kaydedildiğini doğrulamaz.</p><a href="/admin">Verileri yenile</a></main></html>''')


@app.after_request
def count_private_statistics(response):
    if request.method == 'POST' and request.path == '/download':
        disposition = response.headers.get('Content-Disposition', '').lower()
        if response.status_code == 200 and disposition.startswith('attachment'):
            increment('downloads')
    elif request.method == 'GET' and request.path == '/' and response.status_code == 200 and response.mimetype == 'text/html':
        if 'prefetch' not in (request.headers.get('Purpose','') + ' ' + request.headers.get('Sec-Purpose','')).lower():
            increment('visits')
    return response
