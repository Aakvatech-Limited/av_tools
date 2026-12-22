# AV Tools backlog

## TRIP-01 — Trip Sheet operational reporting (v16)

Status: Implemented in draft PR #317; acceptance and deployment pending.

- [x] Trip Sheet Register: vehicle, driver, route, timing, mileage, fuel, status.
- [x] Vehicle Performance Summary: counts, completed distance, fuel, weighted efficiency, average duration.
- [x] Driver Performance Summary: separate internal employee IDs and external driver names, same measures.
- [x] Trip Reference Tracking: six supported reference types; document-level read permission; one row per reference.
- [x] Report filters, role restrictions, Sidebar and Workspace links.
- [ ] Test non-cancelled trips by start date, inclusive date range, missing/reversed readings, weighted ratio, external drivers with identical names, reference permissions and drilldown.
- [ ] Verify reports on Frappe v16 clean installation and historical migration.
- [ ] Additional dashboard KPI cards for total distance, total fuel, weighted efficiency and average duration: agree fuel unit and measurement scope before implementation. Existing status cards/charts retained.

Reporting basis: start time for all reports; cancelled excluded; only completed trips contribute measured values; null/invalid readings excluded individually; weighted efficiency uses the same valid paired observations. No cross-currency sums. Fuel unit is not defined by the existing schema, so label as recorded units, not litres.

## WBT-01 — Weighbridge Ticket agreed Sales Order pricing (v16)

Status: Implemented in source; draft PR and live UAT/deployment pending.

- [x] Capture the exact Sales Order Item reference when loading or creating a ticket.
- [x] Resolve each ticket line from the Sales Order Item rate, including discounted and zero rates. Never query Item Price for an order-linked line or silently fall back on an invalid source.
- [x] For tickets without a Sales Order, resolve the valid Selling Price List rate by posting date, customer and UOM. Store currency, line rate/amount and ticket total.
- [x] Recalculate on the server when saving/submitting and preview on draft changes; reject ambiguous legacy order links and invalid company/customer references.
- [x] Use exact order-row identifiers when mapping to Sales Invoice, preserving mapped commercial pricing and unrelated configured transport lines.
- [x] Preserve existing weight-only sites until ticket pricing is enabled; provide a configurable legacy total uplift, not a fixed VAT rate.
- [x] Add isolated pricing regression tests and a Frappe integration test.
- [ ] On a disposable supported v16 bench, run clean install, base-to-head migration and the Frappe integration tests; validate actual invoice save/submit, roles and client preview.
- [ ] At BdCEL, coordinate replacement of the legacy Get Total Amount client script, enable native pricing, configure the existing total uplift if applicable, and verify the printed total. Do not alter historical submitted tickets.

See [setup and acceptance checklist](docs/weighbridge-ticket-pricing.md).

For IFRS 18 and subsequent financial-report template work, see [docs/backlog.md](docs/backlog.md).
