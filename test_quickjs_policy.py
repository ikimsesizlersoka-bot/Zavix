import unittest
from quickjs_policy import choose
class QuickJSTests(unittest.TestCase):
    url='https://www.tiktok.com/@test/video/123'
    proof=dict(access='public',age_restricted=False,download_allowed=True,is_live=False)
    def test_primary(self): self.assertEqual(choose(self.url),'yt-dlp')
    def test_alternative(self): self.assertEqual(choose(self.url,'timeout',self.proof),'InterAPI')
    def test_denials(self):
        for failure in ('restricted','age_restricted','private','quota','unknown'):
            self.assertIsNone(choose(self.url,failure,self.proof))
        self.assertIsNone(choose(self.url,'timeout'))
        self.assertIsNone(choose(self.url,'timeout',dict(self.proof,download_allowed=False)))
    def test_host(self):
        self.assertIsNone(choose('https://tiktok.com.example.org/'))
        self.assertIsNone(choose('https://user@www.tiktok.com/'))
    def test_injection(self): self.assertIsNone(choose(self.url,'");throw 1;//',self.proof))
if __name__=='__main__': unittest.main()
