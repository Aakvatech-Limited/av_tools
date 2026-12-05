"""Opt-in tax defaults; native ERPNext remains responsible for calculations."""

import frappe
from erpnext.stock.get_item_details import _get_item_tax_map, get_item_tax_template
from frappe import _

SALES = ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice"]
PURCHASE = ["Supplier Quotation", "Purchase Order", "Purchase Receipt", "Purchase Invoice"]


def validate_policy(doc):
	for field in doc.meta.fields:
		if field.fieldtype != "Link" or not (field.options or "").endswith("Template"):
			continue
		value = doc.get(field.fieldname)
		if value:
			_validate_template(field.options, value, doc.company)


def _validate_template(doctype, name, company):
	template = frappe.get_cached_doc(doctype, name)
	if template.company != company or template.get("disabled"):
		frappe.throw(_("Tax template {0} is disabled or belongs to another company.").format(name))


def apply_tax_defaults(doc, method=None):
	if doc.docstatus != 0 or doc.get("is_return") or not doc.get("company"):
		return
	if doc.doctype not in SALES + PURCHASE:
		return
	if doc.get("default_item_tax_template"):
		_validate_template("Item Tax Template", doc.default_item_tax_template, doc.company)
	if not frappe.db.exists("Company Tax Policy", doc.company):
		return
	policy = frappe.get_cached_doc("Company Tax Policy", doc.company)
	if not policy.enable_automatic_tax_defaults:
		return
	selling = doc.doctype in SALES
	side = "sales" if selling else "purchase"
	party_field = "customer" if selling else "supplier"
	party = doc.get(party_field)
	if doc.doctype == "Quotation" and doc.get("quotation_to") == "Customer":
		party = doc.get("party_name")
	party_policy = None
	if party:
		party_policy = frappe.db.get_value(
			"Customer Tax Policy" if selling else "Supplier Tax Policy",
			{"company": doc.company, party_field: party, "enabled": 1},
			["default_item_tax_template", "taxes_and_charges_template"],
			as_dict=True,
		)
	default = (
		doc.get("default_item_tax_template")
		or (party_policy.default_item_tax_template if party_policy else None)
		or policy.get(side + "_default_item_tax_template")
		or frappe.get_cached_value("Company", doc.company, "default_item_tax_template")
	)
	if default:
		_validate_template("Item Tax Template", default, doc.company)
		if doc.meta.has_field("default_item_tax_template") and not doc.get("default_item_tax_template"):
			doc.default_item_tax_template = default
	tax_default = (party_policy.taxes_and_charges_template if party_policy else None) or policy.get(
		side + "_taxes_and_charges_template"
	)
	if tax_default and not doc.get("taxes_and_charges") and not doc.get("taxes"):
		tax_master_doctype = (
			"Sales Taxes and Charges Template" if selling else "Purchase Taxes and Charges Template"
		)
		_validate_template(tax_master_doctype, tax_default, doc.company)
		doc.taxes_and_charges = tax_default
		if hasattr(doc, "append_taxes_from_master"):
			doc.append_taxes_from_master(tax_master_doctype)
	for row in doc.get("items") or []:
		if not row.item_code or not row.meta.has_field("item_tax_template") or row.item_tax_template:
			continue
		ctx = {
			"item_code": row.item_code,
			"company": doc.company,
			"tax_category": doc.get("tax_category"),
			"posting_date": doc.get("posting_date"),
			"bill_date": doc.get("bill_date"),
			"transaction_date": doc.get("transaction_date"),
			"base_net_rate": row.get("base_net_rate") or row.get("base_rate") or 0,
		}
		template = get_item_tax_template(ctx) or default
		if template:
			_validate_template("Item Tax Template", template, doc.company)
			row.item_tax_template = template
			row.item_tax_rate = _get_item_tax_map(doc=doc, tax_template=template, as_json=True)


def _get_party_policy_meta(party_type):
	if party_type == "Customer":
		return "Customer Tax Policy", "customer"
	if party_type == "Supplier":
		return "Supplier Tax Policy", "supplier"
	frappe.throw(_("Invalid party type: {0}").format(party_type))


@frappe.whitelist()
def get_party_tax_policy(party_type, party, company):
	policy_dt, party_field = _get_party_policy_meta(party_type)
	frappe.has_permission(policy_dt, "read", throw=True)
	if not (party and company):
		return None
	return frappe.db.get_value(
		policy_dt,
		{"company": company, party_field: party},
		["name", "enabled", "default_item_tax_template", "taxes_and_charges_template", "remarks"],
		as_dict=True,
	)


@frappe.whitelist()
def save_party_tax_policy(
	party_type,
	party,
	company,
	enabled=1,
	default_item_tax_template=None,
	taxes_and_charges_template=None,
	remarks=None,
):
	policy_dt, party_field = _get_party_policy_meta(party_type)
	existing = frappe.db.get_value(policy_dt, {"company": company, party_field: party}, "name")
	if existing:
		doc = frappe.get_doc(policy_dt, existing)
		doc.check_permission("write")
	else:
		doc = frappe.new_doc(policy_dt)
		doc.company = company
		doc.set(party_field, party)
		doc.check_permission("create")

	doc.enabled = frappe.utils.cint(enabled)
	doc.default_item_tax_template = default_item_tax_template or None
	doc.taxes_and_charges_template = taxes_and_charges_template or None
	doc.remarks = remarks or None
	doc.save()
	return doc.name
