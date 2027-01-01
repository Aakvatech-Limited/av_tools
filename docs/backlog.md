# AV Tools feature backlog

See the [existing backlog](../backlog.md) for previously tracked workstreams.

## FIN-IFRS18-01 — IFRS 18 Statement of Profit or Loss (v16)

Status: Implemented in source; draft PR, deployment acceptance pending.

- [x] Export the verified 40-row Demo16 native Financial Report Template and 13 supplementary Account Categories.
- [x] Add post-model-sync patch, fresh install support through existing patch runner and retry on migrate.
- [x] Preserve existing templates (including disabled records), account categories, standard reports and GL accounts.
- [x] Cover schema guard, repeat execution, preservation and signed formulas with isolated tests.
- [x] Provide accountant-facing mapping, reconciliation and acceptance instructions.
- [ ] Verify exact PR revision on clean Frappe/ERPNext v16 install and base-to-head migration, including two migrations and customer configuration preservation.
- [ ] Verify non-zero live balances in all categories, native report navigation, roles, permission isolation and first use.
- [ ] Confirm runtime/Pilot packaging, branch protections and applicable CI at the exact remote head.

The Demo16 template reconciled in 2025 and 2026 with zero variance; unmapped amounts must
be reviewed before using this for formal IFRS 18 reporting. See [setup and acceptance](ifrs18-financial-report-template.md).

## WBT-02 — Preserve Weighbridge Ticket references on Credit Notes (v16)

Status: Implemented in source; P1 bug fix, draft PR pending Frappe v16 acceptance.

- [x] Preserve original header and item ticket references on valid Credit Notes against submitted Sales Invoices, including full and partial returns.
- [x] Exempt those references from ticket ownership, quantity consumption and Sales Order pricing checks; keep ERPNext return quantity controls.
- [x] Ensure client fetches never replace return rows, quantities, prices or dates or claim/release original ticket allocations; audit save, submit and cancellation paths.
- [x] Reject unrelated ticket references and retain normal invoice controls and Sales Order pricing.
- [x] Add nine focused regression tests and a Bench full/partial return lifecycle test.
- [ ] Run the Bench integration test and confirm native return mapping, standard quantity limits, cancellation, browser UAT, Pilot runtime and CI before deployment.

Credit Notes with ticket references must point to a submitted non-return Sales Invoice of the same company/customer. Ticket-linked rows must match their original Sales Invoice Item. The Credit Note API is reference-only; it does not claim tickets or map weights. No schema, role, navigation or analytics changes.

Local evidence: 16 Python tests passed with a lightweight mocked Frappe runtime (nine new, seven existing pricing); JavaScript syntax and mocked client events passed. No live site available; real Frappe integration and deployment checks remain pending.


## PDF-01 — Site-controlled PDF storage optimization (v16)

Status: Implemented in source; draft PR and runtime acceptance pending.

- [x] Opt-in Ghostscript dependency, settings, backup acknowledgement and automatic/selected batch processing.
- [x] Local file safety, shared metadata/hash, rollback/recovery, signature/encryption checks, output validation, deduplication and retry/exclusion.
- [x] System Manager Desk actions, report, KPI cards, chart, dashboard and navigation.
- [x] Eight isolated engine/worker regression tests (including real Ghostscript) and onboarding guide.
- [ ] Clean installation, upgrade, worker recovery and role/UI acceptance on a disposable v16 bench.
- [ ] Confirm CI, Pilot runtime and branch protections.

See [PDF optimization onboarding](pdf-optimization.md).
