"""Install the Demo16 IFRS 18 template without changing any existing records."""

import json
from pathlib import Path

import frappe

DATA_PATH = Path(__file__).with_name("ifrs18_financial_report_template.json")


def load_configuration():
	return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def _schema_available(config):
	required = {
		"Account": {"account_category", "root_type"},
		"Account Category": set(config["categories"][0]),
		"Financial Report Template": set(config["template"]),
		"Financial Report Row": set(config["template"]["rows"][0]),
	}
	for doctype, fields in required.items():
		if not frappe.db.exists("DocType", doctype):
			return False
		meta = frappe.get_meta(doctype)
		if not all(meta.has_field(field) for field in fields):
			return False

	template_meta = frappe.get_meta("Financial Report Template")
	return (
		template_meta.get_field("rows").options == "Financial Report Row"
		and config["template"]["report_type"]
		in (template_meta.get_field("report_type").options or "").splitlines()
	)


def execute():
	"""Create missing records only, using native DocType validation.

	The install patch runner also invokes this post-model-sync patch on fresh
	installations. The after_migrate hook retries on sites whose ERPNext schema
	was previously unavailable. Frappe owns the surrounding transaction.
	"""
	config = load_configuration()
	if not _schema_available(config):
		frappe.logger("av_tools").warning(
			"IFRS 18 template skipped: compatible ERPNext financial report schema not available."
		)
		return

	for category in config["categories"]:
		if not frappe.db.exists("Account Category", category["account_category_name"]):
			frappe.get_doc({"doctype": "Account Category", **category}).insert(ignore_permissions=True)

	template = config["template"]
	if not frappe.db.exists("Financial Report Template", template["template_name"]):
		frappe.get_doc({"doctype": "Financial Report Template", **template}).insert(ignore_permissions=True)
