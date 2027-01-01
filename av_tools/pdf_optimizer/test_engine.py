import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject

from av_tools.pdf_optimizer.engine import SkipPDF, digest, inspect_pdf, local_path, render


class TestPDFEngine(unittest.TestCase):
	def test_pdf_read_and_encryption(self):
		with tempfile.TemporaryDirectory() as directory:
			path = Path(directory) / "one.pdf"
			writer = PdfWriter()
			writer.add_blank_page(width=200, height=200)
			writer.write(path)
			self.assertEqual(inspect_pdf(path), 1)
			self.assertEqual(len(digest(path)), 32)
			writer.encrypt("secret")
			writer.write(path)
			with self.assertRaises(SkipPDF):
				inspect_pdf(path)

	def test_path_boundary(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory) / "private" / "files"
			root.mkdir(parents=True)
			path = root / "one.pdf"
			path.write_bytes(b"test")
			self.assertEqual(local_path(directory, "/private/files/one.pdf"), path)
			for url in ("https://example.org/a.pdf", "/private/files/../one.pdf", "/files/no.pdf"):
				with self.assertRaises(SkipPDF):
					local_path(directory, url)

	def test_insufficient_savings_leaves_source(self):
		with tempfile.TemporaryDirectory() as directory:
			source = Path(directory) / "source.pdf"
			target = Path(directory) / "target.pdf"
			source.write_bytes(b"x" * 100)
			target.write_bytes(b"x" * 90)
			with patch("av_tools.pdf_optimizer.engine.inspect_pdf", return_value=1), patch(
				"av_tools.pdf_optimizer.engine.shutil.which", return_value="/usr/bin/gs"
			), patch("av_tools.pdf_optimizer.engine.subprocess.run") as run:
				run.return_value.returncode = 0
				with self.assertRaises(SkipPDF):
					render(source, target, "Balanced", 10, 15)
			self.assertEqual(source.stat().st_size, 100)

	@unittest.skipUnless(shutil.which("gs"), "Ghostscript unavailable")
	def test_real_ghostscript_preserves_page_count(self):
		with tempfile.TemporaryDirectory() as directory:
			source = Path(directory) / "source.pdf"
			target = Path(directory) / "target.pdf"
			writer = PdfWriter()
			page = writer.add_blank_page(width=200, height=200)
			content = DecodedStreamObject()
			content.set_data(b"% comment padding\n" * 25000 + b"0 0 10 10 re S")
			page[NameObject("/Contents")] = writer._add_object(content)
			writer.write(source)
			old, new = render(source, target, "Balanced", 30, 15)
			self.assertLess(new, old * 0.85)
			self.assertEqual(inspect_pdf(target), 1)
