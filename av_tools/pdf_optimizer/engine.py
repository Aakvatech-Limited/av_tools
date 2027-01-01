"""Filesystem and PDF checks, independent of the Frappe request lifecycle."""

import hashlib
import os
import shutil
import subprocess
from pathlib import Path

from pypdf import PdfReader

PRESETS = {"Screen": "/screen", "Balanced": "/ebook", "Print": "/printer", "Prepress": "/prepress"}


class SkipPDF(Exception):
	pass


def digest(path):
	with Path(path).open("rb") as stream:
		hasher = hashlib.md5(usedforsecurity=False)
		for chunk in iter(lambda: stream.read(1024 * 1024), b""):
			hasher.update(chunk)
		return hasher.hexdigest()


def local_path(site, url):
	for prefix, directory in (("/private/files/", "private"), ("/files/", "public")):
		if url.startswith(prefix):
			name = url[len(prefix):]
			if not name or "/" in name or name in (".", "..") or not name.lower().endswith(".pdf"):
				break
			root = Path(site, directory, "files").resolve()
			path = root / name
			if path.is_symlink() or path.resolve().parent != root:
				break
			if not path.is_file() or path.stat().st_nlink != 1:
				raise SkipPDF("Missing or hard-linked local file")
			return path
	raise SkipPDF("Unsupported file storage or path")


def inspect_pdf(path):
	with Path(path).open("rb") as stream:
		reader = PdfReader(stream, strict=True)
		if reader.is_encrypted:
			raise SkipPDF("Encrypted PDF")
		root = reader.trailer["/Root"]
		# Conservative: signatures, forms, portfolios, attachments and annotations
		# may be changed or removed by pdfwrite, even when pages remain readable.
		if any(key in root for key in ("/Perms", "/AcroForm", "/Collection", "/Names", "/OpenAction", "/AA")):
			raise SkipPDF("Signed or interactive PDF")
		count = len(reader.pages)
		if not count:
			raise SkipPDF("Empty PDF")
		for page in reader.pages:
			if page.get("/Annots") or page.get("/AA"):
				raise SkipPDF("PDF contains annotations or actions")
			# Decode content streams to detect malformed output.
			if contents := page.get_contents():
				contents.get_data()
		return count


def render(source, target, quality, timeout, minimum_savings):
	pages = inspect_pdf(source)
	binary = shutil.which("gs")
	if not binary:
		raise RuntimeError("Ghostscript unavailable; rebuild the bench")
	result = subprocess.run(
		[binary, "-dSAFER", "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.4",
		 f"-dPDFSETTINGS={PRESETS[quality]}", "-dNOPAUSE", "-dBATCH", "-dQUIET",
		 "-dPDFSTOPONERROR", f"-sOutputFile={target}", "-f", str(source)],
		capture_output=True, timeout=timeout, check=False,
	)
	if result.returncode:
		raise RuntimeError("Ghostscript could not process PDF")
	old, new = source.stat().st_size, target.stat().st_size
	if not new or new >= old or new * 100 > old * (100 - minimum_savings):
		raise SkipPDF("Insufficient size reduction")
	if inspect_pdf(target) != pages:
		raise RuntimeError("Output page count changed")
	return old, new
