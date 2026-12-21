"""Read-only pricing resolution for weighbridge ticket lines."""

import frappe
from frappe import _
from frappe.utils import flt


def resolve_order_rows(ticket, order):
	"""Resolve exact SO rows; only infer a legacy link when it is unambiguous."""
	by_name = {row.name: row for row in order.items}
	by_item = {}
	for row in order.items:
		by_item.setdefault(row.item_code, []).append(row)

	used = set()
	resolved = []
	for row in ticket.items:
		if not row.item_code:
			continue
		link = row.get("so_detail")
		if link:
			source = by_name.get(link)
		else:
			matches = by_item.get(row.item_code, [])
			source = matches[0] if len(matches) == 1 else None
		if not source or source.item_code != row.item_code or source.name in used:
			frappe.throw(
				_("Row {0}: cannot identify the Sales Order Item for {1}. Reload the Sales Order items on the ticket.").format(
					row.idx, row.item_code
				)
			)
		used.add(source.name)
		resolved.append((row, source))
	return resolved


def get_ticket_order(ticket):
	order = frappe.get_doc("Sales Order", ticket.document_reference)
	order.check_permission("read")
	if order.docstatus == 2:
		frappe.throw(_("Sales Order {0} is cancelled.").format(order.name))
	if ticket.company != order.company or (ticket.customer and ticket.customer != order.customer):
		frappe.throw(_("The Sales Order company and customer must match the Weighbridge Ticket."))
	return order


def stock_factor(item, uom):
	from erpnext.stock.doctype.item.item import get_uom_conv_factor

	if not uom:
		frappe.throw(_("UOM is required for {0}.").format(item.name))
	if uom == item.stock_uom:
		return 1.0
	factor = next((row.conversion_factor for row in item.uoms if row.uom == uom), None)
	if not factor:
		factor = get_uom_conv_factor(uom, item.stock_uom)
	if flt(factor) <= 0:
		frappe.throw(
			_("No valid conversion from {0} to {1} for {2}.").format(uom, item.stock_uom, item.name)
		)
	return flt(factor)


def order_rate(row, source):
	"""Convert an already-discounted order rate to the ticket UOM, never a list rate."""
	if source.get("rate") is None:
		frappe.throw(_("Sales Order Item {0} has no rate.").format(source.name))
	if row.uom == source.uom:
		return flt(source.rate)
	item = frappe.get_doc("Item", row.item_code)
	item.check_permission("read")
	source_factor = flt(source.conversion_factor)
	if source_factor <= 0:
		frappe.throw(_("Sales Order Item {0} has no valid conversion factor.").format(source.name))
	return flt(source.rate) * stock_factor(item, row.uom) / source_factor


def list_rate(ticket, row, price_list):
	from erpnext.stock.get_item_details import get_price_list_rate_for

	item = frappe.get_doc("Item", row.item_code)
	item.check_permission("read")
	ctx = frappe._dict(
		doctype="Sales Order",
		price_list=price_list.name,
		customer=ticket.customer,
		uom=row.uom,
		stock_uom=item.stock_uom,
		conversion_factor=stock_factor(item, row.uom),
		qty=flt(row.qty) or 1,
		transaction_date=ticket.posting_date,
		price_list_uom_dependant=price_list.get("price_not_uom_dependent"),
	)
	rate = get_price_list_rate_for(ctx, item.name)
	if rate is None and item.variant_of:
		rate = get_price_list_rate_for(ctx, item.variant_of)
	if rate is None:
		frappe.throw(
			_("No valid Selling Price List rate for {0} ({1}) on {2}.").format(
				row.item_code, row.uom, ticket.posting_date
			)
		)
	return flt(rate)


def calculate_ticket_prices(ticket):
	"""Return prices without writing any document or Item Price."""
	settings = frappe.get_single("Weighbridge Settings")
	if not settings.get("enable_ticket_pricing"):
		return {"enabled": False}

	rows = []
	currency = None
	price_list_name = ticket.get("selling_price_list")
	is_order = ticket.document_type == "Sales Order" and ticket.document_reference
	if is_order:
		order = get_ticket_order(ticket)
		currency = order.currency
		price_list_name = order.selling_price_list
		for row, source in resolve_order_rows(ticket, order):
			rows.append((row, order_rate(row, source), source.name))
	else:
		active_rows = [row for row in ticket.items if row.item_code]
		if active_rows:
			price_list_name = (
				price_list_name
				or settings.get("ticket_selling_price_list")
				or frappe.db.get_single_value("Selling Settings", "selling_price_list")
			)
			if not price_list_name:
				frappe.throw(_("Select a Selling Price List for this Weighbridge Ticket."))
			price_list = frappe.get_doc("Price List", price_list_name)
			price_list.check_permission("read")
			if not price_list.enabled or not price_list.selling:
				frappe.throw(_("Select an enabled Selling Price List."))
			currency = price_list.currency
			for row in active_rows:
				rows.append((row, list_rate(ticket, row, price_list), None))

	priced = []
	for row, rate, source in rows:
		row.currency = currency
		rate = flt(rate, row.precision("rate"))
		amount = flt(flt(row.qty) * rate, row.precision("amount"))
		priced.append({"name": row.name, "so_detail": source, "rate": rate, "amount": amount})
	ticket.currency = currency
	total = flt(sum(row["amount"] for row in priced), ticket.precision("total_amount"))
	result = {
		"enabled": True,
		"currency": currency,
		"selling_price_list": price_list_name,
		"items": priced,
		"total_amount": total,
	}
	# Some sites print a legacy custom total with a locally agreed uplift.
	# The standard rate/amount/total are always before any such uplift.
	if ticket.meta.has_field("custom_total_amount"):
		uplift = flt(settings.get("legacy_total_uplift_percentage"))
		result["custom_total_amount"] = flt(total * (1 + uplift / 100), ticket.precision("custom_total_amount"))
	return result


def apply_ticket_prices(ticket):
	result = calculate_ticket_prices(ticket)
	if not result["enabled"]:
		return
	by_name = {row["name"]: row for row in result["items"]}
	for row in ticket.items:
		values = by_name.get(row.name, {})
		for field in ("so_detail", "rate", "amount"):
			row.set(field, values.get(field))
		row.currency = result["currency"]
	for field in ("currency", "selling_price_list", "total_amount", "custom_total_amount"):
		if field in result:
			ticket.set(field, result[field])
