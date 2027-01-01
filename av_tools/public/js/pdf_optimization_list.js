(() => {
	const previous = frappe.listview_settings.File || {};
	frappe.listview_settings.File = {
		...previous,
		onload(listview) {
			previous.onload?.(listview);
			if (!frappe.user.has_role("System Manager")) return;
			const method = "av_tools.pdf_optimizer.service.";
			const run = (action, args = {}) => frappe.call({
				method: method + action,
				args,
				callback: () => frappe.show_alert({ message: __("PDF optimization queued"), indicator: "green" }),
			});
			const select = (retry) => {
				const names = listview.get_checked_items().map(row => row.name);
				if (!names.length) return frappe.msgprint(__("Select File records first."));
				frappe.confirm(__("Rewrite eligible selected PDFs in place? Confirm a current files backup exists."), () =>
					run("optimize_selected", { names, retry: retry ? 1 : 0 }));
			};
			listview.page.add_action_item(__("Optimize Selected PDFs"), () => select(false));
			listview.page.add_action_item(__("Retry Selected Failed PDFs"), () => select(true));
			listview.page.add_menu_item(__("Run PDF Optimization Batch"), () =>
				frappe.confirm(__("Rewrite eligible PDFs in place? Confirm a current files backup exists."), () => run("start_batch")));
			listview.page.add_menu_item(__("Retry Failed Optimizations"), () => run("start_batch", { retry: 1 }));
			listview.page.add_menu_item(__("Preview Optimization Candidates"), () =>
				frappe.call({ method: method + "preview", callback: ({ message }) => {
					const table = $("<div>");
					for (const row of message || []) {
						$("<div>").text(row.file_url + " — " + row.file_size + " bytes").appendTo(table);
					}
					frappe.msgprint({ title: __("Pending PDF candidates"), message: table.html() || __("None") });
				}}));
			listview.page.add_menu_item(__("PDF Optimization Register"), () => frappe.set_route("query-report", "PDF Optimization Register"));
		},
	};
})();
