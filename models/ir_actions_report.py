import io

from odoo import models


class IrActionsReport(models.Model):
    _inherit = "ir.actions.report"

    def _render_qweb_pdf_prepare_streams(self, report_ref, data, res_ids=None):
        """The PDF of a posted statement of services carries its despatch advice, as a quotation carries its order file."""
        streams = super()._render_qweb_pdf_prepare_streams(report_ref, data, res_ids=res_ids)
        if not streams or not res_ids or not self._is_invoice_report(report_ref):
            return streams
        builder = self.env["account.edi.xml.ubl_despatch_advice"]
        for move in self.env["account.move"].browse(res_ids):
            stream = (streams.get(move.id) or {}).get("stream")
            if not stream or not move.customer_self_billing or move.state != "posted" or move.move_type != "out_invoice":
                continue
            content = stream.getvalue()
            new_content = builder._embed_in_pdf(move.sudo(), content)
            if new_content is not content:
                stream.close()
                streams[move.id]["stream"] = io.BytesIO(new_content)
        return streams
