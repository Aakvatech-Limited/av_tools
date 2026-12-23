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
			{
				"enable_auto_close_purchase_order": 1,
				"close_purchase_order_after": 30,
				"auto_close_purchase_order_notify_role": "Purchase Manager",
			},
		)

	def tearDown(self):
		frappe.db.rollback()

	def _backdated_po(self, days_old, **kwargs):
		po = create_purchase_order(company=COMPANY, **kwargs)
		frappe.db.set_value("Purchase Order", po.name, "transaction_date", add_days(nowdate(), -days_old))
		return po.name

	def _run(self):
		"""Run the job inline. Returns the frappe.sendmail mock, to inspect the summary."""
		with (
			patch("frappe.enqueue", side_effect=_run_jobs_inline),
			patch("frappe.db.commit"),
			patch("frappe.sendmail") as sendmail,
			patch(
				"frappe.desk.doctype.notification_log.notification_log.enqueue_create_notification"
			) as notify,
			patch.object(po_hooks, "get_auto_close_recipients", return_value=["buyer@example.com"]),
		):
			po_hooks.auto_close_purchase_order()
		self.notify = notify
		return sendmail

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

	def test_sends_one_summary_per_company_listing_closed_ids(self):
		first = self._backdated_po(45)
		second = self._backdated_po(60)
		recent = self._backdated_po(5)

		sendmail = self._run()

		sendmail.assert_called_once()
		kwargs = sendmail.call_args.kwargs
		self.assertEqual(kwargs["recipients"], ["buyer@example.com"])
		self.assertIn(COMPANY, kwargs["subject"])
		self.assertIn(first, kwargs["message"])
		self.assertIn(second, kwargs["message"])
		self.assertNotIn(recent, kwargs["message"])
		self.notify.assert_called_once()

	def test_no_summary_when_nothing_to_close(self):
		self._backdated_po(5)

		sendmail = self._run()

		sendmail.assert_not_called()

	def test_failed_close_is_listed_separately(self):
		good = self._backdated_po(45)
		bad = self._backdated_po(50)
		original_get_doc = frappe.get_doc

		def get_doc(*args, **kwargs):
			if args[:2] == ("Purchase Order", bad):
				raise frappe.ValidationError("boom")
			return original_get_doc(*args, **kwargs)

		with patch("frappe.get_doc", side_effect=get_doc):
			sendmail = self._run()

		self.assertEqual(self._status(good), "Closed")
		self.assertNotEqual(self._status(bad), "Closed")
		message = sendmail.call_args.kwargs["message"]
		self.assertIn("could not be closed", message)
		self.assertIn(bad, message.split("could not be closed")[1])
		self.assertIn("1 failed", sendmail.call_args.kwargs["subject"])
