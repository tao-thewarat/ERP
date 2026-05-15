from odoo import models, fields
from odoo.tests import TransactionCase


class TestImexInventoryReport(TransactionCase):

    def setUp(self):
        super(TestImexInventoryReport, self).setUp()
        self.company = self.env['res.company'].create({
            'name': 'Test Company',
        })

        self.category = self.env['product.category'].create({
            'name': 'Test Category',
        })

        self.product = self.env['product.product'].create({
            'name': 'Test Product',
            'categ_id': self.category.id,
            'uom_id': self.env.ref('uom.product_uom_unit').id,
        })

        self.stock_layer = self.env['stock.valuation.layer'].create({
            'product_id': self.product.id,
            'company_id': self.company.id,
            'quantity': 100,
            'value': 1000,
            'create_date': '2024-01-01',
        })

    def test_get_ids(self):
        report = self.env['inventory.stock.card.report']
        product_ids = report._get_ids(
            'product.product', [('id', '=', self.product.id)])
        self.assertIn(self.product.id, product_ids)

    def test_get_product_category_ids(self):
        report = self.env['inventory.stock.card.report']
        category_ids = report._get_product_category_ids([self.category.id])
        self.assertIn(self.category.id, category_ids)

    def test_table_query(self):
        report = self.env['inventory.stock.card.report']
        filters = {
            'date_from': '2024-01-01',
            'date_to': '2024-12-31',
            'product_ids': [self.product.id],
            'product_category_ids': [self.category.id],
            'company_ids': [self.company.id],
        }
        query = report.with_context(filters=filters)._table_query
        self.assertIn("SELECT", query)
        self.assertIn("FROM stock_valuation_layer", query)

    def test_button_view_details(self):
        filters = {
            'date_from': '2024-01-01',
            'date_to': '2024-12-31',
            'product_ids': [self.product.id],
            'product_category_ids': [self.category.id],
            'company_ids': [self.company.id],
        }
        report = self.env['inventory.stock.card.report'].with_context(filters=filters).search([('product_id', '=', self.product.id)], limit=1)
        action = report.button_view_details()
        self.assertIn('domain', action)
        self.assertEqual(
            action['domain'],
            [('product_id', '=', self.product.id),
             ('company_id', '=', self.company.id),
             ('create_date', '>=', '2024-01-01'),
             ('create_date', '<=', '2024-12-31')])
