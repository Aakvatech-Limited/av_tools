frappe.ui.form.on("Company Tax Policy", {
	setup(frm) {
		for (const field of ["sales_default_item_tax_template","sales_taxes_and_charges_template","purchase_default_item_tax_template","purchase_taxes_and_charges_template"]) {
			frm.set_query(field, () => ({ filters: { company: frm.doc.company, disabled: 0 } }));
		}
	},
});
