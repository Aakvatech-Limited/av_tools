"""Opt-in site-scoped worker and administrative actions."""

import fcntl
import hashlib
import json
import os
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

import frappe
from frappe import _
from frappe.utils import now_datetime

from av_tools.pdf_optimizer.engine import PRESETS, SkipPDF, digest, local_path, render

SETTINGS = "PDF Optimization Settings"
STATUS = "custom_pdf_optimization_status"
ORIGINAL = "custom_pdf_original_size"
STAMP = "custom_pdf_optimized_on"
REMARKS = "custom_pdf_optimization_remarks"
EXCLUDE = "custom_exclude_pdf_optimization"
TERMINAL = ("Optimized", "Skipped", "Failed", "Excluded")


def require_manager():
	frappe.only_for("System Manager")


def settings():
	return frappe.get_single(SETTINGS)


def enabled(config):
	return config.enabled and config.backup_confirmed


def validate_settings(config):
	for field, low, high in (
		("minimum_size_kb", 1, 1048576), ("minimum_savings_percent", 1, 99),
		("batch_size", 1, 25), ("timeout_seconds", 10, 120), ("frequency_hours", 1, 168),
	):
		if not low <= (config.get(field) or 0) <= high:
			frappe.throw(_("{0} must be between {1} and {2}").format(field, low, high))
	if config.quality not in PRESETS:
		frappe.throw(_("Invalid PDF compression quality"))
	if config.enabled and (not config.backup_confirmed or not shutil.which("gs")):
		frappe.throw(_("Confirm a current site and files backup and install Ghostscript before enabling."))


def recovery_dir():
	path = Path(frappe.get_site_path("private", "pdf_optimizer"))
	path.mkdir(mode=0o700, parents=True, exist_ok=True)
	return path


@contextmanager
def worker_lock(wait=False):
	with (recovery_dir() / "worker.lock").open("a") as lock:
		try:
			fcntl.flock(lock, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
		except BlockingIOError:
			yield False
			return
		try:
			yield True
		finally:
			fcntl.flock(lock, fcntl.LOCK_UN)


def rows_for(url, lock=False):
	return frappe.db.get_values(
		"File", filters={"file_url": url, "is_folder": 0},
		fieldname=["name", "file_url", "is_private", "file_size", "content_hash",
			"attached_to_doctype", "attached_to_name", STATUS, ORIGINAL, STAMP, REMARKS, EXCLUDE],
		order_by="name", for_update=lock, as_dict=True,
	)


def mark(rows, status, reason, **values):
	for row in rows:
		frappe.db.set_value("File", row.name, {
			STATUS: status, REMARKS: reason, STAMP: now_datetime(), **values,
		}, update_modified=False)
		frappe.clear_document_cache("File", row.name)


def candidates(config, limit, retry=False):
	f = frappe.qb.DocType("File")
	from frappe.query_builder.functions import Max
	from pypika import Order

	state = f[STATUS]
	criterion = state == "Failed" if retry else (
		state.isnull() | (state == "") | (state == "Pending")
	)
	return (
		frappe.qb.from_(f).select(f.file_url, Max(f.file_size).as_("file_size"))
		.where((f.is_folder == 0) & (f.file_size >= config.minimum_size_kb * 1024)
			& (f.file_url.like("/files/%.pdf") | f.file_url.like("/private/files/%.pdf"))
			& criterion)
		.groupby(f.file_url).orderby(Max(f.file_size), order=Order.desc)
		.orderby(f.file_url).limit(limit).run(as_dict=True)
	)


def journal_paths(url):
	key = hashlib.sha256(url.encode()).hexdigest()
	return recovery_dir() / (key + ".json"), recovery_dir() / (key + ".original")


def sync_dir(path):
	fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
	try:
		os.fsync(fd)
	finally:
		os.close(fd)


def sync_file(path):
	with path.open("rb") as stream:
		os.fsync(stream.fileno())


def recover():
	# Fail closed on unknown state; do not overwrite a file changed independently.
	for journal in recovery_dir().glob("*.json"):
		record = json.loads(journal.read_text())
		url = record["url"]
		expected, backup = journal_paths(url)
		if journal != expected or not backup.is_file():
			raise RuntimeError("Incomplete PDF recovery journal; administrator review required")
		path = local_path(frappe.get_site_path(), url)
		rows = rows_for(url, lock=True)
		current = digest(path)
		if rows and current == record["new"] and all(
			row.content_hash == current for row in rows
		):
			pass  # the replacement and database commit both succeeded
		elif rows and current in (record["old"], record["new"]) and all(
			row.content_hash == record["old"] for row in rows
		):
			if digest(backup) != record["old"]:
				raise RuntimeError("PDF recovery backup hash mismatch")
			if current != record["old"]:
				restore(path, backup)
		else:
			raise RuntimeError("Uncertain PDF recovery state; investigate before processing")
		frappe.db.commit()
		journal.unlink()
		sync_dir(journal.parent)
		backup.unlink()


def restore(path, backup):
	with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".pdf", delete=False) as stream:
		temp = Path(stream.name)
	try:
		shutil.copy2(backup, temp)
		sync_file(temp)
		os.replace(temp, path)
		sync_dir(path.parent)
	finally:
		temp.unlink(missing_ok=True)


def process(url, config, retry=False):
	rows = rows_for(url, lock=True)
	if not rows:
		return
	if any(row.get(EXCLUDE) for row in rows):
		mark(rows, "Excluded", "A shared File record is excluded")
		return
	terminal = next((row for row in rows if row.get(STATUS) in TERMINAL), None)
	if terminal and not (retry and terminal.get(STATUS) == "Failed"):
		# A newly created alias must not restart compression or inflate accounting.
		mark(rows, terminal.get(STATUS), terminal.get(REMARKS) or "",
			**{ORIGINAL: terminal.get(ORIGINAL)})
		return
	try:
		if frappe.get_hooks("write_file") or frappe.get_hooks("delete_file_data_content"):
			raise SkipPDF("Custom storage backend is not supported")
		path = local_path(frappe.get_site_path(), url)
		if path.stat().st_size < config.minimum_size_kb * 1024:
			raise SkipPDF("Below size threshold")
		if any(bool(row.is_private) != url.startswith("/private/") for row in rows):
			raise SkipPDF("Inconsistent shared-file privacy")
		for row in rows:
			if row.attached_to_doctype and row.attached_to_name:
				if frappe.get_meta(row.attached_to_doctype).get("protect_attached_files"):
					raise SkipPDF("Protected attachment")
		old_hash = digest(path)
		if any(row.content_hash != old_hash for row in rows):
			raise SkipPDF("Existing content hash mismatch")
		if frappe.db.exists("File", {"content_hash": old_hash, "file_url": ["!=", url]}):
			raise SkipPDF("Hash also references another physical file")
		with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".pdf", delete=False) as output:
			target = Path(output.name)
		try:
			old, new = render(path, target, config.quality, config.timeout_seconds,
				config.minimum_savings_percent)
			new_hash = digest(target)
			if frappe.db.exists("File", {"content_hash": new_hash, "file_url": ["!=", url]}):
				raise SkipPDF("Optimized hash already references another file")
			if digest(path) != old_hash:
				raise SkipPDF("Source changed during compression")
			shutil.copymode(path, target)
			sync_file(target)
			journal, backup = journal_paths(url)
			shutil.copy2(path, backup)
			sync_file(backup)
			journal_tmp = journal.with_suffix(".tmp")
			journal_tmp.write_text(json.dumps({"url": url, "old": old_hash, "new": new_hash}))
			sync_file(journal_tmp)
			os.replace(journal_tmp, journal)
			sync_dir(journal.parent)
			os.replace(target, path)
			sync_dir(path.parent)
			mark(rows, "Optimized", "Compressed and validated", file_size=new,
				content_hash=new_hash, **{ORIGINAL: old})
			frappe.db.commit()
			journal.unlink()
			sync_dir(journal.parent)
			backup.unlink()
		finally:
			target.unlink(missing_ok=True)
	except SkipPDF as exc:
		mark(rows, "Skipped", str(exc))


def run_batch(urls=None, retry=False, automatic=False, limit=None):
	config = settings()
	if not enabled(config):
		return
	with worker_lock(wait=True) as acquired:
		if not acquired:
			# Let the job fail visibly; manual actions may be requeued.
			frappe.throw(_("A PDF optimization batch is already running. Retry later."))
		recover()
		if not shutil.which("gs"):
			frappe.throw(_("Ghostscript unavailable; rebuild the bench."))
		if automatic and not config.optimize_existing:
			return
		limit = min(config.batch_size, limit or config.batch_size)
		if urls is None:
			urls = [row.file_url for row in candidates(config, limit, retry)]
		for url in urls[:limit]:
			if not enabled(settings()):
				break
			try:
				process(url, config, retry)
				frappe.db.commit()
			except Exception:
				frappe.db.rollback()
				recover()
				remaining = rows_for(url, lock=True)
				if not any(row.get(STATUS) == "Optimized" for row in remaining):
					mark(remaining, "Failed", "Optimization failed; see Error Log")
				frappe.db.commit()
				frappe.log_error(title="PDF optimization failed")
		frappe.logger().info("PDF optimization batch finished")
		if automatic:
			frappe.db.set_single_value(SETTINGS, "last_scheduled_run", now_datetime())
			frappe.db.commit()


def queue(urls=None, retry=False, automatic=False, limit=None):
	config = settings()
	if not enabled(config):
		frappe.throw(_("Enable PDF Optimization and confirm a backup first."))
	return frappe.enqueue(
		"av_tools.pdf_optimizer.service.run_batch", queue="long",
		timeout=600 + config.batch_size * (config.timeout_seconds + 30),
		enqueue_after_commit=True, urls=urls, retry=retry, automatic=automatic, limit=limit,
	)


def enqueue_new_pdf(doc, method=None):
	if not frappe.db.exists("DocType", SETTINGS):
		return
	if doc.is_folder or not doc.file_url or not doc.file_url.lower().endswith(".pdf"):
		return
	config = settings()
	if enabled(config) and config.optimize_new and (doc.file_size or 0) >= config.minimum_size_kb * 1024:
		if doc.file_url.startswith(("/files/", "/private/files/")):
			# Defer queueing through the upload transaction; one unique job per uploaded URL.
			frappe.enqueue(
				"av_tools.pdf_optimizer.service.run_batch", queue="long",
				timeout=600 + config.batch_size * (config.timeout_seconds + 30), enqueue_after_commit=True,
				job_id="pdf-opt-" + hashlib.sha256(doc.file_url.encode()).hexdigest(),
				deduplicate=True, urls=[doc.file_url],
			)


def enqueue_batch():
	if not frappe.db.exists("DocType", SETTINGS):
		return
	config = settings()
	if not enabled(config) or not config.optimize_existing:
		return
	if config.last_scheduled_run and (
		now_datetime() - frappe.utils.get_datetime(config.last_scheduled_run)
	).total_seconds() < config.frequency_hours * 3600:
		return
	frappe.enqueue(
		"av_tools.pdf_optimizer.service.run_batch", queue="long",
		timeout=600 + config.batch_size * (config.timeout_seconds + 30),
		job_id="pdf-optimization-scheduled", deduplicate=True, automatic=True,
	)


@frappe.whitelist()
def preview():
	require_manager()
	return candidates(settings(), settings().batch_size)


@frappe.whitelist(methods=["POST"])
def start_batch(retry=False):
	require_manager()
	queue(retry=bool(int(retry)))


@frappe.whitelist(methods=["POST"])
def optimize_selected(names, retry=False):
	require_manager()
	names = frappe.parse_json(names)
	config = settings()
	if not isinstance(names, list) or not names or len(names) > config.batch_size:
		frappe.throw(_("Select between 1 and the configured batch size of File records."))
	urls = []
	for name in names:
		doc = frappe.get_doc("File", name)
		doc.check_permission("read")
		if not doc.is_folder and doc.file_url and doc.file_url.lower().endswith(".pdf"):
			if doc.file_url.startswith(("/files/", "/private/files/")) and doc.file_url not in urls:
				urls.append(doc.file_url)
	if not urls:
		frappe.throw(_("No supported local PDFs selected."))
	queue(urls, retry=bool(int(retry)))

def preserve_tracking(doc, method=None):
	if not frappe.get_meta("File").has_field(STATUS):
		return
	previous = doc.get_doc_before_save()
	for field in (STATUS, ORIGINAL, STAMP, REMARKS, EXCLUDE):
		doc.set(field, previous.get(field) if previous else None)
	if not previous and doc.file_url and doc.content_hash:
		for row in rows_for(doc.file_url):
			if row.content_hash == doc.content_hash and row.get(STATUS) in TERMINAL:
				for field in (STATUS, ORIGINAL, STAMP, REMARKS):
					doc.set(field, row.get(field))
				break


@frappe.whitelist(methods=["POST"])
def exclude_file(name, exclude=1):
	require_manager()
	doc = frappe.get_doc("File", name)
	doc.check_permission("write")
	if doc.is_folder or not doc.file_url or not doc.file_url.lower().endswith(".pdf"):
		frappe.throw(_("Select a PDF attachment."))
	with worker_lock() as acquired:
		if not acquired:
			frappe.throw(_("Wait until the active PDF batch finishes."))
		rows = rows_for(doc.file_url, lock=True)
		frappe.db.set_value("File", name, EXCLUDE, int(bool(int(exclude))))
		if int(exclude):
			mark(rows, "Excluded", "A shared File record is excluded")
		elif not any(row.get(EXCLUDE) for row in rows if row.name != name):
			for row in rows:
				if row.get(STATUS) == "Excluded":
					frappe.db.set_value("File", row.name, STATUS,
						"Optimized" if row.get(ORIGINAL) else "Pending")
		frappe.db.commit()
