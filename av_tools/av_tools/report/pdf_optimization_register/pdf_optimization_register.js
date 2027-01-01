frappe.query_reports["PDF Optimization Register"] = {
	filters: [{
		fieldname: "status",
		label: __("Status"),
		fieldtype: "Select",
		options: "\nPending\nOptimized\nSkipped\nFailed\nExcluded",
	}],
};
