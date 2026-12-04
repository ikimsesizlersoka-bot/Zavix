"""Private, aggregate ZAVIX analytics; preserves the existing lifetime counters."""
from progress import app
import stats
from preview import valid_link
from flask import request
from datetime import datetime, timedelta, timezone
from html import escape
import hmac
import os

TZ = timezone(timedelta(hours=3))
PLATFORMS = ('TikTok', 'Instagram', 'X', 'YouTube')
FIELDS = ('visits',) + tuple(f'{p}:{outcome}' for p in PLATFORMS for outcome in ('ok', 'failed'))
PREFIX = 'zavix:analytics:v1:'


def today():
    return datetime.now(TZ).date()


def key(day, field):
    return f'{PREFIX}{day.isoformat()}:{field}'


def platform(url):
    link = valid_link(url)
    if not link:
        return None
    _, host = link
    if host.endswith('tiktok.com'):
        return 'TikTok'
    if host.endswith('instagram.com'):
        return 'Instagram'
    if host.endswith('youtube.com') or host == 'youtu.be':
        return 'YouTube'
    return 'X' if host in ('x.com', 'twitter.com') else None


@app.after_request
def count_detailed_statistics(response):
    # Keep existing stats.py hook responsible for lifetime counts.
    # Only save aggregate numbers, never URLs, IPs, or video titles.
    try:
        if not stats.persistent():
            return response
        field = None
        if request.method == 'GET' and request.path == '/' and response.status_code == 200 and response.mimetype == 'text/html':
            if 'prefetch' not in (request.headers.get('Purpose', '') + ' ' + request.headers.get('Sec-Purpose', '')).lower():
                field = 'visits'
        elif request.method == 'POST' and request.path == '/download' and request.headers.get('Sec-Fetch-Site') != 'cross-site':
            data = request.get_json(silent=True)
            if isinstance(data, dict) and data.get('format') in ('mp4', 'mp3') and data.get('quality') in ('best', '1080', '720', '480'):
                p = platform(data.get('url'))
                if p:
                    if response.status_code == 200 and response.headers.get('Content-Disposition', '').lower().startswith('attachment'):
                        field = p + ':ok'
                    elif response.status_code >= 400:
                        field = p + ':failed'
        if field:
            stats.redis('INCR', key(today(), field))
    except Exception:
        app.logger.warning('ZAVIX detailed statistics update failed')
    return response


def read_data():
    dates = [today() - timedelta(days=i) for i in range(29, -1, -1)]
    keys = [stats.KEYS['visits'], stats.KEYS['downloads'], PREFIX+'started'] + [key(d, f) for d in dates for f in FIELDS]
    # SET NX preserves the first date, including across deployments.
    stats.redis('SET', PREFIX+'started', today().isoformat(), 'NX')
    raw = stats.redis('MGET', *keys)
    if not isinstance(raw, list) or len(raw) != len(keys):
        raise ValueError('Unexpected Redis response')
    totals = [int(raw[0] or 0), int(raw[1] or 0)]
    started = str(raw[2] or today().isoformat())
    rows = [{f: int(raw[3+i*len(FIELDS)+j] or 0) for j, f in enumerate(FIELDS)} for i in range(len(dates))]
    return dates, rows, totals, started


def aggregate(rows):
    return (sum(r['visits'] for r in rows),
            sum(r[p+':ok'] for r in rows for p in PLATFORMS),
            sum(r[p+':failed'] for r in rows for p in PLATFORMS))


def private_admin():
    password = os.environ.get('ZAVIX_ADMIN_PASSWORD', '')
    if len(password) < 16:
        return stats.protected_response('Not found', 404)
    auth = request.authorization
    if not auth or auth.type != 'basic' or not hmac.compare_digest((auth.username or '').encode(), b'admin') or not hmac.compare_digest((auth.password or '').encode(), password.encode()):
        return stats.protected_response('Yetkili giriş gerekli.', 401, True)
    if not stats.persistent():
        return stats.admin()
    try:
        dates, rows, totals, started = read_data()
    except Exception:
        return stats.protected_response('İstatistikler şu anda kullanılamıyor.', 503)
    periods = ''
    for label, n in [('Bugün', 1), ('Son 7 gün', 7), ('Son 30 gün', 30)]:
        v, s, f = aggregate(rows[-n:])
        periods += f'<tr><th scope="row">{label}</th><td>{v:,}</td><td>{s:,}</td><td>{f:,}</td></tr>'
    platforms = ''
    for p in PLATFORMS:
        s = sum(r[p+':ok'] for r in rows)
        f = sum(r[p+':failed'] for r in rows)
        platforms += f'<tr><th scope="row">{p}</th><td>{s:,}</td><td>{f:,}</td></tr>'
    daily = [aggregate([r]) for r in rows[-7:]]
    maximum = max(1, *(max(v, s) for v, s, _ in daily))
    chart = ''
    for d, (v, s, _) in zip(dates[-7:], daily):
        chart += f'<div class="day"><small>{d:%d.%m}</small><div><div class="track"><i style="width:{100*v/maximum:.2f}%"></i></div><div class="track"><i class="down" style="width:{100*s/maximum:.2f}%"></i></div></div><span>{v} / {s}</span></div>'
    return stats.protected_response(f'''<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZAVIX Admin</title><style>
    *{{box-sizing:border-box}}body{{background:#100d20;color:#f2edff;font:15px system-ui;margin:0;padding:18px}}main{{max-width:780px;margin:auto}}small,p{{color:#c8bce4}}h1{{font-size:34px;color:#c4adff;margin:6px 0}}h2{{font-size:17px;margin:0 0 14px}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}.card,section{{border:1px solid #554479;border-radius:16px;background:#201832;padding:15px;margin-bottom:14px}}strong{{display:block;font-size:32px;color:#c4adff;margin:6px 0}}a{{color:#e0c9ff}}p{{line-height:1.5}}table{{width:100%;border-collapse:collapse;font-size:13px}}td,th{{padding:9px 3px;text-align:right;border-bottom:1px solid #403451;overflow-wrap:anywhere}}th:first-child{{text-align:left}}thead th{{color:#c8bce4;font-weight:500}}.day{{display:grid;grid-template-columns:40px 1fr 65px;gap:9px;align-items:center;margin:10px 0}}.day span{{text-align:right;font-variant-numeric:tabular-nums}}.track{{height:7px;background:#392f4d;border-radius:8px;margin:4px 0;overflow:hidden}}.track i{{display:block;height:100%;background:#ad83ff;border-radius:8px}}.track i.down{{background:#75d5ad}}.purple{{color:#c4adff}}.green{{color:#75d5ad}}.top{{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:12px 0}}.refresh{{border:1px solid #7761a3;border-radius:10px;padding:8px 12px;text-decoration:none}}@media(max-width:350px){{body{{padding:10px}}.card,section{{padding:10px}}table{{font-size:12px}}}}
    </style></head><body><main><small>ÖZEL YÖNETİM PANELİ · KALICI VERİ</small><div class="top"><h1>ZAVIX</h1><a class="refresh" href="/admin">Yenile</a></div><div class="grid"><div class="card">Toplam ziyaret<strong>{totals[0]:,}</strong></div><div class="card">Toplam hazırlanan dosya<strong>{totals[1]:,}</strong></div></div><section><h2>Kullanım özeti</h2><table><thead><tr><th>Dönem</th><th>Ziyaret</th><th>Başarılı</th><th>Başarısız</th></tr></thead><tbody>{periods}</tbody></table></section><section><h2>Son 7 gün</h2><small><span class="purple">● Ziyaret</span> · <span class="green">● Başarılı</span></small>{chart}</section><section><h2>Platformlar · Son 30 gün</h2><table><thead><tr><th>Platform</th><th>Başarılı</th><th>Başarısız</th></tr></thead><tbody>{platforms}</tbody></table></section><p>Yeni ayrıntılı kayıtlar geriye dönük oluşturulmaz. İlk panel sorgusu: {escape(started)}. Saat dilimi: Türkiye (UTC+3). Ziyaretler tekil kişi değildir. Başarılı sayısı sunucuda hazırlanan dosyaları gösterir, cihaza kaydı doğrulamaz. Başarısız sayısı tanınan platformlardaki HTTP hata yanıtlarını (yoğunluk ve erişim hataları dahil) gösterir. Önizleme sayılmaz.</p></main></body></html>''')


# Replace the existing private admin handler; never register a public stats endpoint.
app.view_functions['admin'] = private_admin
