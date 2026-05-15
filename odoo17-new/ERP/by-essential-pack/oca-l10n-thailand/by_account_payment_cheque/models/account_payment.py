from odoo import api, models, fields, _
from odoo.exceptions import UserError
from dateutil.relativedelta import relativedelta

class AccountPayment(models.Model):
    _inherit = 'account.payment'

    account_payment_cheque_ids = fields.One2many(
        'account.payment.cheque', 'account_payment_id', string="Payment Cheque")
    account_payment_cheque_count = fields.Integer(string="# Cheque",
        compute="_compute_stat_button_account_payment_cheque_count")
    can_create_cheque = fields.Boolean(default=False, compute='_compute_can_create_cheque')

    cheque_payee = fields.Char(string="Cheque Payee", compute='_compute_cheque_payee')

    cheque_expire_date = fields.Date('Cheque Expire date')
    cheque_number = fields.Char('Cheque Number', size=64)
    bank_branch = fields.Char('Bank Branch')

    bank_id = fields.Many2one('res.bank', string='Bank')

    @api.onchange('check_date')
    def _compute_cheque_expire_date(self):
        for record in self:
            record.cheque_expire_date = record.check_date + relativedelta(months=6)

    @api.depends('partner_id')
    def _compute_cheque_payee(self):
        for record in self:
            if record.partner_id:
                cheque = self.env['account.payment.cheque'].search([('name','=',self.check_number)], limit=1)
                record.cheque_payee = cheque.payee
            else:
                record.cheque_payee = False

    @api.depends('account_payment_cheque_ids')
    def _compute_can_create_cheque(self):
        for record in self:
            if record.state != 'posted':
                record.can_create_cheque = False
                continue
            not_at_least_one_is_not_cancel = not any(cheque.state not in ['cancelled', 'voided'] for cheque in record.account_payment_cheque_ids)
            record.can_create_cheque =  not_at_least_one_is_not_cancel and record.payment_method_code == 'check_printing' and record.state == 'posted' and not record.is_move_sent

    def button_open_account_payment_cheque(self):
        ''' Redirect the user to the cheque(s) paid by this payment.
        :return:    An action on account.move.
        '''
        self.ensure_one()

        action = {
            'name': _("Payment Cheque"),
            'type': 'ir.actions.act_window',
            'res_model': 'account.payment.cheque',
            'context': {'create': False},
        }
        if len(self.account_payment_cheque_ids) == 1:
            action.update({
                'view_mode': 'form',
                'res_id': self.account_payment_cheque_ids.id,
            })
        else:
            action.update({
                'view_mode': 'list,form',
                'domain': [('id', 'in', self.account_payment_cheque_ids.ids)],
            })
        return action
    
    @api.depends('account_payment_cheque_ids')
    def _compute_stat_button_account_payment_cheque_count(self):
        self.ensure_one()
        self.account_payment_cheque_count = len(self.account_payment_cheque_ids)

    def action_void_check(self):
        return {
            'name': _('Void Cheque Reason'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.payment.cheque.void.reason.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'payment_id': self.id,
            }
        }
    
    def action_draft(self):
        super().action_draft()
        if not self.env.context.get('action_void_cheque'):
            cheques = self.env['account.payment.cheque'].browse(self.account_payment_cheque_ids.ids)
            cheques.filtered(lambda r: r.state in ['draft', 'printed']).write({'state': 'cancelled'})

    def action_cancel(self):
        super().action_cancel()
        if not self.env.context.get('action_void_cheque'):
            cheques = self.env['account.payment.cheque'].browse(self.account_payment_cheque_ids.ids)
            cheques.filtered(lambda r: r.state in ['draft', 'printed']).write({'state': 'voided'})

    def print_checks(self):
        if len(self) > 1:
            raise UserError(_('Please create one cheque for each payment.'))
        if len(self) == 1:
            if any(cheque.state not in ['voided', 'cancelled'] for cheque in self.account_payment_cheque_ids):
                raise UserError(_('This payment has already created a cheque.'))
        res = super().print_checks()
        if not self[0].journal_id.check_manual_sequencing:
            res['name'] = _('Print Pre-numbered Cheque')

            # If the check number is '1' (the first check in the system),
            # we will replace it with the number set on the setting page.
            if res['context']['default_next_check_number'] == '1':
                res['context']['default_next_check_number'] = self[0].journal_id.non_manual_starting_check_number

        return res