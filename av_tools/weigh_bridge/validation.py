import frappe
from frappe import _
from frappe.utils import flt

from av_tools.weigh_bridge.pricing import get_ticket_order, order_rate, resolve_order_rows


def _get_qty_by_item(rows):
	qty_by_item = {}
	for row in rows or []:
		item_code = (row.get("item_code") or "").strip()
		if not item_code:
			continue
		qty_by_item[item_code] = qty_by_item.get(item_code, 0) + flt(row.get("qty"))
	return qty_by_item


def is_credit_note(doc):
	return doc.doctype == "Sales Invoice" and bool(doc.get("is_return"))


def get_original_invoice(doc):
	if not doc.get("return_against"):
		frappe.throw(_("A Credit Note with a Weighbridge Ticket must reference the original Sales Invoice."))
	original = frappe.get_doc("Sales Invoice", doc.return_against)
	original.check_permission("read")
	if (
		original.docstatus != 1
		or original.get("is_return")
		or original.company != doc.company
		or original.customer != doc.customer
	):
		frappe.throw(_("The original Sales Invoice must be submitted and match the Credit Note company and customer."))
	return original


def get_invoice_ticket_names(doc):
	names = {row.get("weighbridge_ticket") for row in doc.get("items") or []}
	names.add(doc.get("weighbridge_ticket"))
	return names - {None, ""}


def validate_credit_note_tickets(doc, original):
	"""Credit Notes inherit references, not a new allocation of weighed quantities."""
	allowed = get_invoice_ticket_names(original)
	if doc.get("weighbridge_ticket") and doc.weighbridge_ticket not in allowed:
		frappe.throw(_("The Weighbridge Ticket is not linked to the original Sales Invoice."))

	original_rows = {row.name: row for row in original.get("items") or []}
	for row in doc.get("items") or []:
		ticket = row.get("weighbridge_ticket")
		if not ticket:
			continue
		source = original_rows.get(row.get("sales_invoice_item"))
		if not source or source.item_code != row.item_code or source.get("weighbridge_ticket") != ticket:
			frappe.throw(
				_("Row {0}: the Weighbridge Ticket must match the original Sales Invoice Item.").format(row.idx)
			)


def validate_weighbridge_ticket(doc, method=None):
	"""Validate ticket-controlled item rows without restricting other document items."""
	header_ticket = doc.get("weighbridge_ticket")
	linked_rows = [row for row in doc.get("items") or [] if row.get("weighbridge_ticket")]
	ticket_names = {row.get("weighbridge_ticket") for row in linked_rows}
	if header_ticket:
		ticket_names.add(header_ticket)
	if not ticket_names:
		return

	if is_credit_note(doc):
		validate_credit_note_tickets(doc, get_original_invoice(doc))
		return

	for ticket_name in ticket_names:
		ticket = frappe.get_doc("Weighbridge Ticket", ticket_name)
		if ticket.docstatus != 1:
			frappe.throw(f"Weighbridge Ticket {ticket_name} must be submitted.")

		is_source_doc = (
			ticket.get("document_type") == doc.doctype
			and ticket.get("document_reference") == doc.name
		)
		if ticket.get("document_type") == doc.doctype and not is_source_doc:
			frappe.throw(
				f"Cannot use Weighbridge Ticket {ticket_name} from {ticket.document_type} as target {doc.doctype}."
			)
		if ticket.get("target_document_type") and not is_source_doc:
			if ticket.target_document_type != doc.doctype:
				frappe.throw(f"Weighbridge Ticket {ticket_name} has a different target document type.")
		if (
			not doc.get("__islocal")
			and ticket.get("target_document_type") == doc.doctype
			and ticket.get("target_document_reference")
			and ticket.target_document_reference != doc.name
		):
			frappe.throw(f"Weighbridge Ticket {ticket_name} belongs to another document.")

		# A header ticket is contextual. Only items carrying a ticket link
		# represent goods controlled by that ticket.
		rows = [row for row in linked_rows if row.get("weighbridge_ticket") == ticket_name]
		if not rows or is_source_doc:
			continue

		if (
			doc.doctype in ("Sales Invoice", "Delivery Note")
			and ticket.document_type == "Sales Order"
			and ticket.document_reference
			and frappe.get_single("Weighbridge Settings").get("enable_ticket_pricing")
		):
			order = get_ticket_order(ticket)
			allowed = {source.name: source for _ticket_row, source in resolve_order_rows(ticket, order)}
			for row in rows:
				source = allowed.get(row.get("so_detail"))
				if not source or source.item_code != row.item_code or doc.currency != order.currency:
					frappe.throw(_("Row {0}: use the Sales Order Item and currency linked to the ticket.").format(row.idx))
				if flt(row.rate, row.precision("rate")) != flt(order_rate(row, source), row.precision("rate")):
					frappe.throw(
						_("Row {0}: the rate must match the agreed Sales Order Item rate.").format(row.idx)
					)

		ticket_qty = _get_qty_by_item(ticket.get("items"))
		used_qty = {}
		for row in rows:
			code = (row.get("item_code") or "").strip()
			if code not in ticket_qty:
				frappe.throw(
					f"Row {row.idx}: {code or 'Item'} is not in Weighbridge Ticket {ticket_name}."
				)
			used_qty[code] = used_qty.get(code, 0) + flt(row.get("qty"))

		for code, qty in used_qty.items():
			if qty > ticket_qty[code] + 1e-9:
				frappe.throw(
					f"Weighbridge Ticket {ticket_name}: {code} quantity {qty} exceeds ticket quantity {ticket_qty[code]}."
				)

