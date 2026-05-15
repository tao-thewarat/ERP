from odoo import models, fields
from odoo.tests import TransactionCase, Form
from datetime import datetime

class TestImexInventoryReportWizard(TransactionCase):

    def setUp(self):
        super(TestImexInventoryReportWizard, self).setUp()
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

        self.location = self.env['stock.location'].create({
            'name': 'Test Location',
            'usage': 'internal',
        })
        
        self.stock_layer = self.env['stock.valuation.layer'].create({
            'product_id': self.product.id,
            'company_id': self.company.id,
            'quantity': 100,
            'value': 1000,
            'create_date': '2024-01-01',
        })

    def test_prepare_imex_inventory_report(self):
        wizard = self.env['inventory.stock.card.report.wizard'].create({
            'date_from': '2024-01-01',
            'date_to': '2024-12-31',
            'company_ids': [(6, 0, [self.company.id])],
            'location_id': self.location.id,
            'product_ids': [(6, 0, [self.product.id])],
            'product_category_ids': [(6, 0, [self.category.id])],
            'is_groupby_location': True,
        })
        
        expected_filters = {
            'date_from': datetime.strptime('2024-01-01', '%Y-%m-%d').date(),
            'date_to': datetime.strptime('2024-12-31', '%Y-%m-%d').date(),
            'company_ids': [self.company.id],
            'product_ids': [self.product.id],
            'location_id': self.location.id,
            'product_category_ids': [self.category.id],
            'is_groupby_location': True,
        }

        filters = wizard._prepare_imex_inventory_report()
        self.assertEqual(filters, expected_filters)

    def test_onchange_product_ids(self):
        wizard = self.env['inventory.stock.card.report.wizard']
        with Form(wizard) as form_wizard:
            self.assertEqual(form_wizard.len_product, 0)
            form_wizard.product_ids.add(self.product)
            self.assertEqual(form_wizard.len_product, 1)
            form_wizard.product_ids.clear()
            self.assertEqual(form_wizard.len_product, 0)

    def test_button_view(self):
        wizard = self.env['inventory.stock.card.report.wizard'].create({
            'date_from': '2024-01-01',
            'date_to': '2024-12-31',
            'company_ids': [(6, 0, [self.company.id])],
            'product_ids': [(6, 0, [self.product.id])],
            'location_id': self.location.id,
        })
        
        action = wizard.button_view()
        self.assertIn('context', action)
        self.assertIn('filters', action['context'])
        filters = action['context']['filters']
        
        self.assertEqual(filters['date_from'], datetime.strptime('2024-01-01', '%Y-%m-%d').date())
        self.assertEqual(filters['date_to'], datetime.strptime('2024-12-31', '%Y-%m-%d').date())
        self.assertEqual(filters['company_ids'], [self.company.id])
        self.assertEqual(filters['product_ids'], [self.product.id])
        self.assertEqual(filters['location_id'], self.location.id)

    def test_button_view_details(self):
        wizard = self.env['inventory.stock.card.report.wizard'].create({
            'product_ids': [(6, 0, [self.product.id])],
            'company_ids': [(6, 0, [self.company.id])],
            'date_from': '2024-01-01',
            'date_to': '2024-12-31',
        })
        action = wizard.button_view_details()
        self.assertIn('domain', action)
        self.assertEqual(
            action['domain'],
            [('product_id', '=', self.product.id),
             ('company_id', '=', self.company.id),
             ('create_date', '>=', datetime.strptime('2024-01-01', '%Y-%m-%d').date()),
             ('create_date', '<=', datetime.strptime('2024-12-31', '%Y-%m-%d').date())])

