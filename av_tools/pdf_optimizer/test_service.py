import unittest
from types import SimpleNamespace
from unittest.mock import patch

from av_tools.pdf_optimizer import service


class Row(dict):
	__getattr__ = dict.__getitem__


class TestPDFService(unittest.TestCase):
	def test_disabled_without_backup(self):
		self.assertFalse(service.enabled(SimpleNamespace(enabled=1, backup_confirmed=0)))
		self.assertFalse(service.enabled(SimpleNamespace(enabled=0, backup_confirmed=1)))
		self.assertTrue(service.enabled(SimpleNamespace(enabled=1, backup_confirmed=1)))

	def test_shared_exclusion_prevents_compression(self):
		rows = [Row(name="A"), Row(name="B", **{service.EXCLUDE: 1})]
		with patch.object(service, "rows_for", return_value=rows), patch.object(
			service, "mark"
		) as mark, patch.object(service, "render") as render:
			service.process("/private/files/a.pdf", SimpleNamespace())
			render.assert_not_called()
			mark.assert_called_once_with(rows, "Excluded", "A shared File record is excluded")

	def test_terminal_alias_not_reprocessed(self):
		rows = [Row(name="A", **{service.STATUS: "Optimized", service.ORIGINAL: 1000}),
			Row(name="B", **{service.STATUS: "Pending"})]
		with patch.object(service, "rows_for", return_value=rows), patch.object(
			service, "mark"
		) as mark, patch.object(service, "render") as render:
			service.process("/files/a.pdf", SimpleNamespace())
			render.assert_not_called()
			mark.assert_called_once_with(rows, "Optimized", "", **{service.ORIGINAL: 1000})

	def test_mark_updates_all_aliases(self):
		rows = [Row(name="A"), Row(name="B")]
		with patch.object(service, "frappe") as frappe:
			service.mark(rows, "Optimized", "ok", file_size=500, content_hash="hash",
				**{service.ORIGINAL: 1000})
			self.assertEqual(frappe.db.set_value.call_count, 2)
			for call in frappe.db.set_value.call_args_list:
				_, name, values = call.args
				self.assertIn(name, ("A", "B"))
				self.assertEqual(values["file_size"], 500)
				self.assertEqual(values["content_hash"], "hash")
				self.assertEqual(values[service.ORIGINAL], 1000)
