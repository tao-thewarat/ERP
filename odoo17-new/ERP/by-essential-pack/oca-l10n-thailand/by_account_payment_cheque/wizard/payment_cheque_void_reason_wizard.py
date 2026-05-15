from odoo import api, models, fields

class AccountPaymentChequeVoidReasonWizard(models.TransientModel):
    _name = 'account.payment.cheque.void.reason.wizard'

    reason = fields.Char('Reason', required=True)

    def void_cheque(self):
        payment_id = self.env.context['payment_id']
        payment = self.env['account.payment'].browse(payment_id)
        payment.with_context(action_void_cheque=True).action_draft()
        payment.with_context(action_void_cheque=True).action_cancel()
        cheque = self.env['account.payment.cheque'].search([('state', '=', 'printed'), ('account_payment_id', '=', payment_id)])
        if cheque:
            cheque.write({'void_reason': self.reason, 'state': 'voided'})