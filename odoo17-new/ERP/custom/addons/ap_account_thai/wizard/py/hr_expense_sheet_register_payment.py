from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from werkzeug import url_encode
from odoo.exceptions import UserError, ValidationError

class HrExpenseSheetRegisterPaymentWizard(models.TransientModel):
    _inherit = "hr.expense.sheet.register.payment.wizard"

    @api.model
    def _default_journal(self):
        journal_id = self.env['account.journal'].search([('type','=','payment')])
        return journal_id

    vendor_journal_id = fields.Many2one('account.journal', string='Payment Journal',default= _default_journal, required=True, domain=[('type', 'in', ('payment'))])
    bank_book_id = fields.Many2one('account.bank.book', string="Bank Book",index=True, readonly=False)
    bank_account_id = fields.Many2one('account.journal', string="Bank Account",index=True, readonly=False , domain=[('type', 'in', ('bank'))])
    journal_id = fields.Many2one('account.journal', string='Payment Method', required=True, domain=[('type', 'in', ('bank', 'cash'))])

    def _get_payment_vals(self):
        """ Hook for extension """
        context = dict(self._context or {})
        active_ids = context.get('active_ids', [])
        model = self.env[context.get('active_model', [])].browse(active_ids)
        vals = {'account_id': model.journal_id.default_debit_account_id.id,
                'amount': self.amount,
                'currency_id': self.currency_id.id,
        }
        cash=[]
        if self.journal_id.type == 'cash':
            cash = [[0,False, {'account_id':self.company_id.cash_account_id.id,
                    'amount':self.amount,
                    'company_id': self.company_id.id,
                    'type': 'out',
            }]]
        bank =[]
        if self.journal_id.type == 'bank':
            if self.bank_account_id:
                bank = [[0,False,{'account_id':self.bank_account_id.account_id.id,
                        'bank_account_id':self.bank_account_id.id,
                        'amount':self.amount,
                        'company_id': self.company_id.id,
                        'subtype': 'transfer',
                        'type': 'out',
                        'journal_id': self.company_id.bank_transfer_journal_id.id,
                }]]
            else:
                raise UserError(_('Not bank_account_id'))
        return {
            'partner_type': 'supplier',
            'payment_type': 'outbound',
            'partner_id': self.partner_id.id,
            'journal_id': self.vendor_journal_id.id,
            'account_id': self.journal_id.default_debit_account_id.id,
            'company_id': self.company_id.id,
            'payment_method_id': self.payment_method_id.id,
            'amount': self.amount,
            'currency_id': self.currency_id.id,
            'currency_rate': self.currency_id.rate,
            'payment_date': self.payment_date,
            'communication': self.communication,
            'lines':[[0,False,vals]],
            'cash_moves':cash,
            'bank_moves':bank,
            'amount_inv': 0,
        }


    @api.multi
    def expense_post_payment(self):
        self.ensure_one()
        context = dict(self._context or {})
        active_ids = context.get('active_ids', [])
        expense_sheet = self.env['hr.expense.sheet'].browse(active_ids)

        # Create payment and post it
        payment = self.env['account.payment'].create(self._get_payment_vals())
        payment.post()
        expense_sheet.update({'state': 'done'})

        # Log the payment in the chatter
        body = (_("A payment of %s %s with the reference <a href='/mail/view?%s'>%s</a> related to your expense %s has been made.") % (payment.amount, payment.currency_id.symbol, url_encode({'model': 'account.payment', 'res_id': payment.id}), payment.name, expense_sheet.name))
        expense_sheet.message_post(body=body)

        # Reconcile the payment and the expense, i.e. lookup on the payable account move lines
        account_move_lines_to_reconcile = self.env['account.move.line']
        for line in payment.move_line_ids + expense_sheet.account_move_id.line_ids:
            if line.account_id.internal_type == 'payable':
                account_move_lines_to_reconcile |= line
        account_move_lines_to_reconcile.reconcile()

        return {'type': 'ir.actions.act_window_close'}
