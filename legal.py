"""ZAVIX public information pages; does not replace the HTML or existing routes."""
from seo import app
from flask import Response, request
from html import escape
import os
import re

PAGES = {
 'privacy': {
  'tr': ('Gizlilik politikası', '''<h2>Hangi bilgiler işlenir?</h2><p>Video bağlantısı, format ve kalite seçiminiz, talep ettiğiniz önizleme veya indirme işlemini gerçekleştirmek için sunucuda işlenir. Video ve ses dosyaları işlem sırasında geçici olarak hazırlanır. Hizmet bir video arşivi değildir.</p><h2>Teknik kayıtlar ve istatistikler</h2><p>Sunucu hata kayıtlarında video bağlantıları ve teknik işlem bilgileri bulunabilir. Barındırma altyapısı IP adresi ve istek bilgileri gibi teknik kayıtlar işleyebilir. Ziyaret, hazırlanan dosya ve hata sayıları ile platform bazlı toplu istatistikler Upstash Redis üzerinde saklanır. Ziyaret sayısı tekil kişi sayısı değildir. İstatistik paneli yetkili yöneticiye açıktır.</p><h2>Tarayıcı ve dış hizmetler</h2><p>Dil tercihi cihazınızın yerel depolamasında tutulur. Uygulama kurulumu için service worker kullanılır. Hizmet Render üzerinde barındırılır; istatistik altyapısı Upstash üzerinden sağlanır. Bu hizmetlerin ve kaynak video platformlarının kendi veri işleme kuralları vardır. Önizleme görselleri dış kaynaklardan yüklenebilir. Altyapının Frankfurt bölgesinde yapılandırılması nedeniyle işlemler Türkiye dışında gerçekleşebilir.</p><h2>Saklama ve haklar</h2><p>Geçici dosyalar normal işlem tamamlandığında temizlenir. Teknik kayıtların ve toplu istatistiklerin saklanma süreleri altyapı ve işletim ayarlarına bağlıdır. Uygulanabilir mevzuat kapsamındaki kişisel veri talepleriniz için iletişim sayfasını kullanabilirsiniz.</p><p>Bu metin hizmetin teknik işleyişine ilişkin genel bilgilendirmedir; veri sorumlusuna özgü KVKK aydınlatma metninin yerine geçmez.</p>'''),
  'en': ('Privacy policy', '''<h2>Information processed</h2><p>Your video link, format and quality selections are processed on the server to provide the requested preview or download. Video and audio files are prepared temporarily. This service is not a media archive.</p><h2>Technical logs and statistics</h2><p>Server error logs may contain video links and technical processing information. Hosting infrastructure may process IP addresses and request details. Aggregate visits, prepared files, errors and platform statistics are stored in Upstash Redis. Visits are not unique people. The statistics dashboard is restricted to the authorized administrator.</p><h2>Browser and external services</h2><p>Your language preference is stored locally on your device. A service worker supports app installation. Render hosts the service; Upstash provides statistics storage. These services and source platforms have their own data practices. Preview images may load from external sources. Processing may occur outside Türkiye because the infrastructure is configured in Frankfurt.</p><h2>Retention and rights</h2><p>Temporary files are cleaned up after normal processing. Technical log and aggregate statistics retention depends on infrastructure and operational settings. Use the contact page for applicable data rights requests.</p><p>This is general technical privacy information, not a substitute for a controller-specific statutory privacy notice.</p>''')},
 'terms': {
  'tr': ('Kullanım koşulları', '''<h2>İzinli içerik</h2><p>ZAVIX yalnızca kendi içeriklerinizi veya kaydetme hakkınız bulunan içerikleri önizlemek ve indirmek içindir. Telif haklarına, kişilik haklarına ve kaynak platformun geçerli kurallarına uyun. Özel, korumalı veya izinsiz içerikleri elde etmek için kullanmayın.</p><h2>Hizmet sınırları</h2><p>Video erişimi, çözünürlük, dosya boyutu ve sunucu kapasitesi sınırlı olabilir. YouTube erişimi kısıtlıdır. Her bağlantının çalışacağı garanti edilmez. Hizmet ücretsiz deneme sürümündedir.</p><h2>Kötüye kullanım</h2><p>Otomatik toplu istekler, hizmeti aşırı yükleme, güvenlik kontrollerini aşma veya hukuka aykırı kullanım yasaktır. Kötüye kullanım durumunda erişim sınırlandırılabilir.</p><h2>Haklar ve bildirimler</h2><p>ZAVIX kaynak platformlarla bağlantılı resmi bir hizmet değildir. İçerik üzerindeki haklar ilgili hak sahiplerine aittir. Hata veya hak ihlali bildirimi için iletişim sayfasına başvurun. Bu koşullar emredici mevzuattan doğan hakları ortadan kaldırmaz.</p>'''),
  'en': ('Terms of use', '''<h2>Authorized content</h2><p>ZAVIX is for previewing and saving your own media or content you have permission to save. Respect copyright, personal rights and applicable platform rules. Do not use it to obtain private, protected or unauthorized content.</p><h2>Service limits</h2><p>Availability, resolution, file size and server capacity may be limited. YouTube access is restricted. Not every link will work. This is a free trial service.</p><h2>Misuse</h2><p>Automated bulk requests, overloading the service, bypassing security controls and unlawful use are prohibited. Access may be restricted in case of misuse.</p><h2>Rights and reports</h2><p>ZAVIX is not an official service of the source platforms. Content rights remain with their holders. Use the contact page for errors or rights-related reports. These terms do not exclude mandatory statutory rights.</p>''')},
}

def contact(lang):
    email = os.environ.get('ZAVIX_CONTACT_EMAIL', '').strip()
    valid = re.fullmatch(r'[A-Za-z0-9._+%-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', email)
    if lang == 'en':
        title = 'Contact'
        body = '<p>For technical support, rights-related reports or privacy requests, contact the site operator using the address below.</p>' if valid else '<p>A support address has not yet been configured. This page will display it once the operator adds one.</p>'
    else:
        title = 'İletişim'
        body = '<p>Teknik destek, hak ihlali bildirimi ve kişisel veri talepleri için aşağıdaki adres üzerinden site işletmecisine ulaşabilirsiniz.</p>' if valid else '<p>Destek e-posta adresi henüz tanımlanmadı. Site işletmecisi adresi eklediğinde burada görünecektir.</p>'
    if valid:
        addr = escape(email, quote=True)
        body += f'<p><a href="mailto:{addr}">{addr}</a></p>'
    return title, body

CSS = '''*{box-sizing:border-box}body{margin:0;background:#100d20;color:#f2edff;font:16px/1.7 system-ui,sans-serif}main{max-width:760px;margin:auto;padding:24px 16px 48px}nav{display:flex;justify-content:space-between;gap:12px;align-items:center}a{color:#d7bdff;overflow-wrap:anywhere}nav a{text-decoration:none;font-weight:700}article{background:#201832;border:1px solid #5b4785;border-radius:20px;padding:clamp(16px,4vw,32px);margin:20px 0}h1{font-size:clamp(28px,6vw,38px);line-height:1.2;color:#d2baff;margin:0 0 24px}h2{font-size:19px;line-height:1.4;margin:25px 0 8px}p{color:#ded5ed;margin:8px 0 16px}footer{display:flex;gap:14px;flex-wrap:wrap;font-size:14px}small{color:#c2b4d5}'''

def page(kind):
    lang = 'en' if request.args.get('lang') == 'en' else 'tr'
    title, body = contact(lang) if kind == 'contact' else PAGES[kind][lang]
    title=title.replace('ZAVIX','DKVideo'); body=body.replace('ZAVIX','DKVideo')
    if kind in ('privacy','terms'): body += ACCOUNT_NOTES[kind][lang]
    back = 'Home' if lang == 'en' else 'Ana sayfa'
    labels = ('Privacy', 'Terms', 'Contact') if lang == 'en' else ('Gizlilik', 'Koşullar', 'İletişim')
    links = ' '.join(f'<a href="/{p}?lang={lang}">{label}</a>' for p,label in zip(('privacy','terms','contact'),labels))
    html = f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#0b1426"><title>{title} | DKVideo</title><style>{CSS}</style></head><body><main><nav><a href="/">← DKVideo · {back}</a><div><a href="/{kind}?lang=tr" lang="tr">TR</a> · <a href="/{kind}?lang=en" lang="en">EN</a></div></nav><article><h1>{title}</h1>{body}</article><footer>{links}</footer></main></body></html>'''
    return Response(html, mimetype='text/html', headers={'X-Content-Type-Options':'nosniff', 'Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'", 'Cache-Control':'no-cache'})

@app.get('/privacy')
def zavix_privacy(): return page('privacy')
@app.get('/terms')
def zavix_terms(): return page('terms')
@app.get('/contact')
def zavix_contact(): return page('contact')

STYLE = '<style>.zavix-public-links{display:flex;flex-wrap:wrap;justify-content:center;gap:8px 15px;margin:12px auto 20px;font-size:13px}.zavix-public-links a{color:#93c5fd;text-decoration:underline;text-underline-offset:3px}.zavix-public-links .en{display:none}html[lang="en"] .zavix-public-links .en{display:inline}html[lang="en"] .zavix-public-links .tr{display:none}</style>'
LINKS = '<nav class="zavix-public-links" aria-label="ZAVIX"><a class="tr" href="/privacy">Gizlilik politikası</a><a class="tr" href="/terms">Kullanım koşulları</a><a class="tr" href="/contact">İletişim</a><a class="en" href="/privacy?lang=en">Privacy policy</a><a class="en" href="/terms?lang=en">Terms of use</a><a class="en" href="/contact?lang=en">Contact</a></nav>'
_original_home = app.view_functions['home']

def legal_home():
    response = _original_home()
    if response.status_code == 200 and response.mimetype == 'text/html':
        html = response.get_data(as_text=True)
        if 'zavix-public-links' not in html and '</head>' in html and '</footer>' in html:
            response.set_data(html.replace('</head>', STYLE+'</head>', 1).replace('</footer>', '</footer>'+LINKS, 1))
    return response

app.view_functions['home'] = legal_home

ACCOUNT_NOTES = {
 'privacy': {'tr':'<h2>Üyelik bilgileri</h2><p>Üyelikte ad, kullanıcı adı, e-posta, doğrulama durumu, şifre özeti, oturum bilgisi, kullanım hakkı sayaçları ve koşul onay tarihi ile sürümü işlenir. Google ile girişte Google kimliği, ad, e-posta ve profil fotoğrafı bilgileri alınır. Doğrulama kodu gönderimi için Brevo kullanılır. Hesap verileri Upstash Redis üzerinde tutulur. Üretim araçları, seçilen işleme göre dış hizmetlerle veri paylaşabilir; araç ekranındaki bilgilendirmeyi inceleyin. Hesap veya kişisel veri talepleri için iletişim sayfasını kullanın.</p>', 'en':'<h2>Account information</h2><p>Registration processes name, username, email, verification status, password hash, session information, usage counters and terms acceptance date and version. Google sign-in retrieves Google identity, name, email and profile picture information. Brevo sends verification codes. Account records are stored in Upstash Redis. Production tools may share information with external services depending on the operation; review the information in the relevant tool. Use Contact for account or personal data requests.</p>'},
 'terms': {'tr':'<h2>Üyelik ve üretim araçları</h2><p>Hesap oluştururken kullanım koşulları onaylanır. Yalnızca kullanma hakkınız olan medya ve sesleri işleyin. Başkasının sesini taklit etmek için gerekli izinleri alın. Kullanım hakları ve erişim sınırları deneme aşamasında değişebilir. Satın alma sistemi aktif değilse ücret alınmaz. Hesap güvenliğinden ve giriş bilgilerinin gizliliğinden sorumlusunuz.</p>', 'en':'<h2>Accounts and production tools</h2><p>Terms are accepted when registering. Process only media and audio you have permission to use. Obtain necessary permission before imitating another person’s voice. Usage allowances and access limits may change during the trial. No charge is made while purchasing is disabled. Keep your account credentials secure.</p>'}
}
CSS += "body{background:#0b1426;color:#f1f5f9}article{background:#172b46;border-color:#475569}a,h1{color:#93c5fd}p,small{color:#cbd5e1} @media(prefers-color-scheme:light){html{color-scheme:light}body{background:#f8fafc;color:#0f172a}article{background:white;border-color:#cbd5e1}a,h1{color:#1d4ed8}p,small{color:#475569}}"
