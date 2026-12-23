"""Run trusted local routing policy in a bounded QuickJS context."""
import json
from pathlib import Path
from urllib.parse import urlsplit
import quickjs

_POLICY=Path(__file__).with_name('engine_policy.cjs').read_text(encoding='utf-8')
def choose(url, failure=None, proof=None, available=('yt-dlp','InterAPI')):
    try:
        p=urlsplit(url)
        if p.scheme!='https' or p.username or p.password or p.port not in (None,443) or not p.hostname:
            return None
        host=p.hostname.lower()
    except (ValueError,TypeError,AttributeError):
        return None
    ctx=quickjs.Context()
    ctx.set_memory_limit(8*1024*1024)
    ctx.set_max_stack_size(128*1024)
    ctx.set_time_limit(0.1)
    ctx.eval("const module = {exports:{}};")
    ctx.eval(_POLICY)
    args=json.dumps([host,failure,proof,list(available)],ensure_ascii=True,allow_nan=False)
    result=ctx.eval("JSON.stringify((([host,failure,proof,available])=>{const platform=Object.entries(domains).find(([d])=>host===d||host.endsWith('.'+d))?.[1]??null;return nextEngine(platform,failure,proof,available);})("+args+"))")
    return json.loads(result)
