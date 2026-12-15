frappe.query_reports["Vehicle Performance Summary"] = {
	filters: [
		{fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.month_start(), reqd: 1},
		{fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1},
		{fieldname: "vehicle", label: __("Vehicle"), fieldtype: "Link", options: "Vehicle"},
		{fieldname: "driver", label: __("Driver"), fieldtype: "Link", options: "Employee"},
		{fieldname: "transporter_type", label: __("Transporter Type"), fieldtype: "Select", options: "\nInternal Transporter\nExternal Transporter"},
		{fieldname: "status", label: __("Trip Status"), fieldtype: "Select", options: "\nDraft\nIn Transit\nCompleted"},
	],
};
