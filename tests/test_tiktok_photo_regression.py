"""Offline regression tests for public photo extraction; no network or app startup."""
import ast
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
tree = ast.parse((ROOT / 'studio.py').read_text(encoding='utf-8'))
node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == '_dk40118_make_photo_support')
ns = {}
exec(compile(ast.Module(body=[node], type_ignores=[]), 'photo_support', 'exec'), ns)
photo = ns[node.name]()

def page(item, scope='webapp.video-detail'):
    data = {'__DEFAULT_SCOPE__': {scope: {'statusCode': 0, 'itemInfo': {'itemStruct': item}}}}
    return ('<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">'+json.dumps(data)+'</script>').encode()

class PhotoTests(unittest.TestCase):
    def item(self):
        return {'id':'123', 'desc':'Example', 'imagePost': {'images': [
            {'imageURL': {'urlList':['https://p16.tiktokcdn.com/a.webp','https://p16.tiktokcdn.com/a.jpg']}},
            {'imageURL': {'urlList':['https://p16.tiktokcdn-eu.com/b.jpg']}}
        ]}}
    def test_both_scopes(self):
        for scope in ('webapp.video-detail','webapp.photo-detail'):
            info = photo.parse_page(page(self.item(),scope),'123')
            self.assertEqual(info['urls'], ['https://p16.tiktokcdn.com/a.jpg','https://p16.tiktokcdn-eu.com/b.jpg'])
    def test_alternate_photo_fields(self):
        item = self.item()
        item['imagePost']['images'] = [{'imageUrl': {'url_list': ['https://p16.tiktokcdn.com/a.jpg']}}]
        self.assertEqual(photo.parse_page(page(item,'webapp.photo-detail'),'123')['urls'], ['https://p16.tiktokcdn.com/a.jpg'])
    def test_diagnostic_categories(self):
        with self.assertRaisesRegex(photo.PhotoError, '^metadata_missing
        item = self.item()
        item['privateItem'] = True
        with self.assertRaises(photo.PhotoError): photo.parse_page(page(item),'123')
        with self.assertRaises(photo.PhotoError): photo.parse_page(page(self.item()),'124')
    def test_urls(self):
        self.assertEqual(photo.safe_url('https://m.tiktok.com/@user/photo/123?x=1'),'https://www.tiktok.com/@user/photo/123')
        self.assertEqual(photo.safe_url('https://vt.tiktok.com/ABC/'),'https://vt.tiktok.com/ABC/')
        self.assertIsNone(photo.safe_url('https://www.tiktok.com/@user/video/123'))
        for u in ('https://tiktokcdn.com.evil.example/a','http://p16.tiktokcdn.com/a','https://user@p16.tiktokcdn.com/a','https://p16.tiktokcdn.com:8443/a'):
            self.assertIsNone(photo.safe_url(u, True))
    def test_image_signatures(self):
        self.assertEqual(photo.image_type(bytes.fromhex('ffd8ff00ffd9')),('jpg','image/jpeg'))
        self.assertEqual(photo.image_type(bytes.fromhex('89504e470d0a1a0a')),('png','image/png'))
        with self.assertRaises(photo.PhotoError): photo.image_type(b'<html>error</html>')
    def test_metadata_fallback_is_present(self):
        n = next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_dk40118_preview')
        guards = [x.test for x in ast.walk(n) if isinstance(x, ast.If) and isinstance(x.test, ast.BoolOp) and isinstance(x.test.op, ast.And)]
        self.assertTrue(any(any(isinstance(v, ast.UnaryOp) and isinstance(v.op, ast.Not) and isinstance(v.operand, ast.Name) and v.operand.id == 'metadata_only' for v in g.values) for g in guards))

if __name__ == '__main__':
    unittest.main()
):
            photo.parse_page(b'<html></html>', '123')
        item = self.item()
        item.pop('imagePost')
        with self.assertRaisesRegex(photo.PhotoError, '^images_missing
        item = self.item()
        item['privateItem'] = True
        with self.assertRaises(photo.PhotoError): photo.parse_page(page(item),'123')
        with self.assertRaises(photo.PhotoError): photo.parse_page(page(self.item()),'124')
    def test_urls(self):
        self.assertEqual(photo.safe_url('https://m.tiktok.com/@user/photo/123?x=1'),'https://www.tiktok.com/@user/photo/123')
        self.assertEqual(photo.safe_url('https://vt.tiktok.com/ABC/'),'https://vt.tiktok.com/ABC/')
        self.assertIsNone(photo.safe_url('https://www.tiktok.com/@user/video/123'))
        for u in ('https://tiktokcdn.com.evil.example/a','http://p16.tiktokcdn.com/a','https://user@p16.tiktokcdn.com/a','https://p16.tiktokcdn.com:8443/a'):
            self.assertIsNone(photo.safe_url(u, True))
    def test_image_signatures(self):
        self.assertEqual(photo.image_type(bytes.fromhex('ffd8ff00ffd9')),('jpg','image/jpeg'))
        self.assertEqual(photo.image_type(bytes.fromhex('89504e470d0a1a0a')),('png','image/png'))
        with self.assertRaises(photo.PhotoError): photo.image_type(b'<html>error</html>')
    def test_metadata_fallback_is_present(self):
        n = next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_dk40118_preview')
        guards = [x.test for x in ast.walk(n) if isinstance(x, ast.If) and isinstance(x.test, ast.BoolOp) and isinstance(x.test.op, ast.And)]
        self.assertTrue(any(any(isinstance(v, ast.UnaryOp) and isinstance(v.op, ast.Not) and isinstance(v.operand, ast.Name) and v.operand.id == 'metadata_only' for v in g.values) for g in guards))

if __name__ == '__main__':
    unittest.main()
):
            photo.parse_page(page(item), '123')
        self.assertEqual(photo.safe_url('https://www.tiktok.com/t/ABC/'), 'https://www.tiktok.com/t/ABC/')
    def test_private_and_wrong_id(self):
        item = self.item()
        item['privateItem'] = True
        with self.assertRaises(photo.PhotoError): photo.parse_page(page(item),'123')
        with self.assertRaises(photo.PhotoError): photo.parse_page(page(self.item()),'124')
    def test_urls(self):
        self.assertEqual(photo.safe_url('https://m.tiktok.com/@user/photo/123?x=1'),'https://www.tiktok.com/@user/photo/123')
        self.assertEqual(photo.safe_url('https://vt.tiktok.com/ABC/'),'https://vt.tiktok.com/ABC/')
        self.assertIsNone(photo.safe_url('https://www.tiktok.com/@user/video/123'))
        for u in ('https://tiktokcdn.com.evil.example/a','http://p16.tiktokcdn.com/a','https://user@p16.tiktokcdn.com/a','https://p16.tiktokcdn.com:8443/a'):
            self.assertIsNone(photo.safe_url(u, True))
    def test_image_signatures(self):
        self.assertEqual(photo.image_type(bytes.fromhex('ffd8ff00ffd9')),('jpg','image/jpeg'))
        self.assertEqual(photo.image_type(bytes.fromhex('89504e470d0a1a0a')),('png','image/png'))
        with self.assertRaises(photo.PhotoError): photo.image_type(b'<html>error</html>')
    def test_metadata_fallback_is_present(self):
        n = next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_dk40118_preview')
        guards = [x.test for x in ast.walk(n) if isinstance(x, ast.If) and isinstance(x.test, ast.BoolOp) and isinstance(x.test.op, ast.And)]
        self.assertTrue(any(any(isinstance(v, ast.UnaryOp) and isinstance(v.op, ast.Not) and isinstance(v.operand, ast.Name) and v.operand.id == 'metadata_only' for v in g.values) for g in guards))

if __name__ == '__main__':
    unittest.main()
