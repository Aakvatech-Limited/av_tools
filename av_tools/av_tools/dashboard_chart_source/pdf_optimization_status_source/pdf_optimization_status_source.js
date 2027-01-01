frappe.provide("frappe.dashboards.chart_sources");
frappe.dashboards.chart_sources["PDF Optimization Status Source"] = {
	method: "av_tools.pdf_optimizer.analytics.status_chart",
	filters: [],
};
