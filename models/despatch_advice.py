import io

from lxml import etree

from odoo import models
from odoo.tools.pdf import OdooPdfFileReader, OdooPdfFileWriter

NS_DOC = "urn:oasis:names:specification:ubl:schema:xsd:DespatchAdvice-2"
NS_CAC = "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
NS_CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
CUSTOMIZATION_ID = "urn:fdc:peppol.eu:poacc:trns:despatch_advice:3"
PROFILE_ID = "urn:fdc:peppol.eu:poacc:bis:despatch_advice:3"


def _cac(parent, name):
    return etree.SubElement(parent, "{%s}%s" % (NS_CAC, name))


def _cbc(parent, name, text, **attributes):
    """Add a text element; nothing is added for an empty value."""
    if text in (None, False, ""):
        return None
    element = etree.SubElement(parent, "{%s}%s" % (NS_CBC, name), **attributes)
    element.text = str(text)
    return element


class AccountEdiXmlUblDespatchAdvice(models.AbstractModel):
    _name = "account.edi.xml.ubl_despatch_advice"
    _description = "Peppol BIS Despatch Advice 3 of a Statement of Services"

    # A statement of services tells the customer what was delivered so that it can book its goods
    # receipt and issue its self-billing invoice. The Peppol message for that is the Despatch Advice.
    # It carries what was delivered and for which order; it has no prices and no VAT.

    def _export_filename(self, move):
        return "%s_ubl_despatch_advice.xml" % (move.name or "").replace("/", "_")

    def _delivered_lines(self, move):
        """The lines that are deliveries: no sections, notes, discounts or negative lines."""
        return move.invoice_line_ids.filtered(
            lambda line: line.display_type == "product" and line.quantity > 0 and line.price_subtotal >= 0
        )

    def _supplier_number_at_customer(self, move):
        """The number the customer has given this company, where the module account_einvoice_contact_refs keeps one."""
        partner = move.partner_id
        if "x_supplier_number" in partner._fields and hasattr(partner, "_einvoice_value_from_contact_chain"):
            return partner._einvoice_value_from_contact_chain("x_supplier_number")
        return False

    def _add_address(self, party, partner):
        partner = partner if (partner.street or partner.city or partner.zip) else partner.commercial_partner_id
        if not partner.country_id.code:
            return
        address = _cac(party, "PostalAddress")
        _cbc(address, "StreetName", partner.street)
        _cbc(address, "AdditionalStreetName", partner.street2)
        _cbc(address, "CityName", partner.city)
        _cbc(address, "PostalZone", partner.zip)
        _cbc(_cac(address, "Country"), "IdentificationCode", partner.country_id.code)

    def _add_contact(self, parent, name, person_name, phone, email):
        if not (person_name or phone or email):
            return
        contact = _cac(parent, name)
        _cbc(contact, "Name", person_name)
        _cbc(contact, "Telephone", phone)
        _cbc(contact, "ElectronicMail", email)

    def _export(self, move):
        """The despatch advice of a posted statement as bytes; None when a value the message requires is missing."""
        move = move.with_context(lang=move.partner_id.lang or self.env.lang)
        supplier = move.company_id.partner_id.commercial_partner_id
        customer = move.commercial_partner_id
        lines = self._delivered_lines(move)
        issue_date = move.invoice_date or move.date
        if not (
            move.name
            and move.name != "/"
            and issue_date
            and lines
            and supplier.routing_scheme
            and supplier.routing_endpoint
            and customer.routing_scheme
            and customer.routing_endpoint
        ):
            return None

        root = etree.Element("{%s}DespatchAdvice" % NS_DOC, nsmap={None: NS_DOC, "cac": NS_CAC, "cbc": NS_CBC})
        _cbc(root, "CustomizationID", CUSTOMIZATION_ID)
        _cbc(root, "ProfileID", PROFILE_ID)
        _cbc(root, "ID", move.name)
        _cbc(root, "IssueDate", issue_date.isoformat())
        if move.ref:
            # the customer's purchase order
            _cbc(_cac(root, "OrderReference"), "ID", move.ref)
        if move.invoice_origin:
            # this company's order
            reference = _cac(root, "AdditionalDocumentReference")
            _cbc(reference, "ID", move.invoice_origin)
            _cbc(reference, "DocumentType", "Sales order")

        party = _cac(_cac(root, "DespatchSupplierParty"), "Party")
        _cbc(party, "EndpointID", supplier.routing_endpoint, schemeID=supplier.routing_scheme)
        supplier_number = self._supplier_number_at_customer(move)
        if supplier_number:
            _cbc(_cac(party, "PartyIdentification"), "ID", supplier_number)
        self._add_address(party, supplier)
        _cbc(_cac(party, "PartyLegalEntity"), "RegistrationName", supplier.name)
        user = move.invoice_user_id
        self._add_contact(party, "Contact", user.name, user.partner_id.phone or supplier.phone, user.email or supplier.email)

        delivery = _cac(root, "DeliveryCustomerParty")
        party = _cac(delivery, "Party")
        _cbc(party, "EndpointID", customer.routing_endpoint, schemeID=customer.routing_scheme)
        receiver = move.partner_shipping_id or move.partner_id
        self._add_address(party, receiver)
        _cbc(_cac(party, "PartyLegalEntity"), "RegistrationName", customer.name)
        person = move.partner_id
        if not person.is_company and person.name:
            self._add_contact(delivery, "DeliveryContact", person.name, person.phone, person.email)

        shipment = _cac(root, "Shipment")
        _cbc(shipment, "ID", "NA")
        despatch = _cac(_cac(shipment, "Delivery"), "Despatch")
        _cbc(despatch, "ActualDespatchDate", (move.delivery_date or issue_date).isoformat())

        for number, line in enumerate(lines, start=1):
            element = _cac(root, "DespatchLine")
            _cbc(element, "ID", number)
            product = line.product_id
            item_name = (product.name or (line.name or "").strip().split("\n")[0] or "-").strip()
            description = " ".join((line.name or "").split())
            if description and description != item_name:
                _cbc(element, "Note", description[:1000])
            unit = line.product_uom_id._get_unece_code() if line.product_uom_id else False
            _cbc(element, "DeliveredQuantity", ("%f" % line.quantity).rstrip("0").rstrip("."), unitCode=unit or "C62")
            order_line = _cac(element, "OrderLineReference")
            _cbc(order_line, "LineID", "NA")  # the line number of the customer's order is not known
            if move.ref:
                _cbc(_cac(order_line, "OrderReference"), "ID", move.ref)
            item = _cac(element, "Item")
            _cbc(item, "Name", item_name)
            if product.default_code:
                _cbc(_cac(item, "SellersItemIdentification"), "ID", product.default_code)

        return etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)

    def _embed_in_pdf(self, move, pdf_content):
        """Return the PDF with the despatch advice of the statement embedded; unchanged when there is none or it is in already."""
        xml_content = self._export(move)
        if not xml_content:
            return pdf_content
        filename = self._export_filename(move)
        reader = OdooPdfFileReader(io.BytesIO(pdf_content), strict=False)
        if any(name == filename for name, _data in reader.get_attachments()):
            return pdf_content
        writer = OdooPdfFileWriter()
        writer.clone_reader_document_root(reader)
        writer.add_attachment(filename, xml_content, subtype="text/xml")
        result = io.BytesIO()
        writer.write(result)
        return result.getvalue()
