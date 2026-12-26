# Customers Who Settle by Self-Billing (account_customer_self_billing)

Odoo 20. Some customers issue the invoice for what they buy themselves: after delivery they send the supplier a self-billing
invoice (in Germany "Gutschrift" in the "Gutschriftsverfahren") and ask not to be sent an invoice. Their document is the invoice
for VAT purposes. What they still need from the supplier is a numbered document of what was delivered, to book their goods
receipt against.

With this module such a customer is marked on its contact ("Settles by Self-Billing" on the Invoicing tab of the company). An
order of that customer is then settled with a statement of services instead of an invoice:

- "Create Invoice" on the order creates the statement in a journal of its own, with its own number range.
- The statement has no invoice file (Factur-X/ZUGFeRD) in its PDF, and it is sent with a mail text of its own.
- The amounts are booked as for an invoice, VAT included, because the customer pays the gross amount of its own document.
- The PDF of a posted statement carries a Peppol Despatch Advice (UBL, `<number>_ubl_despatch_advice.xml`): what was delivered,
  in which quantities and for which purchase order of the customer, without prices and without VAT. It is left out when the
  company or the customer has no electronic address (for example a VAT number) on its contact.
- When the customer's self-billing invoice arrives, its number and date are entered on the statement. The filter
  "Self-Billing Document Missing" and the menu Invoicing > Customers > Statements of Services list the statements that are
  still waiting for one.

The module does not change how the statement is printed. Odoo's invoice layout prints it like an invoice, with VAT. A layout
that should print it without VAT and without a payment request can test the journal of the document
(`journal_id.customer_self_billing`).

Setup: installing the module creates the journal "Statements of Services" (code SOS) for every company that has a sales
journal. Name, code and number format of the journal can be changed like those of any journal.

Tests: `odoo-bin -d <test database> -i account_customer_self_billing --test-tags /account_customer_self_billing --stop-after-init`

Licence: LGPL-3, see `LICENSE`.
