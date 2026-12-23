import frappe
from frappe import _
from frappe.utils import flt

from av_tools.weigh_bridge.pricing import calculate_ticket_prices, get_ticket_order, resolve_order_rows
from av_tools.weigh_bridge.validation import (
	get_invoice_ticket_names,
	get_original_invoice,
	is_credit_note,
)

ALLOWED_REFERENCE_DOCTYPES = {
	"Sales Invoice",
	"Delivery Note",
	"Sales Order",
	"Purchase Order",
	"Purchase Invoice",
	"Purchase Receipt",
}

ALLOWED_TARGETS_BY_SOURCE = {
	"Sales Order": {"Sales Invoice"},
	"Delivery Note": {"Sales Invoice"},
	"Purchase Order": {"Purchase Invoice"},
	"Purchase Receipt": {"Purchase Invoice"},
}


def _get_settings():
	settings = frappe.get_single("Weighbridge Settings")
	if not settings.enabled:
		frappe.throw(_("Weighbridge Settings is disabled."))
	if not settings.read_weight_url:
		frappe.throw(_("Read Weight URL is required in Weighbridge Settings."))
	return settings


@frappe.whitelist()
def get_uom_conversion_factor(from_uom: str, to_uom: str):
	"""Return multiplier to convert qty in from_uom -> to_uom.

	Uses ERPNext UOM Conversion Factor rules (direct, inverse, intermediate).
	"""
	from_uom = (from_uom or "").strip()
	to_uom = (to_uom or "").strip()
	if not from_uom or not to_uom:
		frappe.throw(_("From UOM and To UOM are required."))
	if from_uom == to_uom:
		return {"conversion_factor": 1.0}

	from erpnext.stock.doctype.item.item import get_uom_conv_factor

	return {"conversion_factor": flt(get_uom_conv_factor(from_uom, to_uom))}


def _apply_ticket_items_to_target(target_doc, ticket_doc):
	"""Mutate target_doc.items to match ticket items (item_code + qty + uom),
	while preserving other mapped fields on existing rows.
	"""

	ticket_items = ticket_doc.get("items") or []
	if not ticket_items:
		frappe.throw(_("Selected Weighbridge Ticket has no items."))

	order_rows = {}
	if ticket_doc.document_type == "Sales Order" and ticket_doc.document_reference:
		order = get_ticket_order(ticket_doc)
		order_rows = {source.name: row for row, source in resolve_order_rows(ticket_doc, order)}

	ticket_by_item_code = {}
	for row in ticket_items:
		item_code = (row.get("item_code") or "").strip()
		if not item_code:
			continue
		ticket_by_item_code.setdefault(item_code, []).append(row)

	settings = frappe.get_single("Weighbridge Settings")
	allowed_transport_items = {
		(row.item_code or "").strip()
		for row in (settings.get("transport_items") or [])
		if row.get("item_code")
	}

	kept_rows = []
	for row in target_doc.get("items") or []:
		item_code = (row.get("item_code") or "").strip()
		matches = ticket_by_item_code.get(item_code) if item_code else None
		if order_rows:
			linked = order_rows.get(row.get("so_detail"))
			matches = [linked] if linked and linked in (matches or []) else None
		if not matches:
			if item_code:
				is_stock_item = frappe.db.get_value("Item", item_code, "is_stock_item")
				if not is_stock_item and item_code in allowed_transport_items:
					kept_rows.append(row)
			continue

		ticket_row = matches[0]
		ticket_by_item_code[item_code].remove(ticket_row)
		if flt(ticket_row.get("qty_in_kg")):
			# Convert from kg to the row's existing uom (keep uom to satisfy previous-doc validation).
			if row.get("uom") and row.uom.lower() != "kg":
				from erpnext.stock.doctype.item.item import get_uom_conv_factor

				row.qty = flt(ticket_row.get("qty_in_kg")) * flt(get_uom_conv_factor("Kg", row.uom))
			else:
				row.qty = flt(ticket_row.get("qty_in_kg"))
		elif ticket_row.get("qty") is not None:
			row.qty = flt(ticket_row.get("qty"))

		if ticket_row.get("description"):
			row.description = ticket_row.get("description")

		# Optional sales order link fields (present on some sales doctypes).
		if ticket_row.get("sales_order") and hasattr(row, "sales_order"):
			row.sales_order = ticket_row.get("sales_order")
		if ticket_row.get("so_detail") and hasattr(row, "so_detail"):
			row.so_detail = ticket_row.get("so_detail")

		if row.meta.has_field("weighbridge_ticket"):
			row.weighbridge_ticket = ticket_doc.name

		kept_rows.append(row)

	# An order row omitted by ERPNext (e.g. fully billed) must not become an unlinked,
	# Price List-priced invoice row.
	if order_rows and any(ticket_by_item_code.values()):
		frappe.throw(_("Some Sales Order items on the ticket cannot be mapped to the invoice."))

	# Add remaining ticket items that didn't exist on mapped target.
	for pending_rows in ticket_by_item_code.values():
		for ticket_row in pending_rows or []:
			child = target_doc.append("items", {})
			child.item_code = ticket_row.get("item_code")
			if ticket_row.get("item_name"):
				child.item_name = ticket_row.get("item_name")
			if ticket_row.get("description"):
				child.description = ticket_row.get("description")
			# For non-mapped adds (direct from ticket), exactly copy the ticket's qty and uom
			if ticket_row.get("uom"):
				child.uom = ticket_row.get("uom")

			if flt(ticket_row.get("qty")):
				child.qty = flt(ticket_row.get("qty"))
			elif flt(ticket_row.get("qty_in_kg")):
				child.qty = flt(ticket_row.get("qty_in_kg"))
			if ticket_row.get("sales_order") and hasattr(child, "sales_order"):
				child.sales_order = ticket_row.get("sales_order")
			if ticket_row.get("so_detail") and hasattr(child, "so_detail"):
				child.so_detail = ticket_row.get("so_detail")

			if child.meta.has_field("weighbridge_ticket"):
				child.weighbridge_ticket = ticket_doc.name

			from erpnext.stock.get_item_details import get_item_details

			args = frappe._dict(
				{
					"item_code": child.item_code,
					"company": target_doc.company,
					"customer": target_doc.get("customer"),
					"supplier": target_doc.get("supplier"),
					"doctype": target_doc.doctype,
					"name": target_doc.name,
					"qty": child.qty,
					"uom": child.uom,
					"price_list": target_doc.get("selling_price_list") or target_doc.get("buying_price_list"),
					"currency": target_doc.get("currency"),
				}
			)

			details = get_item_details(args, target_doc)
			for k, v in details.items():
				if child.meta.has_field(k) and not child.get(k):
					child.set(k, v)

			kept_rows.append(child)

	target_doc.set("items", kept_rows)


@frappe.whitelist()
def make_target_from_ticket(source_name: str):
	"""Create a mapped target document from a submitted Weighbridge Ticket.

	Uses standard ERPNext mapper methods to pull all defaults, then overrides only
	ticket-controlled fields (items qty/uom + links), preserving everything else.
	"""

	args = getattr(frappe.flags, "args", None) or {}
	target_doctype = (args.get("target_doctype") or "").strip()
	if not target_doctype:
		frappe.throw(_("Target Doctype is required."))

	ticket = frappe.get_doc("Weighbridge Ticket", source_name)
	ticket.check_permission("read")
	if ticket.docstatus != 1:
		frappe.throw(_("Weighbridge Ticket must be submitted."))

	source_type = ticket.document_type
	source_name = ticket.document_reference

	target = None
	if source_type and source_name:
		if source_type == "Sales Order" and target_doctype == "Sales Invoice":
			from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice

			target = make_sales_invoice(source_name)
		elif source_type == "Delivery Note" and target_doctype == "Sales Invoice":
			from erpnext.stock.doctype.delivery_note.delivery_note import make_sales_invoice

			target = make_sales_invoice(source_name)
		elif source_type == "Purchase Order" and target_doctype == "Purchase Invoice":
			from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_invoice

			target = make_purchase_invoice(source_name)
		elif source_type == "Purchase Receipt" and target_doctype == "Purchase Invoice":
			from erpnext.stock.doctype.purchase_receipt.purchase_receipt import make_purchase_invoice

			target = make_purchase_invoice(source_name)
		else:
			frappe.throw(_("Unsupported mapping: {0} -> {1}").format(source_type, target_doctype))
	else:
		# Create directly from Weighbridge Ticket without a source document
		target = frappe.new_doc(target_doctype)
		if ticket.company and target.meta.has_field("company"):
			target.company = ticket.company
		if ticket.customer and target.meta.has_field("customer"):
			target.customer = ticket.customer
		if ticket.supplier and target.meta.has_field("supplier"):
			target.supplier = ticket.supplier

	# Link ticket so existing validation + UI continue to work.
	if target.meta.has_field("weighbridge_ticket"):
		target.weighbridge_ticket = ticket.name

	# Prefer ticket posting date/time when target supports them.
	if ticket.get("posting_date") and target.meta.has_field("posting_date"):
		target.posting_date = ticket.posting_date
	if ticket.get("posting_time") and target.meta.has_field("posting_time"):
		target.posting_time = ticket.posting_time
	if target.meta.has_field("set_posting_time"):
		target.set_posting_time = 1

	_apply_ticket_items_to_target(target, ticket)

	# Re-apply document defaults after qty changes.
	target.flags.ignore_permissions = True
	target.run_method("set_missing_values")

	if target.doctype == "Sales Invoice" and target.get("customer") and not target.get("debit_to"):
		from erpnext.accounts.party import get_party_account

		target.debit_to = get_party_account("Customer", target.customer, target.company)

	if target.doctype == "Purchase Invoice" and target.get("supplier") and not target.get("credit_to"):
		from erpnext.accounts.party import get_party_account

		target.credit_to = get_party_account("Supplier", target.supplier, target.company)

	if target.doctype == "Sales Invoice":
		target.run_method("set_po_nos")
		if source_type == "Sales Order" and source_name:
			order = get_ticket_order(ticket)
			sources = {row.name: row for row in order.items}
			for row in target.items:
				if row.get("weighbridge_ticket") != ticket.name:
					continue
				source = sources.get(row.get("so_detail"))
				if not source:
					frappe.throw(_("A ticket-controlled invoice row is missing its Sales Order Item."))
				# Keep the original pricing block, including zero rate, discount and margin.
				for field in (
					"price_list_rate",
					"rate",
					"discount_percentage",
					"discount_amount",
					"margin_type",
					"margin_rate_or_amount",
					"rate_with_margin",
					"pricing_rules",
				):
					if row.meta.has_field(field):
						row.set(field, source.get(field))
	target.run_method("calculate_taxes_and_totals")

	return target


@frappe.whitelist()
def read_weight(mode: str | None = None):
	settings = _get_settings()
	return {
		"read_weight_url": settings.read_weight_url,
		"mode": mode,
	}


@frappe.whitelist()
def get_gateway_payload():
	settings = _get_settings()
	return {
		"read_weight_url": settings.read_weight_url,
		"timeout_seconds": settings.timeout_seconds,
	}


@frappe.whitelist()
def get_reference_items(document_type: str | None = None, document_reference: str | None = None):
	if not document_type or not document_reference:
		frappe.throw(_("Document Type and Document Reference are required."))

	if document_type not in ALLOWED_REFERENCE_DOCTYPES:
		frappe.throw(_("Unsupported reference doctype: {0}").format(document_type))

	doc = frappe.get_doc(document_type, document_reference)
	doc.check_permission("read")

	if doc.meta.is_submittable and doc.docstatus == 2:
		frappe.throw(_("{0} {1} is Cancelled.").format(document_type, document_reference))

	items = []
	for row in doc.get("items") or []:
		if not row.item_code:
			continue

		is_stock_item = frappe.db.get_value("Item", row.item_code, "is_stock_item")
		if not is_stock_item:
			continue

		items.append(
			{
				"item_code": row.item_code,
				"item_name": row.get("item_name"),
				"description": row.get("description"),
				"uom": row.get("uom"),
				"so_detail": row.name if document_type == "Sales Order" else None,
			}
		)

	return {
		"items": items,
		"company": doc.get("company"),
		"customer": doc.get("customer"),
		"supplier": doc.get("supplier"),
	}


@frappe.whitelist()
def get_ticket_items(ticket: str, doctype: str | None = None, document_name: str | None = None):
	if not ticket:
		frappe.throw(_("Weighbridge Ticket is required."))

	doc = frappe.get_doc("Weighbridge Ticket", ticket)
	doc.check_permission("read")
	# A saved Credit Note can inspect an inherited ticket, but must never
	# claim it or return positive weighed quantities for re-mapping.
	if doctype == "Sales Invoice" and document_name and frappe.db.exists(doctype, document_name):
		invoice = frappe.get_doc(doctype, document_name)
		invoice.check_permission("read")
		if is_credit_note(invoice):
			original = get_original_invoice(invoice)
			if ticket not in get_invoice_ticket_names(original):
				frappe.throw(_("The Weighbridge Ticket is not linked to the original Sales Invoice."))
			return {
				"reference_only": True,
				"items": [],
				"target_document_type": doc.target_document_type,
				"target_document_reference": doc.target_document_reference,
			}

	if doc.docstatus != 1:
		frappe.throw(_("Weighbridge Ticket must be submitted."))

	is_source_request = (
		doctype and document_name and doc.document_type == doctype and doc.document_reference == document_name
	)

	if doctype and doc.document_type == doctype and not is_source_request:
		frappe.throw(
			f"Cannot use Weighbridge Ticket {doc.name} from {doc.document_type} as target {doctype}."
		)

	if doctype and doc.target_document_type and doc.target_document_type != doctype and not is_source_request:
		frappe.throw(_("Weighbridge Ticket target document type does not match."))
	if (
		document_name
		and doc.target_document_reference
		and doc.target_document_reference != document_name
		and not is_source_request
	):
		frappe.throw(_("Weighbridge Ticket belongs to another document."))

	so_name = None
	so_details = {}
	if doc.document_type == "Sales Order" and doc.document_reference:
		so = get_ticket_order(doc)
		so_name = so.name
		so_details = {row.name: source for row, source in resolve_order_rows(doc, so)}

	if document_name and doctype and frappe.db.exists(doctype, document_name) and not is_source_request:
		if doc.document_type:
			allowed_targets = ALLOWED_TARGETS_BY_SOURCE.get(doc.document_type, set())
			if doctype not in allowed_targets:
				frappe.throw(
					f"Weighbridge source {doc.document_type} can only create: {', '.join(sorted(allowed_targets)) or 'None'}."
				)

		frappe.db.set_value(
			"Weighbridge Ticket",
			doc.name,
			{
				"target_document_type": doctype,
				"target_document_reference": document_name,
			},
			update_modified=True,
		)
		doc.target_document_type = doctype
		doc.target_document_reference = document_name

	items = []
	for row in doc.items or []:
		item_code = row.item_code
		if not item_code:
			continue
		item = {
			"item_code": item_code,
			"item_name": row.item_name,
			"description": row.description,
			"qty": row.qty,
			"uom": row.uom,
		}
		if so_name:
			item["sales_order"] = so_name
			item["so_detail"] = so_details[row.name].name
		items.append(item)

	return {
		"items": items,
		"document_type": doc.document_type,
		"document_reference": doc.document_reference,
		"target_document_type": doc.target_document_type,
		"target_document_reference": doc.target_document_reference,
		"company": doc.company,
		"customer": doc.customer,
		"supplier": doc.supplier,
		"posting_date": doc.posting_date,
		"posting_time": doc.posting_time,
		"tare_weight": doc.tare_weight,
		"gross_weight": doc.gross_weight,
		"net_weight": doc.net_weight,
	}


@frappe.whitelist()
def create_weighbridge_ticket(source_name: str, source_doctype: str):
	if not source_name or not source_doctype:
		frappe.throw(_("Source Name and Doctype are required."))

	if source_doctype not in ALLOWED_REFERENCE_DOCTYPES:
		frappe.throw(_("Unsupported source doctype: {0}").format(source_doctype))
	doc = frappe.get_doc(source_doctype, source_name)
	doc.check_permission("read")

	if is_credit_note(doc):
		frappe.throw(_("Credit Notes retain the original Weighbridge Ticket; they cannot create a new ticket."))

	ticket = frappe.new_doc("Weighbridge Ticket")
	ticket.document_type = source_doctype
	ticket.document_reference = source_name
	ticket.company = doc.get("company")

	if source_doctype in ["Sales Order", "Sales Invoice", "Delivery Note"]:
		ticket.customer = doc.get("customer")
	else:
		ticket.supplier = doc.get("supplier")

	for row in doc.get("items") or []:
		if not row.item_code:
			continue

		is_stock_item = frappe.db.get_value("Item", row.item_code, "is_stock_item")
		if not is_stock_item:
			continue

		child = ticket.append("items", {})
		child.item_code = row.item_code
		child.item_name = row.get("item_name")
		child.description = row.get("description")
		child.uom = row.get("uom")
		if source_doctype == "Sales Order":
			child.so_detail = row.name

	ticket.insert(ignore_permissions=True)
	return ticket.name


@frappe.whitelist()
def preview_ticket_prices(ticket: str):
	data = frappe.parse_json(ticket)
	if data.get("doctype") != "Weighbridge Ticket":
		frappe.throw(_("Only Weighbridge Ticket pricing is supported."))
	doc = frappe.get_doc(data)
	if doc.name and frappe.db.exists("Weighbridge Ticket", doc.name):
		saved = frappe.get_doc("Weighbridge Ticket", doc.name)
		saved.check_permission("write")
		if saved.docstatus != 0:
			frappe.throw(_("Only draft tickets can be priced."))
	else:
		doc.check_permission("create")
	doc.check_permission("write" if not doc.is_new() else "create")
	if not frappe.get_single("Weighbridge Settings").get("enable_ticket_pricing"):
		return {"enabled": False}
	if doc.company:
		frappe.get_doc("Company", doc.company).check_permission("read")
	if doc.customer:
		frappe.get_doc("Customer", doc.customer).check_permission("read")
	return calculate_ticket_prices(doc)
