for (const partyType of ["Customer", "Supplier"]) {
	const policyDoctype = `${partyType} Tax Policy`;
	const taxesOptions =
		partyType === "Customer"
			? "Sales Taxes and Charges Template"
			: "Purchase Taxes and Charges Template";

	frappe.ui.form.on(partyType, {
		refresh(frm) {
			if (frm.is_new() || !frappe.model.can_read(policyDoctype)) return;

			const btn = frm.add_custom_button(__("Tax Policy"), () =>
				openPartyTaxPolicyDialog(frm, partyType, taxesOptions)
			);

			const defaultCompany = frappe.defaults.get_user_default("Company");
			if (defaultCompany) {
				frappe.call({
					method: "av_tools.tax_policy.service.get_party_tax_policy",
					args: { party_type: partyType, party: frm.doc.name, company: defaultCompany },
					callback: (r) => {
						const d = r.message;
						if (!d) return;
						if (d.enabled) {
							btn.html(
								`<span class="indicator green"></span> ${__(
									"Tax Policy (Active)"
								)}`
							);
						} else {
							btn.html(
								`<span class="indicator gray"></span> ${__(
									"Tax Policy (Disabled)"
								)}`
							);
						}
					},
				});
			}
		},
	});
}

function openPartyTaxPolicyDialog(frm, partyType, taxesOptions) {
	const defaultCompany = frappe.defaults.get_user_default("Company") || "";

	const dialog = new frappe.ui.Dialog({
		title: __("{0} Tax Policy", [partyType]),
		fields: [
			{
				fieldname: "company",
				fieldtype: "Link",
				label: __("Company"),
				options: "Company",
				reqd: 1,
				default: defaultCompany,
				onchange: () => loadPolicy(),
			},
			{
				fieldname: "enabled",
				fieldtype: "Check",
				label: __("Enabled"),
				default: 1,
			},
			{
				fieldname: "default_item_tax_template",
				fieldtype: "Link",
				label: __("Default Item Tax Template"),
				options: "Item Tax Template",
				get_query: () => ({
					filters: { company: dialog.get_value("company"), disabled: 0 },
				}),
			},
			{
				fieldname: "taxes_and_charges_template",
				fieldtype: "Link",
				label: __("Taxes and Charges Template"),
				options: taxesOptions,
				get_query: () => ({
					filters: { company: dialog.get_value("company"), disabled: 0 },
				}),
			},
			{
				fieldname: "remarks",
				fieldtype: "Small Text",
				label: __("Remarks"),
			},
		],
		primary_action_label: __("Save"),
		primary_action(values) {
			frappe.call({
				method: "av_tools.tax_policy.service.save_party_tax_policy",
				args: {
					party_type: partyType,
					party: frm.doc.name,
					...values,
				},
				freeze: true,
				callback: () => {
					frappe.show_alert({
						message: __("Tax Policy saved"),
						indicator: "green",
					});
					dialog.hide();
					frm.refresh();
				},
			});
		},
	});

	function loadPolicy() {
		const company = dialog.get_value("company");
		if (!company) return;
		frappe.call({
			method: "av_tools.tax_policy.service.get_party_tax_policy",
			args: { party_type: partyType, party: frm.doc.name, company },
			callback: (r) => {
				const d = r.message || {};
				dialog.set_values({
					enabled: d.name ? d.enabled : 1,
					default_item_tax_template: d.default_item_tax_template || "",
					taxes_and_charges_template: d.taxes_and_charges_template || "",
					remarks: d.remarks || "",
				});
			},
		});
	}

	dialog.show();
	if (defaultCompany) loadPolicy();
}
