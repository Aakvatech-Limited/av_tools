"""Storage totals count one local file URL, not attachment rows."""

import frappe

from av_tools.pdf_optimizer.service import ORIGINAL, STATUS, require_manager


def rows():
	require_manager()
	f = frappe.qb.DocType("File")
	from frappe.query_builder.functions import Max

	return (
		frappe.qb.from_(f)
		.select(f.file_url, Max(f.file_size).as_("current_bytes"),
			Max(f[ORIGINAL]).as_("original_bytes"), Max(f[STATUS]).as_("status"))
		.where((f.is_folder == 0) & (f.file_url.like("/files/%.pdf") | f.file_url.like("/private/files/%.pdf")))
		.groupby(f.file_url).orderby(f.file_url).run(as_dict=True)
	)


def totals():
	data = rows()
	current = sum(row.current_bytes or 0 for row in data)
	original = sum(max(row.original_bytes or 0, row.current_bytes or 0) for row in data)
	return current, original


def card(value, fieldtype="Float"):
	return {"value": value, "fieldtype": fieldtype, "route": ["query-report", "PDF Optimization Register"]}


@frappe.whitelist()
def current_storage(*args, **kwargs):
	current, _ = totals()
	return card(round(current / 1048576, 2))


@frappe.whitelist()
def original_storage(*args, **kwargs):
	_, original = totals()
	return card(round(original / 1048576, 2))


@frappe.whitelist()
def storage_saved(*args, **kwargs):
	current, original = totals()
	return card(round((original - current) / 1048576, 2))


@frappe.whitelist()
def reduction(*args, **kwargs):
	current, original = totals()
	return card(round(100 * (original - current) / original, 2) if original else 0)


@frappe.whitelist()
def failed(*args, **kwargs):
	return card(sum(row.status == "Failed" for row in rows()), "Int")


@frappe.whitelist()
def status_chart(*args, **kwargs):
	data = rows()
	labels = ["Pending", "Optimized", "Skipped", "Failed", "Excluded"]
	return {"labels": labels,
		"datasets": [{"name": "PDFs", "values": [
			sum((row.status or "Pending") == label for row in data) for label in labels
		]}]}
