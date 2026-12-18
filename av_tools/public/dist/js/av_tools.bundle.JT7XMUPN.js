(() => {
  // ../av_tools/av_tools/public/js/financial_statements_override.js
  (function() {
    frappe.provide("av_tools.financial_drilldown");
    frappe.provide("av_tools.financial_statements");
    const ACCOUNTS_RECEIVABLE_SUMMARY = "Accounts Receivable Summary";
    const GENERAL_LEDGER = "General Ledger";
    const VOUCHER_CONSOLIDATED = "Categorize by Voucher (Consolidated)";
    const DRILLDOWN_ROUTE_METHOD = "av_tools.av_tools.doctype.financial_drilldown_rule.financial_drilldown_rule.get_drilldown_route";
    function get_report_filter_value(fieldname) {
      return frappe.query_report ? frappe.query_report.get_filter_value(fieldname, false) : null;
    }
    function get_report_context() {
      const context = {};
      if (!frappe.query_report || !frappe.query_report.filters)
        return context;
      frappe.query_report.filters.forEach(function(filter) {
        if (!filter.df || !filter.df.fieldname)
          return;
        context[filter.df.fieldname] = filter.get_value();
      });
      return context;
    }
    function get_source_report() {
      const route = frappe.get_route();
      return route && route[0] === "query-report" ? route[1] : null;
    }
    function get_year_start(date_value) {
      const date = date_value || frappe.datetime.get_today();
      return `${date.slice(0, 4)}-01-01`;
    }
    av_tools.financial_drilldown.route = function(data) {
      if (!data)
        return;
      const native_fallback = av_tools.financial_drilldown.original_open_general_ledger;
      const has_account = Boolean(data.account || data.accounts);
      const fallback = function() {
        if (has_account && native_fallback) {
          native_fallback(data);
        }
      };
      frappe.call({
        method: DRILLDOWN_ROUTE_METHOD,
        args: {
          row_context: JSON.stringify(data),
          report_context: JSON.stringify(get_report_context()),
          source_report: get_source_report()
        },
        callback: function(response) {
          const route = response && response.message;
          if (!route || !route.matched || !route.target_report) {
            fallback();
            return;
          }
          frappe.route_options = route.route_options || {};
          frappe.set_route("query-report", route.target_report);
        },
        error: fallback
      });
    };
    av_tools.financial_statements.route_drilldown = av_tools.financial_drilldown.route;
    function install_financial_statements_override() {
      if (typeof erpnext === "undefined" || !erpnext.financial_statements) {
        return false;
      }
      const current_handler = erpnext.financial_statements.open_general_ledger;
      if (current_handler === av_tools.financial_drilldown.route) {
        return true;
      }
      if (current_handler) {
        av_tools.financial_drilldown.original_open_general_ledger = current_handler;
      }
      erpnext.financial_statements.open_general_ledger = av_tools.financial_drilldown.route;
      return true;
    }
    function retry_financial_statement_override() {
      let attempts = 0;
      const install = function() {
        attempts++;
        if (install_financial_statements_override() || attempts >= 100) {
          clearInterval(interval);
        }
      };
      if (install_financial_statements_override())
        return;
      const interval = setInterval(install, 200);
    }
    av_tools.financial_statements.open_customer_general_ledger = function(data) {
      if (!data || data.party_type !== "Customer" || !data.party)
        return;
      const to_date = get_report_filter_value("report_date") || frappe.datetime.get_today();
      frappe.route_options = {
        company: get_report_filter_value("company"),
        from_date: get_year_start(to_date),
        to_date,
        party_type: "Customer",
        party: data.party,
        categorize_by: VOUCHER_CONSOLIDATED
      };
      ["finance_book", "cost_center", "project"].forEach(function(fieldname) {
        const value = get_report_filter_value(fieldname);
        if (value) {
          frappe.route_options[fieldname] = value;
        }
      });
      frappe.set_route("query-report", GENERAL_LEDGER);
    };
    function install_accounts_receivable_summary_override() {
      const report = frappe.query_reports && frappe.query_reports[ACCOUNTS_RECEIVABLE_SUMMARY];
      if (!report || report.__av_tools_customer_gl_override_installed) {
        return Boolean(report);
      }
      const original_formatter = report.formatter;
      report.formatter = function(value, row, column, data, default_formatter, filter) {
        if (column.fieldname === "party") {
          if (data && data.party_type === "Customer" && data.party) {
            column.link_onclick = "av_tools.financial_statements.open_customer_general_ledger(" + JSON.stringify({ party_type: data.party_type, party: data.party }) + ")";
          } else {
            delete column.link_onclick;
          }
        }
        if (original_formatter) {
          return original_formatter.call(
            this,
            value,
            row,
            column,
            data,
            default_formatter,
            filter
          );
        }
        return default_formatter(value, row, column, data);
      };
      report.__av_tools_customer_gl_override_installed = true;
      return true;
    }
    function retry_accounts_receivable_summary_override() {
      let attempts = 0;
      const install = function() {
        attempts++;
        if (install_accounts_receivable_summary_override() || attempts >= 100) {
          clearInterval(interval);
        }
      };
      if (install_accounts_receivable_summary_override())
        return;
      const interval = setInterval(install, 200);
    }
    function is_accounts_receivable_summary_route() {
      const route = frappe.get_route();
      return route && route[0] === "query-report" && route[1] === ACCOUNTS_RECEIVABLE_SUMMARY;
    }
    $(document).on("app_ready startup", retry_financial_statement_override);
    frappe.router.on("change", function() {
      retry_financial_statement_override();
      if (is_accounts_receivable_summary_route()) {
        retry_accounts_receivable_summary_override();
      }
    });
    $(function() {
      retry_financial_statement_override();
      if (is_accounts_receivable_summary_route()) {
        retry_accounts_receivable_summary_override();
      }
    });
  })();

  // ../av_tools/av_tools/public/js/capture_override.js
  (function() {
    var captureSettingsRequest;
    function getCaptureSettings() {
      if (!captureSettingsRequest) {
        captureSettingsRequest = frappe.call("av_tools.av_tools_hooks.capture.get_capture_settings").then(function(response) {
          return response.message;
        }).catch(function() {
          return { enabled: false };
        });
      }
      return captureSettingsRequest;
    }
    function renderStream(capture, settings) {
      var constraints = {
        video: {
          facingMode: { ideal: capture.facing_mode },
          width: { ideal: settings.ideal_width },
          height: { ideal: settings.ideal_height }
        },
        audio: false
      };
      return navigator.mediaDevices.getUserMedia(constraints).then(function(stream) {
        capture.stream = stream;
        capture.dialog.custom_actions.empty();
        capture.dialog.get_primary_btn().off("click");
        capture.setup_take_photo_action();
        capture.setup_preview_action();
        capture.setup_toggle_camera();
        capture.$template.find(".fc-stream-container").show();
        capture.$template.find(".fc-preview-container").hide();
        capture.video = capture.$template.find("video")[0];
        capture.video.srcObject = stream;
        capture.video.load();
        return capture.video.play();
      });
    }
    function installCaptureOverride() {
      if (!frappe.ui || !frappe.ui.Capture || frappe.ui.Capture.__av_tools_capture_override_installed) {
        return;
      }
      var originalRenderStream = frappe.ui.Capture.prototype.render_stream;
      frappe.ui.Capture.prototype.render_stream = function() {
        var capture = this;
        return getCaptureSettings().then(function(settings) {
          if (!settings.enabled) {
            return originalRenderStream.call(capture);
          }
          return renderStream(capture, settings);
        });
      };
      frappe.ui.Capture.__av_tools_capture_override_installed = true;
    }
    $(installCaptureOverride);
  })();
})();
//# sourceMappingURL=av_tools.bundle.JT7XMUPN.js.map
