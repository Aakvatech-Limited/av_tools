# IFRS 18 Statement of Profit or Loss (ERPNext v16)

## Install and upgrade

This is an optional native ERPNext Financial Report Template for conventional non-financial
businesses, not a new Script Report or a statutory compliance certification.

Prerequisites: a supported Frappe v16 + ERPNext v16 site exposing Account Category,
Financial Report Template and Financial Report Row with the required fields. Install ERPNext
before av_tools. Use your site's existing Accounts roles and company permissions.

For an existing site, deploy the reviewed av_tools revision and run:

```sh
bench --site <site> migrate
```

For a fresh site (after installing ERPNext and its dependencies):

```sh
bench --site <site> install-app av_tools
```

The post-model-sync patch is included in the existing av_tools fresh-install patch runner.
An idempotent after_migrate hook also retries the setup if the compatible schema was previously
unavailable. The installer creates the 13 missing supplementary Account Categories and the
40-row template only if absent. It does not save existing records, relabel categories, change
accounts, post GL entries, create new permissions, or modify standard reports. Missing schema
is logged and skipped; native validation failures propagate rather than silently creating
an incomplete template. No explicit commit is performed by this patch. Use **Disabled** to
retain an intentionally disabled template; deliberately deleted seed records will be recreated
on the next migration. Retry a failed migration after resolving the logged error.

## First use

1. An Accounts Manager reviews the **Financial Report Template** named
   **IFRS 18 - Statement of Profit or Loss** and the Account Category list.
2. Map accounts to the applicable categories after assessing the underlying transactions.
   Existing standard categories are reused; the supplementary categories allow additional detail.
   An accountant should review legacy account-name filters for selling and administrative costs.
3. An Accounts User, Accounts Manager or Auditor with normal report/company permissions opens
   **Profit and Loss Statement** from Accounting or search.
4. Choose the company, fiscal years and Yearly periodicity; leave **Accumulated Values** off,
   choose **IFRS 18 - Statement of Profit or Loss** in **Report Template**, and refresh.
   Use Account Breakdown for account-level checks; use the standard report without the template
   for the same filters to reconcile.
5. Confirm operating profit, profit before financing and income taxes, profit for the year,
   and the reconciliation variance. The latter must be zero. Unmapped income and expense
   are highlighted as provisional operating amounts, not approved IFRS classifications.
   Review them even when the net variance is zero; inspect mixed-purpose FX, tax and investment
   accounts individually. Confirm the discontinued operations result is net of tax.
6. A qualified accountant approves classification, presentation, comparative restatement,
   and other IFRS 18 disclosures before external use. Financing/investment main-business
   entities may require a different template. The supplementary categories alone do not establish
   compliance or create transaction-level classifications.

The template is a native filter option, so it uses the standard P&L report permissions,
navigation, drilldown and chart. No separate workspace, number cards, or dashboard with
provisional or cross-company accounting figures is introduced.

## Source and evidence

The configuration was sanitized from the verified Demo16 native template on 22 December 2026:
40 rows, 13 supplementary categories; document ownership, timestamps and child IDs excluded.
No site-specific company, account names with company suffixes, or GL data are installed.
The prior Demo16 run reconciled to the standard P&L for two annual periods with zero variance;
all five sections rendered, and 46 leaf accounts were covered without overlap (20 unmapped).
Non-zero investing, financing, tax and discontinued operations were checked with illustrative
formula inputs, not live postings. This is evidence for the template, not an app migration test.

## Acceptance checklist (disposable bench only)

- Install ERPNext/av_tools on a clean supported site at the proposed revision; verify 13 categories,
  one enabled template with 40 rows, native validation and the first-use path above.
- Separately install the base revision, upgrade to the proposed revision, run migrate twice and
  verify no duplicate records. Before migrating, edit a same-name category and change/disable
  a same-name template; confirm both documents, including child rows, remain unchanged.
- Confirm an older/incomplete schema skips the installer and retries on a compatible upgrade.
- Create test transactions in all five categories, compare signed amounts and subtotals to the
  standard P&L with identical filters; verify unmatched categories and duplicate coverage.
- Verify company restrictions and the report as Accounts Manager, Accounts User and Auditor.
- Confirm bundled JSON is present in the built wheel and review central CI and Pilot validation.

References: [ERPNext Financial Report Template](https://docs.frappe.io/erpnext/financial-report-template),
[IFRS 18 key terms](https://www.ifrs.org/supporting-implementation/supporting-materials-by-ifrs-standards/ifrs-18/key-terms/).
