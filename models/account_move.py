from textwrap import shorten

from odoo import api, fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    customer_self_billing = fields.Boolean(
        related="journal_id.customer_self_billing", store=True, string="Statement for a Self-Billing Customer"
    )
    self_billing_ref = fields.Char(
        string="Customer's Self-Billing Number",
        copy=False,
        tracking=True,
        help="Number of the self-billing invoice the customer issued for this statement.",
    )
    self_billing_date = fields.Date(string="Customer's Self-Billing Date", copy=False, tracking=True)
    self_billing_pending = fields.Boolean(
        string="Self-Billing Document Missing",
        compute="_compute_self_billing_pending",
        store=True,
        help="A posted statement of services for which the customer's self-billing number has not been entered.",
    )

    @api.depends("customer_self_billing", "state", "move_type", "self_billing_ref")
    def _compute_self_billing_pending(self):
        for move in self:
            move.self_billing_pending = (
                move.customer_self_billing
                and move.move_type == "out_invoice"
                and move.state == "posted"
                and not move.self_billing_ref
            )

    @api.onchange("partner_id")
    def _onchange_partner_id_customer_self_billing(self):
        """A new customer document typed in by hand goes to the journal that fits its customer."""
        Journal = self.env["account.journal"]
        for move in self:
            if move.state != "draft" or move.move_type != "out_invoice" or (move.name and move.name != "/"):
                continue
            company = move.company_id or self.env.company
            statements = Journal._get_customer_self_billing_journal(company)
            wanted = bool(statements) and bool(move.partner_id.commercial_partner_id.customer_self_billing)
            if wanted and not move.journal_id.customer_self_billing:
                move.journal_id = statements
            elif not wanted and move.journal_id.customer_self_billing:
                move.journal_id = Journal.search(
                    [("company_id", "=", company.id), ("type", "=", "sale"), ("customer_self_billing", "=", False)], limit=1
                )

    def _customer_self_billing_label(self):
        """What the document is called, in the language of its customer."""
        self.ensure_one()
        env = self.with_context(lang=self.partner_id.lang or self.env.lang).env
        if self.move_type == "out_refund":
            return env._("Correction to Statement of Services")
        if self.state == "draft":
            return env._("Draft Statement of Services")
        return env._("Statement of Services")

    def _get_move_display_name(self, show_ref=False):
        self.ensure_one()
        context = self.env.context
        if (
            not self.customer_self_billing
            or self.move_type != "out_invoice"
            or context.get("name_as_amount_total")
            or context.get("name_as_amount_residual")
        ):
            return super()._get_move_display_name(show_ref=show_ref)
        name = self.env._("Draft Statement of Services") if self.state == "draft" else self.env._("Statement of Services")
        if self.name and self.name != "/":
            name = f"{name} {self.name}"
        return name + (f" ({shorten(self.ref, width=50)})" if show_ref and self.ref else "")

    def _get_report_base_filename(self):
        self.ensure_one()
        if not self.customer_self_billing:
            return super()._get_report_base_filename()
        label = self._customer_self_billing_label()
        return f"{label} {self.name}" if self.name and self.name != "/" else label

    def _get_invoice_report_filename(self, extension="pdf", report=None):
        self.ensure_one()
        if not self.customer_self_billing:
            return super()._get_invoice_report_filename(extension=extension, report=report)
        return f"{self._get_report_base_filename().replace('/', '_')}.{extension}"

    def _get_mail_template(self):
        if self and all(move.customer_self_billing and move.move_type == "out_invoice" for move in self):
            return self.env.ref("account_customer_self_billing.email_template_statement")
        return super()._get_mail_template()
