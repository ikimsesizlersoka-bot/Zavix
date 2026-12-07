"""Server-managed, expiring authorization records. Not a TikTok API.
Only populate from a verified rights/access source; never from client assertions.
Absent or malformed records deny fallback.
"""
import json, os, time, math
from media_provider import canonical_input, ProviderError
from engine_router import authorized

def access_check(value):
    try:
        url=canonical_input(value)
        if '/video/' not in url: return None
        records=json.loads(os.environ.get('DKVIDEO_VERIFIED_PERMISSIONS','{}'))
        if not isinstance(records,dict): return None
        record=records.get(url)
        if not authorized(record): return None
        if record.get('id')!=url.rsplit('/',1)[-1]: return None
        expires=record.get('expires_at')
        now=time.time()
        if type(expires) not in (int,float) or not math.isfinite(expires) or not now<expires<=now+300: return None
        if not isinstance(record.get('evidence_ref'),str) or not record['evidence_ref'].strip(): return None
        return dict(record)
    except (ValueError,TypeError,ProviderError):
        return None
