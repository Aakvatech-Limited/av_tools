"""Integration tests for automatic tax defaults via Tax Policies."""

import frappe
from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
from frappe.tests.utils import FrappeTestCase

from av_tools.tax_policy.service import get_party_tax_policy, save_party_tax_policy


class TestTaxPolicy(FrappeTestCase):
	def setUp(self):
		super().setUp()
		self.company = self._get_or_create_company()
		self.company_currency = frappe.get_cached_value("Company", self.company, "default_currency")
		self.other_company = self._get_other_company()
		self.warehouse = frappe.db.get_value("Warehouse", {"company": self.company, "is_group": 0}, "name")
		self.tax_account = self._get_tax_account(self.company)
		self.other_tax_account = self._get_tax_account(self.other_company)

		self.item_vat_18 = self._make_item_tax_template(self.company, "Test VAT 18%", self.tax_account, 18)
		self.item_vat_0 = self._make_item_tax_template(self.company, "Test VAT Exempt", self.tax_account, 0)
		self.item_vat_disabled = self._make_item_tax_template(
			self.company, "Test VAT Disabled", self.tax_account, 18, disabled=1
		)
		self.other_item_vat = self._make_item_tax_template(
			self.other_company, "Other VAT 18%", self.other_tax_account, 18
		)

		self.sales_taxes = self._make_taxes_template(
			"Sales Taxes and Charges Template", self.company, "Test Output VAT 18%", self.tax_account, 18
		)
		self.purchase_taxes = self._make_taxes_template(
			"Purchase Taxes and Charges Template", self.company, "Test Input VAT 18%", self.tax_account, 18
		)

		self.customer = self._make_party("Customer", "_Test TP Customer")
		self.exempt_customer = self._make_party("Customer", "_Test TP Exempt Customer")
		self.supplier = self._make_party("Supplier", "_Test TP Supplier")

		self.plain_item = self._make_item("_Test TP Plain Item")
		self.exempt_item = self._make_item("_Test TP Exempt Item", item_tax_template=self.item_vat_0)

		self._upsert_company_policy(
			enable=1,
			sales_item=self.item_vat_18,
			sales_taxes=self.sales_taxes,
			purchase_item=self.item_vat_18,
			purchase_taxes=self.purchase_taxes,
		)

	def _get_or_create_company(self):
		company = frappe.db.get_value("Account", {"account_type": "Tax", "is_group": 0}, "company")
		if company:
			return company
		doc = frappe.get_doc(
			{
				"doctype": "Company",
				"company_name": "_Test Tax Policy Co",
				"abbr": "_TTPC",
				"default_currency": "TZS",
				"country": "Tanzania",
			}
		).insert(ignore_permissions=True)
		return doc.name

	def _get_other_company(self):
		other = frappe.db.get_value("Company", {"name": ("!=", self.company)}, "name")
		if other:
			return other
		doc = frappe.get_doc(
			{
				"doctype": "Company",
				"company_name": "_Test Other TP Co",
				"abbr": "_TOTC",
				"default_currency": self.company_currency or "TZS",
				"country": frappe.get_cached_value("Company", self.company, "country") or "Tanzania",
			}
		).insert(ignore_permissions=True)
		return doc.name

	def _get_tax_account(self, company):
		for account_type in ("Tax", "Chargeable", "Income Account", "Expense Account"):
			account = frappe.db.get_value(
				"Account", {"company": company, "account_type": account_type, "is_group": 0}, "name"
			)
			if account:
				return account
		return frappe.db.get_value(
			"Account",
			{"company": company, "is_group": 0, "root_type": ("in", ["Income", "Expense"])},
			"name",
		)

	def _make_item_tax_template(self, company, title, account, rate, disabled=0):
		taxes = [{"tax_type": account, "tax_rate": rate}] if account else []
		doc = frappe.get_doc(
			{
				"doctype": "Item Tax Template",
				"title": f"{title} - {frappe.generate_hash(length=10)}",
				"company": company,
				"disabled": disabled,
				"taxes": taxes,
			}
		).insert(ignore_permissions=True)
		return doc.name

	def _make_taxes_template(self, doctype, company, title, account, rate):
		doc = frappe.get_doc(
			{
				"doctype": doctype,
				"title": f"{title} - {frappe.generate_hash(length=10)}",
				"company": company,
				"taxes": [
					{
						"charge_type": "On Net Total",
						"account_head": account,
						"description": title,
						"rate": rate,
					}
				],
			}
		).insert(ignore_permissions=True)
		return doc.name

	def _make_party(self, doctype, name):
		if frappe.db.exists(doctype, name):
			return name
		field = "customer_name" if doctype == "Customer" else "supplier_name"
		doc = frappe.get_doc({"doctype": doctype, field: name}).insert(ignore_permissions=True)
		return doc.name

	def _make_item(self, item_code, item_tax_template=None):
		if frappe.db.exists("Item", item_code):
			doc = frappe.get_doc("Item", item_code)
		else:
			doc = frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": item_code,
					"item_name": item_code,
					"item_group": frappe.db.get_value("Item Group", {"is_group": 0}, "name")
					or "All Item Groups",
					"stock_uom": "Nos",
					"is_stock_item": 0,
				}
			)
		if item_tax_template:
			doc.set("taxes", [{"item_tax_template": item_tax_template}])
		else:
			doc.set("taxes", [])
		doc.save(ignore_permissions=True)
		return doc.name

	def _upsert_company_policy(
		self, enable=1, sales_item=None, sales_taxes=None, purchase_item=None, purchase_taxes=None
	):
		if frappe.db.exists("Company Tax Policy", self.company):
			doc = frappe.get_doc("Company Tax Policy", self.company)
		else:
			doc = frappe.new_doc("Company Tax Policy")
			doc.company = self.company
		doc.enable_automatic_tax_defaults = enable
		doc.sales_default_item_tax_template = sales_item
		doc.sales_taxes_and_charges_template = sales_taxes
		doc.purchase_default_item_tax_template = purchase_item
		doc.purchase_taxes_and_charges_template = purchase_taxes
		doc.save(ignore_permissions=True)
		return doc

	def _make_sales_invoice(self, customer=None, items=None, **kwargs):
		row_items = items or [{"item_code": self.plain_item, "qty": 1, "rate": 100}]
		if self.warehouse:
			for row in row_items:
				row.setdefault("warehouse", self.warehouse)
		si = frappe.get_doc(
			{
				"doctype": "Sales Invoice",
				"company": self.company,
				"customer": customer or self.customer,
				"currency": self.company_currency,
				"set_warehouse": self.warehouse,
				"items": row_items,
				**kwargs,
			}
		)
		si.insert(ignore_permissions=True)
		return si

	def test_sales_invoice_applies_company_and_populates_taxes(self):
		si = self._make_sales_invoice()
		self.assertEqual(si.default_item_tax_template, self.item_vat_18)
		self.assertEqual(si.taxes_and_charges, self.sales_taxes)
		self.assertTrue(len(si.taxes) > 0)
		self.assertEqual(si.items[0].item_tax_template, self.item_vat_18)

	def test_customer_policy_overrides_company_default(self):
		save_party_tax_policy(
			"Customer",
			self.exempt_customer,
			self.company,
			enabled=1,
			default_item_tax_template=self.item_vat_0,
		)
		si = self._make_sales_invoice(customer=self.exempt_customer)
		self.assertEqual(si.default_item_tax_template, self.item_vat_0)
		self.assertEqual(si.taxes_and_charges, self.sales_taxes)
		self.assertEqual(si.items[0].item_tax_template, self.item_vat_0)

	def test_mixed_taxable_and_exempt_rows(self):
		si = self._make_sales_invoice(
			items=[
				{"item_code": self.plain_item, "qty": 1, "rate": 100},
				{"item_code": self.exempt_item, "qty": 1, "rate": 100},
			]
		)
		self.assertEqual(si.items[0].item_tax_template, self.item_vat_18)
		self.assertEqual(si.items[1].item_tax_template, self.item_vat_0)

	def test_manual_overrides_are_preserved(self):
		si = self._make_sales_invoice(
			default_item_tax_template=self.item_vat_0,
			items=[
				{"item_code": self.plain_item, "qty": 1, "rate": 100, "item_tax_template": self.item_vat_18}
			],
			taxes=[
				{
					"charge_type": "On Net Total",
					"account_head": self.tax_account,
					"description": "Manual Tax",
					"rate": 5,
				}
			],
		)
		self.assertEqual(si.default_item_tax_template, self.item_vat_0)
		self.assertEqual(si.items[0].item_tax_template, self.item_vat_18)
		self.assertFalse(si.taxes_and_charges)
		self.assertEqual(len(si.taxes), 1)
		self.assertEqual(si.taxes[0].description, "Manual Tax")

	def test_returns_are_skipped(self):
		si = self._make_sales_invoice(
			is_return=1, items=[{"item_code": self.plain_item, "qty": -1, "rate": 100}]
		)
		self.assertFalse(si.default_item_tax_template)
		self.assertFalse(si.taxes_and_charges)
		self.assertFalse(si.items[0].item_tax_template)

	def test_disabled_company_policy_applies_nothing(self):
		self._upsert_company_policy(enable=0)
		si = self._make_sales_invoice()
		self.assertFalse(si.default_item_tax_template)
		self.assertFalse(si.taxes_and_charges)
		self.assertFalse(si.items[0].item_tax_template)

	def test_disabled_or_cross_company_template_raises(self):
		with self.assertRaises(frappe.ValidationError):
			self._make_sales_invoice(default_item_tax_template=self.item_vat_disabled)
		with self.assertRaises(frappe.ValidationError):
			self._make_sales_invoice(default_item_tax_template=self.other_item_vat)

	def test_sales_order_to_sales_invoice_mapping(self):
		so = frappe.get_doc(
			{
				"doctype": "Sales Order",
				"company": self.company,
				"customer": self.customer,
				"currency": self.company_currency,
				"delivery_date": frappe.utils.nowdate(),
				"set_warehouse": self.warehouse,
				"items": [
					{
						"item_code": self.plain_item,
						"qty": 1,
						"rate": 100,
						"warehouse": self.warehouse,
						"asset_location": frappe.db.get_value("Location", {}, "name"),
					}
				],
			}
		).insert(ignore_permissions=True)
		so.submit()
		si = make_sales_invoice(so.name)
		si.insert(ignore_permissions=True)
		self.assertEqual(si.default_item_tax_template, self.item_vat_18)
		self.assertEqual(si.taxes_and_charges, self.sales_taxes)
		self.assertTrue(len(si.taxes) > 0)

	def test_purchase_invoice_applies_supplier_policy_and_populates_taxes(self):
		save_party_tax_policy(
			"Supplier",
			self.supplier,
			self.company,
			enabled=1,
			default_item_tax_template=self.item_vat_0,
		)
		pi = frappe.get_doc(
			{
				"doctype": "Purchase Invoice",
				"company": self.company,
				"supplier": self.supplier,
				"currency": self.company_currency,
				"set_warehouse": self.warehouse,
				"items": [
					{
						"item_code": self.plain_item,
						"qty": 1,
						"rate": 100,
						"warehouse": self.warehouse,
						"asset_location": frappe.db.get_value("Location", {}, "name"),
					}
				],
			}
		).insert(ignore_permissions=True)
		self.assertEqual(pi.default_item_tax_template, self.item_vat_0)
		self.assertEqual(pi.taxes_and_charges, self.purchase_taxes)
		self.assertTrue(len(pi.taxes) > 0)
		self.assertEqual(pi.items[0].item_tax_template, self.item_vat_0)

	def test_party_tax_policy_api(self):
		name = save_party_tax_policy(
			"Customer",
			self.exempt_customer,
			self.company,
			enabled=1,
			default_item_tax_template=self.item_vat_0,
			remarks="Exempt NGO",
		)
		self.assertTrue(name)
		fetched = get_party_tax_policy("Customer", self.exempt_customer, self.company)
		self.assertEqual(fetched.enabled, 1)
		self.assertEqual(fetched.default_item_tax_template, self.item_vat_0)
		self.assertEqual(fetched.remarks, "Exempt NGO")
