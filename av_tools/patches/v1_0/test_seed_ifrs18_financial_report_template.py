"""Isolated installer and exported formula regression tests (no database required)."""

import ast
import importlib.util
import json
import operator
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

PATCH_PATH = Path(__file__).with_name("seed_ifrs18_financial_report_template.py")
spec = importlib.util.spec_from_file_location("ifrs18_seed_under_test", PATCH_PATH)
seed = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules, {"frappe": MagicMock()}):
	spec.loader.exec_module(seed)


class TestIFRS18Seed(unittest.TestCase):
	def setUp(self):
		self.config = seed.load_configuration()
		self.records = {}
		self.doctypes = {"Account", "Account Category", "Financial Report Template", "Financial Report Row"}
		self.frappe = MagicMock()
		self.frappe.db.exists.side_effect = self.exists
		self.frappe.get_meta.side_effect = self.meta
		self.frappe.get_doc.side_effect = self.get_doc
		self.frappe_patch = patch.object(seed, "frappe", self.frappe)
		self.frappe_patch.start()
		self.addCleanup(self.frappe_patch.stop)

	def exists(self, doctype, name):
		if doctype == "DocType":
			return name in self.doctypes
		return (doctype, name) in self.records

	def meta(self, doctype):
		return SimpleNamespace(
			has_field=lambda field: True,
			get_field=lambda field: SimpleNamespace(
				options="Financial Report Row" if field == "rows" else "Profit and Loss Statement"
			),
		)

	def get_doc(self, data):
		def insert(**kwargs):
			self.assertTrue(kwargs["ignore_permissions"])
			key = (data["doctype"], data.get("template_name") or data["account_category_name"])
			self.assertNotIn(key, self.records)
			self.records[key] = deepcopy(data)

		return SimpleNamespace(insert=insert)

	def test_fresh_install_and_repeat_migration(self):
		seed.execute()
		first = deepcopy(self.records)
		self.assertEqual(len(first), 14)
		template = first[("Financial Report Template", self.config["template"]["template_name"])]
		self.assertEqual(len(template["rows"]), 40)
		seed.execute()
		self.assertEqual(self.records, first)
		self.assertEqual(self.frappe.get_doc.call_count, 14)
		self.frappe.db.commit.assert_not_called()

	def test_existing_disabled_customized_records_preserved(self):
		template_name = self.config["template"]["template_name"]
		category_name = self.config["categories"][0]["account_category_name"]
		template_key = ("Financial Report Template", template_name)
		category_key = ("Account Category", category_name)
		self.records[template_key] = {"disabled": 1, "rows": [{"custom": "keep"}]}
		self.records[category_key] = {"description": "customer policy", "root_type": ""}
		existing = deepcopy(self.records)
		seed.execute()
		for key, value in existing.items():
			self.assertEqual(self.records[key], value)
		self.assertEqual(len(self.records), 14)
		self.assertEqual(self.frappe.get_doc.call_count, 12)

	def test_missing_schema_skips_then_retries(self):
		self.doctypes.remove("Financial Report Row")
		seed.execute()
		self.frappe.get_doc.assert_not_called()
		self.frappe.logger.return_value.warning.assert_called_once()
		self.doctypes.add("Financial Report Row")
		seed.execute()
		self.assertEqual(len(self.records), 14)

	def test_incompatible_schema_skips_without_partial_writes(self):
		self.frappe.get_meta.return_value = SimpleNamespace(has_field=lambda field: False)
		self.frappe.get_meta.side_effect = None
		seed.execute()
		self.frappe.get_doc.assert_not_called()

	def test_native_validation_failure_propagates(self):
		self.frappe.get_doc.side_effect = ValueError("native validation failure")
		with self.assertRaisesRegex(ValueError, "native validation failure"):
			seed.execute()
		self.frappe.db.commit.assert_not_called()

	def test_export_shape_and_signs(self):
		rows = self.config["template"]["rows"]
		codes = [row["reference_code"] for row in rows if row["reference_code"]]
		self.assertEqual(len(set(codes)), len(codes))
		self.assertEqual(len(self.config["categories"]), 13)
		for row in rows:
			self.assertFalse({"name", "owner", "modified", "parent", "creation"} & row.keys())
			if row["data_source"] == "Account Data":
				self.assertEqual(row["reverse_sign"], 1)
				self.assertEqual(row["balance_type"], "Period Movement (Debits - Credits)")
				self.assertIsNotNone(json.loads(row["calculation_formula"]))

	def test_signed_subtotals_with_nonzero_values_in_all_categories(self):
		values = {
			"REV": 5000, "COS": -3000, "ODC": 0, "OOI": 100, "SELL": -250,
			"ADMIN": -450, "RD": -50, "OOE": -100, "UNINC": 0, "UNEXP": 0,
			"III": 50, "DIV": 30, "ASSOC": 40, "OII": 20, "IE": 0,
			"BI": -150, "LI": -30, "OFE": -10, "FI": 0, "CT": -330,
			"DT": -30, "TX": 0, "DO": -40, "ACTINC": 5240, "ACTEXP": -4440,
		}

		def evaluate(node):
			if isinstance(node, ast.Name):
				return values[node.id]
			if isinstance(node, ast.Constant):
				return node.value
			if isinstance(node, ast.BinOp):
				op = {ast.Add: operator.add, ast.Sub: operator.sub}[type(node.op)]
				return op(evaluate(node.left), evaluate(node.right))
			if isinstance(node, ast.Call) and node.func.id == "round":
				return round(*(evaluate(arg) for arg in node.args))
			raise AssertionError(f"Unexpected formula AST: {ast.dump(node)}")

		for row in self.config["template"]["rows"]:
			if row["data_source"] == "Calculated Amount":
				values[row["reference_code"]] = evaluate(ast.parse(row["calculation_formula"], mode="eval").body)
		for code, expected in {
			"GP": 2000, "OP": 1250, "PBFIT": 1390, "PBT": 1200,
			"PCO": 840, "PAT": 800, "DIFF": 0,
		}.items():
			self.assertEqual(values[code], expected, code)


if __name__ == "__main__":
	unittest.main()
