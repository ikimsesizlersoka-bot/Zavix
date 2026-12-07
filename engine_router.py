"""Independent engine dispatcher. No third-party APK code.
Only retry known technical failures; stop on access or unknown failures."""
from dataclasses import dataclass
from urllib.parse import urlsplit
TECHNICAL=frozenset(('api_connection','api_endpoint','api_json','schema','media_source_missing','media_size_missing','timeout','format'))
STOP=frozenset(('restricted','age_restricted','private','upstream_denied','login_required','quota','api_auth','api_subscription','permission_missing'))
PLATFORMS={
 'tiktok.com':'TikTok','instagram.com':'Instagram','facebook.com':'Facebook',
 'fb.watch':'Facebook','x.com':'X','twitter.com':'X','pinterest.com':'Pinterest',
 'pin.it':'Pinterest','threads.net':'Threads','threads.com':'Threads','youtube.com':'YouTube','youtu.be':'YouTube'
}
class EngineError(Exception): pass
def platform(url):
    try:
        p=urlsplit(url)
        if p.scheme!='https' or p.username or p.password or p.port not in (None,443): raise ValueError()
        for domain,name in PLATFORMS.items():
            if p.hostname==domain or (p.hostname or '').endswith('.'+domain): return name
    except (ValueError,TypeError,AttributeError): pass
    raise EngineError('invalid')
def authorized(a):
    return isinstance(a,dict) and a.get('access')=='public' and a.get('age_restricted') is False and a.get('download_allowed') is True and a.get('is_live') is False
@dataclass(frozen=True)
class Engine:
    name:str
    platforms:frozenset
    run:object
def dispatch(url, primary, alternatives, access_check):
    name=platform(url)
    if name not in primary.platforms: raise EngineError('unsupported')
    try:
        return primary.run(url)
    except EngineError as exc:
        if str(exc) not in TECHNICAL: raise
        failure = str(exc)
    proof=access_check(url)
    if not authorized(proof): raise EngineError('permission_missing')
    from quickjs_policy import choose
    alternatives = tuple(alternatives)
    selected = choose(url, failure, proof, tuple(e.name for e in alternatives))
    for engine in alternatives:
        if name not in engine.platforms or engine.name != selected: continue
        try: return engine.run(url,proof)
        except EngineError as exc:
            if str(exc) not in TECHNICAL: raise
    raise EngineError('unavailable')
