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
    if any(x in s for x in ('login','log in','sign in','private','403','429','rate limit','too many requests','cookies','challenge_required')):return 'restricted'
    if 'timeout' in s or 'timed out' in s:return 'timeout'
    return 'unavailable'

def cdn(value):
    try:
        p=urlsplit(value)
        return isinstance(value,str) and len(value)<=4000 and p.scheme=='https' and not p.username and not p.password and p.port in (None,443) and any(p.hostname==s or p.hostname.endswith('.'+s) for s in ('cdninstagram.com','fbcdn.net'))
    except (ValueError,TypeError,AttributeError):return False

def metadata(value):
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
    if data.get('is_live') or data.get('availability') in ('private','needs_auth','subscriber_only','premium_only'):raise InstagramError('restricted')
    formats=[f for f in data.get('formats',[]) if isinstance(f,dict) and f.get('vcodec') not in ('none',None)]
    if not formats:raise InstagramError('unavailable')
    sizes=sorted({min(f['width'],f['height']) for f in formats if type(f.get('width')) is int and type(f.get('height')) is int and 0<min(f['width'],f['height'])<=10000},reverse=True)
    thumb=data.get('thumbnail')
    return {'platform':'Instagram','kind':'video','title':str(data.get('title') or '')[:240],'thumbnail':thumb if cdn(thumb) else None,'duration':data.get('duration') if type(data.get('duration')) in (int,float) else None,'resolutions':sizes[:12]}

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
