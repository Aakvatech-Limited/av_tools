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
