from odoo import api, models, fields
from dateutil.relativedelta import relativedelta

class AccountRegisterPayments(models.TransientModel):
    _inherit = "account.payment.register"

    cheque_expire_date = fields.Date('Cheque Expire Date')
    cheque_number = fields.Char('Cheque Number', size=64)
    bank_branch = fields.Char('Bank Branch')
    bank_id = fields.Many2one('res.bank', string='Bank')

    @api.onchange('check_date')
    def _compute_cheque_expire_date(self):
        for record in self:
            record.cheque_expire_date = record.check_date + relativedelta(months=6)

    def _create_payment_vals_from_wizard(self, batch_result):
        payment_vals = super()._create_payment_vals_from_wizard(batch_result)
        payment_vals['check_date'] = self.check_date
        payment_vals['cheque_expire_date'] = self.cheque_expire_date
        payment_vals['cheque_number'] = self.cheque_number
        payment_vals['bank_branch'] = self.bank_branch
        payment_vals['bank_id'] = self.bank_id.id
        return payment_vals

    def _create_payment_vals_from_batch(self, batch_result):
        payment_vals = super()._create_payment_vals_from_batch(batch_result)
        payment_vals['check_date'] = self.check_date
        payment_vals['cheque_expire_date'] = self.cheque_expire_date
        payment_vals['cheque_number'] = self.cheque_number
        payment_vals['bank_branch'] = self.bank_branch
        payment_vals['bank_id'] = self.bank_id.id
        return payment_vals