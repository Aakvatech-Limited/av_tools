import frappe


def target_warehouse_based_price_list(doc, method):
	if not frappe.db.get_single_value("AV Tools Settings", "target_warehouse_based_price_list"):
		return

	for item in doc.items:
		if item.item_code is None or item.warehouse is None:
			frappe.throw(f"Both Item Code {item.item_code} and Warehouse {item.warehouse} are required.")

		price_list = frappe.db.get_value(
			"Dynamic Price List Assignment",
			{"supplier": doc.supplier, "warehouse": item.warehouse},
			"price_list",
		)
		if not price_list:
			frappe.throw(
				f"Price List not found. Please create one in Dynamic Price List Assignment for Supplier {doc.supplier} and Warehouse {item.warehouse}"
			)

		rate = frappe.db.get_value(
			"Item Price",
			{"item_code": item.item_code, "price_list": price_list},
			"price_list_rate",
		)
		if not rate:
			frappe.throw(f"Price List not found for Item {item.item_code}. Please create one.")

		item.price_list_rate = rate
		item.rate = rate
		item.amount = item.qty * rate


def _auto_close_purchase_order_batch(purchase_order_names):
	for name in purchase_order_names:
		frappe.db.savepoint("auto_close_purchase_order")
		try:
			purchase_order = frappe.get_doc("Purchase Order", name)
			purchase_order.update_status("Closed")
			purchase_order.update_blanket_order()
		except Exception:
			frappe.db.rollback(save_point="auto_close_purchase_order")
			frappe.log_error(title=f"Auto Close Purchase Order Error: {name}")


def get_purchase_orders_to_auto_close(company, date_before):
	po = frappe.qb.DocType("Purchase Order")
	return (
		frappe.qb.from_(po)
		.select(po.name)
		.where(
			(po.docstatus == 1)
			& (po.company == company)
			& (po.status.notin(["Closed", "Completed", "Cancelled", "On Hold"]))
			& ((po.per_received < 100) | (po.per_billed < 100))
			& (po.transaction_date <= date_before)
		)
		.orderby(po.transaction_date)
	).run(pluck="name")


def auto_close_purchase_order():
	"""Close old Purchase Orders for every Company that enabled it (Company > Enable Auto Close Purchase Order)."""
	from frappe.utils import add_days, create_batch, nowdate

	company = frappe.qb.DocType("Company")
	companies = (
		frappe.qb.from_(company)
		.select(company.name, company.close_purchase_order_after)
		.where(company.enable_auto_close_purchase_order == 1)
	).run(as_dict=True)

	for row in companies:
		if not row.close_purchase_order_after or row.close_purchase_order_after < 1:
			continue

		date_before = add_days(nowdate(), -row.close_purchase_order_after)
		names = get_purchase_orders_to_auto_close(row.name, date_before)

		for batch in create_batch(names, 100):
			frappe.enqueue(
				_auto_close_purchase_order_batch,
				queue="long",
				timeout=1200,
				job_id=f"auto_close_purchase_order_{row.name}_{batch[0]}",
				deduplicate=True,
				purchase_order_names=list(batch),
			)
