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

Status: Pending implementation (P1 bug fix).

- [ ] Preserve original header and item ticket references on valid Credit Notes against submitted Sales Invoices, including full and partial returns.
- [ ] Exempt those references from ticket ownership, quantity consumption and Sales Order pricing checks; keep ERPNext return quantity controls.
- [ ] Ensure client fetches never replace return rows, quantities, prices or dates or claim/release original ticket allocations; audit save, submit and cancellation paths.
- [ ] Reject unrelated ticket references and retain normal invoice controls and Sales Order pricing.
- [ ] Add regression tests and verify Frappe v16 acceptance before deployment.
