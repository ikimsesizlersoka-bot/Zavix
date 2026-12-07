import unittest,json,time,os
from unittest.mock import patch
from access_policy import access_check
class AccessTests(unittest.TestCase):
    url='https://www.tiktok.com/@test/video/123'
    def test_default(self):
        with patch.dict(os.environ,{'DKVIDEO_VERIFIED_PERMISSIONS':'{}'}): self.assertIsNone(access_check(self.url))
    def test_records(self):
        proof=dict(access='public',age_restricted=False,download_allowed=True,is_live=False,id='123',expires_at=time.time()+60,evidence_ref='test-fixture')
        for overrides,valid in [({},True),({'age_restricted':True},False),({'download_allowed':False},False),({'id':'456'},False),({'expires_at':0},False),({'evidence_ref':''},False)]:
            with patch.dict(os.environ,{'DKVIDEO_VERIFIED_PERMISSIONS':json.dumps({self.url:dict(proof,**overrides)})}):
                self.assertEqual(access_check(self.url) is not None,valid)
    def test_malformed(self):
        with patch.dict(os.environ,{'DKVIDEO_VERIFIED_PERMISSIONS':'invalid'}): self.assertIsNone(access_check(self.url))
