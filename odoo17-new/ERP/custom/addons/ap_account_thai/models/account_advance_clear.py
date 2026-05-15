# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import RedirectWarning, UserError, ValidationError
from odoo.addons.ap_account_thai.models.num2word import num2word
from datetime import *

class AccountAdvanceClear(models.Model):
    _name = "account.advance.clear"
    _description = 'Advance Clear'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = "id desc"

    _CONTROL_STATE={"draft":[("readonly",False)]}
    _REQUIRED = {'required': True, 'readonly': True, 'states': {'draft': [('readonly', False)]}}
    _OPTIONAL = {'required': False, 'readonly': True, 'states': {'draft': [('readonly', False)]}}
    STATES = [('draft', 'Draft'), ('posted', 'Posted'), ('canceled', 'Canceled')]


    
    @api.depends('lines.amount_untaxed' ,'advance_id','paid_total','wht_lines.amount', 'vat_lines.amount')
    def _compute_amount_tax(self):
        amount_tax = 0.0
        amount_wht = 0.0
        amount_untaxed = 0.0
        amount_total = 0.0
        amount_diff = 0.0
        amount_advance = 0.0
        amount_total_company_signed = 0.0
        amount_untaxed_signed = 0.0


        if not self.advance_id:
            return
        advance_clear = self.env['account.advance.clear'].search([('advance_id', '=', self.advance_id.id)])

        if advance_clear:

            amount_advance = round(self.advance_id.amount_total,2)
            for advance_amount in advance_clear:
                if advance_amount.state in ['posted']:
                    amount_advance -= round(advance_amount.amount_total,2)
        else:
            amount_advance = self.advance_id.amount_total

        # kitcle 2566
        if self.state == 'posted' :
            amount_advance = self.advance_id.amount_total

        for line in self.lines:


            # # # # for include in line.taxes:
            # # # #     if include.price_include==True:
            # # # #         amount_untaxed = round(sum(line.amount for line in self.lines) * (100 /107),2)
            # # # # if not line.taxes:
            # # # #     amount_untaxed = sum(line.amount for line in self.lines)

            amount_untaxed += line.amount_untaxed
            amount_tax += line.tax_amount


        amount_tax = sum(line.amount for line in self.vat_lines)
        amount_wht = sum(line.amount for line in self.wht_lines)
        amount_total = round((amount_untaxed + amount_tax),2)  - round(amount_wht,2)

        # amount_advance += amount_total

        amount_diff = round(amount_advance,2) 
        
        amount_total_company_signed = amount_total
        amount_untaxed_signed = amount_untaxed
        amount_total_signed = amount_total
        if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
            currency_id = self.currency_id.with_context(date=self.date,type ="purchase",rate = self.currency_rate)
            amount_total_company_signed = currency_id.compute(amount_total, self.company_id.currency_id) # * self.currency_rate
            amount_untaxed_signed = currency_id.compute(amount_untaxed, self.company_id.currency_id) #* self.currency_rate
            amount_total_company_signed = amount_total_company_signed


        if amount_advance > amount_total:
            self.write({"type":"in"})

            amount_diff = round(amount_advance,2) - round(amount_total,2) - self.recv_total
            self.amount_balance = amount_diff
        else:

            amount_diff = round(amount_advance,2) - round(amount_total,2)
            self.write({"type":"out"})
            self.amount_balance = amount_diff * -1


        if not self.lines:
            amount_tax = sum(line.amount for line in self.vat_lines)
            amount_wht = sum(line.amount for line in self.wht_lines)
            amount_untaxed = round(self.advance_id.amount_total,2)
            amount_total = round((amount_untaxed + amount_tax),2)  - round(amount_wht,2)
            amount_diff = round(amount_advance,2) - round(amount_total,2)
            amount_advance = round(self.advance_id.amount_total,2)

            amount_total_company_signed = amount_total
            amount_untaxed_signed = amount_untaxed
            amount_untaxed = amount_untaxed
            amount_total_signed = amount_total
            if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
                currency_id = self.currency_id.with_context(date=self.date,type ="purchase",rate = self.currency_rate)
                amount_total_company_signed = currency_id.compute(amount_total, self.company_id.currency_id) # * self.currency_rate
                amount_untaxed_signed = currency_id.compute(amount_untaxed, self.company_id.currency_id) #* self.currency_rate
                amount_total_company_signed = amount_total_company_signed
           
                amount_total_signed = amount_total_company_signed

        self.amount_untaxed = amount_untaxed
        self.amount_advance = amount_advance

        self.amount_tax = amount_tax
        self.amount_wht = amount_wht

        self.amount_untaxed_signed = amount_untaxed_signed
        self.amount_total_signed = amount_total_signed
        self.amount_total_company_signed = amount_total_company_signed

        self.amount_total = amount_total
        self.amount_diff = amount_diff

    
    @api.depends('cash_moves','cheques','bank_moves','payment_difference')
    def _paid_amount(self):
        #vals={}
        for obj in self:
            paid_cheque=0.0
            paid_transfer=0.0
            paid_cash=0.0
            paid_credit_card =0.0
            fee_amount=0.0
            paid_diff = 0.0

            for cq in obj.cheques:
                if cq.type=="out":
                    paid_cheque+=cq.amount
                # else:
                #     paid_cheque-=cq.amount
            for bm in obj.bank_moves:
                if bm.type=="out":
                    paid_transfer+=bm.amount
                    fee_amount+=bm.fee_amount
                # else:
                #     paid_transfer-=bm.amount
                #     fee_amount-=bm.fee_amount

            for cm in obj.cash_moves:
                if cm.type=="out":
                    paid_cash+=cm.amount

                # else:
                #     paid_cash-=cm.amount


            if obj.payment_difference_handling=='reconcile':
                if obj.type == 'out':
                    paid_diff = obj.payment_difference * -1
            paid_total=paid_cash+paid_cheque+paid_transfer+paid_credit_card+paid_diff
            obj.paid_cheque = paid_cheque
            obj.paid_transfer = paid_transfer
            obj.paid_cash = paid_cash
            obj.paid_credit_card = paid_credit_card
            obj.paid_diff = paid_diff
            obj.paid_total = paid_total
            obj.fee_amount = fee_amount

    
    @api.depends('cash_moves','cheques','bank_moves','payment_difference')
    def _recv_amount(self):
        for obj in self:
            recv_cheque=0.0
            recv_transfer=0.0
            recv_cash=0.0
            recv_credit_card=0.0
            recv_total=0.0
            recv_diff = 0.0
            for cq in obj.cheques:
                if cq.type=="in":
                    recv_cheque+=cq.amount
            for bm in obj.bank_moves:
                if bm.type=="in":
                    recv_transfer+=bm.amount
            for cm in obj.cash_moves:
                if cm.type=="in":
                    recv_cash+=cm.amount

            if obj.payment_difference_handling=='reconcile':
                if obj.type == 'in':
                    recv_diff = obj.payment_difference
            recv_total=recv_cash+recv_cheque+recv_transfer+recv_credit_card+recv_diff
            obj.recv_cheque = recv_cheque
            obj.recv_transfer = recv_transfer
            obj.recv_cash = recv_cash
            obj.recv_credit_card = recv_credit_card
            obj.recv_diff = recv_diff
            obj.recv_total = recv_total
        #return vals

    def _get_amount_word(self):
        result = {}
        for obj in self:
            result[obj.id] = num2word(obj.amount_total, self._context.get('lang','th_TH'))
        return result

    @api.model
    def _default_journal(self):
        if self._context.get('default_journal_id', False):
            return self.env['account.journal'].browse(self._context.get('default_journal_id'))
        journal_id = False
        # for multi-company company = self.env.company
        # company = self.env.user.company_id
        company = self.env.company
        journal_id = company.advance_journal_id
        journal_id = self.env['account.journal'].search([('code','=', 'AC'),('company_id','=',company.id)], limit = 1)
        return journal_id

    @api.model
    def _default_currency(self):
        journal = self._default_journal()
        # for multi-company company = self.env.company
        # res = journal.currency_id or journal.company_id.currency_id or self.env.user.company_id.currency_id
        res = journal.currency_id or journal.company_id.currency_id or self.env.company.currency_id
        return res

    
    @api.depends("wht_lines")
    def _assembly_type_other(self):
        partner = False
        for obj in self:
            base_40_1 = base_40_2 = base_40_3 = base_40_4a = base_40_4b_1_1 = base_40_4b_1_2 = base_40_4b_1_3 = base_40_4b_1_4 = base_40_4b_2_1 = base_40_4b_2_2 = base_40_4b_2_3 = base_40_4b_2_4 = base_40_4b_2_5 = base_section_3 = base_other = 0.0
            amount_40_1 = amount_40_2 = amount_40_3 = amount_40_4a = amount_40_4b_1_1 = amount_40_4b_1_2 = amount_40_4b_1_3 = amount_40_4b_1_4 = amount_40_4b_2_1 = amount_40_4b_2_2 = amount_40_4b_2_3 = amount_40_4b_2_4 = amount_40_4b_2_5 = amount_section_3 = amount_other = 0.0
            data_40_1 = data_40_1 = data_40_2 = data_40_3 = data_40_4a = data_40_4b_1_1 = data_40_4b_1_2 = data_40_4b_1_3 = data_40_4b_1_4 = data_40_4b_2_1 = data_40_4b_2_2 = data_40_4b_2_3 = data_40_4b_2_4 = data_40_4b_2_5 = data_section_3 = data_other = ''

            for wht in obj.wht_lines:
                partner = wht.partner_id and wht.partner_id.id or False
                if wht.assessable_type == '40_1':
                    base_40_1 += wht.base
                    amount_40_1 += wht.amount
                    data_40_1 = str(wht.date)+','+str(base_40_1)+','+str(amount_40_1)
                elif wht.assessable_type == '40_2':
                    base_40_2 += wht.base
                    amount_40_2 += wht.amount
                    data_40_2 = str(wht.date)+','+str(base_40_2)+','+str(amount_40_2)
                elif wht.assessable_type == '40_3':
                    base_40_3 += wht.base
                    amount_40_3 += wht.amount
                    data_40_3 = str(wht.date)+','+str(base_40_3)+','+str(amount_40_3)
                elif wht.assessable_type == '40_4a':
                    base_40_4a += wht.base
                    amount_40_4a += wht.amount
                    data_40_4a = str(wht.date)+','+str(base_40_4a)+','+str(amount_40_4a)
                elif wht.assessable_type == '40_4b_1.1':
                    base_40_4b_1_1 += wht.base
                    amount_40_4b_1_1 += wht.amount
                    data_40_4b_1_1 = str(wht.date)+','+str(base_40_4b_1_1)+','+str(amount_40_4b_1_1)
                elif wht.assessable_type == '40_4b_1.2':
                    base_40_4b_1_2 += wht.base
                    amount_40_4b_1_2 += wht.amount
                    data_40_4b_1_2 = str(wht.date)+','+str(base_40_4b_1_2)+','+str(amount_40_4b_1_2)
                elif wht.assessable_type == '40_4b_1.3':
                    base_40_4b_1_3 += wht.base
                    amount_40_4b_1_3 += wht.amount
                    data_40_4b_1_3 = str(wht.date)+','+str(base_40_4b_1_3)+','+str(amount_40_4b_1_3)
                elif wht.assessable_type == '40_4b_1.4':
                    base_40_4b_1_4 += wht.base
                    amount_40_4b_1_4 += wht.amount
                    data_40_4b_1_4 = str(wht.date)+','+str(base_40_4b_1_4)+','+str(amount_40_4b_1_4)
                elif wht.assessable_type == '40_4b_2.1':
                    base_40_4b_2_1 += wht.base
                    amount_40_4b_2_1 += wht.amount
                    data_40_4b_2_1 = str(wht.date)+','+str(base_40_4b_2_1)+','+str(amount_40_4b_2_1)
                elif wht.assessable_type == '40_4b_2.2':
                    base_40_4b_2_2 += wht.base
                    amount_40_4b_2_2 += wht.amount
                    data_40_4b_2_2 = str(wht.date)+','+str(base_40_4b_2_2)+','+str(amount_40_4b_2_2)
                elif wht.assessable_type == '40_4b_2.3':
                    base_40_4b_2_3 += wht.base
                    amount_40_4b_2_3 += wht.amount
                    data_40_4b_2_3 = str(wht.date)+','+str(base_40_4b_2_3)+','+str(amount_40_4b_2_3)
                elif wht.assessable_type == '40_4b_2.4':
                    base_40_4b_2_4 += wht.base
                    amount_40_4b_2_4 += wht.amount
                    data_40_4b_2_4 = str(wht.date)+','+str(base_40_4b_2_4)+','+str(amount_40_4b_2_4)
                elif wht.assessable_type == '40_4b_2.5':
                    base_40_4b_2_5 += wht.base
                    amount_40_4b_2_5 += wht.amount
                    data_40_4b_2_5 = str(wht.date)+','+str(base_40_4b_2_5)+','+str(amount_40_4b_2_5)
                elif wht.assessable_type == 'section_3':
                    base_section_3 += wht.base
                    amount_section_3 += wht.amount
                    data_section_3 += str(wht.date)+','+str(base_section_3)+','+str(amount_section_3)
                elif wht.assessable_type == 'other':
                    base_other += wht.base
                    amount_other += wht.amount
                    data_other = str(wht.date)+','+str(base_other)+','+str(amount_other)+','+str(wht.name)
            obj.assembly_type_other = data_other
            obj.assembly_type_40_1 = data_40_1
            obj.assembly_type_40_2 = data_40_2
            obj.assembly_type_40_3 = data_40_3
            obj.assembly_type_40_4a = data_40_4a
            obj.assembly_type_40_4b_1_1 = data_40_4b_1_1
            obj.assembly_type_40_4b_1_2 = data_40_4b_1_2
            obj.assembly_type_40_4b_1_3 = data_40_4b_1_3
            obj.assembly_type_40_4b_1_4 = data_40_4b_1_4
            obj.assembly_type_40_4b_2_1 = data_40_4b_2_1
            obj.assembly_type_40_4b_2_2 = data_40_4b_2_2
            obj.assembly_type_40_4b_2_3 = data_40_4b_2_3
            obj.assembly_type_40_4b_2_4 = data_40_4b_2_4
            obj.assembly_type_40_4b_2_5 = data_40_4b_2_5
            obj.assembly_type_section_3 = data_section_3
            obj.partner_wht_id = partner

    def _get_amount_word_wht(self):
        for obj in self:
            obj.amount_word_wht = num2word(obj.amount_wht,l='th_TH')


    @api.depends("wht_lines")
    def _amount_base_wht(self):
        amount_base_wht=0.0
        for obj in self:
            for wht in obj.wht_lines:
                amount_base_wht += wht.type_tax_use=="purchase" and wht.base or 0.0
            obj.amount_base_wht = amount_base_wht

    
    @api.depends('lines', 'amount_total','amount_advance', 'date', 'currency_id','cash_moves','cheques','bank_moves')
    def _compute_payment_difference(self):
        # if len(self.lines) == 0:
        #     return
        payment_difference = 0.0
        if self.lines:
            amount_to_pay =0.0
            if self.type == 'in':
                for cq in self.cheques:
                    if cq.type=="in":
                       amount_to_pay +=cq.amount
                for bm in self.bank_moves:
                    if bm.type=="in":
                       amount_to_pay+=bm.amount
                for cm in self.cash_moves:
                    if cm.type=="in":
                       amount_to_pay+=cm.amount

                payment_difference += self.amount_advance - (self.amount_total + amount_to_pay)
            elif self.type == 'out':
                for cq in self.cheques:
                    if cq.type=="out":
                        amount_to_pay+=cq.amount
                for bm in self.bank_moves:
                    if bm.type=="out":
                        amount_to_pay+=bm.amount
                        amount_to_pay+=bm.fee_amount
                for cm in self.cash_moves:
                    if cm.type=="out":
                        amount_to_pay+=cm.amount

                payment_difference += self.amount_advance - (self.amount_total - amount_to_pay)
        self.payment_difference = payment_difference

    # Fields

    # # # @api.depends('employee_id')
    # # # def _get_info(self):
    # # #     for obj in self:
    # # #         obj.branch_id = obj.department_id = False
    # # #         if obj.employee_id:
    # # #             user = obj.employee_id.user_id
    # # #             if user and user.branch_ids:

    # # #                 branch_ids = user.branch_ids.filtered(lambda a: a.company_id == self.company_id)
    # # #                 obj.branch_id = branch_ids[0].id if branch_ids else False
    # # #             if obj.employee_id.companies and obj.employee_id.department_ids :
    # # #                 department_ids = obj.employee_id.department_ids 
    # # #                 obj.department_id = self.env['hr.department'].search([('id', 'in', department_ids.ids), ('company_id', '=', self.env.company.id)], limit=1)


    @api.depends('employee_id')
    def _get_info(self):
        for obj in self:
            branch = obj.department_id = False
            user = self.env.user
            company=  self.env.company
            if obj.employee_id:
                user = obj.employee_id.user_id
                if user and user.branch_ids:
                    branch = user.branch_ids.filtered(lambda x: x.company_id == company.id)
                else:
                    branch = self.env['res.branch'].sudo().search([('company_id', '=', company.id)], limit=1)
                obj.branch_id = branch and branch.id or False
                if obj.employee_id.department_id :

                    obj.department_id = obj.employee_id.department_id.id






    employee_id = fields.Many2one('hr.employee', 'Employee', index=True, **_REQUIRED, default=lambda self: self.env.user.employee_id )
    branch_id = fields.Many2one('res.branch',string="Branch", readonly=True , compute= '_get_info' ,store=True)
    department_id = fields.Many2one('hr.department',string="Department", readonly=True , compute= '_get_info' ,store=True)




    # employee_id = fields.Many2one('hr.employee', 'Employee', index=True, **_REQUIRED,track_visibility='onchange')
    # branch_id = fields.Many2one('res.branch', related='employee_id.branch_id', string="Branch", readonly=True,store=True ,track_visibility='always')
    # department_id = fields.Many2one('hr.department', related='employee_id.department_id', string="Department", readonly=True,store=True ,track_visibility='always')


    
    name = fields.Char('Number', copy=False, default=lambda x: _('New'), index=True, readonly=True)
    number = fields.Char(string = 'Number',readonly=True, copy=False,index=True)
    date = fields.Date('Doc Date', copy=False, index=True, default=fields.Date.context_today, **_REQUIRED)
    description = fields.Char('Description', copy=False, **_OPTIONAL)

    partner_id = fields.Many2one("res.partner",string="Partner",index=True)
    notes = fields.Text(string='Notes', **_OPTIONAL)
    # for multi-company company = self.env.company
    # company_id = fields.Many2one('res.company', 'Company', index=True ,default=lambda self: self.env.user.company_id, **_REQUIRED)
    company_id = fields.Many2one('res.company', 'Company', index=True ,default=lambda self: self.env.company, **_REQUIRED)
    advance_id = fields.Many2one('account.advance', 'Advance', index=True, domain=[('state', '=','confirmed')] , **_REQUIRED)
    advance_move_id = fields.Many2one(
        related="advance_id.move_id",string="Advance Entry" ,readonly=True, store=True,
    )


    # journal_id = fields.Many2one('account.journal', 'Journal',index=True,related='company_id.advance_journal_id', **_REQUIRED)
    account_id = fields.Many2one('account.account', 'Advance Account',index=True,related='company_id.advance_account_id',domain=[('deprecated', '=', False)],**_OPTIONAL)

    journal_id = fields.Many2one('account.journal', 'Journal',index=True,related=False,default= _default_journal, **_REQUIRED)

    currency_id = fields.Many2one('res.currency', string='Currency',index=True,
        required=True, readonly=True, states={'draft': [('readonly', False)]},
        default=_default_currency, track_visibility='always')
    company_currency_id = fields.Many2one('res.currency', related='company_id.currency_id', string="Company Currency", readonly=True,index=True)
    currency_rate = fields.Float("Exchange Rate", readonly=True, states={'draft': [('readonly', False)]}, digits=(12, 6))
    currency_rate_date = fields.Date("Exchange Rate Date", readonly=True, states={'draft': [('readonly', False)]})
    amount_untaxed_signed = fields.Monetary(string='Untaxed Amount in Company Currency', currency_field='company_currency_id',
        store=True, readonly=True, compute='_compute_amount_tax')
    amount_total_signed = fields.Monetary(string='Total in Currency', currency_field='currency_id',
        store=True, readonly=True, compute='_compute_amount_tax',
        help="Total amount in the currency of the invoice.")
    amount_total_company_signed = fields.Monetary(string='Total in Company Currency', currency_field='company_currency_id',
        store=True, readonly=True, compute='_compute_amount_tax',
        help="Total amount in the currency of the company.")
    move_id = fields.Many2one('account.move', 'Journal Entry', readonly=True,index=True)
    state = fields.Selection(STATES, string='State',
        copy=False, default='draft', track_visibility='onchange', index=True)

    lines = fields.One2many('account.advance.clear.line', 'advance_clear_id', string='Lines', readonly=True, states={'draft': [('readonly', False)]})


    amount_advance = fields.Monetary(string='Advance Total', store=True, readonly=True,compute='_compute_amount_tax')
    amount_diff = fields.Monetary(string='Remaining/Missing', store=True, readonly=True ,compute='_compute_amount_tax')
    amount_untaxed = fields.Monetary(string='Expense' ,store=True, readonly=True,compute='_compute_amount_tax')
    amount_tax = fields.Float(string='VAT', store=True, readonly=True, compute='_compute_amount_tax')
    amount_wht = fields.Float(string='WHT', store=True, readonly=True, compute='_compute_amount_tax')
    amount_total = fields.Monetary(string='Expense Total', store=True, readonly=True, compute='_compute_amount_tax')
    amount_balance = fields.Float(string='Balance')
    amount_word = fields.Char(compute='_get_amount_word',string="Amount Word")

    cash_moves = fields.One2many('account.cash.move', 'advance_clear_id', string='Cash',)
    cheques = fields.One2many('account.cheque', 'advance_clear_id', string='Cheques',)
    bank_moves = fields.One2many('account.bank.move', 'advance_clear_id', string='Transfer',)
    # # credit_cards = fields.One2many('account.credit.card', 'advance_clear_id', string='Credit Cards',)

    paid_cash = fields.Float(string='Paid Cash', store=True, readonly=True, compute='_paid_amount', track_visibility='onchange')
    paid_cheque = fields.Float(string='Paid Cheque', store=True, readonly=True, compute='_paid_amount', track_visibility='onchange')
    paid_transfer = fields.Float(string='Paid Transfer', store=True, readonly=True, compute='_paid_amount', track_visibility='onchange')
    paid_credit_card = fields.Float(string='Paid Credit Card', store=True, readonly=True, compute='_paid_amount', track_visibility='onchange')
    paid_diff = fields.Float(string='Paid Difference', store=True, readonly=True, compute='_paid_amount', track_visibility='onchange')
    paid_total = fields.Float(string='Paid Total', store=True, readonly=True, compute='_paid_amount', track_visibility='onchange')

    fee_amount= fields.Float(compute='_paid_amount',string="Fee Amount",store=True)
    recv_cheque= fields.Float(compute='_recv_amount',string="Received Cheque",store=True)
    recv_transfer = fields.Float(compute='_recv_amount',string="Received Transfer",store=True)
    recv_cash = fields.Float(compute='_recv_amount',string="Received Cash",store=True)
    recv_credit_card = fields.Float(compute='_recv_amount',string="Received Credit Card",store=True)
    recv_diff = fields.Float(compute='_recv_amount',string="Received Difference",store=True)
    recv_total = fields.Float(compute='_recv_amount',string="Received Total",store=True)

    vat_lines = fields.One2many('account.tax.line', 'advance_clear_id', string='VAT Lines', domain=['|',('tax_id.tax_group_id.tax_type','=','vat'),("tax_group",'=','vat')], readonly=True, states={'draft': [('readonly', False)]}, copy=True)
    wht_lines = fields.One2many('account.tax.line', 'advance_clear_id', string='WHT Lines', domain=[('tax_id.tax_group_id.tax_type','!=','vat')], readonly=True, states={'draft': [('readonly', False)]}, copy=True)
    manual_wht = fields.Boolean("Manual WHT :",**_REQUIRED)
    manual_vat = fields.Boolean("Manual VAT :",**_REQUIRED)
    type =fields.Selection([
        ('in', 'in'),
        ('out','out')],
        copy=False, default='in', index=True )
    assembly_type_40_1 = fields.Char("40_1", compute="_assembly_type_other", readonly=True)
    assembly_type_40_2 = fields.Char("40_2", compute="_assembly_type_other", readonly=True)
    assembly_type_40_3 = fields.Char("40_3", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4a = fields.Char("40_4a", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_1_1 = fields.Char("40_4b_1_1", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_1_2 = fields.Char("40_4b_1_2", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_1_3 = fields.Char("40_4b_1_3", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_1_4 = fields.Char("40_4b_1_4", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_1 = fields.Char("40_4b_2_1", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_2 = fields.Char("40_4b_2_2", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_3 = fields.Char("40_4b_2_3", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_4 = fields.Char("40_4b_2_4", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_5 = fields.Char("40_4b_2_5", compute="_assembly_type_other", readonly=True)
    assembly_type_section_3 = fields.Char("40_4b_section_3", compute="_assembly_type_other", readonly=True)
    assembly_type_other = fields.Char("40_4b_other", compute="_assembly_type_other", readonly=True)
    amount_base_wht = fields.Monetary(string='WHT Base', readonly=True, compute='_amount_base_wht')
    amount_word_wht =  fields.Char(string="Amount Word Wht", readonly=True , compute= '_get_amount_word_wht')
    partner_wht_id = fields.Many2one("res.partner", "Partner" , compute="_assembly_type_other", readonly=True)

    payment_difference = fields.Monetary(compute='_compute_payment_difference', readonly=True,)
    payment_difference_handling = fields.Selection([('open', 'Keep open'), ('reconcile', 'Mark invoice as fully paid')], default='open', string
="Payment Difference", copy=False)
    writeoff_account_id = fields.Many2one('account.account', string="Difference Account", domain=[('deprecated', '=', False)], copy=False,index=True)
    writeoff_label = fields.Char(
        string='Journal Item Label',
        help='Change label of the counterpart that will hold the payment difference',
        default='Write-Off')

    @api.onchange('advance_id')
    def onchange_advance_id(self):
        self.currency_id = self.advance_id.currency_id.id
        self.currency_rate = self.advance_id.currency_rate
        self.currency_rate_date = self.advance_id.currency_rate_date

    @api.onchange('currency_id','date')
    def onchange_currency_id(self):
        currency_id = self.currency_id.id
        currency = self.env["res.currency"].browse(currency_id).with_context(date=self.date)
        for line in self.lines:
            line.currency_id = self.currency_id.id
        if currency:
            self.currency_rate = currency.rate
            self.currency_rate_date = currency.date

    
    def action_draft(self):
        self.state = 'draft'
        return True


    
    def action_confirmed(self):
        self.state = 'confirmed'
        return True


    def _prepare_tax_line_vals(self, line, tax):
        """ Prepare values to create an account.invoice.tax line
        The line parameter is an account.invoice.line, and the
        tax parameter is the output of account.tax.compute_all().
        """
        vals = {
            'advance_clear_id': self.id,
            'name': tax['name'],
            'tax_id': tax['id'],
            'amount': tax['amount'],
            'base': tax['base'],
            'manual': False,
            'sequence': tax['sequence'],
            # 'account_analytic_id': tax['analytic'] and line.account_analytic_id.id or False,
            'account_id': (tax['account_id'] or line.account_id.id),
            # 'branch_id': line.branch_id and line.branch_id.id or False,
            'branch_id': line.branch_id and line.branch_id.id or self.branch_id.id,
            'department_id': line.department_id and line.department_id.id or self.department_id.id,
            'date':self.date
        }

        return vals

    
    def get_taxes_values(self):
        tax_grouped = {}
        amount =0.0
        taxs = 0.0
        for line in self.lines:
            for t in line.taxes:
                if t.price_include==True:
                    taxs = line.tax_amount
            taxes = line.taxes.compute_all(line.amount - taxs)['taxes']
            amount = line.amount # round(sum(line.amount for line in self.lines),2)
            for tax in taxes:
                val = self._prepare_tax_line_vals(line, tax)
                key = self.env['account.tax'].browse(tax['id']).get_grouping_key(val)
                tax_id = self.env['account.tax'].search([('id', '=', val['tax_id'])])
                for include in tax_id:
                    if include.price_include==True:
                        val['amount'] = amount - (line.amount - taxs) #self.amount_untaxed
                if key not in tax_grouped:
                    tax_grouped[key] = val
                else:
                    tax_grouped[key]['amount'] += val['amount']
                    tax_grouped[key]['base'] += val['base']
        return tax_grouped

    
    def button_compute_tax(self):
        """Function used in other module to compute the taxes on a fresh invoice created (onchanges did not applied)"""
        account_tax = self.env['account.tax.line']
        for obj in self:
            if obj.manual_vat:
                return
            # Delete non-manual tax lines
            if obj.manual_wht:
                return
            self._cr.execute("DELETE FROM account_tax_line WHERE advance_clear_id=%s ", (obj.id,))
            self.invalidate_cache()
            
           # Generate one tax line per tax, however many invoice lines it's applied to
            # tax_grouped = obj.get_taxes_values()
            # for tax in tax_grouped.values():
            #     account_tax.create(tax)
            # self._compute_amount_tax()
            # self.amount_partial()

        #############################ถ้าจะ group VAT  ให้ uncomment บน #########################################################
        ############################# NO GROUP   ADD LINE BY LINE ############################################################
        amount =0.0
        taxs = 0.0
        for line in self.lines:
            for t in line.taxes:
                if t.price_include==True:
                    taxs = line.tax_amount
            taxes = line.taxes.compute_all(line.amount - taxs)['taxes']
            amount = line.amount # round(sum(line.amount for line in self.lines),2)
            for tax in taxes:
                val = self._prepare_tax_line_vals(line, tax)

                tax_id = self.env['account.tax'].search([('id', '=', val['tax_id'])])
                for include in tax_id:
                    if include.price_include==True:
                        val['amount'] = amount - (line.amount - taxs) #self.amount_untaxed
                account_tax.create(val)


            self._compute_amount_tax()
            self.amount_partial()




    # kitcle 2566
    def update_compute_tax(self):
        """Function used in other module to compute the taxes on a fresh invoice created (onchanges did not applied)"""
        account_tax = self.env['account.tax.line']
        for obj in self:
           # Generate one tax line per tax, however many invoice lines it's applied to
            tax_grouped = obj.get_taxes_values()
            account_tax.search([('advance_clear_id', '=', obj.id)])
            for tax in tax_grouped.values():
                account_tax.write(tax)

            obj.with_context(advance_manual =True)
            self._paid_amount()
            self._recv_amount()
            self._compute_amount_tax()

            if obj.state == 'posted' :
                self._compute_amount_clear()



    
    def get_advance_clear_move_lines_vat(self):
        advance_clear = self.env["account.advance.clear"].browse(self.id)
        lines = []
        # vat entries
        for vat in advance_clear.vat_lines:
            vals={
                "account_id": vat.account_id.id,
                "debit": vat.amount,
                "credit": 0.0,
                "name": advance_clear.employee_id and _("Advance Clear for ")+advance_clear.employee_id.name or advance_clear.name,
                'ref': advance_clear.name,
                "date": vat.date,

                "branch_id": vat.branch_id and vat.branch_id.id or False,
                "department_id": vat.department_id and vat.department_id.id or False,
            }
            lines.append(vals)
        return lines

    
    def _check_func(self, fund_id,amount,_type):
        amt=0.0
        fund_move = self.env["account.cash.move"].search([('fund_id','=',fund_id.id)])
        if fund_id.initial > 0:
            amt += fund_id.initial
            
        for move in fund_move:
            if move.state!="posted":
                continue
            if move.type=='in':
                amt += self.currency_id.compute(move.amount, self.company_id.currency_id) #move.amount
            elif move.type=='out':
                amt -= self.currency_id.compute(move.amount, self.company_id.currency_id) #move.amount
        if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
            #currency_rate = self.currency_rate
            if _type == 'in':
                amt += self.currency_id.compute(amount, self.company_id.currency_id) #* currency_rate
            elif _type=='out':
                amt -= self.currency_id.compute(amount, self.company_id.currency_id) # * currency_rate
        else:
            if _type == 'in':
                amt += self.currency_id.compute(amount, self.company_id.currency_id)
            elif _type=='out':
                amt -= self.currency_id.compute(amount, self.company_id.currency_id)

        return amt

    
    def amount_partial(self):
        amount = 0.0
        for line in self.lines:
            if line.partial_type == True:
                amount += line.amount
                for include in line.taxes:
                    if include.price_include==True:
                        amount_untax = round(amount * (100 /107),2)
                        amount_vat = amount - amount_untax
                        amount = amount_untax + amount_vat
                    else:
                        amount +=  line.tax_amount
                amount = amount - line.wht_amount

        if self.amount_advance < amount:
            #amount_b = amount - self.amount_advance
            raise UserError(_('amount Advance less than the amount Advance Clearing'))

    
    def _convert_amount(self, amount):
        '''
        This function convert the amount given in company currency. It takes either the rate in the voucher (if the
        payment_rate_currency_id is relevant) either the rate encoded in the system.
        :param amount: float. The amount to convert
        :param voucher: id of the voucher on which we want the conversion
        :param context: to context to use for the conversion. It may contain the key 'date' set to the voucher date
            field in order to select the good rate to use.
        :return: the amount in the currency of the voucher's company
        :rtype: float
        '''
        for advance in self:
            currency_id = advance.currency_id.with_context(date=advance.date,type= 'purchase',rate = advance.currency_rate)
            return currency_id.compute(amount, advance.company_id.currency_id)

    

    def button_posted(self):
        account_name =''
        if not self:
           return
        if not account_name:
            seq = self.journal_id.sequence_id.code
            # seq = 'account.advance.clear'
            sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
            # sequence_id = self.env['ir.sequence'].search([('code','=','account.advance.clear'),('company_id','=',self.company_id.id)])
            sequence_id = sequence_id and sequence_id[0] or False
            if sequence_id:
                name = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
            else:
                raise UserError(_('Please set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
            account_name = name

        #currency_rate = 1.0
        #if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
             #currency_rate = self.currency_rate
        diff_currency = self.currency_id != self.company_id.currency_id

        self.button_compute_tax()
        self.amount_partial()

        #add fields Referent by model and id
        aref = 'account.advance.clear,%s'%(self.id)

        for obj in self:
            #company_id=obj.company_id.id

            #if obj.lines.partial_type == True:
                #obj.lines.update({"partial_type": True})
            for line in obj.lines:
                if line.partial_type == True:
                    line.update({"partial_type": True})
            vals={
                "name": account_name,
                "ref": obj.name,
                "origin": obj.name,
                "aref":aref,
                "journal_id": obj.journal_id.id,
                "date": obj.date,
                'currency_id': obj.currency_id.id,
                'company_id':obj.company_id.id,

                'branch_id':obj.branch_id and obj.branch_id.id or False,
                'department_id':obj.department_id and obj.department_id.id or False,
                
                # 'state':'posted',
                'line_ids': [],
            }

            #wht
            for wht in obj.wht_lines:
                amount = self._convert_amount(round(wht.amount,2))
                # line2[tmp]['debit'] = (amount > 0) and amount or 0.0
                # line2[tmp]['credit'] = (amount < 0) and -amount or 0.0
                lines_vals={
                    "account_id": wht.account_id.id,
                    "debit": 0.0,
                    "amount_currency": diff_currency and wht.amount,
                    "currency_id": self.currency_id.id,
                    "debit": (amount < 0) and -amount or 0.0,
                    "credit" : (amount > 0) and amount or 0.0,
                    #"credit":round(wht.amount * currency_rate,2),
                    "name": wht.name,
                    "partner_id": wht.partner_id.id,
                    "date": wht.date,
                    'branch_id':wht.branch_id and wht.branch_id.id or False,
                    'department_id':wht.department_id and wht.department_id.id or False,
                }
                vals['line_ids'].append((0, 0, lines_vals))


            
            # Make write-off entry
            if self.payment_difference and self.payment_difference_handling=='reconcile':
                wo_amt = round(self.payment_difference,2)
                debit = wo_amt>0 and abs(wo_amt) or 0.0
                credit = wo_amt<0 and abs(wo_amt) or 0.0
                amount_de = self._convert_amount(debit)
                amount_cre = self._convert_amount(credit)
                vals_difference ={
                    "account_id": self.writeoff_account_id.id,
                    "name": obj.employee_id and _("Advance clearing payment for ")+obj.employee_id.name or obj.name,
                    "date": obj.date,
                    "amount_currency": diff_currency and round(wo_amt,2),
                    "currency_id": self.currency_id.id,
                    "debit":  amount_de,
                    "credit": amount_cre,
                    #"debit":round(debit * currency_rate,2),
                    #"credit": round(credit * currency_rate,2),
                    'branch_id':obj.branch_id and obj.branch_id.id or False,
                    'department_id':obj.department_id and obj.department_id.id or False,
                }
                vals['line_ids'].append((0, 0, vals_difference))



            # # # for line in obj.lines:
            # # #     if line.partial_type == True:
            # # #         #credit partial
            # # #         amount = self._convert_amount(obj.amount_total)
            # # #         lines_vals={
            # # #             "account_id": obj.account_id.id,
            # # #             "debit": 0.0,
            # # #             "amount_currency": diff_currency and round(obj.amount_total,2) * -1,
            # # #             "currency_id": obj.currency_id.id,
            # # #             "credit": amount,
            # # #             #"credit": round(obj.amount_total * currency_rate,2),
            # # #             "name": obj.employee_id and _("Advance clearing payment for ")+obj.employee_id.name or obj.name,
            # # #             #"partner_id": self.employee_id.id,
            # # #             "date": obj.date,
            # # #             'branch_id':obj.branch_id and obj.branch_id.id or False,
            # # #             'department_id':obj.department_id and obj.department_id.id or False,
            # # #         }
            # # #         vals['line_ids'].append((0, 0, lines_vals))
            # # #     else:
            # # #         #credit
            # # #         amount = self._convert_amount(obj.amount_advance)
            # # #         lines_vals={
            # # #             "account_id": obj.account_id.id,
            # # #             "debit": 0.0,
            # # #             "amount_currency": diff_currency and round(obj.amount_advance,2) * -1,
            # # #             "currency_id": self.currency_id.id,
            # # #             "credit": amount,
            # # #             #"credit": round(obj.amount_advance * currency_rate,2),
            # # #             "name": obj.employee_id and _("Advance clearing payment for ")+obj.employee_id.name or obj.name,
            # # #             "date": obj.date,
            # # #             'branch_id':obj.branch_id and obj.branch_id.id or False,
            # # #             'department_id':obj.department_id and obj.department_id.id or False,
            # # #         }
            # # #         vals['line_ids'].append((0, 0, lines_vals))
                    
            # # #     # Make write-off entry
            # # #     if self.payment_difference and self.payment_difference_handling=='reconcile':
            # # #         wo_amt = round(self.payment_difference,2)
            # # #         debit = wo_amt>0 and abs(wo_amt) or 0.0
            # # #         credit = wo_amt<0 and abs(wo_amt) or 0.0
            # # #         amount_de = self._convert_amount(debit)
            # # #         amount_cre = self._convert_amount(credit)
            # # #         vals_difference ={
            # # #             "account_id": self.writeoff_account_id.id,
            # # #             "name": obj.employee_id and _("Advance clearing payment for ")+obj.employee_id.name or obj.name,
            # # #             "date": obj.date,
            # # #             "amount_currency": diff_currency and round(wo_amt,2),
            # # #             "currency_id": self.currency_id.id,
            # # #             "debit":  amount_de,
            # # #             "credit": amount_cre,
            # # #             #"debit":round(debit * currency_rate,2),
            # # #             #"credit": round(credit * currency_rate,2),
            # # #             'branch_id':obj.branch_id and obj.branch_id.id or False,
            # # #             'department_id':obj.department_id and obj.department_id.id or False,
            # # #         }
            # # #         vals['line_ids'].append((0, 0, vals_difference))
            


            if self.type == 'in':
                # cash payments
                for cash in obj.cash_moves:
                    if cash.fund_id:
                        max_amount = self.env['account.petty.fund'].search([('id','=',cash.fund_id.id)])
                        amt= self._check_func(cash.fund_id,cash.amount,cash.type)
                        if amt < 0:
                            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                        if max_amount.max_amount < amt:
                            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                    amount = self._convert_amount(cash.amount)
                    lines_vals={
                        "account_id": cash.account_id.id,
                        "amount_currency": diff_currency and cash.amount,
                        "currency_id": self.currency_id.id,
                        #"debit": round(cash.amount * currency_rate,2),
                        "debit":  amount,
                        "credit": 0.0,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        "date": obj.date,

                        'branch_id':obj.branch_id and obj.branch_id.id or False,
                        'department_id':obj.department_id and obj.department_id.id or False,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
                    #if cash.fund_id:
                    cash.update({"state":"posted"})
                # credit card


                # bank transfers
                for trans in obj.bank_moves:
                    amount = self._convert_amount(trans.amount+trans.fee_amount)
                    lines_vals={
                        "account_id": trans.account_id.id,
                        "amount_currency": diff_currency and trans.amount+(trans.fee_amount or 0.0),
                        "currency_id": self.currency_id.id,
                        #"debit": round((trans.amount+(trans.fee_amount or 0.0)) * currency_rate,2),
                        "debit":  amount,
                        "credit": 0.0,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,
                        "advance_clear_id": obj.id,

                        'branch_id':obj.branch_id and obj.branch_id.id or False,
                        'department_id':obj.department_id and obj.department_id.id or False,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
                # cheque payments
                for cq in obj.cheques:
                    amount = self._convert_amount(cq.amount)
                    lines_vals={
                        "account_id": cq.account_id.id,
                        "amount_currency": diff_currency and cq.amount,
                        "currency_id": self.currency_id.id,
                        #"debit": round(cq.amount * currency_rate,2),
                        "debit":  amount,
                        "credit": 0.0,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,

                        'branch_id':obj.branch_id and obj.branch_id.id or False,
                        'department_id':obj.department_id and obj.department_id.id or False,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
                    cq.update({'name': obj.name})
            else:
                # cash payments
                for cash in obj.cash_moves:
                    if cash.fund_id:
                        max_amount = self.env['account.petty.fund'].search([('id','=',cash.fund_id.id)])
                        amt= self._check_func(cash.fund_id,cash.amount,cash.type)
                        if amt < 0:
                            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                        if max_amount.max_amount < amt:
                            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                    amount = self._convert_amount(cash.amount)
                    lines_vals={
                        "account_id": cash.account_id.id,
                        "amount_currency": diff_currency and cash.amount * - 1,
                        "currency_id": self.currency_id.id,
                        "debit": 0.0,
                        #"credit":  round(cash.amount * currency_rate,2),
                        "credit": amount,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,

                        'branch_id':obj.branch_id and obj.branch_id.id or False,
                        'department_id':obj.department_id and obj.department_id.id or False,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
                    cash.update({"state":"posted"})
 

                # bank transfers
                for trans in obj.bank_moves:
                    amount = self._convert_amount(trans.amount+trans.fee_amount)
                    lines_vals={
                        "account_id": trans.account_id.id,
                        "amount_currency":  diff_currency and trans.amount * - 1,
                        "currency_id": self.currency_id.id,
                        "debit": 0.0,
                        "credit": amount,
                        #"credit": round((trans.amount+(trans.fee_amount or 0.0)) * currency_rate,2),
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,
                        "advance_clear_id": obj.id,

                        'branch_id':obj.branch_id and obj.branch_id.id or False,
                        'department_id':obj.department_id and obj.department_id.id or False,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
                # cheque payments
                for cq in obj.cheques:
                    amount = self._convert_amount(cq.amount)
                    lines_vals={
                        "account_id": cq.account_id.id,
                        "amount_currency": diff_currency and cq.amount * - 1,
                        "currency_id": self.currency_id.id,
                        "debit": 0.0,
                        "credit": amount,
                        #"credit":round(cq.amount * currency_rate,2),
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,

                        'branch_id':obj.branch_id and obj.branch_id.id or False,
                        'department_id':obj.department_id and obj.department_id.id or False,

                    }
                    vals['line_ids'].append((0, 0, lines_vals))
                    cq.update({'name': obj.name})

           #vat
            for vat in obj.vat_lines:
                amount = self._convert_amount(vat.amount)
                lines_vals={
                    "account_id": vat.account_id.id,
                    "amount_currency": diff_currency and vat.amount,
                    "currency_id": self.currency_id.id,
                    "debit": amount,
                    "credit": 0.0,
                    "name": vat.name,
                    "ref": vat.ref,
                    "partner_id": vat.partner_id.id,
                    "date": vat.date,

                    'branch_id':vat.branch_id and vat.branch_id.id or False,
                    'department_id':vat.department_id and vat.department_id.id or False,
                }
                vals['line_ids'].append((0, 0, lines_vals))
                if vat.tax_total and vat.tax_total != 0.0:
                    lines_vals= obj.get_advance_clear_move_lines_vat(obj.id)
                    vals['line_ids'].append((0, 0, lines_vals))

        # # # # # # # # # # # # # # # # # # # #    #debit
        # # # # # # # # # # # # # # # # # # # #     for line in obj.lines:
        # # # # # # # # # # # # # # # # # # # #         amount = self._convert_amount(line.amount_untaxed)
        # # # # # # # # # # # # # # # # # # # #         lines_vals={
        # # # # # # # # # # # # # # # # # # # #             "account_id": line.account_id.id,
        # # # # # # # # # # # # # # # # # # # #             "amount_currency":  diff_currency and round(line.amount_untaxed,2),
        # # # # # # # # # # # # # # # # # # # #             "currency_id": self.currency_id.id,
        # # # # # # # # # # # # # # # # # # # #             #"debit": round(line.amount_untaxed * currency_rate,2),
        # # # # # # # # # # # # # # # # # # # #             "debit": amount,
        # # # # # # # # # # # # # # # # # # # #             "credit": 0.0,
        # # # # # # # # # # # # # # # # # # # #             "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
        # # # # # # # # # # # # # # # # # # # #             "analytic_account_id": line.analytic_account_id.id,
        # # # # # # # # # # # # # # # # # # # #             #"partner_id": self.employee_id.id,
        # # # # # # # # # # # # # # # # # # # #             "date": obj.date,

        # # # # # # # # # # # # # # # # # # # #             'branch_id':line.branch_id and line.branch_id.id or False,
        # # # # # # # # # # # # # # # # # # # #             'department_id':line.department_id and line.department_id.id or False,
        # # # # # # # # # # # # # # # # # # # #         }
        # # # # # # # # # # # # # # # # # # # #         vals['line_ids'].append((0, 0, lines_vals))

           #debit
            if obj.lines :

                # credit kitcle 2566
                amount = self._convert_amount(obj.amount_advance)
                lines_vals={
                    "account_id": obj.account_id.id,
                    "debit": 0.0,
                    "amount_currency": diff_currency and round(obj.amount_advance,2) * -1,
                    "currency_id": self.currency_id.id,
                    "credit": amount,
                    #"credit": round(obj.amount_advance * currency_rate,2),
                    "name": obj.employee_id and _("Advance clearing payment for ")+obj.employee_id.name or obj.name,
                    "date": obj.date,
                    'branch_id':obj.branch_id and obj.branch_id.id or False,
                    'department_id':obj.department_id and obj.department_id.id or False,
                }
                vals['line_ids'].append((0, 0, lines_vals))


                # if obj.amount_diff != 0:

                #     amount = self._convert_amount(obj.amount_diff)
                #     lines_vals={
                #         "account_id": obj.account_id.id,
                #         "debit": 0.0,
                #         "amount_currency":0.0,
                #         "currency_id": self.currency_id.id,
                #         "credit": amount,
                #         #"credit": round(obj.amount_advance * currency_rate,2),
                #         "name": obj.employee_id and _("Advance clearing payment for ")+obj.employee_id.name or obj.name,
                #         "date": obj.date,
                #         'branch_id':obj.branch_id and obj.branch_id.id or False,
                #         'department_id':obj.department_id and obj.department_id.id or False,
                #     }
                #     vals['line_ids'].append((0, 0, lines_vals))







                for line in obj.lines:
                    amount = self._convert_amount(line.amount_untaxed)
                    lines_vals={
                        "account_id": line.account_id.id,
                        "amount_currency":  diff_currency and round(line.amount_untaxed,2),
                        "currency_id": self.currency_id.id,
                        #"debit": round(line.amount_untaxed * currency_rate,2),
                        "debit": amount,
                        "credit": 0.0,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        "analytic_account_id": line.analytic_account_id.id,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,

                        'branch_id':line.branch_id and line.branch_id.id or False,
                        'department_id':line.department_id and line.department_id.id or False,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))

            else:
                amount = self._convert_amount(obj.amount_advance)
                lines_vals={
                    "account_id": obj.account_id.id,
                    # "amount_currency":  diff_currency and round(line.amount_untaxed,2),
                    "currency_id": self.currency_id.id,
                    "advance_clear_id": obj.id,
                    #"debit": round(line.amount_untaxed * currency_rate,2),
                    "debit": 0.0,
                    "credit": amount,
                    "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                    # "analytic_account_id": line.analytic_account_id.id,
                    #"partner_id": self.employee_id.id,
                    "date": obj.date,
                    'branch_id':obj.branch_id and obj.branch_id.id or False,
                    'department_id':obj.department_id and obj.department_id.id or False,
                }
                vals['line_ids'].append((0, 0, lines_vals))







            move_id=self.env["account.move"].create(vals)


            if self.cash_moves:
                self.cash_moves.update({"state":"posted",'move_id':move_id.id})

            if self.bank_moves:
                self.bank_moves.update({'move_id':move_id.id})
            if self.cheques:
                self.cheques.update({'move_id':move_id.id})

            if obj.vat_lines:
                for vat in obj.vat_lines:
                    vat.update({"move_id": move_id.id,"type_tax_use":"purchase","state":"open"})
            if obj.wht_lines:
                ref_name = self._set_sequence_wht()
                for wht_line in obj.wht_lines:
                    wht_line.update({"move_id": move_id.id,"ref": ref_name,"type_tax_use":"purchase","state":"open"})

            obj._paid_amount()
            obj._recv_amount()
            obj.update({
                "paid_cheque": obj.paid_cheque,
                "paid_transfer": obj.paid_transfer,
                "paid_cash":obj.paid_cash,
                "paid_credit_card": obj.paid_credit_card,
                "paid_total": obj.paid_total,
                "fee_amount": obj.fee_amount,
                "recv_cheque": obj.recv_cheque,
                "recv_transfer": obj.recv_transfer,
                "recv_cash": obj.recv_cash,
                "recv_credit_card": obj.recv_credit_card,
                "recv_total": obj.recv_total,
                })

            self._compute_amount_clear()
            

            obj.write({"state":"posted",
                         "move_id": move_id.id,
            })
            move_id.action_post()
        return True

    
    def preview_button_posted(self):
        account_name =''
        if not self:
           return
        account_name = '/'

        #currency_rate = 1.0
        #if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
             #currency_rate = self.currency_rate
        diff_currency = self.currency_id != self.company_id.currency_id

        #if self.payment_difference != 0.0 and self.payment_difference_handling !='reconcile':


        self.button_compute_tax()
        self.amount_partial()

        for obj in self:
            #company_id=obj.company_id.id

            #if obj.lines.partial_type == True:
                #obj.lines.update({"partial_type": True})
            for line in obj.lines:
                if line.partial_type == True:
                    line.update({"partial_type": True})

            vals={
                "name": account_name,
                #"ref": obj.name,
                "origin": obj.name,
                "journal_id": obj.journal_id.id,
                "date": obj.date,
                'currency_id': obj.currency_id.id,
                'company_id':obj.company_id.id,
                'state':'posted',
                "advance_clear_id": obj.id,
                'line_ids': [],
            }
#----------------------------------------------------------
            #wht
            for wht in obj.wht_lines:
                amount = self._convert_amount(round(wht.amount,2))
                lines_vals={
                    "account_id": wht.account_id.id,
                    "debit": 0.0,
                    "amount_currency": diff_currency and wht.amount,
                    "currency_id": self.currency_id.id,
                    "credit":amount,
                    "name": wht.name,
                    "advance_clear_id": obj.id,
                    "partner_id": wht.partner_id.id,
                    "date": wht.date,
                }
                vals['line_ids'].append((0, 0, lines_vals))


            if self.payment_difference and self.payment_difference_handling=='reconcile':
                wo_amt = round(self.payment_difference,2)
                debit = wo_amt>0 and abs(wo_amt) or 0.0
                credit = wo_amt<0 and abs(wo_amt) or 0.0
                amount_de = self._convert_amount(debit)
                amount_cre = self._convert_amount(credit)
                vals_difference ={  
                    "account_id": self.writeoff_account_id.id,
                    "name": obj.employee_id and _("Advance clearing payment for ")+obj.employee_id.name or obj.name,
                    "date": obj.date,
                    "advance_clear_id": obj.id,
                    "amount_currency": diff_currency and round(wo_amt,2),
                    "currency_id": self.currency_id.id,
                    #"debit":round(debit * currency_rate,2),
                    #"credit": round(credit * currency_rate,2),
                    "debit": amount_de,
                    "credit": amount_cre,
                }
                vals['line_ids'].append((0, 0, vals_difference))



            if self.type == 'in':
                # cash payments
                for cash in obj.cash_moves:
                    if cash.fund_id:
                        max_amount = self.env['account.petty.fund'].search([('id','=',cash.fund_id.id)])
                        amt= self._check_func(cash.fund_id,cash.amount,cash.type)
                        if amt < 0:
                            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                        if max_amount.max_amount < amt:
                            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                    amount = self._convert_amount(cash.amount)
                    lines_vals={
                        "account_id": cash.account_id.id,
                        "amount_currency": diff_currency and cash.amount,
                        "currency_id": self.currency_id.id,
                        "advance_clear_id": obj.id,
                        #"debit": round(cash.amount * currency_rate,2),
                        "debit":amount,
                        "credit": 0.0,
                        "name": obj.employee_id and _("Advance Clearing payment for ") + obj.employee_id.name or obj.name,
                        "date": obj.date,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
                    if cash.fund_id:
                        self.cash_moves.update({"state":"posted"})
                # credit card

                # bank transfers
                for trans in obj.bank_moves:
                    amount = self._convert_amount(trans.amount+trans.fee_amount)
                    lines_vals={
                        "account_id": trans.account_id.id,
                        "amount_currency": diff_currency and trans.amount+(trans.fee_amount or 0.0),
                        "currency_id": self.currency_id.id,
                        "advance_clear_id": obj.id,
                        #"debit": round((trans.amount+(trans.fee_amount or 0.0)) * currency_rate,2),
                        "debit": amount,
                        "credit": 0.0,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
                # cheque payments
                for cq in obj.cheques:
                    amount = self._convert_amount(cq.amount)
                    lines_vals={
                        "account_id": cq.account_id.id,
                        "amount_currency": diff_currency and cq.amount,
                        "currency_id": self.currency_id.id,
                        "advance_clear_id": obj.id,
                        #"debit": round(cq.amount * currency_rate,2),
                        "debit": amount,
                        "credit": 0.0,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
            else:
         # cash payments
                for cash in obj.cash_moves:
                    if cash.fund_id:
                        max_amount = self.env['account.petty.fund'].search([('id','=',cash.fund_id.id)])
                        amt= self._check_func(cash.fund_id,cash.amount,cash.type)
                        if amt < 0:
                            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                        if max_amount.max_amount < amt:
                            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                    amount = self._convert_amount(cash.amount)
                    lines_vals={
                        "account_id": cash.account_id.id,
                        "amount_currency": diff_currency and cash.amount * - 1,
                        "currency_id": self.currency_id.id,
                        "advance_clear_id": obj.id,
                        "debit": 0.0,
                        "credit": amount,
                        #"credit":  round(cash.amount * currency_rate,2),
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,
                    }  
                    vals['line_ids'].append((0, 0, lines_vals))
                # credit card

                # bank transfers
                for trans in obj.bank_moves:
                    amount = self._convert_amount(trans.amount+trans.fee_amount)
                    lines_vals={
                        "account_id": trans.account_id.id,
                        "amount_currency":  diff_currency and trans.amount * - 1,
                        "currency_id": self.currency_id.id,
                        "advance_clear_id": obj.id,
                        "debit": 0.0,
                        "credit": amount,
                        #"credit": round((trans.amount+(trans.fee_amount or 0.0)) * currency_rate,2),
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,
                    }  
                    vals['line_ids'].append((0, 0, lines_vals))
                # cheque payments
                for cq in obj.cheques:
                    amount = self._convert_amount(cq.amount)
                    lines_vals={
                        "account_id": cq.account_id.id,
                        "amount_currency": diff_currency and cq.amount * - 1,
                        "currency_id": self.currency_id.id,
                        "advance_clear_id": obj.id,
                        "debit": 0.0,
                        #"credit":round(cq.amount * currency_rate,2),
                        "credit": amount,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
#----------------------------------------------------------
           #vat
            #for vat in obj.vat_lines:
                #lines_vals={
                    #"account_id": vat.account_id.id,
                    #"amount_currency": diff_currency and vat.amount,
                    #"currency_id": self.currency_id.id,
                    #"advance_clear_id": obj.id,
                    #"debit": round(vat.amount * currency_rate,2),
                    #"credit": 0.0,
                    #"name": vat.name,
                    #"ref": vat.ref,
                    #"partner_id": vat.partner_id.id,
                    #"date": vat.date,
                #}  
                #vals['line_ids'].append((0, 0, lines_vals))
            for vat in obj.vat_lines:
                amount = self._convert_amount(vat.amount)
                lines_vals={
                    "account_id": vat.account_id.id,
                    "amount_currency": diff_currency and vat.amount,
                    "currency_id": self.currency_id.id,
                    "advance_clear_id": obj.id,
                    "debit": amount,
                    "credit": 0.0,
                    "name": vat.name,
                    "ref": vat.ref,
                    "partner_id": vat.partner_id.id,
                    "date": vat.date,
                }
                vals['line_ids'].append((0, 0, lines_vals))
                if vat.tax_total and vat.tax_total != 0.0:
                    lines_vals= obj.get_advance_clear_move_lines_vat_pre(obj.id)
                    vals['line_ids'].append((0, 0, lines_vals))


           #debit
            if obj.lines :

                #credit
                amount = self._convert_amount(obj.amount_advance)
                lines_vals={
                    "account_id": obj.account_id.id,
                    "debit": 0.0,
                    "amount_currency": diff_currency and round(obj.amount_advance,2) * -1,
                    "currency_id": self.currency_id.id,
                    "advance_clear_id": obj.id,
                    "credit": amount,
                    #"credit": round(obj.amount_advance * currency_rate,2),
                    "name": obj.employee_id and _("Advance clearing payment for ")+obj.employee_id.name or obj.name,
                    "date": obj.date,
                }
                vals['line_ids'].append((0, 0, lines_vals))




                for line in obj.lines:
                    amount = self._convert_amount(line.amount_untaxed)
                    lines_vals={
                        "account_id": line.account_id.id,
                        "amount_currency":  diff_currency and round(line.amount_untaxed,2),
                        "currency_id": self.currency_id.id,
                        "advance_clear_id": obj.id,
                        #"debit": round(line.amount_untaxed * currency_rate,2),
                        "debit": amount,
                        "credit": 0.0,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        "analytic_account_id": line.analytic_account_id.id,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))

          

            else:
                amount = self._convert_amount(obj.amount_advance)
                lines_vals={
                    "account_id": obj.account_id.id,
                    # "amount_currency":  diff_currency and round(line.amount_untaxed,2),
                    "currency_id": self.currency_id.id,
                    "advance_clear_id": obj.id,
                    #"debit": round(line.amount_untaxed * currency_rate,2),
                    "debit": 0.0,
                    "credit": amount,
                    "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                    # "analytic_account_id": line.analytic_account_id.id,
                    #"partner_id": self.employee_id.id,
                    "date": obj.date,
                }
                vals['line_ids'].append((0, 0, lines_vals))


            self.env["account.move.preview"].create(vals)
        return True













    def button_postedXXXXX(self):
        account_name =''
        if not self:
           return
        if not account_name:
            seq = self.journal_id.sequence_id.code
            sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
            sequence_id = sequence_id and sequence_id[0] or False
            if sequence_id:
                name = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
            else:
                raise UserError(_('Please set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
            account_name = name

        #currency_rate = 1.0
        #if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
             #currency_rate = self.currency_rate
        diff_currency = self.currency_id != self.company_id.currency_id

        self.button_compute_tax()
        self.amount_partial()

        #add fields Referent by model and id
        aref = 'account.advance.clear,%s'%(self.id)

        for obj in self:
            #company_id=obj.company_id.id

            #if obj.lines.partial_type == True:
                #obj.lines.update({"partial_type": True})
            for line in obj.lines:
                if line.partial_type == True:
                    line.update({"partial_type": True})
            vals={
                "name": account_name,
                "ref": obj.name,
                "origin": obj.name,
                "aref":aref,
                "journal_id": obj.journal_id.id,
                "date": obj.date,
                'currency_id': obj.currency_id.id,
                'company_id':obj.company_id.id,

                'branch_id':obj.branch_id and obj.branch_id.id or False,
                'department_id':obj.department_id and obj.department_id.id or False,
                
                # 'state':'posted',
                'line_ids': [],
            }

            #wht
            for wht in obj.wht_lines:
                amount = self._convert_amount(round(wht.amount,2))
                # line2[tmp]['debit'] = (amount > 0) and amount or 0.0
                # line2[tmp]['credit'] = (amount < 0) and -amount or 0.0
                lines_vals={
                    "account_id": wht.account_id.id,
                    "debit": 0.0,
                    "amount_currency": diff_currency and wht.amount,
                    "currency_id": self.currency_id.id,
                    "debit": (amount < 0) and -amount or 0.0,
                    "credit" : (amount > 0) and amount or 0.0,
                    #"credit":round(wht.amount * currency_rate,2),
                    "name": wht.name,
                    "partner_id": wht.partner_id.id,
                    "date": wht.date,
                    'branch_id':wht.branch_id and wht.branch_id.id or False,
                    'department_id':wht.department_id and wht.department_id.id or False,
                }
                vals['line_ids'].append((0, 0, lines_vals))


            
            # Make write-off entry
            if self.payment_difference and self.payment_difference_handling=='reconcile':
                wo_amt = round(self.payment_difference,2)
                debit = wo_amt>0 and abs(wo_amt) or 0.0
                credit = wo_amt<0 and abs(wo_amt) or 0.0
                amount_de = self._convert_amount(debit)
                amount_cre = self._convert_amount(credit)
                vals_difference ={
                    "account_id": self.writeoff_account_id.id,
                    "name": obj.employee_id and _("Advance clearing payment for ")+obj.employee_id.name or obj.name,
                    "date": obj.date,
                    "amount_currency": diff_currency and round(wo_amt,2),
                    "currency_id": self.currency_id.id,
                    "debit":  amount_de,
                    "credit": amount_cre,
                    #"debit":round(debit * currency_rate,2),
                    #"credit": round(credit * currency_rate,2),
                    'branch_id':obj.branch_id and obj.branch_id.id or False,
                    'department_id':obj.department_id and obj.department_id.id or False,
                }
                vals['line_ids'].append((0, 0, vals_difference))



            # # # for line in obj.lines:
            # # #     if line.partial_type == True:
            # # #         #credit partial
            # # #         amount = self._convert_amount(obj.amount_total)
            # # #         lines_vals={
            # # #             "account_id": obj.account_id.id,
            # # #             "debit": 0.0,
            # # #             "amount_currency": diff_currency and round(obj.amount_total,2) * -1,
            # # #             "currency_id": obj.currency_id.id,
            # # #             "credit": amount,
            # # #             #"credit": round(obj.amount_total * currency_rate,2),
            # # #             "name": obj.employee_id and _("Advance clearing payment for ")+obj.employee_id.name or obj.name,
            # # #             #"partner_id": self.employee_id.id,
            # # #             "date": obj.date,
            # # #             'branch_id':obj.branch_id and obj.branch_id.id or False,
            # # #             'department_id':obj.department_id and obj.department_id.id or False,
            # # #         }
            # # #         vals['line_ids'].append((0, 0, lines_vals))
            # # #     else:
            # # #         #credit
            # # #         amount = self._convert_amount(obj.amount_advance)
            # # #         lines_vals={
            # # #             "account_id": obj.account_id.id,
            # # #             "debit": 0.0,
            # # #             "amount_currency": diff_currency and round(obj.amount_advance,2) * -1,
            # # #             "currency_id": self.currency_id.id,
            # # #             "credit": amount,
            # # #             #"credit": round(obj.amount_advance * currency_rate,2),
            # # #             "name": obj.employee_id and _("Advance clearing payment for ")+obj.employee_id.name or obj.name,
            # # #             "date": obj.date,
            # # #             'branch_id':obj.branch_id and obj.branch_id.id or False,
            # # #             'department_id':obj.department_id and obj.department_id.id or False,
            # # #         }
            # # #         vals['line_ids'].append((0, 0, lines_vals))
                    
            # # #     # Make write-off entry
            # # #     if self.payment_difference and self.payment_difference_handling=='reconcile':
            # # #         wo_amt = round(self.payment_difference,2)
            # # #         debit = wo_amt>0 and abs(wo_amt) or 0.0
            # # #         credit = wo_amt<0 and abs(wo_amt) or 0.0
            # # #         amount_de = self._convert_amount(debit)
            # # #         amount_cre = self._convert_amount(credit)
            # # #         vals_difference ={
            # # #             "account_id": self.writeoff_account_id.id,
            # # #             "name": obj.employee_id and _("Advance clearing payment for ")+obj.employee_id.name or obj.name,
            # # #             "date": obj.date,
            # # #             "amount_currency": diff_currency and round(wo_amt,2),
            # # #             "currency_id": self.currency_id.id,
            # # #             "debit":  amount_de,
            # # #             "credit": amount_cre,
            # # #             #"debit":round(debit * currency_rate,2),
            # # #             #"credit": round(credit * currency_rate,2),
            # # #             'branch_id':obj.branch_id and obj.branch_id.id or False,
            # # #             'department_id':obj.department_id and obj.department_id.id or False,
            # # #         }
            # # #         vals['line_ids'].append((0, 0, vals_difference))
            


            if self.type == 'in':
                # cash payments
                for cash in obj.cash_moves:
                    if cash.fund_id:
                        max_amount = self.env['account.petty.fund'].search([('id','=',cash.fund_id.id)])
                        amt= self._check_func(cash.fund_id,cash.amount,cash.type)
                        if amt < 0:
                            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                        if max_amount.max_amount < amt:
                            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                    amount = self._convert_amount(cash.amount)
                    lines_vals={
                        "account_id": cash.account_id.id,
                        "amount_currency": diff_currency and cash.amount,
                        "currency_id": self.currency_id.id,
                        #"debit": round(cash.amount * currency_rate,2),
                        "debit":  amount,
                        "credit": 0.0,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        "date": obj.date,

                        'branch_id':obj.branch_id and obj.branch_id.id or False,
                        'department_id':obj.department_id and obj.department_id.id or False,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
                    #if cash.fund_id:
                    cash.update({"state":"posted"})

                # bank transfers
                for trans in obj.bank_moves:
                    amount = self._convert_amount(trans.amount+trans.fee_amount)
                    lines_vals={
                        "account_id": trans.account_id.id,
                        "amount_currency": diff_currency and trans.amount+(trans.fee_amount or 0.0),
                        "currency_id": self.currency_id.id,
                        #"debit": round((trans.amount+(trans.fee_amount or 0.0)) * currency_rate,2),
                        "debit":  amount,
                        "credit": 0.0,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,
                        "advance_clear_id": obj.id,

                        'branch_id':obj.branch_id and obj.branch_id.id or False,
                        'department_id':obj.department_id and obj.department_id.id or False,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
                # cheque payments
                for cq in obj.cheques:
                    amount = self._convert_amount(cq.amount)
                    lines_vals={
                        "account_id": cq.account_id.id,
                        "amount_currency": diff_currency and cq.amount,
                        "currency_id": self.currency_id.id,
                        #"debit": round(cq.amount * currency_rate,2),
                        "debit":  amount,
                        "credit": 0.0,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,

                        'branch_id':obj.branch_id and obj.branch_id.id or False,
                        'department_id':obj.department_id and obj.department_id.id or False,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
                    cq.update({'name': obj.name})
            else:
                # cash payments
                for cash in obj.cash_moves:
                    if cash.fund_id:
                        max_amount = self.env['account.petty.fund'].search([('id','=',cash.fund_id.id)])
                        amt= self._check_func(cash.fund_id,cash.amount,cash.type)
                        if amt < 0:
                            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                        if max_amount.max_amount < amt:
                            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                    amount = self._convert_amount(cash.amount)
                    lines_vals={
                        "account_id": cash.account_id.id,
                        "amount_currency": diff_currency and cash.amount * - 1,
                        "currency_id": self.currency_id.id,
                        "debit": 0.0,
                        #"credit":  round(cash.amount * currency_rate,2),
                        "credit": amount,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,

                        'branch_id':obj.branch_id and obj.branch_id.id or False,
                        'department_id':obj.department_id and obj.department_id.id or False,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
                    cash.update({"state":"posted"})

                # bank transfers
                for trans in obj.bank_moves:
                    amount = self._convert_amount(trans.amount+trans.fee_amount)
                    lines_vals={
                        "account_id": trans.account_id.id,
                        "amount_currency":  diff_currency and trans.amount * - 1,
                        "currency_id": self.currency_id.id,
                        "debit": 0.0,
                        "credit": amount,
                        #"credit": round((trans.amount+(trans.fee_amount or 0.0)) * currency_rate,2),
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,
                        "advance_clear_id": obj.id,

                        'branch_id':obj.branch_id and obj.branch_id.id or False,
                        'department_id':obj.department_id and obj.department_id.id or False,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
                # cheque payments
                for cq in obj.cheques:
                    amount = self._convert_amount(cq.amount)
                    lines_vals={
                        "account_id": cq.account_id.id,
                        "amount_currency": diff_currency and cq.amount * - 1,
                        "currency_id": self.currency_id.id,
                        "debit": 0.0,
                        "credit": amount,
                        #"credit":round(cq.amount * currency_rate,2),
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,

                        'branch_id':obj.branch_id and obj.branch_id.id or False,
                        'department_id':obj.department_id and obj.department_id.id or False,

                    }
                    vals['line_ids'].append((0, 0, lines_vals))
                    cq.update({'name': obj.name})

           #vat
            for vat in obj.vat_lines:
                amount = self._convert_amount(vat.amount)
                lines_vals={
                    "account_id": vat.account_id.id,
                    "amount_currency": diff_currency and vat.amount,
                    "currency_id": self.currency_id.id,
                    "debit": amount,
                    "credit": 0.0,
                    "name": vat.name,
                    "ref": vat.ref,
                    "partner_id": vat.partner_id.id,
                    "date": vat.date,

                    'branch_id':vat.branch_id and vat.branch_id.id or False,
                    'department_id':vat.department_id and vat.department_id.id or False,
                }
                vals['line_ids'].append((0, 0, lines_vals))
                if vat.tax_total and vat.tax_total != 0.0:
                    lines_vals= obj.get_advance_clear_move_lines_vat(obj.id)
                    vals['line_ids'].append((0, 0, lines_vals))

        # # # # # # # # # # # # # # # # # # # #    #debit
        # # # # # # # # # # # # # # # # # # # #     for line in obj.lines:
        # # # # # # # # # # # # # # # # # # # #         amount = self._convert_amount(line.amount_untaxed)
        # # # # # # # # # # # # # # # # # # # #         lines_vals={
        # # # # # # # # # # # # # # # # # # # #             "account_id": line.account_id.id,
        # # # # # # # # # # # # # # # # # # # #             "amount_currency":  diff_currency and round(line.amount_untaxed,2),
        # # # # # # # # # # # # # # # # # # # #             "currency_id": self.currency_id.id,
        # # # # # # # # # # # # # # # # # # # #             #"debit": round(line.amount_untaxed * currency_rate,2),
        # # # # # # # # # # # # # # # # # # # #             "debit": amount,
        # # # # # # # # # # # # # # # # # # # #             "credit": 0.0,
        # # # # # # # # # # # # # # # # # # # #             "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
        # # # # # # # # # # # # # # # # # # # #             "analytic_account_id": line.analytic_account_id.id,
        # # # # # # # # # # # # # # # # # # # #             #"partner_id": self.employee_id.id,
        # # # # # # # # # # # # # # # # # # # #             "date": obj.date,

        # # # # # # # # # # # # # # # # # # # #             'branch_id':line.branch_id and line.branch_id.id or False,
        # # # # # # # # # # # # # # # # # # # #             'department_id':line.department_id and line.department_id.id or False,
        # # # # # # # # # # # # # # # # # # # #         }
        # # # # # # # # # # # # # # # # # # # #         vals['line_ids'].append((0, 0, lines_vals))

           #debit
            if obj.lines :

                # credit kitcle 2566
                amount = self._convert_amount(obj.amount_advance)
                lines_vals={
                    "account_id": obj.account_id.id,
                    "debit": 0.0,
                    "amount_currency": diff_currency and round(obj.amount_advance,2) * -1,
                    "currency_id": self.currency_id.id,
                    "credit": amount,
                    #"credit": round(obj.amount_advance * currency_rate,2),
                    "name": obj.employee_id and _("Advance clearing payment for ")+obj.employee_id.name or obj.name,
                    "date": obj.date,
                    'branch_id':obj.branch_id and obj.branch_id.id or False,
                    'department_id':obj.department_id and obj.department_id.id or False,
                }
                vals['line_ids'].append((0, 0, lines_vals))


                # if obj.amount_diff != 0:

                #     amount = self._convert_amount(obj.amount_diff)
                #     lines_vals={
                #         "account_id": obj.account_id.id,
                #         "debit": 0.0,
                #         "amount_currency":0.0,
                #         "currency_id": self.currency_id.id,
                #         "credit": amount,
                #         #"credit": round(obj.amount_advance * currency_rate,2),
                #         "name": obj.employee_id and _("Advance clearing payment for ")+obj.employee_id.name or obj.name,
                #         "date": obj.date,
                #         'branch_id':obj.branch_id and obj.branch_id.id or False,
                #         'department_id':obj.department_id and obj.department_id.id or False,
                #     }
                #     vals['line_ids'].append((0, 0, lines_vals))







                for line in obj.lines:
                    amount = self._convert_amount(line.amount_untaxed)
                    lines_vals={
                        "account_id": line.account_id.id,
                        "amount_currency":  diff_currency and round(line.amount_untaxed,2),
                        "currency_id": self.currency_id.id,
                        #"debit": round(line.amount_untaxed * currency_rate,2),
                        "debit": amount,
                        "credit": 0.0,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        "analytic_account_id": line.analytic_account_id.id,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,

                        'branch_id':line.branch_id and line.branch_id.id or False,
                        'department_id':line.department_id and line.department_id.id or False,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))

            else:
                amount = self._convert_amount(obj.amount_advance)
                lines_vals={
                    "account_id": obj.account_id.id,
                    # "amount_currency":  diff_currency and round(line.amount_untaxed,2),
                    "currency_id": self.currency_id.id,
                    "advance_clear_id": obj.id,
                    #"debit": round(line.amount_untaxed * currency_rate,2),
                    "debit": 0.0,
                    "credit": amount,
                    "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                    # "analytic_account_id": line.analytic_account_id.id,
                    #"partner_id": self.employee_id.id,
                    "date": obj.date,
                    'branch_id':obj.branch_id and obj.branch_id.id or False,
                    'department_id':obj.department_id and obj.department_id.id or False,
                }
                vals['line_ids'].append((0, 0, lines_vals))







            move_id=self.env["account.move"].create(vals)


            if self.cash_moves:
                self.cash_moves.update({"state":"posted",'move_id':move_id.id})

            if self.bank_moves:
                self.bank_moves.update({'move_id':move_id.id})
            if self.cheques:
                self.cheques.update({'move_id':move_id.id})

            if obj.vat_lines:
                for vat in obj.vat_lines:
                    vat.update({"move_id": move_id.id,"type_tax_use":"purchase","state":"open"})
            if obj.wht_lines:
                ref_name = self._set_sequence_wht()
                for wht_line in obj.wht_lines:
                    wht_line.update({"move_id": move_id.id,"ref": ref_name,"type_tax_use":"purchase","state":"open"})

            obj._paid_amount()
            obj._recv_amount()
            obj.update({
                "paid_cheque": obj.paid_cheque,
                "paid_transfer": obj.paid_transfer,
                "paid_cash":obj.paid_cash,
                "paid_credit_card": obj.paid_credit_card,
                "paid_total": obj.paid_total,
                "fee_amount": obj.fee_amount,
                "recv_cheque": obj.recv_cheque,
                "recv_transfer": obj.recv_transfer,
                "recv_cash": obj.recv_cash,
                "recv_credit_card": obj.recv_credit_card,
                "recv_total": obj.recv_total,
                })

            self._compute_amount_clear()
            

            obj.write({"state":"posted",
                         "move_id": move_id.id,
            })
            move_id.action_post()
        return True

    
    def preview_button_postedXXXX(self):
        account_name =''
        if not self:
           return
        account_name = '/'

        #currency_rate = 1.0
        #if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
             #currency_rate = self.currency_rate
        diff_currency = self.currency_id != self.company_id.currency_id

        #if self.payment_difference != 0.0 and self.payment_difference_handling !='reconcile':


        self.button_compute_tax()
        self.amount_partial()

        for obj in self:
            #company_id=obj.company_id.id

            #if obj.lines.partial_type == True:
                #obj.lines.update({"partial_type": True})
            for line in obj.lines:
                if line.partial_type == True:
                    line.update({"partial_type": True})

            vals={
                "name": account_name,
                #"ref": obj.name,
                "origin": obj.name,
                "journal_id": obj.journal_id.id,
                "date": obj.date,
                'currency_id': obj.currency_id.id,
                'company_id':obj.company_id.id,
                'state':'posted',
                "advance_clear_id": obj.id,
                'line_ids': [],
            }
#----------------------------------------------------------
            #wht
            for wht in obj.wht_lines:
                amount = self._convert_amount(round(wht.amount,2))
                lines_vals={
                    "account_id": wht.account_id.id,
                    "debit": 0.0,
                    "amount_currency": diff_currency and wht.amount,
                    "currency_id": self.currency_id.id,
                    "credit":amount,
                    "name": wht.name,
                    "advance_clear_id": obj.id,
                    "partner_id": wht.partner_id.id,
                    "date": wht.date,
                }
                vals['line_ids'].append((0, 0, lines_vals))


            if self.payment_difference and self.payment_difference_handling=='reconcile':
                wo_amt = round(self.payment_difference,2)
                debit = wo_amt>0 and abs(wo_amt) or 0.0
                credit = wo_amt<0 and abs(wo_amt) or 0.0
                amount_de = self._convert_amount(debit)
                amount_cre = self._convert_amount(credit)
                vals_difference ={  
                    "account_id": self.writeoff_account_id.id,
                    "name": obj.employee_id and _("Advance clearing payment for ")+obj.employee_id.name or obj.name,
                    "date": obj.date,
                    "advance_clear_id": obj.id,
                    "amount_currency": diff_currency and round(wo_amt,2),
                    "currency_id": self.currency_id.id,
                    #"debit":round(debit * currency_rate,2),
                    #"credit": round(credit * currency_rate,2),
                    "debit": amount_de,
                    "credit": amount_cre,
                }
                vals['line_ids'].append((0, 0, vals_difference))



            if self.type == 'in':
                # cash payments
                for cash in obj.cash_moves:
                    if cash.fund_id:
                        max_amount = self.env['account.petty.fund'].search([('id','=',cash.fund_id.id)])
                        amt= self._check_func(cash.fund_id,cash.amount,cash.type)
                        if amt < 0:
                            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                        if max_amount.max_amount < amt:
                            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                    amount = self._convert_amount(cash.amount)
                    lines_vals={
                        "account_id": cash.account_id.id,
                        "amount_currency": diff_currency and cash.amount,
                        "currency_id": self.currency_id.id,
                        "advance_clear_id": obj.id,
                        #"debit": round(cash.amount * currency_rate,2),
                        "debit":amount,
                        "credit": 0.0,
                        "name": obj.employee_id and _("Advance Clearing payment for ") + obj.employee_id.name or obj.name,
                        "date": obj.date,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
                    if cash.fund_id:
                        self.cash_moves.update({"state":"posted"})

                # bank transfers
                for trans in obj.bank_moves:
                    amount = self._convert_amount(trans.amount+trans.fee_amount)
                    lines_vals={
                        "account_id": trans.account_id.id,
                        "amount_currency": diff_currency and trans.amount+(trans.fee_amount or 0.0),
                        "currency_id": self.currency_id.id,
                        "advance_clear_id": obj.id,
                        #"debit": round((trans.amount+(trans.fee_amount or 0.0)) * currency_rate,2),
                        "debit": amount,
                        "credit": 0.0,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
                # cheque payments
                for cq in obj.cheques:
                    amount = self._convert_amount(cq.amount)
                    lines_vals={
                        "account_id": cq.account_id.id,
                        "amount_currency": diff_currency and cq.amount,
                        "currency_id": self.currency_id.id,
                        "advance_clear_id": obj.id,
                        #"debit": round(cq.amount * currency_rate,2),
                        "debit": amount,
                        "credit": 0.0,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
            else:
         # cash payments
                for cash in obj.cash_moves:
                    if cash.fund_id:
                        max_amount = self.env['account.petty.fund'].search([('id','=',cash.fund_id.id)])
                        amt= self._check_func(cash.fund_id,cash.amount,cash.type)
                        if amt < 0:
                            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                        if max_amount.max_amount < amt:
                            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                    amount = self._convert_amount(cash.amount)
                    lines_vals={
                        "account_id": cash.account_id.id,
                        "amount_currency": diff_currency and cash.amount * - 1,
                        "currency_id": self.currency_id.id,
                        "advance_clear_id": obj.id,
                        "debit": 0.0,
                        "credit": amount,
                        #"credit":  round(cash.amount * currency_rate,2),
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,
                    }  
                    vals['line_ids'].append((0, 0, lines_vals))

                # bank transfers
                for trans in obj.bank_moves:
                    amount = self._convert_amount(trans.amount+trans.fee_amount)
                    lines_vals={
                        "account_id": trans.account_id.id,
                        "amount_currency":  diff_currency and trans.amount * - 1,
                        "currency_id": self.currency_id.id,
                        "advance_clear_id": obj.id,
                        "debit": 0.0,
                        "credit": amount,
                        #"credit": round((trans.amount+(trans.fee_amount or 0.0)) * currency_rate,2),
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,
                    }  
                    vals['line_ids'].append((0, 0, lines_vals))
                # cheque payments
                for cq in obj.cheques:
                    amount = self._convert_amount(cq.amount)
                    lines_vals={
                        "account_id": cq.account_id.id,
                        "amount_currency": diff_currency and cq.amount * - 1,
                        "currency_id": self.currency_id.id,
                        "advance_clear_id": obj.id,
                        "debit": 0.0,
                        #"credit":round(cq.amount * currency_rate,2),
                        "credit": amount,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))
#----------------------------------------------------------
           #vat
            #for vat in obj.vat_lines:
                #lines_vals={
                    #"account_id": vat.account_id.id,
                    #"amount_currency": diff_currency and vat.amount,
                    #"currency_id": self.currency_id.id,
                    #"advance_clear_id": obj.id,
                    #"debit": round(vat.amount * currency_rate,2),
                    #"credit": 0.0,
                    #"name": vat.name,
                    #"ref": vat.ref,
                    #"partner_id": vat.partner_id.id,
                    #"date": vat.date,
                #}  
                #vals['line_ids'].append((0, 0, lines_vals))
            for vat in obj.vat_lines:
                amount = self._convert_amount(vat.amount)
                lines_vals={
                    "account_id": vat.account_id.id,
                    "amount_currency": diff_currency and vat.amount,
                    "currency_id": self.currency_id.id,
                    "advance_clear_id": obj.id,
                    "debit": amount,
                    "credit": 0.0,
                    "name": vat.name,
                    "ref": vat.ref,
                    "partner_id": vat.partner_id.id,
                    "date": vat.date,
                }
                vals['line_ids'].append((0, 0, lines_vals))
                if vat.tax_total and vat.tax_total != 0.0:
                    lines_vals= obj.get_advance_clear_move_lines_vat_pre(obj.id)
                    vals['line_ids'].append((0, 0, lines_vals))


           #debit
            if obj.lines :

                #credit
                amount = self._convert_amount(obj.amount_advance)
                lines_vals={
                    "account_id": obj.account_id.id,
                    "debit": 0.0,
                    "amount_currency": diff_currency and round(obj.amount_advance,2) * -1,
                    "currency_id": self.currency_id.id,
                    "advance_clear_id": obj.id,
                    "credit": amount,
                    #"credit": round(obj.amount_advance * currency_rate,2),
                    "name": obj.employee_id and _("Advance clearing payment for ")+obj.employee_id.name or obj.name,
                    "date": obj.date,
                }
                vals['line_ids'].append((0, 0, lines_vals))




                for line in obj.lines:
                    amount = self._convert_amount(line.amount_untaxed)
                    lines_vals={
                        "account_id": line.account_id.id,
                        "amount_currency":  diff_currency and round(line.amount_untaxed,2),
                        "currency_id": self.currency_id.id,
                        "advance_clear_id": obj.id,
                        #"debit": round(line.amount_untaxed * currency_rate,2),
                        "debit": amount,
                        "credit": 0.0,
                        "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                        "analytic_account_id": line.analytic_account_id.id,
                        #"partner_id": self.employee_id.id,
                        "date": obj.date,
                    }
                    vals['line_ids'].append((0, 0, lines_vals))

          

            else:
                amount = self._convert_amount(obj.amount_advance)
                lines_vals={
                    "account_id": obj.account_id.id,
                    # "amount_currency":  diff_currency and round(line.amount_untaxed,2),
                    "currency_id": self.currency_id.id,
                    "advance_clear_id": obj.id,
                    #"debit": round(line.amount_untaxed * currency_rate,2),
                    "debit": 0.0,
                    "credit": amount,
                    "name": obj.employee_id and _("Advance Clearing payment for ")+obj.employee_id.name or obj.name,
                    # "analytic_account_id": line.analytic_account_id.id,
                    #"partner_id": self.employee_id.id,
                    "date": obj.date,
                }
                vals['line_ids'].append((0, 0, lines_vals))


            self.env["account.move.preview"].create(vals)
        return True

    
    def button_preview(self):
        if not self.id:
            raise UserError(_('You cannot data.'))
        else:
            move_preview = self.env['account.move.preview'].search([('advance_clear_id','=',self.id)])
            move_preview_line = self.env['account.move.preview.lines'].search([('advance_clear_id','=',self.id)])
            if not move_preview_line:
                self.preview_button_posted()
            else:
                move_preview.unlink()
                move_preview_line.unlink()
                self.preview_button_posted()
        return {
            'name': _('Preview Journal Entries'),
            'view_type': 'form',
            'view_mode': 'tree',
            'res_model': 'account.move.preview.lines',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'target':"new",
            'context':"{'action_id':active_id}",
            'domain': [('advance_clear_id', '=', self.id)],
        }


    
    def get_advance_clear_move_lines_wht(self, advance_clear_id):
        advance_clear = self.env["account.advance.clear"].browse(self.id)
        lines = []
        # make entries in wht accounts
        for wht in advance_clear.wht_lines:
            vals={
                "account_id": wht.account_id.id,
                "debit": 0.0,
                "credit": wht.amount,
                "name": advance_clear.employee_id and _("Advance Clear for ")+advance_clear.employee_id.name or advance_clear.name,
                'ref': advance_clear.name,
                "date": wht.date,
            }
            lines.append(vals)
        return lines

    def _set_sequence_wht(self):
        if not self:
            return
        seq = 'wht.purchase'
        sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
        sequence_id = sequence_id and sequence_id[0] or False
        if sequence_id:
            res = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
        else:
            raise UserError(_('Plase set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
        return res


    def _compute_amount_clear(self):
        clearing = self.env["account.advance.clear"].search([('advance_id','=',self.advance_id.id),('state','<>','canceled')])
        amount_p =0.0
        amount_r =0.0
        if clearing:
            amount_total = self.advance_id.amount_total
            amount_remaining = round(sum(clear.amount_total for clear in clearing),2)
            amount_r = self.recv_total
            amount_p = self.paid_total
            if (amount_remaining + (amount_r) - (amount_p)) >= amount_total:
                self.advance_id.update({'state':'done'})

    
    def action_cancel(self):
        for obj in self:
            for wht in obj.wht_lines:
                wht.button_cancel()
            for vat in obj.vat_lines:
                vat.button_cancel()

            for cq in obj.cheques:
                cq.button_cancel()
            for bm in obj.bank_moves:
                bm.button_cancel()
            for cm in obj.cash_moves:
                cm.button_cancel()

        if self.state in 'canceled':
            raise UserError(_('Not allow to cancel this document (%s)'%(self.name_get()[0][1])))
        self.write({"state":"canceled"})

        clearing = self.env["account.advance.clear"].search([('advance_id','=',self.advance_id.id),('state','=','canceled')])
        for clear in clearing:
            self.advance_id.update({"state":"confirmed"})

        return True


    
    def button_cancel(self):
        return {
            'name': _('Advance Cancel'),
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'account.advance.cancel',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'multi': True,
            'target': 'new',
            'context':"{'action_id':active_id}",
            #'domain': [('id', 'in', [x.id for x in self.payment_ids])],
        }



    
    def action_button_cancel(self):
        move_obj = self.env['account.move'].browse(self.move_id.id)
        # date_today = fields.Date.today()#datetime.now().strftime("%Y-%m-%d")
        date_today = self.env.context.get('accounting_date') or fields.Date.context_today(self)
        for obj in self:
            if obj.state=='canceled':
                continue
            # cancel_date = datetime.strptime(date_today,"%Y-%m-%d")
            # advance_date = datetime.strptime(obj.date,"%Y-%m-%d")

            # if advance_date.month < cancel_date.month:
            #     if obj.vat_lines or obj.wht_lines:
            #         raise UserError(_('You cannot cancel an advance because it is not in the current month.'))

            move = obj.move_id
            if move:
                if move.state == 'posted':
            
                    move._reverse_moves([{'ref': _('Reversal of %s') % obj.name}], cancel=True)
                elif move.state == 'draft':
                    move.button_cancel()
                else:
                    raise UserError(_('You cannot cancel the Journal Move in the current state!'))   

        self.action_cancel()
        return True

    @api.model
    def create(self, vals):
        advance = super(AccountAdvanceClear, self).create(vals)
        advance._set_sequence()
        advance.button_compute_tax()
        advance.amount_partial()
        #amount_p =0.0
        #for cash in advance.cash_moves:
            #amount_p +=cash.amount

        #for trans in advance.bank_moves:
            #amount_p +=trans.amount
        #for cq in advance.cheques:
            #amount_p +=cq.amount
        #if (advance.advance_id.amount_total - sum(line.amount for line in self.lines))-amount_p <= 0:
            #advance.advance_id.write({"state":"done"})
        return advance

    def _set_sequence(self):
        if not self:
           return
        if not self.name or str(self.name).lower() in ('new', '/', False):
            seq = 'advance.clearing'
            sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
            sequence_id = sequence_id and sequence_id[0] or False
            if sequence_id:
                ref = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
            else:
                raise UserError(_('Please set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
            self.name = ref
        return True

    
    def write(self, vals):
        #self.amount_partial()
        if 'vat_lines' in vals:
            editable=False
            if 'manual_vat' in vals:
                editable = vals['manual_vat']
            else:
                r = self.read(['manual_vat'])[0]
                editable = r['manual_vat']

        if 'wht_lines' in vals:
            editable=False
            if 'manual_wht' in vals:
                editable = vals['manual_wht']
            else:
                r = self.read(['manual_wht'])[0]
                editable = r['manual_wht']

        res = super(AccountAdvanceClear, self).write(vals)
        if not self.lines:
            for vat in self.vat_lines:
                vat.unlink()
            for wht in self.wht_lines:
                wht.unlink()
        return res

    
    def unlink(self):
        check = [(obj) for obj in self if obj.state not in ('draft') or (obj.name and obj.name != '/')]
        if check:
            raise UserError(_('You cannot delete. You must cancel only.'))
        else:
            return super(AccountAdvanceClear, self).unlink()


class AccountAdvanceClearLine(models.Model):
    _name = "account.advance.clear.line"

    # Untaxed amount is used to get the amount to post in GL

    @api.depends('product_id','amount','taxes')
    def _get_amount_untaxed(self):
        tax_obj = self.env['account.tax']
        result = {}

        for line in self:
            line.amount_untaxed = line.amount
            for  tax in line.taxes:
                result[line.id] = {'amount_untaxed': tax.amount, 'tax_amount': 0.0}
                if line.id:
                    line.amount_untaxed = line.amount
                    if tax.tax_group=='vat':
                        for include in line.taxes:
                            if include.price_include==True:
                                line.amount_untaxed = line.amount * (100 /107)
                                line.tax_amount = line.amount-line.amount_untaxed
                            else:
                                line.tax_amount = (line.amount * tax.amount)/100
                                line.amount_untaxed = line.amount
                    if tax.tax_group not in ['vat','other']:
                        line.wht_amount = (line.amount * tax.amount)/100
                        #line.amount_untaxed =  line.amount - line.wht_amount

    @api.depends('taxes')
    def _type_tax(self):
        type_tax = ""
        for obj in self:
            if obj.taxes:
                for tax in obj.taxes:
                    if tax.tax_group == 'vat' :
                        type_tax = "vat"
            obj.type_tax = type_tax
        return type_tax

    @api.depends('taxes')
    def _type_wht(self):
        type_wht = ""
        for obj in self:
            if obj.taxes:
                for tax in obj.taxes:
                    if tax.tax_group not in ['vat','other']:
                        type_wht = "wht"
            obj.type_wht = type_wht
        return type_wht

    advance_clear_id = fields.Many2one('account.advance.clear', 'Advance', required=True,index=True)
    name = fields.Char('Description', required=True,index=True)
    account_id = fields.Many2one('account.account', 'Account',required=True,domain=[('deprecated', '=', False)],index=True)
    analytic_account_id = fields.Many2one('account.analytic.account', 'Analytic Account')
    amount = fields.Monetary(string="Amount", required=True)
    have_receipt =fields.Boolean('Receipt',help="HAVE RECEIPT",default = True)
    partial_type =fields.Boolean('Partial',help="HAVE PARTIAL")
    type_tax = fields.Char("type tax",compute ="_type_tax")
    type_wht = fields.Char("type wht",compute ="_type_wht")
    taxes = fields.Many2many('account.tax', string='Taxes', domain=['|', ('active', '=', False), ('active', '=', True)])
    amount_untaxed = fields.Monetary(compute = '_get_amount_untaxed',string="Untaxed Amount" ,store = True)
    tax_amount = fields.Float(compute = '_get_amount_untaxed',string="Untaxed Amount",store = True)
    wht_amount = fields.Float(compute = '_get_amount_untaxed',string="Untaxed Amount",store = True)
    product_id = fields.Many2one("product.product","Product",index=True)
    currency_id = fields.Many2one('res.currency', string='Currency', required=False, related='advance_clear_id.currency_id',index=True)



    branch_id = fields.Many2one('res.branch',  string="Branch")
    department_id = fields.Many2one('hr.department', string="Department")


    @api.model
    def create(self, vals):
        res = super(AccountAdvanceClearLine, self).create(vals)
        res.advance_clear_id.button_compute_tax()
        return res

    
    def write(self, vals):
        res = super(AccountAdvanceClearLine, self).write(vals)
        if 'amount' in vals or 'taxes' in vals or 'amount_untaxed' in vals or 'product_id' in vals or 'currency_id' in vals:
            self.advance_clear_id.button_compute_tax()
        return res


    @api.onchange('product_id')
    def onchange_product(self):
        if not self.product_id:
            return {}
        prod=self.env["product.product"].browse(self.product_id.id)
        vals={
            "name": prod.name,
            "account_id": prod.product_tmpl_id.property_account_expense_id.id or prod.categ_id.property_account_expense_categ_id.id,
            "taxes": [t.id for t in prod.supplier_taxes_id],
        }
        self.name = self.product_id.id
        return {"value": vals}

