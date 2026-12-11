import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tiktok_alternative import normalize,preview,may_try_alternative,ProviderError

class AlternativeTests(unittest.TestCase):
    def fixture(self):
        return dict(id='123',access='public',age_restricted=False,download_allowed=True,is_live=False,duration=491,size=31200000,source='https://v16m.tiktokcdn-us.com/test.mp4')
    def test_long_video_and_missing_title(self):
        info=normalize(self.fixture(),'123')
        self.assertEqual(info['duration'],491)
        self.assertEqual(info['title'],'')
        self.assertNotIn('source',preview(info))
    def test_access_controls(self):
        for change in ({'age_restricted':True},{'age_restricted':None},{'access':'private'},{'download_allowed':False},{'is_live':True}):
            with self.assertRaisesRegex(ProviderError,'restricted'):
                normalize(dict(self.fixture(),**change),'123')
    def test_bounds(self):
        for change,category in (({'duration':601},'duration'),({'size':70000000},'size'),({'source':'https://evil.example/a.mp4'},'media_source_missing'),({'id':'456'},'id_mismatch')):
            with self.assertRaisesRegex(ProviderError,category):
                normalize(dict(self.fixture(),**change),'123')
    def test_retry(self):
        self.assertTrue(may_try_alternative('api_connection'))
        for category in ('restricted','upstream_denied','quota','api_auth'):
            self.assertFalse(may_try_alternative(category))
if __name__=='__main__':unittest.main(verbosity=2)
