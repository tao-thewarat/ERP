from odoo import api, models, fields, _
import pytz
from datetime import datetime

ACCOUNT_PAYMENT_CHEQUE_STATE = [
    ('draft', 'Draft'),
    ('printed', 'Printed'),
    ('voided', 'Voided'),
    ('cancelled', 'Cancelled'),
]
ACCOUNT_PAYMENT_CHEQUE_RELEASE_STATUS = [
    ('unreleased', 'Unreleased'),
    ('released', 'Released'),
]

class AccountPaymentCheque(models.Model):
    _name = 'account.payment.cheque'
    _description = 'Account Payment Cheque'
    _order = 'id desc'

    name = fields.Char('Cheque Number', readonly=True, copy=False, index=True,)
    account_payment_id = fields.Many2one(comodel_name='account.payment', string='Payment Number', readonly=True, copy=False)
    partner_id = fields.Many2one(comodel_name='res.partner', string='Vendor', readonly=True, copy=False)
    payee = fields.Char('Payee', copy=False, compute='_compute_payee', store=True)
    amount = fields.Monetary('Amount', readonly=True, copy=False)
    amount_in_words = fields.Char('Amount in Words', readonly=True, copy=False)
    cheque_date = fields.Date('Cheque Date')
    cheque_expired_date = fields.Date('Cheque Expire Date')
    void_reason = fields.Char('Cheque Void Reason', readonly=True, copy=False)
    release_date = fields.Date('Release Date')
    release_status = fields.Selection(
        selection=ACCOUNT_PAYMENT_CHEQUE_RELEASE_STATUS,
        string="Release Status",
        readonly=True, copy=False, index=True,
        default='unreleased')
    release_name = fields.Char('Release Name')
    release_remarks = fields.Char('Release Remarks')
    state = fields.Selection(
        selection=ACCOUNT_PAYMENT_CHEQUE_STATE,
        string="Status",
        readonly=True, copy=False, index=True,
        default='draft')
    currency_id = fields.Many2one('res.currency', 'Currency', readonly=True, required=True,
                                  default=lambda self: self.env.company.currency_id.id)
    company_currency_id = fields.Many2one(related='company_id.currency_id')
    company_id = fields.Many2one('res.company', 'Company', required=True,
                                 index=True, default=lambda self: self.env.company.id)
    cheque_cancelled_reason = fields.Text(string='Cheque Cancelled Reason', readonly=True)

    def button_print_cheque(self):
        payments = self.env['account.payment'].browse([self.account_payment_id.id])
        self.write({'state': 'printed'})
        checks_action = payments.with_context(active_model='account.payment').do_print_checks()
        checks_action.update({'close_on_report_download': True})
        return checks_action
    
    def button_cancel_cheque(self):
        ctx = dict(self.env.context, active_id=self.id, acc_payment_jd=self.account_payment_id.id)
        return {
            'type': 'ir.actions.act_window',
            'name': _('Cheque Cancelled Reason'),
            'view_mode': 'form',
            'res_model': 'account.payment.cheque.cancelled.reason.wizard',
            'target': 'new',
            'context': ctx
        }
    
    def button_release_cheque(self):
        self.write({'release_status': 'released'})

    def write(self, vals):
        # Update the cheque_date back to the related account.payment model
        if 'cheque_date' in vals and self.account_payment_id:
            cheque_date = vals['cheque_date']
            self.account_payment_id.write({'check_date': cheque_date})
        return super().write(vals)

    @api.depends('account_payment_id')
    def _compute_payee(self):
        for rec in self:
            if rec.account_payment_id:
                rec.payee = rec.account_payment_id.payment_to
            else:
                rec.payee = False
