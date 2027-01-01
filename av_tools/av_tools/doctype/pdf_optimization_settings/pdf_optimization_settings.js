frappe.ui.form.on("PDF Optimization Settings", {
	refresh(frm) {
		frm.add_custom_button(__("Optimization Register"), () => frappe.set_route("query-report", "PDF Optimization Register"));
		frm.add_custom_button(__("File List"), () => frappe.set_route("List", "File"));
	},
});
