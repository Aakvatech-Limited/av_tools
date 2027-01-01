from frappe.model.document import Document

from av_tools.pdf_optimizer.service import validate_settings


class PDFOptimizationSettings(Document):
	def validate(self):
		validate_settings(self)
