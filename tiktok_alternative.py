"""Experimental independent adapter for explicitly authorized TikTok media.

Disabled by default. A contracted provider must affirm download permission,
public access and absence of age restrictions. Never retry access denials.
"""
import math
import re
from urllib.parse import urlsplit
from media_provider import canonical_input, media_url, ProviderError

MAX_SECONDS = 600
MAX_BYTES = 60 * 1024 * 1024

def normalize(payload, expected_id):
    if not isinstance(payload, dict):
        raise ProviderError('schema')
    if payload.get('access') != 'public' or payload.get('age_restricted') is not False or payload.get('download_allowed') is not True:
        raise ProviderError('restricted')
    if payload.get('is_live') is not False:
        raise ProviderError('restricted')
    if not isinstance(expected_id, str) or not re.fullmatch(r'[0-9]+', expected_id) or str(payload.get('id')) != expected_id:
        raise ProviderError('id_mismatch')
    duration = payload.get('duration')
    if type(duration) not in (int,float) or not math.isfinite(duration) or not 0 < duration <= MAX_SECONDS:
        raise ProviderError('duration')
    size = payload.get('size')
    if type(size) is not int or not 0 < size <= MAX_BYTES:
        raise ProviderError('size')
    source = media_url(payload.get('source'))
    if not source:
        raise ProviderError('media_source_missing')
    title = payload.get('title')
    return {'platform':'TikTok','kind':'video','id':expected_id,
            'title':title[:240] if isinstance(title,str) else '',
            'thumbnail':media_url(payload.get('thumbnail')),
            'duration':duration,'size':size,'source':source,'resolutions':[]}

def preview(info):
    return {k:v for k,v in info.items() if k not in ('source','size')}

def may_try_alternative(category):
    return category in ('api_connection','api_endpoint','api_json','schema','media_source_missing','media_size_missing','timeout','format')
