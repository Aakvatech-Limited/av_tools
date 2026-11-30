frappe.ui.form.on("Customer Tax Policy", {
	setup(frm) {
		for (const field of ["default_item_tax_template","taxes_and_charges_template"]) {
			frm.set_query(field, () => ({ filters: { company: frm.doc.company, disabled: 0 } }));
		}
	},
});
