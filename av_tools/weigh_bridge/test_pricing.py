from unittest import TestCase
from unittest.mock import Mock, patch

import frappe

from av_tools.weigh_bridge import pricing


class Row:
	def __init__(self, **values):
		self.__dict__.update(values)

	def get(self, name, default=None):
		return getattr(self, name, default)

	def precision(self, field):
		return 2


class TestTicketPricing(TestCase):
	def setUp(self):
		self.settings = frappe._dict(
			enable_ticket_pricing=1, ticket_selling_price_list="Test List", legacy_total_uplift_percentage=15
		)
		self.first = Row(name="SO-line-1", item_code="Rock", uom="Tonne", rate=45, price_list_rate=50)
		self.second = Row(name="SO-line-2", item_code="Rock", uom="Tonne", rate=0, price_list_rate=50)
		self.order = Row(
			name="SO-1", currency="MUR", company="Company", customer="Buyer",
			selling_price_list="Original List", docstatus=1, items=[self.first, self.second]
		)
		self.order.check_permission = Mock()
		self.ticket = Row(
			document_type="Sales Order", document_reference="SO-1", company="Company",
			customer="Buyer", posting_date="2026-12-21", items=[
				Row(name="ticket-1", idx=1, item_code="Rock", so_detail=self.second.name, qty=2, uom="Tonne"),
				Row(name="ticket-2", idx=2, item_code="Rock", so_detail=self.first.name, qty=3, uom="Tonne"),
			],
		)
		self.ticket.meta = Mock()
		self.ticket.meta.has_field.return_value = True

	def test_discounted_and_zero_rates_with_reordered_duplicate_items(self):
		with (
			patch.object(pricing.frappe, "get_single", return_value=self.settings),
			patch.object(pricing.frappe, "get_doc", return_value=self.order),
			patch.object(pricing, "list_rate") as list_rate,
		):
			result = pricing.calculate_ticket_prices(self.ticket)
			list_rate.assert_not_called()
		self.assertEqual([(r["so_detail"], r["rate"]) for r in result["items"]], [
			(self.second.name, 0), (self.first.name, 45)
		])
		self.assertEqual(result["total_amount"], 135)
		self.assertEqual(result["custom_total_amount"], 155.25)
		self.assertEqual(result["currency"], "MUR")
		self.order.check_permission.assert_called_once_with("read")

	def test_ambiguous_legacy_and_foreign_row_are_rejected(self):
		self.ticket.items[0].so_detail = None
		with self.assertRaises(frappe.ValidationError):
			pricing.resolve_order_rows(self.ticket, self.order)
		self.ticket.items[0].so_detail = "other-order-item"
		with self.assertRaises(frappe.ValidationError):
			pricing.resolve_order_rows(self.ticket, self.order)

	def test_unique_legacy_link(self):
		self.ticket.items = [self.ticket.items[1]]
		self.ticket.items[0].so_detail = None
		self.order.items = [self.first]
		self.assertEqual(pricing.resolve_order_rows(self.ticket, self.order)[0][1], self.first)

	def test_no_order_uses_price_list(self):
		self.ticket.document_type = ""
		self.ticket.document_reference = ""
		price_list = Row(name="Test List", enabled=1, selling=1, currency="MUR")
		price_list.check_permission = Mock()
		with (
			patch.object(pricing.frappe, "get_single", return_value=self.settings),
			patch.object(pricing.frappe, "get_doc", return_value=price_list),
			patch.object(pricing, "list_rate", return_value=50) as list_rate,
		):
			result = pricing.calculate_ticket_prices(self.ticket)
		self.assertEqual(list_rate.call_count, 2)
		self.assertEqual(result["total_amount"], 250)
		self.assertTrue(all(r["so_detail"] is None for r in result["items"]))

	def test_order_currency_and_uom_conversion(self):
		row = self.ticket.items[1]
		row.uom = "Kg"
		self.first.conversion_factor = 1000
		with (
			patch.object(pricing.frappe, "get_doc", return_value=Mock()),
			patch.object(pricing, "stock_factor", return_value=1),
		):
			self.assertAlmostEqual(pricing.order_rate(row, self.first), 0.045)

	def test_cross_company_and_cancelled_order_rejected(self):
		with patch.object(pricing.frappe, "get_doc", return_value=self.order):
			self.ticket.company = "Other"
			with self.assertRaises(frappe.ValidationError):
				pricing.get_ticket_order(self.ticket)
			self.ticket.company = self.order.company
			self.order.docstatus = 2
			with self.assertRaises(frappe.ValidationError):
				pricing.get_ticket_order(self.ticket)

	def test_disabled_keeps_existing_weight_only_workflow(self):
		self.settings.enable_ticket_pricing = 0
		with patch.object(pricing.frappe, "get_single", return_value=self.settings):
			self.assertEqual(pricing.calculate_ticket_prices(self.ticket), {"enabled": False})
