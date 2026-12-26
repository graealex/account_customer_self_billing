{
    "name": "Customers Who Settle by Self-Billing",
    "summary": "For customers who issue the invoice themselves (Gutschriftsverfahren): a statement of services "
    "without VAT instead of an invoice, with the customer's self-billing number recorded on it",
    "version": "20.0.1.1.0",
    "category": "Accounting/Accounting",
    "author": "Milano Medien GmbH",
    "license": "LGPL-3",
    "depends": ["sale", "account_edi_ubl_cii"],
    "data": [
        "data/mail_template_data.xml",
        "views/res_partner_views.xml",
        "views/account_journal_views.xml",
        "views/account_move_views.xml",
    ],
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
}
