"""One startup diagnostic: account authentication and documented sample."""
import os,json
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError
from urllib.parse import urlencode
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args): return None
def request(path,params=None):
    key=os.environ.get('INTERAPI_API_KEY')
    if not key: raise RuntimeError('missing key')
    url='https://api.interapi.dev/api/v1/'+path
    if params: url+='?'+urlencode(params)
    req=Request(url,headers={'X-API-Key':key,'Accept':'application/json'})
    with build_opener(NoRedirect()).open(req,timeout=45) as r:
        return r.status,json.loads(r.read(1048576))
def check():
    for path,params in [('account',None),('tiktok',{'url':'https://vt.tiktok.com/ZSQrfS4U7/'})]:
        try:
            status,data=request(path,params)
            print('InterAPI',path,'HTTP',status,'JSON object',isinstance(data,dict),'video field',bool(isinstance(data,dict) and data.get('video_url')),flush=True)
        except HTTPError as e:
            print('InterAPI',path,'HTTP',e.code,flush=True)
        except Exception as e:
            print('InterAPI',path,'error',type(e).__name__,flush=True)
if __name__=='__main__':check()
