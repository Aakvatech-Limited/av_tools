from frappe.model.document import Document

from av_tools.tax_policy.service import validate_policy


class CustomerTaxPolicy(Document):
	def validate(self):
		validate_policy(self)


def on_doctype_update():
	import frappe

	frappe.db.add_unique("Customer Tax Policy", ["company", "customer"])
