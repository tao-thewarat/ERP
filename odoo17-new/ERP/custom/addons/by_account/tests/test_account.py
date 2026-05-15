from odoo.tests.common import Form, TransactionCase
from odoo import fields
from datetime import timedelta


class TestAccount(TransactionCase):
    def setUp(self):
        super(TestAccount, self).setUp()
        self.partner_2 = self.env.ref("base.res_partner_2")
        self.product = self.env.ref('product.product_product_4')

        # Prepare accounting period for a new account.move and account.payment record
        self.env['sh.account.period'].create({
            'name': 'Current Period',
            'date_start': fields.datetime.now() - timedelta(days=15),
            'date_end': fields.datetime.now() + timedelta(days=15),
            'company_id': self.env.company.id,
            'special': False,
        })
        
        with Form(self.env["account.move"].with_context(default_move_type="out_invoice")) as invoice_form:
            with invoice_form.invoice_line_ids.new() as line_form:
                line_form.product_id = self.product
                line_form.quantity = 1.0
                line_form.price_unit = 100
            self.invoice = invoice_form.save()
        self.invoice.partner_id = self.partner_2
        
    def test_account_register_payment_not_posted(self):
        self.invoice.action_post()
        action = self.invoice.action_register_payment()
        with Form(self.env["account.payment.register"].with_context(action['context'])) as wizard_form:
            wizard = wizard_form.save()
        action = wizard.action_create_payments()
        payment = self.env['account.payment'].browse(action['res_id'])
        payment._compute_reference_invoices()
        self.assertTrue(payment.state == 'draft')       
        self.assertTrue(self.invoice.id in payment.reference_invoice_ids.ids)
        self.assertTrue(payment.id in self.invoice.reference_payment_ids.ids)
