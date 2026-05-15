import re
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class PrintPreNumberedChecks(models.TransientModel):
    _inherit = 'print.prenumbered.checks'

    def print_checks(self):
        check_number = int(self.next_check_number)
        number_len = len(self.next_check_number or "")
        payments = self.env['account.payment'].browse(self.env.context['payment_ids'])
        cheque_number = '%0{}d'.format(number_len) % check_number
        for payment in payments:
            payment.check_number = '%0{}d'.format(number_len) % check_number
            check_number += 1
        data = {
            'name': cheque_number,
            'account_payment_id': payments[0].id,
            'partner_id': payments[0].partner_id.id,
            'amount': payments[0].amount,
            'amount_in_words': payments[0].check_amount_in_words,
            'cheque_date': payments[0].check_date
        }
        payment_cheque_id = self.env['account.payment.cheque'].create(data)
        return {
                'type': 'ir.actions.act_window',
                'res_model': 'account.payment.cheque',
                'view_mode': 'form',
                'res_id': payment_cheque_id.id,
            }
