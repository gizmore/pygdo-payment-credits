# pygdo-payment-credits
Credits Payment Module for pygdo. Introduces credit user setting and allows purchasing and spending credits.

`payment_credits.order_credits.html` lets an authenticated user choose credits,
review the fixed purchase price, and select a payment processor. The account
sidebar links here and shows the current balance.

The owner can grant new credits at `payment_credits.gift_credits.html`, also
linked from the module administration page. Select a user and a positive
whole-number amount; this creates credits rather than transferring a balance.
Each form carries a request key: retrying the same submission cannot grant
twice. A new form creates a new gift. The new gift table requires a module
migration before use.

Like PHPGDO, `paycreds_min_purchase` defaults to EUR 5.00 and `paycreds_rate`
to EUR 0.01 per credit: the default minimum is 500 credits. Rates are calculated
with Decimal and rounded to cents. Limits are defined on the configuration GDTs.

The credits increment is an atomic database update committed together with the
order's paid marker. Opening checkout or returning without a confirmed capture
does not grant credits. Install `payment_paypal` and configure sandbox credentials
to exercise the checkout. The payment transaction requires InnoDB.

Tests (separate `pygdo_test` database):

```sh
.venv/bin/python gdoadm.py -u install payment_credits,payment_paypal
.venv/bin/python -m unittest gdo.payment_credits.test.test_order_credits -v
```
