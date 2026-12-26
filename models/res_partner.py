from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    customer_self_billing = fields.Boolean(
        string="Settles by Self-Billing",
        help="This customer issues the invoice for what it buys itself (self-billing, in Germany "
        "'Gutschriftsverfahren'). It gets a statement of services without VAT instead of an invoice.",
    )

    @api.model
    def _commercial_fields(self):
        return super()._commercial_fields() + ["customer_self_billing"]
