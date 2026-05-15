from odoo.tests.common import TransactionCase, Form
from odoo import fields
from datetime import timedelta

class TestAccountPayment(TransactionCase):

    def setUp(self):
        super(TestAccountPayment, self).setUp()
        self.partner = self.env.ref("base.res_partner_2")
        self.product = self.env.ref('product.product_product_4')
        self.analytic_distribution = dict(
            {str(self.env.ref('analytic.analytic_agrolait').id): 100.0}
        )
        
        # Prepare accounting period for a new account.move and account.payment record
        self.env['sh.account.period'].create({
            'name': 'Current Period',
            'date_start': fields.datetime.now() - timedelta(days=15),
            'date_end': fields.datetime.now() + timedelta(days=15),
            'company_id': self.env.company.id,
            'special': False,
        })

        with Form(self.env['account.move'].with_context(default_move_type='out_invoice')) as invoice_form:
            invoice_form.partner_id = self.partner
            with invoice_form.invoice_line_ids.new() as line_form:
                line_form.product_id = self.product
                line_form.quantity = 1.0
                line_form.price_unit = 100
            self.invoice = invoice_form.save()
        self.invoice.invoice_line_ids[0].analytic_distribution = (
            self.analytic_distribution
        )
        self.invoice.action_post()
        action = self.invoice.action_register_payment()
        with Form(self.env["account.payment.register"].with_context(action['context'])) as wizard_form:
            wizard = wizard_form.save()
        action = wizard.action_create_payments()
        self.payment = self.env['account.payment'].browse(action['res_id'])
        self.payment_account = self.env['account.account'].create(
            {
                'code': 'x101010010',
                'name': 'Cash in Transit',
                'account_type': 'asset_cash',
            }
        )
        
    def test_compute_reference_invoices(self):
        self.payment._compute_reference_invoices()
        self.assertTrue(self.invoice.id in self.payment.reference_invoice_ids.ids)
        self.assertEqual(self.payment.reference_invoice_count, 1)
        self.assertEqual(self.payment.reference_invoices_type, 'invoice')

    def test_button_open_ref_invoices(self):
        self.payment._compute_reference_invoices()
        action = self.payment.button_open_ref_invoices()
        self.assertEqual(action['res_id'], self.payment.reference_invoice_ids.id)
    
    def test_action_post(self):
        self.payment._compute_reference_invoices()
        self.payment.action_post()
        self.assertTrue(self.invoice.id in self.payment.reconciled_invoice_ids.ids)

    def test_get_analytic_distribution(self):
        analytic_distribution = self.payment._get_analytic_distribution()
        self.assertEqual(analytic_distribution, self.analytic_distribution)

    def test_prepare_move_line_default_vals(self):
        lines = self.payment._prepare_move_line_default_vals()
        for line in lines:
            if line['account_id'] == self.payment.outstanding_account_id.id:
                self.assertEqual(
                    line['analytic_distribution'], self.analytic_distribution
                )

    def test_onchange_payment_method_line_id(self):
        pay_method_line = (
            self.payment.journal_id._get_available_payment_method_lines(
                'inbound'
            )
        )[0]
        pay_method_line.payment_account_id = self.payment_account
        with Form(self.payment) as payment_form:
            payment_form.payment_method_line_id = pay_method_line
            payment = payment_form.save()

        self.assertEqual(
            payment.outstanding_account_id, self.payment_account
        )

    def test_get_trigger_fields_to_synchronize(self):
        result = self.payment._get_trigger_fields_to_synchronize()
        self.assertIn('payment_method_line_id', result)
        self.assertIn('payment_account_id', result)
