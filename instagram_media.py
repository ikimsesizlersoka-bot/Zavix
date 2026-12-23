"""Instagram-only public media adapter. No cookies, proxy or account credentials."""
import json
import re
import subprocess
import sys
from urllib.parse import urlsplit
from pathlib import Path
import tempfile

HOSTS={'instagram.com','www.instagram.com'}
class InstagramError(Exception): pass

def canonical(value):
    if not isinstance(value,str) or len(value)>4000: return None
    try:
        p=urlsplit(value)
        if p.scheme=='https' and p.hostname in HOSTS and not p.username and not p.password and p.port in (None,443) and re.fullmatch(r'/(?:p|reel)/[A-Za-z0-9_-]+/?',p.path):
            return 'https://www.instagram.com'+p.path.rstrip('/')+'/'
    except ValueError: pass
    return None

def category(log):
    s=log.lower()
    if any(x in s for x in ('login','log in','sign in','private','age-restricted','age restricted','age restriction','age verification','cookies','challenge_required','403','401')):return 'restricted'
    if any(x in s for x in ('429','rate limit','rate-limit','too many requests')):return 'blocked'
    if 'timeout' in s or 'timed out' in s:return 'timeout'
    return 'unavailable'

def cdn(value):
    try:
        p=urlsplit(value)
        return isinstance(value,str) and len(value)<=4000 and p.scheme=='https' and not p.username and not p.password and p.port in (None,443) and any(p.hostname==s or p.hostname.endswith('.'+s) for s in ('cdninstagram.com','fbcdn.net'))
    except (ValueError,TypeError,AttributeError):return False

MAX_SECONDS=300

def metadata(value, include_source=False):
    url=canonical(value)
    if not url:raise InstagramError('invalid')
    cmd=[sys.executable,'-m','yt_dlp','--ignore-config','--no-playlist','--playlist-items','1','--skip-download','--dump-single-json','--use-extractors','default,-generic','--socket-timeout','8','--retries','0','--extractor-retries','0','--',url]
    try:
        with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
            p=subprocess.run(cmd,stdout=out,stderr=err,timeout=18,check=False)
            if p.returncode:
                err.seek(max(0,err.seek(0,2)-65536))
                raise InstagramError(category(err.read().decode('utf-8','replace')))
            if out.tell()>4*1024*1024:raise InstagramError('unavailable')
            out.seek(0);data=json.load(out)
    except subprocess.TimeoutExpired:raise InstagramError('timeout') from None
    except (OSError,ValueError):raise InstagramError('unavailable') from None
    if not isinstance(data,dict):raise InstagramError('unavailable')
    if data.get('_type')=='playlist':
        data=next((x for x in data.get('entries',[]) if isinstance(x,dict)),{})
    if data.get('is_live') or (data.get('age_limit') or 0)>=18 or data.get('availability') in ('private','needs_auth','subscriber_only','premium_only'):raise InstagramError('restricted')
    formats=[f for f in data.get('formats',[]) if isinstance(f,dict) and f.get('vcodec') not in ('none',None)]
    if not formats:raise InstagramError('unavailable')
    sizes=sorted({min(f['width'],f['height']) for f in formats if type(f.get('width')) is int and type(f.get('height')) is int and 0<min(f['width'],f['height'])<=10000},reverse=True)
    thumb=data.get('thumbnail')
    result={'platform':'Instagram','kind':'video','title':str(data.get('title') or '')[:240],'thumbnail':thumb if cdn(thumb) else None,'duration':data.get('duration') if type(data.get('duration')) in (int,float) else None,'resolutions':sizes[:12]}
    if include_source:
        if result['duration'] is not None and result['duration']>MAX_SECONDS:raise InstagramError('duration')
        candidates=[f for f in formats if cdn(f.get('url')) and f.get('protocol') in ('https','http') and f.get('ext')=='mp4' and f.get('acodec') not in (None,'none') and not f.get('has_drm')]
        if not candidates:raise InstagramError('unavailable')
        sources={}
        for f in candidates:
            w,h=f.get('width'),f.get('height')
            if type(w) is int and type(h) is int and 0<min(w,h)<=10000:sources[min(w,h)]=f['url']
        result['source']=sources[max(sources)] if sources else candidates[-1]['url']
        result['sources']=sources
        result['resolutions']=sorted(sources,reverse=True)[:12]
    return result

def photos(value):
    url=canonical(value)
    if not url:raise InstagramError('invalid')
    if '/reel/' in url:raise InstagramError('unavailable')
    cmd=[sys.executable,'-m','gallery_dl','--config-ignore','--no-input','--range','1-36','--filter',"extension in ('jpg','jpeg','png','webp')",'-g',url]
    try:
        with tempfile.TemporaryDirectory(prefix='dk-ig-') as folder,tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
            p=subprocess.run(cmd,cwd=folder,stdin=subprocess.DEVNULL,stdout=out,stderr=err,timeout=18,check=False)
            if p.returncode:
                err.seek(max(0,err.seek(0,2)-65536))
                raise InstagramError(category(err.read().decode('utf-8','replace')))
            if out.tell()>1024*1024:raise InstagramError('unavailable')
            out.seek(0)
            urls=list(dict.fromkeys(u.strip() for u in out.read().decode('utf-8','replace').splitlines() if cdn(u.strip())))
    except subprocess.TimeoutExpired:raise InstagramError('timeout') from None
    except OSError:raise InstagramError('unavailable') from None
    if not 1<=len(urls)<=35:raise InstagramError('unavailable')
    return {'title':'Instagram','urls':urls}

def preview(value):
    try:return metadata(value)
    except InstagramError as e:
        if str(e)!='unavailable' or '/reel/' in (canonical(value) or ''):raise
    info=photos(value)
    return {'platform':'Instagram','kind':'photo','title':info['title'],'thumbnail':info['urls'][0],'duration':None,'resolutions':[],'photos':info['urls']}

# Standard public HTML metadata, used only when the extractor reports missing
# metadata, never when login, rate limits or other access restrictions appear.
from html.parser import HTMLParser
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):return None

class _OpenGraph(HTMLParser):
    def __init__(self):
        super().__init__();self.fields={}
    def handle_starttag(self,tag,attrs):
        if tag!='meta':return
        a=dict(attrs);key=a.get('property') or a.get('name')
        if key in ('og:title','og:description','og:image','og:type','og:url') and a.get('content'):
            self.fields.setdefault(key,a['content'])

def public_card(value):
    url=canonical(value)
    if not url:raise InstagramError('invalid')
    try:
        with build_opener(_NoRedirect()).open(Request(url,headers={'Accept':'text/html'}),timeout=6) as response:
            raw=response.read(1024*1024+1)
    except HTTPError as e:
        raise InstagramError('restricted' if e.code in (301,302,303,307,308,401,403,429) else 'unavailable') from None
    except (URLError,OSError):raise InstagramError('unavailable') from None
    if len(raw)>1024*1024:raise InstagramError('unavailable')
    parser=_OpenGraph();parser.feed(raw.decode('utf-8','replace'));d=parser.fields
    if canonical(d.get('og:url'))!=url or not cdn(d.get('og:image')):raise InstagramError('unavailable')
    if not d.get('og:title') and not d.get('og:description'):raise InstagramError('unavailable')
    return {'platform':'Instagram','title':(d.get('og:description') or d.get('og:title'))[:240],'thumbnail':d['og:image'],'duration':None,'resolutions':[],'metadata_only':True}

def preview(value):
    try:return metadata(value)
    except InstagramError as e:
        if str(e)!='unavailable':raise
    if '/reel/' not in (canonical(value) or ''):
        try:
            info=photos(value)
            return {'platform':'Instagram','kind':'photo','title':info['title'],'thumbnail':info['urls'][0],'duration':None,'resolutions':[],'photos':info['urls']}
        except InstagramError as e:
            if str(e)!='unavailable':raise
    return public_card(value)

# APIWren documented public-post API, isolated from TikTok credentials.
import os,time,threading,io,zipfile,math
from urllib.parse import urlencode
from collections import OrderedDict
API_HOST='instagram-reels-downloader-videos-carousels-music-reels.p.rapidapi.com'
LIMIT=60*1024*1024
_cache=OrderedDict()
_guard=threading.Lock()
def provider_enabled():return bool(os.environ.get('DKVIDEO_INSTAGRAM_API_KEY'))
def provider_metadata(value):
    url=canonical(value)
    if not url:raise InstagramError('invalid')
    with _guard:
        entry=_cache.get(url)
        if entry and entry[0]>time.monotonic():return entry[1]
        req=Request('https://'+API_HOST+'/reel?'+urlencode({'url':url}),headers={'X-RapidAPI-Key':os.environ['DKVIDEO_INSTAGRAM_API_KEY'],'X-RapidAPI-Host':API_HOST,'Accept':'application/json'})
        try:
            with build_opener(_NoRedirect()).open(req,timeout=20) as res:raw=res.read(262145)
            if len(raw)>262144:raise InstagramError('unavailable')
            payload=json.loads(raw)
        except HTTPError as e:raise InstagramError({401:'api_auth',403:'api_subscription',429:'quota'}.get(e.code,'unavailable')) from None
        except (OSError,ValueError):raise InstagramError('unavailable') from None
        if not isinstance(payload,dict):raise InstagramError('unavailable')
        if payload.get('success') is False or 'error' in payload:
            err=payload.get('error');code=err.get('code') if isinstance(err,dict) else None
            raise InstagramError('restricted' if code in ('restricted','not_found') else 'unavailable')
        d=payload.get('data')
        if not isinstance(d,dict) or d.get('shortcode')!=url.rstrip('/').split('/')[-1] or d.get('type') not in ('video','photo','carousel'):raise InstagramError('unavailable')
        if any(d.get(k) for k in ('private','is_private','restricted')):raise InstagramError('restricted')
        title=d.get('caption');title=title[:240] if isinstance(title,str) else 'Instagram'
        thumb=d.get('thumbnail_url');duration=d.get('duration')
        duration=duration if type(duration) in (int,float) and math.isfinite(duration) and 0<duration<=300 else None
        video=d.get('video_url')
        items=d.get('items') or []
        if not isinstance(items,list) or len(items)>35:raise InstagramError('unavailable')
        if cdn(video):
            if duration is None:raise InstagramError('duration')
            result={'platform':'Instagram','kind':'video','title':title,'thumbnail':thumb if cdn(thumb) else None,'duration':duration,'resolutions':[],'source':video}
        else:
            if d.get('type')=='video' or not items or any(not isinstance(i,dict) or i.get('type') not in ('photo','image') or not cdn(i.get('image_url')) for i in items):raise InstagramError('unavailable')
            urls=[i['image_url'] for i in items]
            result={'platform':'Instagram','kind':'photo','title':title,'thumbnail':urls[0],'duration':None,'resolutions':[],'photos':urls}
        _cache[url]=(time.monotonic()+120,result)
        while len(_cache)>32:_cache.popitem(last=False)
        return result

_direct_cache=OrderedDict()
_direct_guard=threading.Lock()
FALLBACK_CAUSES=('unavailable','timeout','blocked')

def resolve_media(value):
    url=canonical(value)
    if not url:raise InstagramError('invalid')
    with _direct_guard:
        entry=_direct_cache.get(url)
        if entry and entry[0]>time.monotonic():return entry[1]
    try:info=metadata(url,include_source=True)
    except InstagramError as e:
        cause=str(e)
        if cause not in FALLBACK_CAUSES:raise
        info=None
        if cause=='unavailable' and '/reel/' not in url:
            try:
                p=photos(url)
                info={'platform':'Instagram','kind':'photo','title':p['title'],'thumbnail':p['urls'][0],'duration':None,'resolutions':[],'photos':p['urls']}
            except InstagramError as pe:
                if str(pe) not in FALLBACK_CAUSES:raise
                if str(pe)!='unavailable':cause=str(pe)
        if info is None:
            if not provider_enabled():raise InstagramError('restricted' if cause=='blocked' else cause)
            info=provider_metadata(url)
    with _direct_guard:
        _direct_cache[url]=(time.monotonic()+120,info)
        while len(_direct_cache)>32:_direct_cache.popitem(last=False)
    return info

def preview(value):
    return {k:v for k,v in resolve_media(value).items() if k not in ('source','sources')}

def fetch_media(url,limit,deadline):
    if not cdn(url):raise InstagramError('unavailable')
    try:
        with build_opener(_NoRedirect()).open(Request(url),timeout=10) as res:
            chunks=[];size=0
            while True:
                if time.monotonic()>deadline:raise InstagramError('timeout')
                b=res.read(65536)
                if not b:break
                size+=len(b)
                if size>limit:raise InstagramError('size')
                chunks.append(b)
            return b''.join(chunks)
    except HTTPError as e:raise InstagramError('restricted' if e.code in (401,403,429) else 'unavailable') from None
    except OSError:raise InstagramError('unavailable') from None

def download(value,fmt,quality):
    info=resolve_media(value)
    deadline=time.monotonic()+55
    if fmt=='photo':
        if info['kind']!='photo':raise InstagramError('options')
        urls=info['photos']
        if quality=='all':indices=list(range(len(urls)))
        elif isinstance(quality,str) and re.fullmatch(r'[0-9]{1,2}',quality) and int(quality)<len(urls):indices=[int(quality)]
        else:raise InstagramError('options')
        files=[];total=0
        for i in indices:
            raw=fetch_media(urls[i],min(8*1024*1024,LIMIT-total),deadline)
            if raw.startswith(b'\xff\xd8\xff') and raw.endswith(b'\xff\xd9'):ext,mime='jpg','image/jpeg'
            elif raw.startswith(b'\x89PNG\r\n\x1a\n'):ext,mime='png','image/png'
            elif raw[:4]==b'RIFF' and raw[8:12]==b'WEBP':ext,mime='webp','image/webp'
            else:raise InstagramError('format')
            total+=len(raw);files.append((f'DKVideo-{i+1:02d}.{ext}',mime,raw))
        if len(files)==1:
            n,m,b=files[0];return b,m,n
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as z:
            for n,m,b in files:z.writestr(n,b)
        if out.tell()>LIMIT:raise InstagramError('size')
        return out.getvalue(),'application/zip','DKVideo-photos.zip'
    sources=info.get('sources') or {}
    quality_ok=quality in ('best','1080','720','480') or (isinstance(quality,str) and re.fullmatch(r'[0-9]{3,4}',quality) is not None and int(quality) in sources)
    if info['kind']!='video' or fmt not in ('mp4','mp3') or not quality_ok:raise InstagramError('options')
    source=info['source']
    if fmt=='mp4' and quality!='best' and sources:
        source=sources.get(int(quality))
        if not source:raise InstagramError('options')
    raw=fetch_media(source,LIMIT,deadline)
    if raw[4:8]!=b'ftyp':raise InstagramError('format')
    with tempfile.TemporaryDirectory(prefix='dk-ig-save-') as folder:
        p=Path(folder)/'source.mp4';p.write_bytes(raw)
        try:
            probe=subprocess.run(['ffprobe','-v','error','-protocol_whitelist','file','-show_format','-show_streams','-of','json',str(p)],capture_output=True,timeout=10,check=True)
            d=json.loads(probe.stdout);duration=float(d['format']['duration'])
            if not 0<duration<=300:raise InstagramError('duration')
            v=next((s for s in d['streams'] if s.get('codec_type')=='video'),None)
            if not v:raise InstagramError('format')
            if fmt=='mp4':
                if quality!='best' and min(int(v.get('width',0)),int(v.get('height',0)))!=int(quality):raise InstagramError('format')
                return raw,'video/mp4','DKVideo.mp4'
            if not any(s.get('codec_type')=='audio' for s in d['streams']):raise InstagramError('format')
            out=Path(folder)/'audio.mp3'
            subprocess.run(['ffmpeg','-nostdin','-v','error','-protocol_whitelist','file','-i',str(p),'-vn','-codec:a','libmp3lame','-q:a','2','-fs',str(LIMIT),str(out)],timeout=35,check=True,capture_output=True)
            if not 0<out.stat().st_size<LIMIT:raise InstagramError('size')
            return out.read_bytes(),'audio/mpeg','DKVideo.mp3'
        except subprocess.TimeoutExpired:raise InstagramError('timeout') from None
        except (OSError,ValueError,KeyError,subprocess.CalledProcessError):raise InstagramError('format') from None
