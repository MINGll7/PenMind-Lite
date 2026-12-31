"""Offline notebook round trips. Run python -m unittest discover -s tests."""
import base64
from copy import deepcopy
import hashlib
from importlib.util import find_spec
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO

from scripts import notebook as nb

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a+jMAAAAASUVORK5CYII=")
BOX = dict(x=.2, y=.5, w=.8, h=.35)


def spec():
    return dict(sourceType='image', title='手记', blocks=[
        dict(body='第一段 </script>', regions=[dict(BOX), dict(x=0, y=0, w=1, h=.2)],
             notes=[dict(author='原注', text='明天复盘')]),
        dict(body='不确定具体位置', regions=[])
    ])


class NotebookTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.image = self.folder / '页图.png'
        self.image.write_bytes(PNG)
        self.book = self.folder / '测试手记.html'
        self.batch = self.folder / 'input.json'
        self.batch.write_text(json.dumps({'pages': [spec()]}), 'utf8')

    def call(self, command, *args):
        out = StringIO()
        with patch.object(sys, 'argv', ['notebook', command, str(self.book), *map(str, args)]), redirect_stdout(out):
            nb.main()
        return json.loads(out.getvalue())

    def create(self, *args):
        return self.call('create', '--title', '手记', '--input', self.batch, *args)

    def test_annotated_image_survives_insert_and_duplicate(self):
        info = self.create('--image', 1, self.image)
        self.assertEqual((info['images'], info['unlocated'], info['annotations']), (1, 1, 1))
        first = nb.parse(self.book.read_bytes())['pages'][0]
        self.assertEqual(first['blocks'][0]['regions'], spec()['blocks'][0]['regions'])
        self.assertEqual(base64.b64decode(first['image'].split(',')[1]), PNG)
        self.assertNotIn(str(self.image).encode(), self.book.read_bytes())
        duplicate = self.call('append', '--expect', info['revision'], '--input', self.batch, '--image', 1, self.image)
        self.assertEqual(duplicate['skipped'], 1)
        self.image.unlink()
        other = self.folder / '练习.txt'
        other.write_text('新页', 'utf8')
        self.call('append', '--expect', info['revision'], '--text', other, '--after', 0)
        self.assertEqual(nb.parse(self.book.read_bytes())['pages'][1], first)

    def test_missing_image_never_silently_drops_original(self):
        for kind in ('image', 'pdf'):
            item = spec()
            item['sourceType'] = kind
            item['blocks'][0]['regions'] = []
            with self.assertRaises(ValueError):
                nb.convert(item, None)
        with self.assertRaises(ValueError):
            self.create()
        self.assertFalse(self.book.exists())
        result = self.create('--text-only')
        self.assertEqual(result['images'], 0)
        self.assertEqual(nb.parse(self.book.read_bytes())['pages'][0]['blocks'][0]['regions'], [])

    def test_invalid_regions_rejected_without_replacing_book(self):
        info = self.create('--text-only')
        original = self.book.read_bytes()
        for bad in [None, 'x', [None], [{}], [{**BOX, 'y': -.1}], [{**BOX, 'w': 0}],
                    [{**BOX, 'w': True}], [{**BOX, 'x': 1}], [{**BOX, 'h': float('nan')}]]:
            item = spec()
            item['blocks'][0]['regions'] = bad
            self.batch.write_text(json.dumps({'pages': [item]}), 'utf8')
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.call('append', '--expect', info['revision'], '--input', self.batch, '--image', 1, self.image)
            self.assertEqual(original, self.book.read_bytes())

    def test_refresh_legacy_preserves_ids_and_notes(self):
        self.create('--text-only')
        old = nb.parse(self.book.read_bytes())
        for b in old['pages'][0]['blocks']:
            b.pop('regions')
        self.book.write_bytes(nb.render(deepcopy(old)))
        info = self.call('refresh', '--expect', old['revision'], '--image', 1, self.image)
        self.assertEqual((info['images'], info['unlocated']), (1, 2))
        self.assertEqual(nb.parse(self.book.read_bytes())['pages'][0]['blocks'], old['pages'][0]['blocks'])
        with self.assertRaises(ValueError):
            self.call('refresh', '--expect', old['revision'])
        with self.assertRaises(ValueError):
            self.call('refresh', '--expect', info['revision'], '--image', 1, self.image)

    def test_restore_missing_locations_by_stable_block_id(self):
        self.create('--text-only')
        info = self.call('inspect', '--page', 1)
        key = info['page']['blocks'][0]['id']
        locations = self.folder / 'locations.json'
        locations.write_text(json.dumps({key: [BOX]}), 'utf8')
        updated = self.call('refresh', '--expect', info['revision'], '--image', 1, self.image,
                            '--locations', locations)
        self.assertEqual(updated['unlocated'], 1)
        image = self.folder / 'saved.png'
        page = self.call('inspect', '--page', 1, '--export-image', image)['page']
        self.assertEqual(image.read_bytes(), PNG)
        self.assertEqual(page['blocks'][0]['regions'], [BOX])
        with self.assertRaises(FileExistsError):
            self.call('inspect', '--page', 1, '--export-image', image)
        old = self.book.read_bytes()
        for bad in [key, 'unknown']:
            locations.write_text(json.dumps({bad: [BOX]}), 'utf8')
            with self.assertRaises(ValueError):
                self.call('refresh', '--expect', updated['revision'], '--locations', locations)
            self.assertEqual(self.book.read_bytes(), old)

    @unittest.skipUnless(find_spec('pypdfium2') and find_spec('PIL'), 'optional PDF dependencies')
    def test_pdf_embeds_only_requested_page(self):
        import pypdfium2 as pdfium
        from PIL import Image
        import io
        pdf = self.folder / '两页.pdf'
        with pdfium.PdfDocument.new() as doc:
            doc.new_page(90, 120).close()
            doc.new_page(120, 90).close()
            doc.save(pdf)
        with self.assertRaises(ValueError):
            self.create('--pdf', 1, pdf, 3)
        self.create('--pdf', 1, pdf, 2)
        page = nb.parse(self.book.read_bytes())['pages'][0]
        raw = base64.b64decode(page['image'].split(',')[1])
        with Image.open(io.BytesIO(raw)) as im:
            self.assertGreater(im.width, im.height)
        self.assertEqual(page['fingerprint'], hashlib.sha256(raw).hexdigest())
        self.assertNotIn(base64.b64encode(pdf.read_bytes()), self.book.read_bytes())
