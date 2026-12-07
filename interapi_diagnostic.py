"""Private Railway connectivity diagnostic. No media URLs or secrets logged."""
import os,json
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError
from urllib.parse import urlencode
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args): return None
def check():
    key=os.environ.get('INTERAPI_API_KEY')
    if not key:
        print('InterAPI: key missing',flush=True)
        return
    # Authentication/transport check only; no restricted media retrieval.
    req=Request('https://api.interapi.dev/api/v1/tiktok?'+urlencode({'url':'invalid'}),headers={'X-API-Key':key,'Accept':'application/json'})
    try:
        with build_opener(NoRedirect()).open(req,timeout=12) as r:
            print('InterAPI diagnostic HTTP',r.status,flush=True)
    except HTTPError as e:
        print('InterAPI diagnostic HTTP',e.code,flush=True)
    except Exception as e:
        print('InterAPI diagnostic connection:',type(e).__name__,flush=True)
if __name__=='__main__':check()
