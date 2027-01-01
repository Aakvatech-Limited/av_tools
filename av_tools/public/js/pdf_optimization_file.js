frappe.ui.form.on("File", {
	refresh(frm) {
		if (!frappe.user.has_role("System Manager") || frm.is_new() || frm.doc.is_folder ||
			!frm.doc.file_url?.toLowerCase().endsWith(".pdf")) return;
		const excluded = frm.doc.custom_exclude_pdf_optimization;
		frm.add_custom_button(excluded ? __("Allow PDF Optimization") : __("Exclude PDF Optimization"), () =>
			frappe.call({
				method: "av_tools.pdf_optimizer.service.exclude_file",
				args: { name: frm.doc.name, exclude: excluded ? 0 : 1 },
				callback: () => frm.reload_doc(),
			}));
	},
});
