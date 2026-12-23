from unittest.mock import patch

import frappe
from erpnext.buying.doctype.purchase_order.test_purchase_order import create_purchase_order
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

from av_tools.av_tools_hooks import purchase_order as po_hooks

COMPANY = "_Test Company"
test_dependencies = ["Purchase Order"]


def _run_jobs_inline(method, **kwargs):
	kwargs.pop("queue", None)
	kwargs.pop("timeout", None)
	kwargs.pop("job_id", None)
	kwargs.pop("deduplicate", None)
	method(**kwargs)


class TestPurchaseOrderAutoClose(FrappeTestCase):
	def setUp(self):
		frappe.db.set_value(
			"Company",
			COMPANY,
			{"enable_auto_close_purchase_order": 1, "close_purchase_order_after": 30},
		)

	def tearDown(self):
		frappe.db.rollback()

	def _backdated_po(self, days_old, **kwargs):
		po = create_purchase_order(company=COMPANY, **kwargs)
		frappe.db.set_value("Purchase Order", po.name, "transaction_date", add_days(nowdate(), -days_old))
		return po.name

	def _run(self):
		with patch("frappe.enqueue", side_effect=_run_jobs_inline):
			po_hooks.auto_close_purchase_order()

	def _status(self, name):
		return frappe.db.get_value("Purchase Order", name, "status")

	def test_closes_old_open_purchase_order(self):
		old_po = self._backdated_po(45)
		recent_po = self._backdated_po(5)

		self._run()

		self.assertEqual(self._status(old_po), "Closed")
		self.assertNotEqual(self._status(recent_po), "Closed")

	def test_skips_on_hold_and_fully_received_and_billed(self):
		on_hold = self._backdated_po(45)
		frappe.get_doc("Purchase Order", on_hold).update_status("On Hold")

		completed = self._backdated_po(45)
		frappe.db.set_value(
			"Purchase Order", completed, {"per_received": 100, "per_billed": 100, "status": "Completed"}
		)

		self._run()

		self.assertEqual(self._status(on_hold), "On Hold")
		self.assertEqual(self._status(completed), "Completed")

	def test_does_nothing_when_disabled(self):
		frappe.db.set_value("Company", COMPANY, "enable_auto_close_purchase_order", 0)
		old_po = self._backdated_po(45)

		self._run()

		self.assertNotEqual(self._status(old_po), "Closed")

	def test_zero_days_is_ignored(self):
		frappe.db.set_value("Company", COMPANY, "close_purchase_order_after", 0)
		old_po = self._backdated_po(45)

		self._run()

		self.assertNotEqual(self._status(old_po), "Closed")

	def test_only_closes_enabled_company(self):
		other_company = frappe.db.get_value("Company", {"name": ("!=", COMPANY)}, "name")
		if other_company:
			frappe.db.set_value("Company", other_company, "enable_auto_close_purchase_order", 0)

		old_po = self._backdated_po(45)
		names = po_hooks.get_purchase_orders_to_auto_close(
			other_company or "No Such Company", add_days(nowdate(), -30)
		)

		self.assertNotIn(old_po, names)
