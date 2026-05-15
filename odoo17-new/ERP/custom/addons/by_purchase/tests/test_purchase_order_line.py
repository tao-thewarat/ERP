from odoo.tests.common import TransactionCase


class TestComputeTaxId(TransactionCase):
    def setUp(self):
        super(TestComputeTaxId, self).setUp()
        self.partner_non_vat = self.env['res.partner'].create(
            {
                'name': 'Non-VAT Partner',
                'is_non_vat': True,
                'ref': 'V100',
            }
        )

        self.tax = self.env['account.tax'].create(
            {
                'name': 'Test Tax',
                'amount': 10,
                'type_tax_use': 'purchase',
            }
        )

        self.purchase_order_non_vat = self.env['purchase.order'].create(
            {
                'partner_id': self.partner_non_vat.id,
            }
        )

        self.order_line_non_vat = self.env['purchase.order.line'].create(
            {
                'order_id': self.purchase_order_non_vat.id,
                'name': 'Test Product',
                'product_id': self.env['product.product']
                .create(
                    {
                        'name': 'Test Product',
                        'type': 'consu',
                    }
                )
                .id,
                'product_qty': 1,
                'price_unit': 100,
                'taxes_id': [(6, 0, [self.tax.id])],
            }
        )

    def test_compute_tax_id_non_vat(self):
        self.order_line_non_vat._compute_tax_id()
        self.assertFalse(
            self.order_line_non_vat.taxes_id,
            'Taxes should be False for non-VAT partners',
        )
