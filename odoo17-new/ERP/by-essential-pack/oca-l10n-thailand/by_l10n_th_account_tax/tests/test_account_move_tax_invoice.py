import unittest
from odoo.tests.common import TransactionCase
from odoo.tests import tagged


@tagged('-at_install', 'post_install')
class TestAccountMoveTaxInvoice(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

    def create_partner(self):
        return self.env['res.partner'].create({
            'name': 'Test Partner',
            'is_company': True,
            'street': '123 Test St',
            'street2': 'Suite 456',
            'zip': '12345',
            'city': 'Test City',
            'state_id': self.env.ref('base.state_us_1').id,
            'country_id': self.env.ref('base.us').id,
            'vat': 'US123456789',
            'branch': 'Test Branch',
            'ref': 'TEMP_VENDOR_ID'
        })

    def create_vals(self, partner_id):
        return {
            'partner_id': partner_id,
            'tax_base_amount': 1000,
            'balance': 2000
        }

    def create_invoice(self, vals):
        return self.env['account.move.tax.invoice'].create(vals)

    def test_print_partner_should_be_filled_when_partner_id_exits(self):

        # Arrange
        partner = self.create_partner()
        vals = self.create_vals(partner.id)
        invoice = self.create_invoice(vals)

        # Act & Assert
        self.assertEqual(invoice.choose_print_partner_id.id, partner.id, "Partner ID should match")
        self.assertEqual(invoice.print_partner_display_name, partner.complete_name, "Display name should match")
        self.assertEqual(invoice.print_partner_address_street, partner.street, "Street should match")
        self.assertEqual(invoice.print_partner_address_street2, partner.street2, "Street2 should match")
        self.assertEqual(invoice.print_partner_address_zip, partner.zip, "ZIP should match")
        self.assertEqual(invoice.print_partner_address_city, partner.city, "City should match")
        self.assertEqual(invoice.print_partner_address_state_id.id, partner.state_id.id, "State ID should match")
        self.assertEqual(invoice.print_partner_address_country_id.id, partner.country_id.id, "Country ID should match")
        self.assertEqual(invoice.print_partner_tax_branch, partner.branch, "Tax branch should match")
        self.assertEqual(invoice.print_partner_vat_code, partner.vat, "VAT code should match")