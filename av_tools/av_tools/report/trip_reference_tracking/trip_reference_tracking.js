frappe.query_reports["Trip Reference Tracking"] = {
	filters: [
		{fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.month_start(), reqd: 1},
		{fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1},
		{fieldname: "vehicle", label: __("Vehicle"), fieldtype: "Link", options: "Vehicle"},
		{fieldname: "driver", label: __("Driver"), fieldtype: "Link", options: "Employee"},
		{fieldname: "transporter_type", label: __("Transporter Type"), fieldtype: "Select", options: "\nInternal Transporter\nExternal Transporter"},
		{fieldname: "status", label: __("Trip Status"), fieldtype: "Select", options: "\nDraft\nIn Transit\nCompleted"},
		{fieldname: "reference_doctype", label: __("Reference Type"), fieldtype: "Select", options: "\nPurchase Order\nDelivery Note\nPurchase Receipt\nPurchase Invoice\nSales Order\nStock Entry"},
		{fieldname: "reference_document", label: __("Reference Document"), fieldtype: "Dynamic Link", options: "reference_doctype", depends_on: "eval:doc.reference_doctype"},
	],
};
