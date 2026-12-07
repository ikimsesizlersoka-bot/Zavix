"""InterAPI transport for the isolated test branch.
Never treat a successful extraction as proof of public access or permission.
"""
import json, os
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from urllib.error import HTTPError, URLError
from media_provider import canonical_input, media_url, NoRedirect, ProviderError, download_media
from tiktok_alternative import normalize

def request_metadata(value):
    url=canonical_input(value)
    key=os.environ.get('INTERAPI_API_KEY')
    if not key: raise ProviderError('disabled')
    req=Request('https://api.interapi.dev/api/v1/tiktok?'+urlencode({'url':url}),headers={'X-API-Key':key,'Accept':'application/json'})
    try:
        with build_opener(NoRedirect()).open(req,timeout=25) as response:
            raw=response.read(262145)
        if len(raw)>262144: raise ProviderError('size')
        data=json.loads(raw)
    except HTTPError as exc:
        raise ProviderError({401:'api_auth',403:'restricted',429:'quota'}.get(exc.code,'upstream_http')) from None
    except (URLError,OSError): raise ProviderError('api_connection') from None
    except ValueError: raise ProviderError('api_json') from None
    if not isinstance(data,dict) or data.get('status')!='success': raise ProviderError('upstream_denied')
    return data

def verified_metadata(value, authorization):
    # Authorization must originate from a trusted server-side access check,
    # not from request JSON or a successful extraction alone.
    if not isinstance(authorization,dict): raise ProviderError('restricted')
    if authorization.get('access')!='public' or authorization.get('age_restricted') is not False or authorization.get('download_allowed') is not True or authorization.get('is_live') is not False:
        raise ProviderError('restricted')
    canonical=canonical_input(value)
    expected=canonical.rsplit('/',1)[-1]
    if '/video/' not in canonical or str(authorization.get('id'))!=expected: raise ProviderError('id_mismatch')
    data=request_metadata(canonical)
    payload=dict(authorization)
    payload.update(source=data.get('video_url'),title=data.get('title'),thumbnail=data.get('thumbnail'))
    return normalize(payload,expected)

def documented_sample_download(folder):
    # Fixed provider-published sample; never accepts arbitrary user input.
    data=request_metadata('https://vt.tiktok.com/ZSQrfS4U7/')
    source=media_url(data.get('video_url'))
    if not source: raise ProviderError('media_source_missing')
    return download_media({'source':source},folder,'mp4','best')
