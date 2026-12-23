import frappe
from frappe import _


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


AUTO_CLOSE_BATCH_SIZE = 100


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
	from frappe.utils import add_days, nowdate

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
		if not names:
			continue

		frappe.enqueue(
			auto_close_company_purchase_orders,
			queue="long",
			timeout=3600,
			job_id=f"auto_close_purchase_order_{row.name}",
			deduplicate=True,
			company=row.name,
			purchase_order_names=names,
		)


def auto_close_company_purchase_orders(company, purchase_order_names):
	"""Close the given Purchase Orders of one company, then tell the company's notify role which ones."""
	from frappe.utils import create_batch

	closed, failed = [], []
	for batch in create_batch(purchase_order_names, AUTO_CLOSE_BATCH_SIZE):
		for name in batch:
			frappe.db.savepoint("auto_close_purchase_order")
			try:
				purchase_order = frappe.get_doc("Purchase Order", name)
				purchase_order.update_status("Closed")
				purchase_order.update_blanket_order()
				closed.append(name)
			except Exception:
				frappe.db.rollback(save_point="auto_close_purchase_order")
				frappe.log_error(title=f"Auto Close Purchase Order Error: {name}")
				failed.append(name)
		frappe.db.commit()  # nosemgrep: keep closed POs if a later batch hits the job timeout

	if closed or failed:
		send_auto_close_summary(company, closed, failed)

	return closed, failed


def get_auto_close_recipients(company):
	from frappe.utils.user import get_users_with_role

	role = frappe.db.get_value("Company", company, "auto_close_purchase_order_notify_role")
	return get_users_with_role(role) if role else []


def send_auto_close_summary(company, closed, failed):
	"""One email and one Desk notification per company, listing the Purchase Orders closed by the job."""
	from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification
	from frappe.utils import get_url_to_form

	recipients = get_auto_close_recipients(company)
	if not recipients:
		return

	days = frappe.db.get_value("Company", company, "close_purchase_order_after")
	details = {
		row.name: row
		for row in frappe.get_all(
			"Purchase Order",
			filters={"name": ("in", closed + failed)},
			fields=[
				"name",
				"supplier_name",
				"transaction_date",
				"grand_total",
				"currency",
				"per_received",
				"per_billed",
			],
		)
	}

	def rows(names):
		html = []
		for name in names:
			d = details.get(name) or frappe._dict(name=name)
			html.append(
				"<tr>"
				f'<td><a href="{get_url_to_form("Purchase Order", name)}">{name}</a></td>'
				f"<td>{frappe.utils.escape_html(d.supplier_name or '')}</td>"
				f"<td>{frappe.format(d.transaction_date, {'fieldtype': 'Date'})}</td>"
				f'<td style="text-align:right">{frappe.format(d.grand_total, {"fieldtype": "Currency", "options": "currency"}, d)}</td>'
				f'<td style="text-align:right">{flt_pct(d.per_received)}</td>'
				f'<td style="text-align:right">{flt_pct(d.per_billed)}</td>'
				"</tr>"
			)
		return "".join(html)

	header = (
		"<tr><th>Purchase Order</th><th>Supplier</th><th>Date</th>"
		"<th>Grand Total</th><th>Received</th><th>Billed</th></tr>"
	)
	table_style = 'border="1" cellpadding="6" style="border-collapse:collapse"'

	message = _(
		"The following Purchase Orders of <b>{0}</b> were closed automatically because they are older than {1} days."
	).format(frappe.utils.escape_html(company), days)
	message += f"<table {table_style}>{header}{rows(closed)}</table>" if closed else ""
	if failed:
		message += "<p>" + _("These Purchase Orders could not be closed. See Error Log for details:") + "</p>"
		message += f"<table {table_style}>{header}{rows(failed)}</table>"

	subject = _("{0}: {1} Purchase Order(s) auto-closed").format(company, len(closed))
	if failed:
		subject += _(", {0} failed").format(len(failed))

	frappe.sendmail(recipients=recipients, subject=subject, message=message, delayed=True)
	enqueue_create_notification(
		recipients,
		{
			"type": "Alert",
			"document_type": "Company",
			"document_name": company,
			"subject": subject,
			"email_content": message,
		},
	)


def flt_pct(value):
	return f"{frappe.utils.flt(value, 2):g}%"
