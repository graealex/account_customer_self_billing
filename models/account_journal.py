from odoo import api, fields, models
from odoo.exceptions import ValidationError


class AccountJournal(models.Model):
    _inherit = "account.journal"

    customer_self_billing = fields.Boolean(
        string="Statements for Self-Billing Customers",
        help="The documents of this journal are statements of services for customers who issue the invoice "
        "themselves. They print without VAT, carry no e-invoice data and have their own number range.",
    )

    @api.constrains("customer_self_billing", "type")
    def _check_customer_self_billing_type(self):
        for journal in self:
            if journal.customer_self_billing and journal.type != "sale":
                raise ValidationError(self.env._("Only a sales journal can hold statements for self-billing customers."))

    @api.model
    def _get_customer_self_billing_journal(self, company):
        return self.search([("company_id", "=", company.id), ("customer_self_billing", "=", True)], limit=1)

    @api.model
    def _create_customer_self_billing_journal(self, company):
        """Create the statement journal of a company as a copy of its first sales journal's settings."""
        journal = self._get_customer_self_billing_journal(company)
        if journal:
            return journal
        sales = self.search([("company_id", "=", company.id), ("type", "=", "sale")], limit=1)
        if not sales:
            return journal
        return self.with_company(company).create(
            {
                "name": self.env._("Statements of Services"),
                "code": "SOS",
                "type": "sale",
                "company_id": company.id,
                "customer_self_billing": True,
                "default_account_id": sales.default_account_id.id,
                "refund_sequence": False,
                # after the sales journals, so that it never becomes the default journal of an invoice
                "sequence": max(sales.sequence, 10) + 80,
            }
        )
