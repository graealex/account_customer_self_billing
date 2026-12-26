from lxml import etree

from odoo import Command
from odoo.tests import Form, tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestCustomerSelfBilling(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.write({"group_ids": [Command.link(cls.env.ref("sales_team.group_sale_manager").id)]})
        cls.company = cls.company_data["company"]
        cls.Journal = cls.env["account.journal"]
        cls.statements = cls.Journal._create_customer_self_billing_journal(cls.company)
        cls.customer = cls.env["res.partner"].create({"name": "Self-Billing AG", "is_company": True, "customer_self_billing": True})
        cls.buyer = cls.env["res.partner"].create({"name": "Buyer", "parent_id": cls.customer.id, "type": "contact"})

    def _invoice_of_order(self, partner):
        order = self.env["sale.order"].create(
            {
                "partner_id": partner.id,
                "order_line": [Command.create({"product_id": self.product_a.id, "product_uom_qty": 2, "price_unit": 475.0})],
            }
        )
        order.action_confirm()
        return order._create_invoices()

    def test_journal_is_created_once_and_sorts_last(self):
        self.assertTrue(self.statements.customer_self_billing)
        self.assertEqual(self.Journal._create_customer_self_billing_journal(self.company), self.statements)
        default = self.env["account.move"].with_context(default_move_type="out_invoice").new({})
        self.assertFalse(default.journal_id.customer_self_billing)

    def test_order_of_self_billing_customer_becomes_statement(self):
        statement = self._invoice_of_order(self.buyer)
        self.assertTrue(self.buyer.customer_self_billing, "a contact takes the setting of its company")
        self.assertEqual(statement.journal_id, self.statements)
        self.assertTrue(statement.customer_self_billing)
        invoice = self._invoice_of_order(self.partner_a)
        self.assertFalse(invoice.customer_self_billing)

    def test_statement_books_vat_and_waits_for_the_customer_document(self):
        statement = self._invoice_of_order(self.customer)
        self.assertFalse(statement.self_billing_pending)
        statement.action_post()
        self.assertTrue(statement.self_billing_pending)
        self.assertEqual(statement.amount_untaxed, 950.0)
        self.assertGreater(statement.amount_total, statement.amount_untaxed, "the receivable is the gross amount")
        statement.write({"self_billing_ref": "5100000001", "self_billing_date": "2027-01-15"})
        self.assertFalse(statement.self_billing_pending)
        self.assertEqual(
            self.env["account.move"].search([("self_billing_pending", "=", True), ("partner_id", "=", self.customer.id)]),
            self.env["account.move"],
        )

    def test_names_mail_template_and_no_einvoice(self):
        statement = self._invoice_of_order(self.customer)
        self.assertEqual(statement._get_move_display_name(), "Draft Statement of Services")
        statement.action_post()
        self.assertEqual(statement._get_report_base_filename(), "Statement of Services %s" % statement.name)
        self.assertEqual(statement._get_invoice_report_filename(), ("Statement of Services %s.pdf" % statement.name).replace("/", "_"))
        self.assertEqual(statement._get_mail_template(), self.env.ref("account_customer_self_billing.email_template_statement"))
        Send = self.env["account.move.send"]
        self.assertFalse(Send._get_default_invoice_edi_format(statement))
        self.assertEqual(Send._get_default_extra_edis(statement), [])
        invoice = self._invoice_of_order(self.partner_a)
        invoice.action_post()
        self.assertEqual(invoice._get_mail_template(), self.env.ref("account.email_template_edi_invoice"))

    def test_invoice_typed_by_hand_follows_its_customer(self):
        with Form(self.env["account.move"].with_context(default_move_type="out_invoice")) as form:
            form.partner_id = self.customer
            self.assertEqual(form.journal_id, self.statements)
            form.partner_id = self.partner_a
            self.assertFalse(form.journal_id.customer_self_billing)

    def test_only_sales_journals(self):
        with self.assertRaises(Exception):
            self.company_data["default_journal_purchase"].customer_self_billing = True

    def test_despatch_advice(self):
        self.company.partner_id.write({"country_id": self.env.ref("base.de").id, "vat": "DE100000008", "street": "Lieferweg 1", "zip": "97421", "city": "Schweinfurt"})
        self.customer.write({"country_id": self.env.ref("base.de").id, "vat": "DE200000005", "street": "Musterstr. 1", "zip": "60311", "city": "Frankfurt am Main"})
        statement = self._invoice_of_order(self.buyer)
        statement.ref = "4500012345"
        builder = self.env["account.edi.xml.ubl_despatch_advice"]
        self.assertFalse(builder._export(statement), "a draft has no number yet")
        statement.action_post()
        xml = builder._export(statement)
        self.assertTrue(xml)
        tree = etree.fromstring(xml)
        ns = {"cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2", "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"}
        self.assertEqual(tree.findtext("cbc:CustomizationID", namespaces=ns), "urn:fdc:peppol.eu:poacc:trns:despatch_advice:3")
        self.assertEqual(tree.findtext("cbc:ID", namespaces=ns), statement.name)
        self.assertEqual(tree.findtext("cac:OrderReference/cbc:ID", namespaces=ns), "4500012345")
        self.assertEqual(tree.findtext("cac:DeliveryCustomerParty/cac:Party/cac:PartyLegalEntity/cbc:RegistrationName", namespaces=ns), "Self-Billing AG")
        lines = tree.findall("cac:DespatchLine", ns)
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0].findtext("cbc:DeliveredQuantity", namespaces=ns), "2")
        text = xml.decode()
        for word in ("Amount", "Price", "Tax"):
            self.assertNotIn(word, text, "a despatch advice has no prices and no VAT")
        self.assertEqual(builder._export_filename(statement), ("%s_ubl_despatch_advice.xml" % statement.name).replace("/", "_"))
