from frappe.model.document import Document

from av_tools.tax_policy.service import validate_policy


class CompanyTaxPolicy(Document):
	def validate(self):
		validate_policy(self)
