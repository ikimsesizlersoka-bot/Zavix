"""Optional authorized TikTok media provider. Disabled until explicitly configured.

The provider contract is independent of any third-party APK. No embedded keys,
cookies or proprietary code are used. The configured endpoint must be an
authorized service returning the documented normalized response.
"""
import json
import os
import re
from urllib.parse import urlsplit, urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

HOST = 'tiktok-scraper7.p.rapidapi.com'
MAX_RESPONSE = 256 * 1024

class ProviderError(Exception):
    pass

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def enabled():
    return (os.environ.get('DKVIDEO_PROVIDER_ENABLED') == '1'
            and bool(os.environ.get('DKVIDEO_RAPIDAPI_KEY'))
            and bool(os.environ.get('DKVIDEO_PROVIDER_PATH')))

def canonical_input(value):
    if not isinstance(value, str) or len(value)>4000:
        raise ProviderError('invalid')
    try:
        p=urlsplit(value)
        if p.scheme!='https' or p.username or p.password or p.port not in (None,443):
            raise ProviderError('invalid')
        if p.hostname in ('www.tiktok.com','m.tiktok.com','tiktok.com') and re.fullmatch(r'/@[A-Za-z0-9_.-]+/(?:video|photo)/[0-9]+/?',p.path):
            return 'https://www.tiktok.com'+p.path.rstrip('/')
        if p.hostname in ('vt.tiktok.com','vm.tiktok.com') and re.fullmatch(r'/[A-Za-z0-9]+/?',p.path):
            return 'https://'+p.hostname+p.path
    except ValueError:
        pass
    raise ProviderError('invalid')

def request_metadata(value):
    """Transport only; response mapping requires the verified provider contract."""
    if not enabled():
        raise ProviderError('disabled')
    url=canonical_input(value)
    path=os.environ['DKVIDEO_PROVIDER_PATH']
    if not re.fullmatch(r'/[A-Za-z0-9_/-]{0,100}',path) or '//' in path or '..' in path:
        raise ProviderError('configuration')
    req=Request('https://'+HOST+path+'?'+urlencode({'url':url}),
                headers={'X-RapidAPI-Key':os.environ['DKVIDEO_RAPIDAPI_KEY'],
                         'X-RapidAPI-Host':HOST,'Accept':'application/json'})
    try:
        with build_opener(NoRedirect()).open(req,timeout=8) as res:
            raw=res.read(MAX_RESPONSE+1)
        if len(raw)>MAX_RESPONSE:
            raise ProviderError('size')
        payload=json.loads(raw)
        if not isinstance(payload,dict):
            raise ProviderError('schema')
        return payload
    except HTTPError as exc:
        raise ProviderError('quota' if exc.code==429 else 'upstream_http') from None
    except (URLError,OSError,ValueError):
        raise ProviderError('unavailable') from None


# Map the documented example response, not an inferred photo schema.
def media_url(value):
    if not isinstance(value,str) or len(value)>8192:
        return None
    try:
        p=urlsplit(value)
        h=p.hostname or ''
        suffixes=('tiktokcdn.com','tiktokcdn-us.com','tiktokcdn-eu.com','tiktokcdn-eu.net','tokcdn.com')
        if p.scheme=='https' and not p.username and not p.password and p.port in (None,443) and any(h==s or h.endswith('.'+s) for s in suffixes):
            return value
    except ValueError:
        pass
    return None

def normalize_video(payload, expected_id):
    if not isinstance(payload,dict) or type(payload.get('code')) is not int or payload['code']!=0:
        raise ProviderError('upstream_denied')
    d=payload.get('data')
    if not isinstance(d,dict):
        raise ProviderError('schema')
    if not isinstance(expected_id,str) or not re.fullmatch(r'[0-9]+',expected_id) or str(d.get('id'))!=expected_id:
        raise ProviderError('id_mismatch')
    if any(d.get(k) for k in ('private','privateItem','secret','is_live')):
        raise ProviderError('restricted')
    duration=d.get('duration')
    if type(duration) not in (int,float) or not 0<duration<=300:
        raise ProviderError('duration')
    # Preserve attribution; use the documented watermarked source only.
    source=media_url(d.get('wmplay'))
    size=d.get('wm_size')
    if not source or type(size) is not int or not 0<size<=60*1024*1024:
        raise ProviderError('unavailable')
    title=d.get('title')
    return {'kind':'video','platform':'TikTok','id':expected_id,
            'title':title[:240] if isinstance(title,str) else '',
            'thumbnail':media_url(d.get('cover')),
            'duration':duration,'resolutions':[],
            'source':source,'size':size}
