# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
import odoo.addons.decimal_precision as dp
import time
from odoo.exceptions import UserError, ValidationError
from pprint import pprint as pp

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
    _inherit = ['mail.thread.main.attachment', 'mail.activity.mixin']
    _description = "Bank Transaction"
    _CONTROL = {'draft': [('readonly', False)]}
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
    invoice_id = fields.Many2one('account.move', string='Invoice', readonly=False, ondelete='cascade', index=True)
    voucher_id = fields.Many2one('account.move', string='Voucher', readonly=False, ondelete='cascade', index=True)
    payment_id = fields.Many2one('account.payment', string='Payment', readonly=False, ondelete='cascade', index=True)
    advance_id = fields.Many2one('account.advance', string='Advance', ondeleted='cascade',index=True)
    advance_clear_id = fields.Many2one('account.advance.clear', string='Advance Clear', ondeleted='cascade',index=True)
    transfer_id = fields.Many2one('account.bank.transfer', string='Transfer', readonly=False, ondelete='cascade', index=True)
    bank_book_id = fields.Many2one('account.bank.book', string="Bank Book", index=True, readonly=False,  required=False)
    bank_account_id = fields.Many2one('account.journal', string="Bank Account",domain=lambda self: self._get_jn_domain(), index=True, readonly=False, required=True)


    bank_id = fields.Many2one('res.bank', string='Bank', related='bank_account_id.bank_id', readonly=False,index=True)
    partner_id = fields.Many2one('res.partner', string="Partner", related='bank_account_id.partner_id', readonly=False,index=True)
	
	
    # partner_id = fields.Many2one('res.partner', string="Partner", index=True)
	
    account_id = fields.Many2one('account.account', string="Account",readonly=False, required=True,index=True)
    other_account_id = fields.Many2one('account.account', string="Other Account", readonly=False,index=True)
    # for multi-company
    # fee_account_id = fields.Many2one('account.account', string="Fee Account", states=_CONTROL, default=lambda self: self.env.user.company_id.bank_charge_account_id, readonly=True,index=True)
    fee_account_id = fields.Many2one('account.account', string="Fee Account",  default=lambda self: self.env.company.bank_charge_account_id, readonly=False,index=True)
    ar_account_id = fields.Many2one('account.account', string="A/R Other Account",  readonly=False,index=True)
    move_id = fields.Many2one('account.move', string='Journal Entry', readonly=False,index=True)
    # for multi-company
    company_id = fields.Many2one('res.company', string='Company', required=True, readonly=False, index=True,
        default=lambda self: self.env.company)
    # company_id = fields.Many2one('res.company', string='Company', required=True, readonly=True, states=_CONTROL,index=True,
        # default=lambda self: self.env.user.company_id)
    journal_id = fields.Many2one('account.journal', string='Journal', readonly=False, required=True,index=True)
    analytic_account_id = fields.Many2one('account.analytic.account', string='Analytic Account', readonly=False,index=True)

    vat_lines = fields.One2many('account.tax.line', 'bank_move_id',
            string='VAT Lines', domain=[('tax_id.tax_group_id.tax_type', '=', 'vat')])
    wht_lines = fields.One2many('account.tax.line', 'bank_move_id',
            string='WHT Lines', domain=[('tax_id.tax_group_id.tax_type', '=', 'wht')])

    # Documents
    name = fields.Char(string='Doc No.', required=True, index=True, copy=False, readonly=False,
        default = "/")
    origin = fields.Char(string='Source Document', readonly=False,
        default=lambda self: self._get_origin())
    description = fields.Char(string='Description', readonly=False)
    operation_code = fields.Char(string='Operation',
        store=True, readonly=True, compute='_get_operation', track_visibility='always')
    operation_name = fields.Char(string='Operation',
        store=True, readonly=False, compute='_get_operation', track_visibility='always')
    date = fields.Date(string='Doc Date', index=True, copy=False, default=fields.Date.context_today, required=True, readonly=False)
    type = fields.Selection(
        [('in', 'In')
        ,('out', 'Out')], index=False, required=False, readonly=False,
        default=lambda self: self._get_type())
    subtype = fields.Selection(
        [('cash', 'Cash')
        ,('bank', 'Bank')
        ,('transfer', 'Transfer')
        ,('internal', 'Internal Transfer')
        ,('charge', 'Charge')], index=True,  required=True, readonly=False,
        default=lambda self: self._context.get('subtype', False))


    branch = fields.Char(string='Branch', related='bank_account_id.branch', readonly=False)
    branch_id = fields.Many2one('res.branch', string='Branch', required=False, default=lambda self: self.env.user.branch_id,track_visibility='onchange')


    note = fields.Text('Notes', readonly=False)
    state = fields.Selection(
        [('draft', 'Draft')
        ,('posted', 'Posted')
        ,('canceled', 'Cancelled')], readonly=False, index=True, required=True, default = "draft")
    amount = fields.Float(string='Amount', required=True, digits=dp.get_precision('Account'),  readonly=False,
        default=lambda self: self._context.get('amount',0.0))

    # amount_currency = fields.Float(string='Amount', required=True, digits=dp.get_precision('Account'), states=_CONTROL, readonly=True,
    #     default=lambda self: self._context.get('amount',0.0))


    writeoff_amount = fields.Float(string='Write-off', digits=dp.get_precision('Account'),  readonly=False)
    fee_amount = fields.Float(string='Fee Amount', digits=dp.get_precision('Account'), readonly=False)

    amount_paid = fields.Float(string='Paid Amount',
        store=True, readonly=True, compute='_amount_paid', track_visibility='always')
    amount_deposit = fields.Float(string='Deposit',
        store=True, readonly=True, compute='_dep_wit', track_visibility='always')
    amount_withdraw = fields.Float(string='Withdraw',
        store=True, readonly=True, compute='_dep_wit', track_visibility='always')
    amount_balance = fields.Float(string='Balance',
        store=True, readonly=True, compute='_balance', track_visibility='always')

    bank_move_id = fields.Many2one('account.bank.move', string='Bank Charge',index=True)
    bank_move_ids = fields.One2many('account.bank.move', string='Bank Charges', compute="_compute_bank_move_ids")
    bank_move_count = fields.Integer(string='# of Bank Charges', compute='_compute_bank_move_ids', readonly=False)
    cheque_move_id = fields.Many2one('account.cheque.move', string='Cheque Transaction', readonly=False, ondeleted='cascade', index=True)
    credit_card_move_id = fields.Many2one('account.credit.card.move', string='Credit Card Transaction', readonly=False, ondeleted='cascade', index=True)


    def _get_jn_domain(self):
        user = self.env.user
        branch = user.branch_id
        if user.branch_ids:
            ids = [x.id for x in user.branch_ids]
            return [('type', '=', 'bank'), '|',('branch_id', '=', branch.id),('branch_id', 'in', ids)]
        else:
            return [('type', '=', 'bank'),('branch_id', '=', branch.id)]



    # # # @api.onchange('branch_id')
    # # # def _onchange_branch_id(self):

    # # #     if self.branch_id:
    # # #     #     journal = self.env['account.journal'].search([('branch_id','=',self.branch_id.id)],limit=1)
    # # #         # # self.bank_account_id = self.branch_id.bank_journal_id and self.branch_id.bank_journal_id.id or False
    # # #     return {'domain': {'bank_account_id': self._get_jn_domain()}}


    # kitcle  20211215
    # # # # @api.onchange('fee_amount','type')
    # # # # def onchange_fee(self):
    # # # #     # amount = self._context.get('amount',0.0)
    # # # #     amount = self.amount
    # # # #     bank_currency_id = self.bank_account_id.currency_id
    # # # #     fee_amount = self.fee_amount
    # # # #     fee_amountx = self.fee_amount
        
    # # # #     if self.type=="in":
    # # # #         # amount -= self.fee_amount
    # # # #         if self.payment_id:
    # # # #             payment_currency_id = self.payment_id.currency_id
    # # # #             if payment_currency_id != bank_currency_id:
    # # # #                 if self.payment_id.currency_rate_invert > 1: 

    # # # #                     fee_amount = bank_currency_id._convert(fee_amount, payment_currency_id, self.company_id, self.payment_id.payment_date,self.payment_id.currency_rate_invert, round=True)
    # # # #         self.amount -= fee_amount
    # # # #         # raise UserError(_("บาท = %s ---- %s   dollar= %s  --> %s     --- %s") % (fee_amountx,self.fee_amount,fee_amount,1/self.payment_id.currency_rate_invert,self.payment_id.currency_rate_invert))
    # # # #     else:

    # # # #         if self.payment_id:
    # # # #             payment_currency_id = self.payment_id.currency_id
    # # # #             if payment_currency_id != bank_currency_id:
    # # # #                 if self.payment_id.currency_rate_invert > 1:               
                
    # # # #                     fee_amount = bank_currency_id._convert(fee_amount, payment_currency_id, self.company_id, self.payment_id.payment_date,self.payment_id.currency_rate_invert, round=True)
                 
    # # # #         self.amount += fee_amount
    # # # #         # raise UserError(_("บาท = %s   dollar= %s  --x> %s ") % (self.fee_amount,fee_amount,self.amount))

    @api.model
    def _get_type(self):
        context = self._context
        if not context:
            context = {}

        res = context.get('type',False)
        if 'default_invoice_id' in context:
            res = context.get('bm_type',False)
        elif 'default_payment_id' in context:
            res = context.get('bm_type',False)
        elif 'default_advance_id' in context:
            res = context.get('bm_type',False)
        elif 'default_advance_clear_id' in context:
            res = context.get('bm_type',False)

        return res

    @api.model
    def _get_origin(self):
        context = self._context
        if not context:
            context = {}
        res = ''
        if context.get("default_payment_id",False):
            payment_id = context.get("default_payment_id")
            payment = self.env['account.payment'].browse(payment_id, context)
            res = payment.name or '/'
        return res

    @api.model
    def _get_account_journal(self):
        res = False
        branch = self.env.user.branch_id
        if self.type=='in' and self.subtype=='cash':
            journal = branch.bank_journal_id
            res = journal or False
        return res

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

    @api.onchange('bank_book_id')
    def _onchange_bank_book(self):
        vals = {}
        if self.bank_book_id:
            vals = {
                "account_id": self.bank_book_id.account_id.id,
                "company_id": self.bank_book_id.company_id.id,
            }
        return {"value" : vals}

    @api.onchange('bank_account_id')
    def _onchange_bank_account(self):
        vals = {}
        
        if self.bank_account_id:
            # raise ValidationError(_("%s ||| " % (str(self.bank_account_id.account_id.id),)))
            vals = {
                # "account_id": self.bank_account_id.account_id.id,
                "account_id": self.bank_account_id.default_account_id.id,
                "company_id": self.bank_account_id.company_id.id,
                "journal_id": self.bank_account_id.id,
            }  
        return {"value" : vals}

    @api.onchange('company_id')
    def _onchange_company(self):
        vals = {}
        if self.company_id:
            journal_id = self._get_journal()
            bank_account_journal = self._get_account_journal()
            company = self.company_id
            vals["journal_id"] = bank_account_journal and bank_account_journal.id or False
            vals["bank_account_id"] = bank_account_journal and bank_account_journal.id or False
            vals["account_id"] = bank_account_journal and bank_account_journal.account_id or False
            vals["type"] = self.type
            vals["subtype"] = self.subtype
            operation_code = OPERRATION_MAPS.get((vals['type'],vals['subtype']),'')
            # cash
            if 'cash' in operation_code:
                vals['other_account_id'] = company.cash_account_id.id

            # bank
            if operation_code == 'bank_interest':
                vals['other_account_id'] = company.bank_income_account_id and company.bank_income_account_id.id or False
            elif operation_code == 'bank_charge':
                vals['other_account_id'] = company.bank_charge_account_id and company.bank_charge_account_id.id or False
        return {"value" : vals}

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super(AccountBankMove, self).fields_view_get(view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        context = self._context
        fields=res.get('fields',{})
        subtype = context.get('subtype','')
        obj_type = context.get('type',False)

        operation_code = OPERRATION_MAPS.get((obj_type,subtype),'')
        if not obj_type:
            obj_type = ''

        if operation_code == 'cash_deposit':
            if fields:
                if fields.get('account_id'):
                    res['fields']['account_id']['string'] = _('Bank Account')

                if fields.get('other_account_id'):
                    res['fields']['other_account_id']['string'] = _('Cash Account')
                    res['fields']['other_account_id']['required'] = True

        elif operation_code == 'cash_withdraw':
            if fields:
                if fields.get('account_id'):
                    res['fields']['account_id']['string'] = _('Bank Account')

                if fields.get('other_account_id'):
                    res['fields']['other_account_id']['string'] = _('Cash Account')
                    res['fields']['other_account_id']['required'] = True

        elif operation_code == 'bank_interest':
            if fields:
                if fields.get('account_id'):
                    res['fields']['account_id']['string'] = _('Bank Account')

                if fields.get('other_account_id'):
                    res['fields']['other_account_id']['string'] = _('Bank Income Account')
                    res['fields']['other_account_id']['required'] = True

        elif operation_code == 'bank_charge':
            if fields:
                if fields.get('account_id'):
                    res['fields']['account_id']['string'] = _('Bank Account')

                if fields.get('other_account_id'):
                    res['fields']['other_account_id']['string'] = _('Bank Charge Account')
                    res['fields']['other_account_id']['required'] = True

        return res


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

    @api.model
    def default_get(self, fields):
        vals = super(AccountBankMove, self).default_get(fields)
        company = self.company_id
        if 'other_account_id' in fields:
            vals['other_account_id'] = company.bank_charge_account_id and company.bank_charge_account_id.id or False
            if vals.get('type') and vals.get('subtype'):
                operation_code = OPERRATION_MAPS.get((vals['type'],vals['subtype']),'')
                if operation_code == 'bank_interest':
                    vals['other_account_id'] = company.bank_income_account_id and company.bank_income_account_id.id or False
                elif operation_code == 'bank_charge':
                    vals['other_account_id'] = company.bank_charge_account_id and company.bank_charge_account_id.id or False
        return vals


    def button_cancel(self):
        date =fields.Date.today()
        if not self:
           return

        for bm in self:
            move = bm.move_id
            if bm.move_id:
                # bm.move_id.reverse_moves(date,bm.move_id.journal_id)
                if move.date > (move.company_id.period_lock_date or date.min):
                    reversed_move = move._reverse_moves([{'ref': _('Bank Move Reversal of %s') % move.name}], cancel=True)
                else:
                    reversed_move = move._reverse_moves([{'date': fields.Date.today(), 'ref': _('Bank Move Reversal of %s') % move.name}], cancel=True)


            for wht in bm.wht_lines:
                wht.button_cancel()
            for vat in bm.vat_lines:
                vat.button_cancel()
            bm.state = 'canceled'
        
        return True

    def button_payment_cancel(self):
        if not self:
           return
        self._cr.execute(""" update account_bank_move set state='canceled' where id = %s """%(self.id))
        return True


    def _prepare_line_vat(self, data):
        if not self:
           return

        lines = []
        bm = data.get('bm',False)
        lname = data.get('lname',False)
        lref = data.get('lref',False)

        vat_amt = 0.0
        for vat in bm.vat_lines:
            #vat_amt += vat.amount
            vat_amt = vat.amount

            if not vat.ref:
                raise UserError(_("Missing Tax Invoice no, please fill"))

            if bm.type == 'in':
                vat_amt = vat_amt * -1

            # vat entry
            vals={
                "account_id": vat.account_id.id,
                "debit": vat_amt > 0.0 and vat_amt or 0.0,
                "credit": vat_amt < 0.0 and -vat_amt or 0.0,
                "name": lname,
                "ref": lref,
                "partner_id": vat.partner_id.id,
                "date": bm.date,
            }
            lines.append(vals)

            # bank entry
            vals={
                "account_id": bm.account_id.id,
                "debit": vat_amt<0.0 and -vat_amt or 0.0,
                "credit": vat_amt>0.0 and vat_amt or 0.0,
                "name": lname,
                "ref": lref,
                "date": bm.date,
            }
            lines.append(vals)

        res = (vat_amt, lines)
        return res


    def _prepare_line_wht(self):
        if not self:
           return

        for bm in self:
            wht_amt = 0.0

            lname = bm.description or bm.operation_name or '/'
            lref = bm.name
            operation_code = bm.operation_code

            lines = []
            for wht in bm.wht_lines:
                wht_amt = wht.amount
                if wht.type_tax_use=='purchase' and not wht.ref:
                    raise UserError(_("Missing WTH no, please generate"))

                if bm.type == 'out':
                    wht_amt = wht_amt * -1


                # wht entry
                vals={
                    "account_id": wht.account_id.id,
                    #"debit": wht_amt > 0.0 and wht_amt or 0.0,
                    #"credit": wht_amt < 0.0 and -wht_amt or 0.0,
                    "debit": bm.type=="in" and abs(wht_amt) or 0.0,
                    "credit": bm.type=="out" and abs(wht_amt) or 0.0,
                    "name": lname,
                    "ref": lref,
                    "partner_id": wht.partner_id.id,
                    "date": bm.date,
                }
                lines.append(vals)

            if bm.ar_account_id and wht_amt:
                vals={
                    "account_id": bm.ar_account_id.id,
                    "debit": bm.type=="out" and abs(wht_amt) or 0.0,
                    "credit": bm.type=="in" and abs(wht_amt) or 0.0,
                    "ref": lref,
                    "name": lname,
                    "date": bm.date,
                }
                lines.append(vals)

            # bank entry (Reverse)  with condition
            if not bm.ar_account_id and wht_amt:

                debit = 0.0
                credit = 0.0

                if bm.type=="out":
                    debit = wht_amt or 0.0
                else:
                    credit = wht_amt or 0.0

                vals={
                    "account_id": bm.account_id.id,
                    #"debit": debit,
                    #"credit": credit,
                    "debit": abs(debit),
                    "credit": abs(credit),
                    "ref": lref,
                    "name": lname,
                    "date": bm.date,
                }
                lines.append(vals)
        return lines and lines or False


    def button_post(self):
        #add fields Referent by model and id
        aref = 'account.advance.clear,%s'%(self.id)

        if not self:
           return
        for bm in self:

            if bm.move_id:
                continue

            new_name = bm._set_sequence()
            if not new_name:
                raise UserError(_("Missing sequence"))
            bm.name = new_name
            bm_date=bm.date
            operation_code = bm.operation_code
            operation_name = bm.operation_name

            company_id=bm.company_id.id
            # Define account.move vals
            lname = bm.description or operation_name or '/' #XXXX
            lref = bm.name
            bm_date = bm.date

            lines=[]
            # Charge entry
            # If charge entries something have vat or wht
            if operation_code == 'bank_charge':
                if not bm.other_account_id:
                    raise UserError(_("Missing bank charge account"))

                # bank charge entry
                fee_amount = bm.amount
                vals={
                    "account_id": bm.other_account_id.id,
                    "debit": fee_amount>0 and fee_amount or 0.0,
                    "credit": fee_amount<0  and fee_amount or 0.0,
                    "ref": lref,
                    "name": lname,
                    "date": bm_date,
                }
                lines.append(vals)

            if operation_code == 'bank_income':
                if not bm.other_account_id:
                    raise UserError(_("Missing bank Income account"))

            # Create vat entry
            vat_amt, vat_lines = bm._prepare_line_vat({'bm':bm, 'lname':lname, 'lref':lref})
            if vat_lines:
                if isinstance(vat_lines,list):
                    for i in vat_lines:
                        lines.append(i)
                else:
                    lines.append(vat_lines)

            # Create wht entry
            wht_lines = bm._prepare_line_wht()
            if wht_lines:
                lines += wht_lines

            # write off account
            if bm.writeoff_amount:
                vals={
                    #"account_id": bm.company_id.write_off.id, Not have write off default
                    "account_id": bm.company_id.bank_write_off_account_id.id or bm.other_account_id.id,
                    "debit": bm.type=='out' and bm.writeoff_amount or 0.0,
                    "credit": bm.type=='in' and bm.writeoff_amount or 0.0,
                    "ref": lref,
                    "name": lname,
                    "date": bm_date,
                }
                lines.append(vals)

            if 'cash' in operation_code:
                if not bm.other_account_id :
                    raise UserError(_("Missing Cash account"))

            # Other account entry ( can be cash on-hand ..)
            if not operation_code == 'bank_charge':
                if bm.other_account_id:
                    vals={
                        "account_id": bm.other_account_id.id,
                        "debit": bm.type=="out" and bm.amount-bm.writeoff_amount or 0.0,
                        "credit": bm.type=="in" and bm.amount-bm.writeoff_amount or 0.0,
                        "ref": lref,
                        "name": lname,
                        "date": bm_date,
                    }
                    lines.append(vals)
                if bm.fee_amount and bm.fee_account_id:
                    vals={
                        "account_id": bm.fee_account_id.id,
                        "debit": bm.type=="in" and bm.fee_amount or 0.0,
                        "credit": bm.type=="out" and bm.fee_amount or 0.0,
                        "ref": lref,
                        "name": lname,
                        "date": bm_date,
                    }
                    lines.append(vals)

            bank_amount = bm.amount_paid

            # bank entry
            vals={
                "account_id": bm.account_id.id,
                "debit": bm.type=="in" and bank_amount or 0.0,
                "credit": bm.type=="out" and bank_amount or 0.0,
                "ref": lref,
                "name": lname,
                "date": bm_date,
            }
            lines.append(vals)

            # JE value
            vals={
                'ref': bm.name,
                "origin": bm.name,
                "aref":aref,
                "journal_id": bm.journal_id.id,
                "date": bm.date,
                'company_id':company_id,
                'narration':bm.note or '',
                'narration':lname,
            }
            move = self.env["account.move"].create(vals)
            aml_obj = self.env['account.move.line'].with_context(check_move_validity=False)
            for line in lines:
                line.update({'move_id':move.id})
                aml_obj.create(line)
            move.post()

            #update move_id to account.tax.line(vat)
            for obj in bm.vat_lines:
                obj.write({"move_id": move.id})
            #update move_id to account.tax.line(wht)
            for obj in bm.wht_lines:
                obj.write({"move_id": move.id})
            bm.move_id = move.id
            bm.state = 'posted'
        return True


    def set_to_draft(self):
        self.write({'state' : 'draft'})


    def preview_post(self):
        if not self:
           return
        for bm in self:

            bm.name ='/' 
            bm_date=bm.date
            operation_code = bm.operation_code
            operation_name = bm.operation_name

            company_id=bm.company_id.id
            # Define account.move vals
            lname = bm.description or operation_name or '/' #XXXX
            lref = bm.name
            bm_date = bm.date

            lines=[]
            # Charge entry
            # If charge entries something have vat or wht
            if operation_code == 'bank_charge':
                if not bm.other_account_id:
                    raise UserError(_("Missing bank charge account"))

                # bank charge entry
                fee_amount = bm.amount
                vals={
                    "account_id": bm.other_account_id.id,
                    "debit": fee_amount>0 and fee_amount or 0.0,
                    "credit": fee_amount<0  and fee_amount or 0.0,
                    "ref": lref,
                    "name": lname,
                    "date": bm_date,
                    "bank_move_id": bm.id,
                }
                lines.append(vals)

            if operation_code == 'bank_income':
                if not bm.other_account_id:
                    raise UserError(_("Missing bank Income account"))

            # Create vat entry
            # vat_amt, vat_lines = bm._prepare_line_vat({'bm':bm, 'lname':lname, 'lref':lref})[0]
            vat_amt, vat_lines = bm._prepare_line_vat({'bm':bm, 'lname':lname, 'lref':lref})
            if vat_lines:
                if isinstance(vat_lines,list):
                    for i in vat_lines:
                        lines.append(i)
                else:
                    lines.append(vat_lines)

            # Create wht entry
            wht_lines = bm._prepare_line_wht()
            if wht_lines:
                lines += wht_lines

            # write off account
            if bm.writeoff_amount:
                vals={
                    #"account_id": bm.company_id.write_off.id, Not have write off default
                    "account_id": bm.company_id.bank_write_off_account_id.id or bm.other_account_id.id,
                    "debit": bm.type=='out' and bm.writeoff_amount or 0.0,
                    "credit": bm.type=='in' and bm.writeoff_amount or 0.0,
                    "ref": lref,
                    "name": lname,
                    "date": bm_date,
                    "bank_move_id": bm.id,
                }
                lines.append(vals)

            if 'cash' in operation_code:
                if not bm.other_account_id :
                    raise UserError(_("Missing Cash account"))

            # Other account entry ( can be cash on-hand ..)
            if not operation_code == 'bank_charge':
                if bm.other_account_id:
                    vals={
                        "account_id": bm.other_account_id.id,
                        "debit": bm.type=="out" and bm.amount-bm.writeoff_amount or 0.0,
                        "credit": bm.type=="in" and bm.amount-bm.writeoff_amount or 0.0,
                        "ref": lref,
                        "name": lname,
                        "date": bm_date,
                        "bank_move_id": bm.id,
                    }
                    lines.append(vals)
                if bm.fee_amount and bm.fee_account_id:
                    vals={
                        "account_id": bm.fee_account_id.id,
                        "debit": bm.type=="in" and bm.fee_amount or 0.0,
                        "credit": bm.type=="out" and bm.fee_amount or 0.0,
                        "ref": lref,
                        "name": lname,
                        "date": bm_date,
                        "bank_move_id": bm.id,
                    }
                    lines.append(vals)

            bank_amount = bm.amount_paid

            # bank entry
            vals={
                "account_id": bm.account_id.id,
                "debit": bm.type=="in" and bank_amount or 0.0,
                "credit": bm.type=="out" and bank_amount or 0.0,
                "ref": lref,
                "name": lname,
                "date": bm_date,
                "bank_move_id": bm.id,
            }
            lines.append(vals)

            # JE value
            vals={
                'ref': lname,
                "origin": bm.name,
                "journal_id": bm.journal_id.id,
                "date": bm.date,
                'company_id':company_id,
                'narration':bm.note or '',
                # 'description':lname,
                "bank_move_id": bm.id,
            }
            move = self.env["account.move.preview"].create(vals)
            aml_obj = self.env['account.move.preview.lines'].with_context(check_move_validity=False)
            for line in lines:
                line.update({'move_id':move.id})
                aml_obj.create(line)
        return True


    def button_preview(self):
        if not self.id:
            raise UserError(_('You cannot data.'))
        else:
            move_preview = self.env['account.move.preview'].search([('bank_move_id','=',self.id)])
            move_preview_line = self.env['account.move.preview.lines'].search([('bank_move_id','=',self.id)])

            if not move_preview_line:
                self.preview_post()
            else:
                move_preview.unlink()
                move_preview_line.unlink()
                self.preview_post()
        return {
            'name': _('Preview Journal Entries'),
            'view_type': 'form',
            'view_mode': 'tree',
            'res_model': 'account.move.preview.lines',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'target':"new",
            'context':"{'action_id':active_id}",
            'domain': [('bank_move_id', '=', self.id)],
        }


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


    @api.model
    def create(self, vals):
        charge = super(AccountBankMove, self).create(vals)
        if not charge.other_account_id:
            operation_code = OPERRATION_MAPS.get((vals['type'],vals['subtype']),'')
            if operation_code == 'bank_interest':
                charge.other_account_id = charge.company_id.bank_income_account_id and charge.company_id.bank_income_account_id.id or False
            elif operation_code == 'bank_charge':
                charge.other_account_id = charge.company_id.bank_charge_account_id and charge.company_id.bank_charge_account_id.id or False
        if not charge.journal_id:
            charge.journal_id = charge._get_journal()
        return charge


    def unlink(self):
        check = [(obj) for obj in self if obj.state not in ('draft')]
        if check:
            raise UserError(_('You cannot delete. You must cancel only.'))
        else:
            return super(AccountBankMove, self).unlink()



class AccountReconcileModel(models.Model):
    _inherit = "account.reconcile.model"

    branch_id = fields.Many2one('res.branch', string='Branch', required=False, default=lambda self: self.env.user.branch_id)
