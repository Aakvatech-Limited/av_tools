app_name = "av_tools"
app_title = "Av Tools"
app_publisher = "Aakvatech"
app_description = "Av Tools"
app_email = "info@aakvatech.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Desktop opens the existing Workspace route; it is not a custom Page.
add_to_apps_screen = [
	{
		"name": "av_tools",
		"logo": "/assets/av_tools/images/av_tools.svg",
		"title": "AV Tools",
		"route": "/desk/av-tools",
	}
]

# Trade In extends ERPNext transactions and has no standalone navigation records.
code_only_modules = {"Trade In": ["Av Tools"]}

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/av_tools/css/av_tools.css"
app_include_js = [
	"/assets/av_tools/js/financial_statements_override.js",
	"/assets/av_tools/js/ai_assist.js",
	"/assets/av_tools/js/parallel_approval.js",
	"/assets/av_tools/js/relationship_map.js",
	"av_tools.bundle.js",
]
app_include_css = "/assets/av_tools/css/theme.css"

# include js, css files in header of web template
web_include_css = "/assets/av_tools/css/theme.css"
# web_include_js = "/assets/av_tools/js/av_tools.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "av_tools/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
doctype_js = {
	"File": "public/js/pdf_optimization_file.js",
	"Asset": ["public/js/asset_accounting_audit.js", "public/js/asset_lifecycle.js"],
	"Sales Invoice": [
		"selling_pricing_engine/sales.js",
		"weigh_bridge/doctype/sales_invoice_weighbridge_ticket.js",
		"authotp/api/sales_invoice.js",
		"av_tools/sales_invoice.js",
		"av_tools/item_remaining_qty.js",
		"public/js/item_wise_tax_detail_rebuild.js",
	],
	"Delivery Note": [
		"weigh_bridge/doctype/delivery_note_weighbridge_ticket.js",
		"av_tools/delivery_note.js",
	],
	"Sales Order": [
		"selling_pricing_engine/sales.js",
		"weigh_bridge/doctype/sales_order_weighbridge_ticket.js",
		"av_tools/sales_order.js",
	],
	"Purchase Order": [
		"weigh_bridge/doctype/purchase_order_weighbridge_ticket.js",
		"av_tools/purchase_order.js",
	],
	"Stock Entry": "av_tools/stock_entry.js",
	"Purchase Invoice": [
		"weigh_bridge/doctype/purchase_invoice_weighbridge_ticket.js",
		"public/js/purchase_invoice_assets.js",
		"public/js/item_wise_tax_detail_rebuild.js",
	],
	"Purchase Receipt": "weigh_bridge/doctype/purchase_receipt_weighbridge_ticket.js",
	"Material Request": "av_tools/material_request.js",
	"Supplier Quotation": "av_tools/supplier_quotation.js",
	"Customer": [
		"authotp/api/customer.js",
		"sales/customer.js",
		"public/js/party_tax_policy.js",
	],
	"Supplier": "public/js/party_tax_policy.js",
	"Account": ["av_tools/account.js", "public/js/bank_account_setup.js"],
	"Quotation": "selling_pricing_engine/sales.js",
}
doctype_list_js = {
	"File": "public/js/pdf_optimization_list.js",
	"Bank Transaction": "public/js/bank_transaction_list.js",
	"Sales Invoice": "public/js/item_wise_tax_detail_rebuild_list.js",
	"Purchase Invoice": "public/js/item_wise_tax_detail_rebuild_list.js",
}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "av_tools/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
jinja = {
	"methods": [
		"av_tools.av_tools_hooks.qr_utils.generate_approver_qr",
		"av_tools.av_tools_hooks.qr_utils.get_qr_svg",
	],
}

# Installation
# ------------

# before_install = "av_tools.install.before_install"
before_install = "av_tools.install.before_install"
after_install = [
	"av_tools.dashboard_sync.execute",
	"av_tools.install.run_migration_patches",
	"av_tools.utils.create_custom_fields.execute",
	"av_tools.utils.create_property_setter.execute",
	"av_tools.utils.module_ownership.execute",
]
after_migrate = [
	"av_tools.dashboard_sync.execute",
	"av_tools.utils.create_custom_fields.execute",
	"av_tools.utils.create_property_setter.execute",
	"av_tools.utils.module_ownership.execute",
	"av_tools.patches.v1_0.migrate_ai_integration_site_data.execute",
	"av_tools.patches.v1_0.migrate_report_extension_site_data.execute",
	"av_tools.patches.v1_0.ensure_financial_drilldown_reports.execute",
	"av_tools.patches.v1_0.seed_financial_drilldown_rules.execute",
	"av_tools.patches.v1_0.upgrade_financial_drilldown_rules_pr02.execute",
	"av_tools.patches.v1_0.upgrade_financial_drilldown_rules_pr04.execute",
	"av_tools.patches.v1_0.upgrade_financial_drilldown_rules_pr05.execute",
	"av_tools.patches.v1_0.upgrade_financial_drilldown_rules_pr07.execute",
	"av_tools.banking.setup.after_migrate",
	"av_tools.patches.v1_0.seed_ifrs18_financial_report_template.execute",
]

# Uninstallation
# ------------

# before_uninstall = "av_tools.uninstall.before_uninstall"
# after_uninstall = "av_tools.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "av_tools.utils.before_app_install"
# after_app_install = "av_tools.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "av_tools.utils.before_app_uninstall"
# after_app_uninstall = "av_tools.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "av_tools.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Bootinfo
# --------

extend_bootinfo = "av_tools.av_tools_hooks.parallel_approval.boot_session"

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }
doc_events = {
	"File": {
		"validate": "av_tools.pdf_optimizer.service.preserve_tracking",
		"after_insert": "av_tools.pdf_optimizer.service.enqueue_new_pdf",
	},
	"Bank Transaction": {
		"before_validate": "av_tools.banking.generation.validate_source",
		"before_insert": "av_tools.banking.generation.require_live_generation",
		"before_cancel": "av_tools.banking.generation.release_source",
		"before_discard": "av_tools.banking.generation.release_source",
	},
	"Sales Invoice": {
		"validate": [
			"av_tools.weigh_bridge.validation.validate_weighbridge_ticket",
			"av_tools.av_tools_hooks.trade_in.validate_trade_in_serial_no_and_batch",
			"av_tools.av_tools_hooks.trade_in.validate_trade_in_sales_percentage",
			"av_tools.av_tools_hooks.item_remaining_qty.validate_items_remaining_qty",
			"av_tools.av_tools_hooks.sales_invoice_payment.validate_payment_allocation",
		],
		"before_submit": "av_tools.authotp.api.sales_invoice.before_submit",
		"on_submit": "av_tools.av_tools_hooks.trade_in.create_trade_in_stock_entry",
		"on_cancel": "av_tools.av_tools_hooks.trade_in.cancel_trade_in_stock_entry",
	},
	"Delivery Note": {"validate": "av_tools.weigh_bridge.validation.validate_weighbridge_ticket"},
	"Sales Order": {"validate": "av_tools.weigh_bridge.validation.validate_weighbridge_ticket"},
	"Purchase Order": {
		"validate": [
			"av_tools.weigh_bridge.validation.validate_weighbridge_ticket",
			"av_tools.av_tools_hooks.purchase_order.target_warehouse_based_price_list",
		]
	},
	"Supplier Quotation": {"onload": "av_tools.av_tools_hooks.supplier_quotation.set_skip_mr_rates_onload"},
	"Purchase Invoice": {
		"validate": [
			"av_tools.weigh_bridge.validation.validate_weighbridge_ticket",
			"av_tools.asset_reconciliation.purchase_assets.validate_purchase_invoice",
		],
		"on_submit": "av_tools.asset_reconciliation.purchase_assets.create_draft_assets",
		"before_cancel": "av_tools.asset_reconciliation.purchase_assets.cancel_invoice_assets",
	},
	"Asset": {"before_validate": "av_tools.asset_reconciliation.purchase_assets.validate_asset_source"},
	"Purchase Receipt": {"validate": "av_tools.weigh_bridge.validation.validate_weighbridge_ticket"},
	"Stock Entry": {
		"validate": "av_tools.av_tools_hooks.stock_entry.set_bom_guided_qty",
	},
	"Custom DocPerm": {
		"validate": "av_tools.av_tools_hooks.custom_docperm.grant_dependant_access",
	},
	"Account": {
		"on_update": "av_tools.av_tools_hooks.account.create_indirect_expense_item",
		"after_insert": "av_tools.av_tools_hooks.account.create_indirect_expense_item",
	},
	"Notification Log": {
		"after_insert": "av_tools.google_chat_conversations.notification.enqueue_notification_log",
	},
	"*": {
		"validate": ["av_tools.av_tools.doctype.visibility.visibility.run_visibility"],
		"onload": ["av_tools.av_tools.doctype.visibility.visibility.run_visibility"],
		"before_insert": ["av_tools.av_tools.doctype.visibility.visibility.run_visibility"],
		"after_insert": [
			"av_tools.av_tools.doctype.visibility.visibility.run_visibility",
			"av_tools.av_tools_hooks.parallel_approval.sync_approver_shares",
		],
		"before_naming": ["av_tools.av_tools.doctype.visibility.visibility.run_visibility"],
		"before_change": ["av_tools.av_tools.doctype.visibility.visibility.run_visibility"],
		"before_update_after_submit": ["av_tools.av_tools.doctype.visibility.visibility.run_visibility"],
		"before_validate": ["av_tools.av_tools.doctype.visibility.visibility.run_visibility"],
		"before_save": ["av_tools.av_tools.doctype.visibility.visibility.run_visibility"],
		"on_update": [
			"av_tools.av_tools.doctype.visibility.visibility.run_visibility",
			"av_tools.av_tools_hooks.parallel_approval.sync_approver_shares",
		],
		"before_submit": [
			"av_tools.av_tools.doctype.visibility.visibility.run_visibility",
			"av_tools.av_tools_hooks.parallel_approval.block_submit_if_not_approved",
		],
		"autoname": ["av_tools.av_tools.doctype.visibility.visibility.run_visibility"],
		"on_cancel": ["av_tools.av_tools.doctype.visibility.visibility.run_visibility"],
		"on_trash": ["av_tools.av_tools.doctype.visibility.visibility.run_visibility"],
		"on_submit": ["av_tools.av_tools.doctype.visibility.visibility.run_visibility"],
		"on_update_after_submit": ["av_tools.av_tools.doctype.visibility.visibility.run_visibility"],
		"on_change": ["av_tools.av_tools.doctype.visibility.visibility.run_visibility"],
	},
}

# Scheduled Tasks
# ---------------

scheduler_events = {
	"hourly": ["av_tools.pdf_optimizer.service.enqueue_batch"],
	"cron": {
		"0 */6 * * *": [
			"av_tools.av_tools.doctype.parking_bill.parking_bill.check_bills_all_vehicles",
		]
	},
	"daily": [
		"av_tools.av_tools.doctype.visibility.visibility.trigger_daily_alerts",
		"av_tools.compliance.doctype.license_register.license_register.update_license_statuses",
	],
}

# Testing
# -------

# before_tests = "av_tools.install.before_tests"

# Overriding Methods
# ------------------------------
#
override_whitelisted_methods = {
	"erpnext.stock.doctype.material_request.material_request.make_supplier_quotation": "av_tools.av_tools_hooks.supplier_quotation.make_supplier_quotation",
	"frappe.desk.search.search_link": "av_tools.av_tools_hooks.item_search.search_link",
	"frappe.desk.search.search_widget": "av_tools.av_tools_hooks.item_search.search_widget",
	"frappe.desk.query_report.get_script": "av_tools.av_tools_hooks.query_report.get_script",
	"erpnext.buying.doctype.purchase_order.purchase_order.update_status": "av_tools.av_tools_hooks.generic_erp_behavior_overrides.update_purchase_order_status",
	"erpnext.buying.doctype.purchase_order.purchase_order.close_or_unclose_purchase_orders": "av_tools.av_tools_hooks.generic_erp_behavior_overrides.close_or_unclose_purchase_orders",
	"erpnext.stock.doctype.material_request.material_request.update_status": "av_tools.av_tools_hooks.generic_erp_behavior_overrides.update_material_request_status",
	"erpnext.stock.get_item_details.get_item_details": "av_tools.av_tools_hooks.generic_erp_behavior_overrides.get_item_details",
}

# Override doctype class to intercept report execution
# ReportOverride subclasses frappe's own Report; this is the documented hook.
# nosemgrep: frappe-semgrep-rules.rules.override-doctype-class
override_doctype_class = {"Report": "av_tools.av_tools_hooks.report_override.ReportOverride"}
extend_doctype_class = {
	"Salary Slip": [
		"av_tools.payroll.fixed_30_days.FixedThirtyDaySalarySlip",
		"av_tools.payroll.deduction_protection.ProtectedSalarySlip",
	],
	"Purchase Invoice": ["av_tools.asset_reconciliation.purchase_assets.NoTimeAppropriationPurchaseInvoice"],
	"Quotation": ["av_tools.selling_pricing_engine.sales.SellingPricingMixin"],
	"Sales Order": ["av_tools.selling_pricing_engine.sales.SellingPricingMixin"],
	"Sales Invoice": ["av_tools.selling_pricing_engine.sales.SellingPricingMixin"],
	"Journal Entry": ["av_tools.compatibility.journal_entry_cancel.JournalEntryCancellationCompatibility"],
}
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "av_tools.task.get_dashboard_data"
# }
override_doctype_dashboards = {
	"Asset": "av_tools.asset_reconciliation.dashboard.asset",
	"Purchase Invoice": [
		"av_tools.asset_reconciliation.dashboard.purchase_invoice",
		"av_tools.tax_detail_rebuild.connections.purchase_invoice",
	],
	"Sales Invoice": "av_tools.tax_detail_rebuild.connections.sales_invoice",
	"Journal Entry": "av_tools.asset_reconciliation.dashboard.journal_entry",
}

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["av_tools.utils.before_request"]
# after_request = ["av_tools.utils.after_request"]

# Job Events
# ----------
# before_job = ["av_tools.utils.before_job"]
# after_job = ["av_tools.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"av_tools.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Generic tax policy runs before native validation, without overriding item details.
for _tax_doctype in [
	"Quotation",
	"Sales Order",
	"Delivery Note",
	"Sales Invoice",
	"POS Invoice",
	"Supplier Quotation",
	"Purchase Order",
	"Purchase Receipt",
	"Purchase Invoice",
]:
	_dt_events = doc_events.setdefault(_tax_doctype, {})
	_existing = _dt_events.get("before_validate")
	if isinstance(_existing, list):
		if "av_tools.tax_policy.service.apply_tax_defaults" not in _existing:
			_existing.append("av_tools.tax_policy.service.apply_tax_defaults")
	elif _existing:
		_dt_events["before_validate"] = [_existing, "av_tools.tax_policy.service.apply_tax_defaults"]
	else:
		_dt_events["before_validate"] = "av_tools.tax_policy.service.apply_tax_defaults"
