from unittest import TestCase
from unittest.mock import Mock, patch

import frappe

from av_tools.weigh_bridge import api, validation


class TestWeighbridgeCreditNote(TestCase):
	def setUp(self):
		self.source_row = frappe._dict(name="SI-item-1", item_code="Rock", weighbridge_ticket="WBT-1")
		self.original = frappe._dict(
			doctype="Sales Invoice", name="SI-1", docstatus=1, is_return=0,
			company="Company", customer="Buyer", weighbridge_ticket="WBT-1", items=[self.source_row],
			check_permission=Mock(),
		)
		self.row = frappe._dict(
			idx=1, item_code="Rock", sales_invoice_item=self.source_row.name,
			weighbridge_ticket="WBT-1", qty=-2, rate=45,
		)
		self.note = frappe._dict(
			doctype="Sales Invoice", name="CN-1", docstatus=0, is_return=1,
			return_against=self.original.name, company="Company", customer="Buyer",
			weighbridge_ticket="WBT-1", items=[self.row], check_permission=Mock(),
		)
		self.ticket = frappe._dict(
			name="WBT-1", docstatus=1, document_type="Sales Order", document_reference="SO-1",
			target_document_type="Sales Invoice", target_document_reference=self.original.name,
			check_permission=Mock(),
		)

	def test_full_partial_and_repeated_returns_are_reference_only(self):
		with (
			patch.object(frappe, "get_doc", return_value=self.original) as get_doc,
			patch.object(validation, "get_ticket_order") as get_order,
		):
			for qty in (-5, -2, -3):
				self.row.qty = qty
				validation.validate_weighbridge_ticket(self.note)
				self.assertEqual(self.row.qty, qty)
				self.assertEqual(self.row.rate, 45)
				self.assertEqual(self.row.weighbridge_ticket, "WBT-1")
			get_order.assert_not_called()
			self.assertTrue(all(call.args == ("Sales Invoice", "SI-1") for call in get_doc.call_args_list))

	def test_foreign_header_ticket_rejected(self):
		self.note.weighbridge_ticket = "WBT-OTHER"
		with patch.object(frappe, "get_doc", return_value=self.original):
			with self.assertRaises(frappe.ValidationError):
				validation.validate_weighbridge_ticket(self.note)

	def test_foreign_row_reference_rejected(self):
		with patch.object(frappe, "get_doc", return_value=self.original):
			for field, bad_value in (
				("sales_invoice_item", "different-row"),
				("item_code", "different-item"),
				("weighbridge_ticket", "WBT-OTHER"),
			):
				with self.subTest(field=field):
					old = self.row[field]
					self.row[field] = bad_value
					with self.assertRaises(frappe.ValidationError):
						validation.validate_weighbridge_ticket(self.note)
					self.row[field] = old

	def test_original_invoice_must_be_valid(self):
		with patch.object(frappe, "get_doc", return_value=self.original):
			for field, bad_value in (("docstatus", 2), ("is_return", 1), ("company", "Other"), ("customer", "Other")):
				with self.subTest(field=field):
					old = self.original[field]
					self.original[field] = bad_value
					with self.assertRaises(frappe.ValidationError):
						validation.validate_weighbridge_ticket(self.note)
					self.original[field] = old
			self.note.return_against = None
			with self.assertRaises(frappe.ValidationError):
				validation.validate_weighbridge_ticket(self.note)

	def test_saved_credit_note_api_does_not_claim_or_remap_ticket(self):
		with (
			patch.object(frappe, "get_doc", side_effect=[self.ticket, self.note, self.original]),
			patch.object(frappe.db, "exists", return_value=True),
			patch.object(frappe.db, "set_value") as set_value,
			patch.object(api, "get_ticket_order") as get_order,
		):
			result = api.get_ticket_items("WBT-1", "Sales Invoice", self.note.name)
		self.assertTrue(result["reference_only"])
		self.assertEqual(result["items"], [])
		self.assertEqual(result["target_document_reference"], self.original.name)
		set_value.assert_not_called()
		get_order.assert_not_called()
		self.original.check_permission.assert_called_once_with("read")
		self.note.check_permission.assert_called_once_with("read")

	def test_saved_credit_note_api_rejects_unrelated_ticket(self):
		with (
			patch.object(frappe, "get_doc", side_effect=[self.ticket, self.note, self.original]),
			patch.object(frappe.db, "exists", return_value=True),
			patch.object(frappe.db, "set_value") as set_value,
		):
			with self.assertRaises(frappe.ValidationError):
				api.get_ticket_items("WBT-OTHER", "Sales Invoice", self.note.name)
		set_value.assert_not_called()

	def test_normal_invoice_still_rejects_owned_ticket(self):
		self.note.is_return = 0
		with patch.object(frappe, "get_doc", return_value=self.ticket):
			with self.assertRaises(frappe.ValidationError):
				validation.validate_weighbridge_ticket(self.note)
		with (
			patch.object(frappe, "get_doc", side_effect=[self.ticket, self.note]),
			patch.object(frappe.db, "exists", return_value=True),
			patch.object(frappe.db, "set_value") as set_value,
		):
			with self.assertRaises(frappe.ValidationError):
				api.get_ticket_items("WBT-1", "Sales Invoice", self.note.name)
		set_value.assert_not_called()

	def test_cannot_create_new_ticket_from_credit_note(self):
		with (
			patch.object(frappe, "get_doc", return_value=self.note),
			patch.object(frappe, "new_doc") as new_doc,
		):
			with self.assertRaises(frappe.ValidationError):
				api.create_weighbridge_ticket(self.note.name, "Sales Invoice")
		new_doc.assert_not_called()

	def test_credit_note_without_ticket_is_unchanged(self):
		self.note.weighbridge_ticket = None
		self.row.weighbridge_ticket = None
		with patch.object(frappe, "get_doc") as get_doc:
			validation.validate_weighbridge_ticket(self.note)
		get_doc.assert_not_called()
