from odoo.tests.common import TransactionCase
from odoo import fields
from unittest.mock import patch


class TestStockValuationRecalculation(TransactionCase):

    def setUp(self):
        super(TestStockValuationRecalculation, self).setUp()
        self.recalculation_wizard = self.env['stock.valuation.recalculation'].create({
            'recal_datetime': fields.Datetime.now(),
        })

    @patch('odoo.addons.by_stock_valuation.wizard.stock_valuation_recaculation.StockValuationRecalculation._get_recal_data')
    def test_action_recalculate(self, mock_get_recal_data):

        mock_get_recal_data.return_value = [
            (
                '1,1',
                {
                    'accum_onhand': 5.0,
                    'accum_value': 500.0,
                    'avg_cost': 100.0
                },
                [
                    {
                        'id': 10,
                        'quantity': 5.0,
                        'value': 600.0,
                        'picking_code': 'incoming',
                        'create_date': fields.Datetime.now(),
                        'move_lines': [
                            {'id': 1, 'balance': 300.0}
                        ]
                    }
                ]
            )
        ]

        self.recalculation_wizard.action_recalculate()

        valuation_layer = self.env['stock.valuation.layer'].browse(10)
        self.assertEqual(valuation_layer.accum_onhand, 10.0)
        self.assertEqual(valuation_layer.accum_value, 1100.0)
        self.assertEqual(valuation_layer.avg_cost, 110.0)

        product = self.env['product.product'].browse(1)
        self.assertEqual(product.standard_price, 110.0)
