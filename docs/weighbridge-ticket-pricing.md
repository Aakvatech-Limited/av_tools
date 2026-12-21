# Weighbridge Ticket pricing (WBT-01)

## Setup and first use

Requires AV Tools, Frappe and ERPNext v16. Existing Weighbridge Settings, Ticket and
Sales Order permissions still apply. No new role or app is required. A ticket
operator needs access to their company, customer, item and source Sales Order
or selected Selling Price List. A System Manager enables pricing.

1. Back up the site and test on a staging copy. Upgrade the app and run
   `bench --site <site> migrate` and `bench build --app av_tools`.
2. Open AV Tools > Weigh Bridge > Weighbridge Settings. Under Ticket Pricing,
   enable **Enable Ticket Pricing**. This is opt-in so existing weight-only,
   purchase and locally customized operations are not silently repriced.
3. Set the Default Ticket Selling Price List, or leave it blank to use the
   Selling Settings default. A ticket without an order may override it.
4. If a site already uses `custom_total_amount` for a printed total with a
   fixed uplift, configure Legacy Total Uplift (%). The default is 0.
   This is compatibility for that legacy field, not an ERPNext tax calculation;
   standard line rates, amounts and total retain the order/list rate without
   an extra discount or uplift. No new custom field is created.
5. Create a ticket from a Sales Order, or select Sales Order as the reference
   document. Verify every item retains the exact Sales Order Item identifier.
   Enter weights/quantities and save. Example: list rate 50, order rate 45,
   qty 3, ticket total 135; a legitimate zero rate remains zero. The currency
   is the order currency. If the ticket uses a different UOM, the rate is
   converted using the source row stock conversion factor.
6. Create a standalone ticket and verify the enabled, date-valid Selling
   Price List rate and its currency. Missing prices/conversions are actionable
   errors, not silent defaults. Save and submit using normal workflow.

Sales Order Item rate is authoritative, not price_list_rate or net_rate.
The ticket is priced during validate, not merely in a client callback.
Existing submitted tickets are not backfilled. For a legacy draft with an
unambiguous single order line the link can be inferred. If multiple lines share
an item code, reload the source items to establish exact links and re-enter the
measured quantities before saving. No positional guessing is allowed.

For order-linked invoices created with the existing Create > Sales Invoice
action, the mapper matches the exact SO Item and reuses the original pricing
block after setting document defaults. If a source row is unavailable in the
standard mapper (for example fully billed), the mapping fails rather than
creating an unlinked, newly priced row. Validate the actual invoice totals,
including discounts, inclusive taxes, free items and any pricing rules on the
site. The ticket amount is quantity times rate, not a tax invoice grand total.

## BdCEL compatibility

The existing **Get Total Amount** Client Script includes a pricing routine
and a destination autocomplete routine. Its pricing branch falls back to
Item Price for a zero order rate and adds a fixed 15% uplift. On a staging
site, remove all of that script's pricing triggers / pricing helpers before
enabling the new native feature. Retain the destination autocomplete routine
and unrelated client scripts. If the site's agreed legacy print total must
continue to include the existing 15% uplift, set Legacy Total Uplift to 15
only after verifying that it is appropriate. Do not hardcode it for other
sites. The standard ticket total has no additional uplift. Check the print
format and retire the legacy get_so_item_rate API only after checking that
nothing else calls it. No live site scripts or settings are changed by this PR.

## Acceptance and rollback

- Test a discounted order line, a zero-rate line, two lines with the same
  item and different rates (including reordering), wrong order row, changed
  Price List after order creation, and different ticket and order UOM.
- Test standalone date-valid price, missing/expired price and customer-specific
  price; test a normal weight-only site with pricing disabled.
- Test source read permissions and mismatch of company/customer; validate
  forged row/rate via API, and validate after rapid quantity/weight changes.
- Test a mapped Sales Invoice, including configured non-ticket transport
  items, and confirm its saved/submitted rate and totals match the source.
- Verify both clean install and base-to-head upgrade, Settings/Workspace/Dock/
  Sidebar and operator permissions, including BdCEL's legacy print total.
- Run `bench --site <test-site> run-tests --app av_tools --module av_tools.weigh_bridge.test_pricing`
  and `bench --site <test-site> run-tests --app av_tools --module av_tools.tests.test_weighbridge`.
- If rollback is required, disable native ticket pricing, restore the approved
  site-specific client script if necessary, and revert the app code on a
  backed-up staging copy first. Do not rewrite submitted tickets.

The change corrects pricing on an existing transaction, not operational
navigation or reporting. Existing Weigh Bridge navigation is retained; no
new dashboard metrics are required or fabricated for this bug fix.
