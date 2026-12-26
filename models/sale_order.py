from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _prepare_invoice(self):
        """An order of a self-billing customer is settled with a statement of services, not an invoice."""
        values = super()._prepare_invoice()
        partner = self.partner_invoice_id or self.partner_id
        if partner.commercial_partner_id.customer_self_billing:
            journal = self.env["account.journal"]._get_customer_self_billing_journal(self.company_id)
            if journal:
                values["journal_id"] = journal.id
        return values
