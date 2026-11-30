from frappe.model.document import Document

from av_tools.tax_policy.service import validate_policy


class SupplierTaxPolicy(Document):
	def validate(self):
		validate_policy(self)


def on_doctype_update():
	import frappe

	frappe.db.add_unique("Supplier Tax Policy", ["company", "supplier"])
