import unittest
from engine_router import *
class Routing(unittest.TestCase):
    def setUp(self):
        self.url='https://www.tiktok.com/@test/video/123'
        self.proof=dict(access='public',age_restricted=False,download_allowed=True,is_live=False)
        self.calls=[]
        self.alt=Engine('InterAPI',frozenset(['TikTok']),lambda u,p:self.calls.append(u) or 'ok')
    def primary(self,category):
        def run(u): raise EngineError(category)
        return Engine('primary',frozenset(['TikTok']),run)
    def test_technical(self):
        self.assertEqual(dispatch(self.url,self.primary('timeout'),[self.alt],lambda u:self.proof),'ok')
    def test_stop(self):
        for category in STOP|{'unknown'}:
            with self.assertRaises(EngineError): dispatch(self.url,self.primary(category),[self.alt],lambda u:self.proof)
        self.assertEqual(self.calls,[])
    def test_permission(self):
        for proof in (None,{},dict(self.proof,age_restricted=True),dict(self.proof,download_allowed=False)):
            with self.assertRaises(EngineError): dispatch(self.url,self.primary('timeout'),[self.alt],lambda u:proof)
        self.assertEqual(self.calls,[])
    def test_platforms(self):
        for domain,name in PLATFORMS.items(): self.assertEqual(platform('https://'+domain+'/test'),name)
        with self.assertRaises(EngineError): platform('https://tiktok.com.evil.example/test')
    def test_primary_preserved(self):
        self.assertEqual(dispatch(self.url,Engine('primary',frozenset(['TikTok']),lambda u:'primary'),[self.alt],lambda u:None),'primary')
        self.assertEqual(self.calls,[])
if __name__=='__main__': unittest.main()
