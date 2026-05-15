# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

OPERRATION_MAPS = {
    ('in','bank',) : 'bank_other_in',
    ('out','bank',) : 'bank_other_out',

    ('in','transfer',) : 'bank_other_in',
    ('out','transfer',) : 'bank_other_out',

    ('in','cash',) : 'cash_deposit',
    ('out','cash',) : 'cash_withdraw',

    ('in','charge',) : 'bank_interest',
    ('out','charge',) : 'bank_charge',
}

class AccountBankMove(models.Model):
    _name = "account.bank.move"
    # _inherit = ['mail.thread']
    # _description = "Bank Transaction"
    # _CONTROL = {'draft': [('readonly', False)]}
    _order = 'date desc, id desc'


    @api.depends('amount', 'fee_amount')
    def _amount_paid(self):
        for bm in self:
            if bm.type == 'in':
                amount = bm.amount - (bm.fee_amount or 0.0)
            else:
                amount = bm.amount + (bm.fee_amount or 0.0)

            #For deduct wht of income
            if bm.type=='in' and  bm.subtype=='bank':
                vat_amt = 0.0
                for vat in bm.vat_lines:
                    vat_amt += vat.amount
                wht_amt = 0.0
                for wht in bm.wht_lines:
                    wht_amt += wht.amount
                amount = amount + vat_amt - wht_amt
            if bm.type == 'out' and  bm.subtype == 'bank':
                vat_amt = 0.0
                for vat in bm.vat_lines:
                    vat_amt += vat.amount
                wht_amt=0.0
                for wht in bm.wht_lines:
                    wht_amt += wht.amount
                amount = amount + vat_amt - wht_amt
            bm.amount_paid= amount


    @api.depends('type', 'subtype')
    def _get_operation(self):
        maps={
            ('in','bank',) : [_('Bank Income'),'bank_other_in'],
            ('out','bank',) : [_('Bank Charge'),'bank_other_out'],

            ('in','cash',) : [_('Cash Deposit'),'cash_deposit'],
            ('out','cash',) : [_('Cash Withdraw'),'cash_withdraw'],

            ('in','charge',) : [_('Bank Interest'),'bank_interest'],
            ('out','charge',) : [_('Bank Charge'),'bank_charge'],

            ('in','transfer',) : [_('Bank Other In'),'bank_other_in'],
            ('out','transfer',) : [_('Bank Other Out'),'bank_other_out'],
        }
        for rec in self:
            operation_code = maps[(rec.type,rec.subtype)][1]
            operation_name = maps[(rec.type,rec.subtype)][0]

            rec.operation_code = operation_code
            rec.operation_name = operation_name

    def _compute_bank_move_ids(self):
        bank_move_ids = self.env['account.bank.move']
        for bm in self:
            if bm.bank_move_id:
                bank_move_ids += bm.bank_move_id
        self.bank_move_ids = bank_move_ids
        self.bank_move_count = len(self.bank_move_ids)

    # Reference Fields
    invoice_id = fields.Many2one('account.move', string='Invoice',  ondelete='cascade', index=True)
    voucher_id = fields.Many2one('account.move', string='Voucher',  ondelete='cascade', index=True)
    payment_id = fields.Many2one('account.payment', string='Payment',  ondelete='cascade', index=True)
    # # # # advance_id = fields.Many2one('account.advance', string='Advance', ondeleted='cascade',index=True)
    # # # # advance_clear_id = fields.Many2one('account.advance.clear', string='Advance Clear', ondeleted='cascade',index=True)
    # # # # transfer_id = fields.Many2one('account.bank.transfer', string='Transfer',  ondelete='cascade', index=True)
    # # # # bank_book_id = fields.Many2one('account.bank.book', string="Bank Book", index=True,   required=False)
    bank_account_id = fields.Many2one('account.journal', string="Bank Account",domain=lambda self: self._get_jn_domain(), index=True,   required=True)


    # # # # bank_id = fields.Many2one('res.bank', string='Bank', related='bank_account_id.bank_id', index=True)
    partner_id = fields.Many2one('res.partner', string="Partner", index=True)
	
	
    # partner_id = fields.Many2one('res.partner', string="Partner", index=True)
	
    account_id = fields.Many2one('account.account', string="Account", required=True,index=True)
    other_account_id = fields.Many2one('account.account', string="Other Account", index=True)
    # for multi-company
    # fee_account_id = fields.Many2one('account.account', string="Fee Account",  default=lambda self: self.env.user.company_id.bank_charge_account_id, index=True)
    fee_account_id = fields.Many2one('account.account', string="Fee Account",  default=lambda self: self.env.company.bank_charge_account_id, index=True)
    move_id = fields.Many2one('account.move', string='Journal Entry', index=True)
    # for multi-company
    company_id = fields.Many2one('res.company', string='Company', required=True,  index=True,
        default=lambda self: self.env.company)
    # company_id = fields.Many2one('res.company', string='Company', required=True,  index=True,
        # default=lambda self: self.env.user.company_id)
    journal_id = fields.Many2one('account.journal', string='Journal',   required=True,index=True)
    # # # # analytic_account_id = fields.Many2one('account.analytic.account', string='Analytic Account',  index=True)

    # # # # vat_lines = fields.One2many('account.tax.line', 'bank_move_id',
    # # # #         string='VAT Lines', domain=[('tax_id.tax_group_id.tax_type', '=', 'vat')], )
    # # # # wht_lines = fields.One2many('account.tax.line', 'bank_move_id',
    # # # #         string='WHT Lines', domain=[('tax_id.tax_group_id.tax_type', '=', 'wht')], )

    # # # # # Documents
    # # # # name = fields.Char(string='Doc No.', required=True, index=True, copy=False,  
    # # # #     default = "/")
    # # # # origin = fields.Char(string='Source Document',  
    # # # #     default=lambda self: self._get_origin())
    # # # # description = fields.Char(string='Description',  )
    # # # # operation_code = fields.Char(string='Operation',
    # # # #     store=True,  compute='_get_operation', track_visibility='always')
    # # # # operation_name = fields.Char(string='Operation',
    # # # #     store=True,  compute='_get_operation', track_visibility='always')
    date = fields.Date(string='Doc Date', index=True, copy=False, default=fields.Date.context_today, required=True )
    # # # # type = fields.Selection(
    # # # #     [('in', 'In')
    # # # #     ,('out', 'Out')], index=True,  required=True, 
    # # # #     default=lambda self: self._get_type())
    # # # # subtype = fields.Selection(
    # # # #     [('cash', 'Cash')
    # # # #     ,('bank', 'Bank')
    # # # #     ,('transfer', 'Transfer')
    # # # #     ,('internal', 'Internal Transfer')
    # # # #     ,('charge', 'Charge')], index=True,  required=True, 
    # # # #     default=lambda self: self._context.get('subtype', False))


    # # # # branch = fields.Char(string='Branch', related='bank_account_id.branch', readonly=True)
    # # # # branch_id = fields.Many2one('res.branch', string='Branch', required=False, default=lambda self: self.env.user.branch_id,track_visibility='onchange')


    note = fields.Text('Notes' )
    state = fields.Selection(
        [('draft', 'Draft')
        ,('posted', 'Posted')
        ,('canceled', 'Cancelled')],  index=True, required=True, default = "draft")
    amount = fields.Float(string='Amount', required=True, digits=(16, 2),  
        default=lambda self: self._context.get('amount',0.0))

    # amount_currency = fields.Float(string='Amount', required=True, digits=(16, 2),  
    #     default=lambda self: self._context.get('amount',0.0))


    writeoff_amount = fields.Float(string='Write-off', digits=(16, 2),  readonly=True)



    charge_account_id = fields.Many2one('account.account', string="Charge Account", readonly=True)
    fee_amount = fields.Float(string='Fee Amount', digits=(16, 2),  readonly=True)

    amount_paid = fields.Float(string='Paid Amount',
        store=True,  compute='_amount_paid', track_visibility='always')
    # # amount_deposit = fields.Float(string='Deposit',
    # #     store=True,  compute='_dep_wit', track_visibility='always')
    # # amount_withdraw = fields.Float(string='Withdraw',
    # #     store=True,  compute='_dep_wit', track_visibility='always')
    # # amount_balance = fields.Float(string='Balance',
    # #     store=True,  compute='_balance', track_visibility='always')

    # # # bank_move_id = fields.Many2one('account.bank.move', string='Bank Charge',index=True)
    # # # bank_move_ids = fields.One2many('account.bank.move', string='Bank Charges', compute="_compute_bank_move_ids")
    # # # bank_move_count = fields.Integer(string='# of Bank Charges', compute='_compute_bank_move_ids', readonly=True)
    # # # cheque_move_id = fields.Many2one('account.cheque.move', string='Cheque Transaction',  ondeleted='cascade', index=True)
    # # # credit_card_move_id = fields.Many2one('account.credit.card.move', string='Credit Card Transaction',  ondeleted='cascade', index=True)


    def _get_jn_domain(self):
        user = self.env.user
        return [('type', '=', 'bank')]
        # # branch = user.branch_id
        # # if user.branch_ids:
        # #     ids = [x.id for x in user.branch_ids]
        # #     return [('type', '=', 'bank'), '|',('branch_id', '=', branch.id),('branch_id', 'in', ids)]
        # # else:
        # #     return [('type', '=', 'bank'),('branch_id', '=', branch.id)]



    # # # # @api.onchange('branch_id')
    # # # # def _onchange_branch_id(self):

    # # # #     if self.branch_id:
    # # # #     #     journal = self.env['account.journal'].search([('branch_id','=',self.branch_id.id)],limit=1)
    # # # #         self.bank_account_id = self.branch_id.bank_journal_id and self.branch_id.bank_journal_id.id or False
    # # # #     return {'domain': {'bank_account_id': self._get_jn_domain()}}



    @api.model
    def _get_journal(self):
        res = False
        branch = self.env.user.branch_id
        if self.type=='in' and self.subtype=='cash':
            journal = self.env['account.journal'].search([('branch_id','=',branch.id)],limit=1)
            res = journal and journal.id or False
            # res = self.company_id.cash_deposit_journal_id and self.company_id.cash_deposit_journal_id.id or False
            
        elif self.type=='out' and self.subtype=='cash':
            res = self.company_id.cash_withdraw_journal_id and self.company_id.cash_withdraw_journal_id.id or False
        elif self.type=='in' and self.subtype=='charge':
            res = self.company_id.bank_income_journal_id and self.company_id.bank_income_journal_id.id or False
        elif self.type=='out' and self.subtype in ['bank','charge']:
            res = self.company_id.bank_income_journal_id and self.company_id.bank_income_journal_id.id or False
        elif  self.subtype in ['transfer']:
            res = self.company_id.bank_transfer_journal_id and self.company_id.bank_transfer_journal_id.id or False
        return res

    # # # # @api.onchange('bank_book_id')
    # # # # def _onchange_bank_book(self):
    # # # #     vals = {}
    # # # #     if self.bank_book_id:
    # # # #         vals = {
    # # # #             "account_id": self.bank_book_id.account_id.id,
    # # # #             "company_id": self.bank_book_id.company_id.id,
    # # # #         }
    # # # #     return {"value" : vals}

    # # # # @api.onchange('bank_account_id')
    # # # # def _onchange_bank_account(self):
    # # # #     vals = {}
        
    # # # #     if self.bank_account_id:
    # # # #         # raise ValidationError(_("%s ||| " % (str(self.bank_account_id.account_id.id),)))
    # # # #         vals = {
    # # # #             # "account_id": self.bank_account_id.account_id.id,
    # # # #             "account_id": self.bank_account_id.default_account_id.id,
    # # # #             "company_id": self.bank_account_id.company_id.id,
    # # # #             "journal_id": self.bank_account_id.id,
    # # # #         }  
    # # # #     return {"value" : vals}

    # # # # @api.onchange('company_id')
    # # # # def _onchange_company(self):
    # # # #     vals = {}
    # # # #     if self.company_id:
    # # # #         journal_id = self._get_journal()
    # # # #         bank_account_journal = self._get_account_journal()
    # # # #         company = self.company_id
    # # # #         vals["journal_id"] = bank_account_journal and bank_account_journal.id or False
    # # # #         vals["bank_account_id"] = bank_account_journal and bank_account_journal.id or False
    # # # #         vals["account_id"] = bank_account_journal and bank_account_journal.account_id or False
    # # # #         vals["type"] = self.type
    # # # #         vals["subtype"] = self.subtype
    # # # #         operation_code = OPERRATION_MAPS.get((vals['type'],vals['subtype']),'')
    # # # #         # cash
    # # # #         if 'cash' in operation_code:
    # # # #             vals['other_account_id'] = company.cash_account_id.id

    # # # #         # bank
    # # # #         if operation_code == 'bank_interest':
    # # # #             vals['other_account_id'] = company.bank_income_account_id and company.bank_income_account_id.id or False
    # # # #         elif operation_code == 'bank_charge':
    # # # #             vals['other_account_id'] = company.bank_charge_account_id and company.bank_charge_account_id.id or False
    # # # #     return {"value" : vals}



    def _set_sequence(self):
        if not self:
           return
        res = ''
        subtype = self.subtype
        type = self.type
        if subtype=='cash':
            if type=='in':
                seq='cash.deposit'
            else:
                seq='cash.withdraw'

        elif subtype=='charge':
            if type=='in':
                seq='bank.income'
            else:
                seq='bank.charge'

        elif subtype in ('bank','transfer'):
            if type=='in':
                seq='bank.transfer.in'
            else:
                seq='bank.transfer.out'
        else:
            return False

        sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
        sequence_id = sequence_id and sequence_id[0] or False
        if sequence_id:
            res = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
        else:
            raise UserError(_('Plase set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
        return res

    # # # @api.model
    # # # def default_get(self, fields):
    # # #     vals = super(AccountBankMove, self).default_get(fields)
    # # #     company = self.company_id
    # # #     if 'other_account_id' in fields:
    # # #         vals['other_account_id'] = company.bank_charge_account_id and company.bank_charge_account_id.id or False
    # # #         if vals.get('type') and vals.get('subtype'):
    # # #             operation_code = OPERRATION_MAPS.get((vals['type'],vals['subtype']),'')
    # # #             if operation_code == 'bank_interest':
    # # #                 vals['other_account_id'] = company.bank_income_account_id and company.bank_income_account_id.id or False
    # # #             elif operation_code == 'bank_charge':
    # # #                 vals['other_account_id'] = company.bank_charge_account_id and company.bank_charge_account_id.id or False
    # # #     return vals





    # # # def button_preview(self):
    # # #     if not self.id:
    # # #         raise UserError(_('You cannot data.'))
    # # #     else:
    # # #         move_preview = self.env['account.move.preview'].search([('bank_move_id','=',self.id)])
    # # #         move_preview_line = self.env['account.move.preview.lines'].search([('bank_move_id','=',self.id)])

    # # #         if not move_preview_line:
    # # #             self.preview_post()
    # # #         else:
    # # #             move_preview.unlink()
    # # #             move_preview_line.unlink()
    # # #             self.preview_post()
    # # #     return {
    # # #         'name': _('Preview Journal Entries'),
    # # #         'view_type': 'form',
    # # #         'view_mode': 'tree',
    # # #         'res_model': 'account.move.preview.lines',
    # # #         'view_id': False,
    # # #         'type': 'ir.actions.act_window',
    # # #         'target':"new",
    # # #         'context':"{'action_id':active_id}",
    # # #         'domain': [('bank_move_id', '=', self.id)],
    # # #     }


    def action_view_bank_move(self):
        bank_move_ids = self.mapped('bank_move_ids')
        action = self.env.ref('ac_account_thai.act_bank_charge').read()[0]
        if len(bank_move_ids) > 1:
            action['domain'] = [('id', 'in', bank_move_ids.ids)]
            action['context'] = {}
        elif len(bank_move_ids) == 1:
            action['views'] = [(self.env.ref('ac_account_thai.view_bank_move_form').id, 'form')]
            action['res_id'] = bank_move_ids.ids[0]
        else:
            action = {'type': 'ir.actions.act_window_close'}
        return action


    # # # @api.model
    # # # def create(self, vals):
    # # #     charge = super(AccountBankMove, self).create(vals)
    # # #     if not charge.other_account_id:
    # # #         operation_code = OPERRATION_MAPS.get((vals['type'],vals['subtype']),'')
    # # #         if operation_code == 'bank_interest':
    # # #             charge.other_account_id = charge.company_id.bank_income_account_id and charge.company_id.bank_income_account_id.id or False
    # # #         elif operation_code == 'bank_charge':
    # # #             charge.other_account_id = charge.company_id.bank_charge_account_id and charge.company_id.bank_charge_account_id.id or False
    # # #     if not charge.journal_id:
    # # #         charge.journal_id = charge._get_journal()
    # # #     return charge


    # # # def unlink(self):
    # # #     check = [(obj) for obj in self if obj.state not in ('draft')]
    # # #     if check:
    # # #         raise UserError(_('You cannot delete. You must cancel only.'))
    # # #     else:
    # # #         return super(AccountBankMove, self).unlink()


