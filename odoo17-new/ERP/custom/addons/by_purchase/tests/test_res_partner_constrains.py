from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError

class TestResPartnerConstraint(TransactionCase):

    def setUp(self):
        super(TestResPartnerConstraint, self).setUp()
        self.env['res.partner'].create({
            'name': 'customer01',
            'customer_code': 'CODE01',
            'company_id': None,
        })
        self.env['res.partner'].create({
            'name': 'customer02',
            'customer_code': 'CODE02',
            'company_id': 1,
        })
        
    def test_01_can_create_another_customer_with_different_customer_code(self):
        self.env['res.partner'].create({
            'name': 'customer03',
            'customer_code': 'CODE03',
            'company_id': None,
        })
        self.env['res.partner'].create({
            'name': 'customer03',
            'customer_code': 'CODE04',
            'company_id': 1,
        })

    def test_02_cannot_create_another_customer_with_same_customer_code_no_company(self):
        with self.assertRaises(ValidationError) as context:
            self.env['res.partner'].create({
                'name': 'customer04',
                'customer_code': 'CODE01',
                'company_id': None,
            })
        self.assertIn('The customer code must be unique within the same company!', str(context.exception))

    def test_03_cannot_create_another_customer_with_same_customer_code_in_the_same_company(self):
        with self.assertRaises(ValidationError) as context:
            self.env['res.partner'].create({
                'name': 'customer05',
                'customer_code': 'CODE02',
                'company_id': 1,
            })
        self.assertIn('The customer code must be unique within the same company!', str(context.exception))

    def test_04_cannot_create_another_customer_with_same_customer_code_because_create_no_company_yet_and_no_company(self):
        # same_customer_code_create_no_company_yet
        with self.assertRaises(ValidationError) as context:
            self.env['res.partner'].create({
                'name': 'customer06',
                'customer_code': 'CODE01',
                'company_id': 1,
            })
            self.assertIn('The customer code must be unique within the same company!', str(context.exception))
        
        # same_customer_code_no_company
        with self.assertRaises(ValidationError) as context:
            self.env['res.partner'].create({
                'name': 'customer07',
                'customer_code': 'CODE02',
                'company_id': None,
            })
            self.assertIn('The customer code must be unique within the same company!', str(context.exception))