"""Offline archive and byte validation with controlled fixtures, no external media."""
import ast
import io
import pathlib
import unittest
import zipfile
from unittest.mock import patch

tree = ast.parse((pathlib.Path(__file__).resolve().parents[1] / 'studio.py').read_text())
node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == '_dk40118_make_photo_support')
ns = {}
exec(compile(ast.Module(body=[node], type_ignores=[]), 'photo_support', 'exec'), ns)
photo = ns[node.name]()
url = 'https://www.tiktok.com/@test/photo/123'
urls = ['https://p16.tiktokcdn.com/a.jpg','https://p16.tiktokcdn.com/b.png']
fixtures = [bytes.fromhex('ffd8ff00ffd9'),bytes.fromhex('89504e470d0a1a0a')]

def cells(fn):
    return dict(zip(fn.__code__.co_freevars, fn.__closure__ or ()))

class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.cl = cells(photo.download)
        self.original_metadata = self.cl['metadata'].cell_contents
        self.original_fetch = self.cl['fetch'].cell_contents
        self.cl['metadata'].cell_contents = lambda _: {'urls':urls}
        self.cl['fetch'].cell_contents = lambda u,limit,deadline,cdn: (u, fixtures[urls.index(u)])
        self.addCleanup(self.restore)
    def restore(self):
        self.cl['metadata'].cell_contents = self.original_metadata
        self.cl['fetch'].cell_contents = self.original_fetch
    def test_zip(self):
        raw,mime,name = photo.download(url,'all')
        self.assertEqual(mime,'application/zip')
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(z.namelist(),['DKVideo-01.jpg','DKVideo-02.png'])
            self.assertEqual([z.read(n) for n in z.namelist()],fixtures)
    def test_single_selection(self):
        for i in range(2):
            raw,mime,name = photo.download(url,str(i))
            self.assertEqual(raw,fixtures[i])
            self.assertEqual(mime,photo.image_type(raw)[1])
    def test_invalid_selection(self):
        for v in ('2','-1','99',None,'abc'):
            with self.assertRaises(photo.PhotoError):
                photo.download(url,v)
    def test_invalid_bytes(self):
        self.cl['fetch'].cell_contents = lambda *a: ('',b'<html>denied</html>')
        with self.assertRaises(photo.PhotoError):
            photo.download(url,'all')

if __name__ == '__main__':
    unittest.main()
