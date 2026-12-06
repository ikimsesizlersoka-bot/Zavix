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
        raise ProviderError({401:'api_auth',403:'api_subscription',404:'api_endpoint',429:'quota'}.get(exc.code,'upstream_http')) from None
    except (URLError,OSError):
        raise ProviderError('api_connection') from None
    except ValueError:
        raise ProviderError('api_json') from None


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
    if not source:
        raise ProviderError('media_source_missing')
    if type(size) is not int or size<=0:
        raise ProviderError('media_size_missing')
    if size>60*1024*1024:
        raise ProviderError('size')
    title=d.get('title')
    return {'kind':'video','platform':'TikTok','id':expected_id,
            'title':title[:240] if isinstance(title,str) else '',
            'thumbnail':media_url(d.get('cover')),
            'duration':duration,'resolutions':[],
            'source':source,'size':size}

# Runtime: cache validated metadata; never send provider credentials to media hosts.
import time
import threading
from collections import OrderedDict
from urllib.parse import urljoin
from pathlib import Path
import subprocess

_cache=OrderedDict()
_guard=threading.Lock()
LIMIT=60*1024*1024

def resolve_video(value):
    url=canonical_input(value)
    for _ in range(5):
        p=urlsplit(url)
        match=re.fullmatch(r'/@[A-Za-z0-9_.-]+/video/([0-9]+)',p.path)
        if match:
            return url,match.group(1)
        if p.hostname not in ('vt.tiktok.com','vm.tiktok.com'):
            raise ProviderError('invalid')
        try:
            with build_opener(NoRedirect()).open(Request(url,method='GET',headers={'Accept':'text/html'}),timeout=5):
                raise ProviderError('short_no_redirect')
        except HTTPError as e:
            if e.code not in (301,302,303,307,308):
                raise ProviderError('restricted' if e.code in (401,403,429) else 'short_http') from None
            try:
                url=canonical_input(urljoin(url,e.headers.get('Location','')))
            except ProviderError:
                raise ProviderError('short_destination') from None
        except (URLError,OSError):
            raise ProviderError('short_connection') from None
    raise ProviderError('short_redirect_limit')

def video_metadata(value):
    if not enabled(): raise ProviderError('disabled')
    url,expected=resolve_video(value)
    with _guard:
        entry=_cache.get(url)
        if entry and entry[0]>time.monotonic(): return entry[1]
        info=normalize_video(request_metadata(url),expected)
        _cache[url]=(time.monotonic()+120,info)
        _cache.move_to_end(url)
        while len(_cache)>32: _cache.popitem(last=False)
        return info

def download_media(info, folder, fmt, quality):
    if fmt not in ('mp4','mp3') or quality not in ('best','1080','720','480'):
        raise ProviderError('options')
    source=media_url(info.get('source'))
    if not source: raise ProviderError('unavailable')
    raw=Path(folder)/'source.mp4'
    deadline=time.monotonic()+35
    total=0
    try:
        with build_opener(NoRedirect()).open(Request(source,headers={'Accept':'video/mp4'}),timeout=8) as response,raw.open('wb') as f:
            while True:
                if time.monotonic()>deadline: raise ProviderError('timeout')
                chunk=response.read(65536)
                if not chunk: break
                total+=len(chunk)
                if total>LIMIT: raise ProviderError('size')
                f.write(chunk)
    except (HTTPError,URLError,OSError):
        raise ProviderError('unavailable') from None
    with raw.open('rb') as f:
        if f.read(12)[4:8]!=b'ftyp': raise ProviderError('format')
    try:
        probe=subprocess.run(['ffprobe','-v','error','-protocol_whitelist','file','-show_format','-show_streams','-of','json',str(raw)],capture_output=True,timeout=10,check=True)
        details=json.loads(probe.stdout)
        duration=float(details['format']['duration'])
        if not 0<duration<=300: raise ProviderError('duration')
        streams=details['streams']
        if not any(s.get('codec_type')=='video' for s in streams): raise ProviderError('format')
        out=Path(folder)/('video.'+fmt)
        if fmt=='mp3':
            if not any(s.get('codec_type')=='audio' for s in streams): raise ProviderError('format')
            subprocess.run(['ffmpeg','-nostdin','-v','error','-protocol_whitelist','file','-i',str(raw),'-vn','-map','0:a:0','-codec:a','libmp3lame','-q:a','2','-fs',str(LIMIT),str(out)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=35,check=True)
        else:
            if quality!='best':
                video=next(s for s in streams if s.get('codec_type')=='video')
                if min(int(video.get('width',0)),int(video.get('height',0)))!=int(quality):
                    raise ProviderError('format')
            out=raw
        if not 0<out.stat().st_size<LIMIT: raise ProviderError('size')
        return out
    except subprocess.TimeoutExpired:
        raise ProviderError('timeout') from None
    except (subprocess.CalledProcessError,ValueError,KeyError,TypeError,OSError):
        raise ProviderError('format') from None
