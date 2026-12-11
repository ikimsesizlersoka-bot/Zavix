import sys, unittest, pathlib
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import instagram_media as ig

URL='https://www.instagram.com/reel/ABC123/'
CDN='https://scontent.cdninstagram.com/'
class Regression(unittest.TestCase):
    def setUp(self):
        ig._direct_cache.clear()
        ig._cache.clear()
    def test_direct(self):
        with patch.object(ig,'metadata',return_value={'kind':'video','source':CDN+'a.mp4','sources':{720:CDN+'a.mp4'}}),patch.object(ig,'provider_metadata') as p:
            self.assertEqual(ig.preview(URL),{'kind':'video'})
            p.assert_not_called()
    def test_timeout(self):
        with patch.object(ig,'metadata',side_effect=ig.InstagramError('timeout')),patch.object(ig,'provider_enabled',return_value=True),patch.object(ig,'provider_metadata',return_value={'kind':'video'}) as p:
            ig.resolve_media(URL)
            p.assert_called_once()
    def test_restriction(self):
        for message in ('login required','age restricted','HTTP Error 403','private video'):
            self.assertEqual(ig.category(message),'restricted')
        with patch.object(ig,'metadata',side_effect=ig.InstagramError('restricted')),patch.object(ig,'provider_metadata') as p:
            with self.assertRaises(ig.InstagramError):ig.resolve_media(URL)
            p.assert_not_called()
    def test_quality(self):
        with patch.object(ig,'resolve_media',return_value={'kind':'video','source':CDN+'1080.mp4','sources':{720:CDN+'720.mp4',1080:CDN+'1080.mp4'}}),patch.object(ig,'fetch_media',return_value=b'bad') as f:
            with self.assertRaises(ig.InstagramError):ig.download(URL,'mp4','720')
            self.assertEqual(f.call_args.args[0],CDN+'720.mp4')
    def test_tiktok_delegation(self):
        self.assertIsNone(ig.canonical('https://vt.tiktok.com/example/'))
        src=(pathlib.Path(__file__).resolve().parents[1]/'studio.py').read_text()
        self.assertIn('if not url:return _dk_ig_previous_download()',src)
if __name__=='__main__':unittest.main()
