from odoo import models, fields, api, _
from datetime import date


class AccountPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'

    def default_get(self, fields_list):
        res = super(AccountPaymentRegister, self).default_get(fields_list)
        context = self.env.context

        move_id = context.get('active_id')
        if move_id:
            account_move = self.env['account.move'].browse(move_id)
            if account_move:
                res['payment_date'] = account_move.invoice_date_due_payment_term

        return res

    @api.onchange('group_payment')
    def _onchange_group_payment(self):
        if self.group_payment:
            move_ids = self.line_ids.mapped('move_id')
            if move_ids:
                dates = move_ids.mapped('invoice_date_due_payment_term')
                min_date = min(dates)
                self.payment_date = min_date
