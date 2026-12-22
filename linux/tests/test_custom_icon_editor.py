"""Local photo editor. No real clipboard, profile, launcher, or network."""
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from tg_ascii.custom_icon import IconWork, export_name, icon_image, load_icon_source
from tg_ascii.translations import CATALOGUES
from tg_ascii.i18n import get_language, set_language


class CustomIconTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(set_language, get_language())
        set_language('en')

    def test_paste_is_explicit_and_handles_empty_unsupported_or_copied_file(self):
        with patch('PIL.ImageGrab.grabclipboard', return_value=None):
            with self.assertRaisesRegex(ValueError, 'No image'):
                load_icon_source(None)
        with patch('PIL.ImageGrab.grabclipboard', side_effect=NotImplementedError):
            with self.assertRaisesRegex(ValueError, 'Unavailable'):
                load_icon_source(None)
        with tempfile.TemporaryDirectory() as folder:
            item = Path(folder) / 'test.png'
            Image.new('RGBA', (25, 30), (17, 7, 91, 82)).save(item)
            with patch('PIL.ImageGrab.grabclipboard', return_value=['bad.txt', str(item)]):
                with load_icon_source(None) as photo:
                    self.assertEqual(photo.getpixel((0, 0)), (17, 7, 91, 82))

    def test_rejects_oversize_file_or_clipboard_and_closes_source(self):
        with tempfile.TemporaryDirectory() as folder:
            item = Path(folder) / 'big.png'
            with item.open('wb') as stream:
                stream.truncate(65 * 1024 * 1024)
            with self.assertRaisesRegex(ValueError, 'too large'):
                load_icon_source(item)
        photo = Image.new('L', (6001, 5000))
        with patch('PIL.ImageGrab.grabclipboard', return_value=photo):
            with self.assertRaisesRegex(ValueError, 'too large'):
                load_icon_source(None)
        with self.assertRaises(ValueError):
            photo.getpixel((0, 0))

    def test_orientation_processed_before_metadata_removed(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'photo.jpg'
            exif = Image.Exif()
            exif[274] = 6
            exif[315] = 'Tester'
            Image.new('RGB', (30, 70), 'red').save(path, exif=exif)
            with load_icon_source(path) as photo:
                self.assertEqual(photo.size, (70, 30))
                self.assertFalse(photo.info)
                with icon_image(photo) as result:
                    self.assertFalse(result.getexif())
                    self.assertEqual(result.info, {})

    def test_color_and_mask_preserve_original_alpha_and_position(self):
        photo = Image.new('RGBA', (100, 100), (255, 0, 0, 128))
        for shape, radius, alpha in (('circle', .2, 0), ('square', .2, 128), ('rounded', 0, 128),
                                     ('rounded', .4, 0), ('auto', 0, 0)):
            with icon_image(photo, shape=shape, size=100, radius=radius) as output:
                self.assertEqual(output.getpixel((50, 50)), (255, 0, 0, 128))
                self.assertEqual(output.getpixel((0, 0))[3], alpha)
        with icon_image(photo, zoom=.5, shape='square', fill='color', first='#0000ff', size=100) as output:
            self.assertEqual(output.getpixel((0, 0)), (0, 0, 255, 255))
            self.assertEqual(output.getpixel((50, 50)), (128, 0, 127, 255))
        with icon_image(photo, zoom=.5, x=.7, y=.4, shape='square', size=100) as output:
            self.assertGreater(output.getbbox()[0], 25)
            self.assertLess(output.getbbox()[1], 25)
        self.assertEqual(photo.getpixel((0, 0)), (255, 0, 0, 128))

    def test_clockwise_rotation_and_gradient_direction(self):
        photo = Image.new('RGBA', (32, 32), 'red')
        photo.paste('blue', (0, 0, 16, 32))
        for turns, spot in enumerate(((8, 16), (16, 8), (24, 16), (16, 24))):
            with icon_image(photo, turns=turns, size=32) as output:
                self.assertEqual(output.getpixel(spot), (0, 0, 255, 255))
        for angle, start, end in [(0, (0, 0), (99, 0)), (90, (0, 0), (0, 99)), (225, (99, 99), (0, 0))]:
            with icon_image(photo, shape='square', fill='gradient', angle=angle, first='#123456',
                            second='#abcdef', zoom=.3, size=100) as output:
                self.assertEqual(output.getpixel(start), (18, 52, 86, 255))
                self.assertEqual(output.getpixel(end), (171, 205, 239, 255))

    def test_names_and_translations(self):
        self.assertEqual(export_name('Fotos.png'), 'Fotos.png')
        self.assertEqual(export_name('   '), 'TeleGraph.png')
        self.assertEqual(export_name('NUL'), '_NUL.png')
        name = export_name('../../my/photo')
        self.assertEqual(name, Path(name).name)
        self.assertEqual(CATALOGUES['es']['Paste image'], 'Pegar imagen')
        self.assertEqual(CATALOGUES['es']['Export icon'], 'Exportar icono')

    def test_cancel_during_user_export_does_not_replace_destination(self):
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / 'icon.png'
            destination.write_bytes(b'old')
            window, accepted = Mock(), Mock()
            worker = IconWork(window, Mock(), Mock(), accepted, folder)
            worker.source = Image.new('RGB', (12, 12))
            finished = threading.Event()
            discard = worker.discard
            worker.discard = lambda: (discard(), finished.set())
            self.assertTrue(worker.export({}, destination))
            worker.work.future.result(timeout=3)
            worker.close()
            self.assertTrue(finished.wait(1))
            self.assertEqual(destination.read_bytes(), b'old')
            self.assertEqual(list(Path(folder).iterdir()), [destination])
            accepted.assert_not_called()

    def test_failed_replacement_preserves_old_file_and_allows_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / 'icon.png'
            destination.write_bytes(b'old')
            window, accepted, failed, ready = Mock(), Mock(), Mock(), Mock()
            worker = IconWork(window, failed, Mock(), accepted, folder)
            worker.source = Image.new('RGBA', (12, 12), 'red')
            worker.export({}, destination, ready)
            worker.work.future.result(timeout=3)
            with patch('tg_ascii.custom_icon.os.replace', side_effect=OSError):
                window.after.call_args.args[1]()
            failed.assert_called_once()
            ready.assert_not_called()
            self.assertEqual(destination.read_bytes(), b'old')
            self.assertFalse(worker.exporting)
            self.assertTrue(worker.export({}, destination, ready))
            worker.work.future.result(timeout=3)
            window.after.call_args.args[1]()
            ready.assert_called_once()
            accepted.assert_not_called()
            worker.close()
            self.assertEqual(list(Path(folder).iterdir()), [destination])
            with Image.open(destination) as photo:
                self.assertEqual((photo.size, photo.mode), ((1024, 1024), 'RGBA'))
                self.assertFalse(photo.info)
