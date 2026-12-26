from odoo import api, models, tools

from odoo.addons.account_edi_ubl_cii.models.account_move_send import AccountMoveSend as EInvoiceSend


class AccountMoveSend(models.AbstractModel):
    _inherit = "account.move.send"

    @api.model
    def _get_default_invoice_edi_format(self, move, **kwargs):
        if move.customer_self_billing:
            return False
        return super()._get_default_invoice_edi_format(move, **kwargs)

    @api.model
    def _get_default_extra_edis(self, move):
        if move.customer_self_billing:
            return []
        return super()._get_default_extra_edis(move)

    def _hook_invoice_document_after_pdf_report_render(self, invoice, invoice_data):
        """A statement of services is no invoice: its PDF gets no e-invoice file.

        The e-invoice module embeds a Factur-X/ZUGFeRD file in the PDF of every customer
        document, whatever format is set. For a statement that step is left out.
        """
        if not invoice.customer_self_billing:
            return super()._hook_invoice_document_after_pdf_report_render(invoice, invoice_data)
        res = super(EInvoiceSend, self)._hook_invoice_document_after_pdf_report_render(invoice, invoice_data)
        # what it carries instead is its despatch advice (already in when the report itself put it there)
        pdf_values = invoice_data.get("pdf_attachment_values") or invoice_data.get("proforma_pdf_attachment_values")
        if pdf_values and pdf_values.get("raw") and not tools.config["test_enable"] and invoice.move_type == "out_invoice":
            pdf_values["raw"] = self.env["account.edi.xml.ubl_despatch_advice"]._embed_in_pdf(invoice, pdf_values["raw"])
        return res
