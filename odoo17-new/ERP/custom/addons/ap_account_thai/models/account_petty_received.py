# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import RedirectWarning, UserError, ValidationError

class AccountPettyReceived(models.Model):
    _name="account.petty.received"
    _inherit = ['mail.thread', 'mail.activity.mixin', 'portal.mixin']
    _order="id desc"

    STATES = [('draft', 'Draft'), ('posted', 'Posted'), ('canceled', 'Canceled')]
    REQUIRED = {'required': True, 'readonly': True, 'states': {'draft': [('readonly', False)]}}
    OPTIONAL = {'required': False, 'readonly': True, 'states': {'draft': [('readonly', False)]}}

    @api.model
    def _default_journal(self):
        if self._context.get('default_journal_id', False):
            return self.env['account.journal'].browse(self._context.get('default_journal_id'))
        journal_id = False
        # for multi-company
        # company = self.env.user.company_id
        company = self.env.company
        journal_id = company.petty_cash_payment_journal_id
        return journal_id

    @api.model
    def _default_receipt_journal_id(self):
        company = self.env.company
        journal_group = self.env['account.journal.group'].search([('name', '=', 'petty_cash_receipt_journal_id')])
        limited_journal_group = journal_group[:1] 

        journal_id = limited_journal_group or False
        return journal_id



    
    @api.depends('payment_id')
    def _amount(self):
        for obj in self:
            currency_id = obj.currency_id.with_context(date=obj.date,type ="purchase",rate = obj.currency_rate)
            obj.amount_total_signed = currency_id.compute(obj.amount,obj.company_id.currency_id)
            obj.amount_total_company_signed = currency_id.compute(obj.amount,obj.company_id.currency_id)
            obj.amount_untaxed_signed = currency_id.compute(obj.amount,obj.company_id.currency_id)

    @api.model
    def _default_currency(self):
        journal = self._default_journal()
        # for multi-company
        # res = journal.currency_id or journal.company_id.currency_id or self.env.user.company_id.currency_id
        res = journal.currency_id or journal.company_id.currency_id or self.env.company.currency_id
        return res

    @api.model
    def default_other_account_id(self):
        journal = self._default_receipt_journal_id()
        res = journal.default_credit_account_id and journal.default_credit_account_id.id or journal.company_id.cash_account_id.id
        return res

    # # # @api.depends('employee_id')
    # # # def _get_info(self):
    # # #     for obj in self:
    # # #         obj.branch_id = obj.department_id = False
    # # #         if obj.employee_id:
    # # #             if obj.employee_id.user_id :
    # # #                 user_id = obj.employee_id.user_id
    # # #                 obj.branch_id = user_id.branch_ids[0].id if user_id.branch_ids else False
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





    employee_id = fields.Many2one('hr.employee', 'Employee', index=True, default=lambda self: self.env.user.employee_id ,track_visibility='onchange' )
    branch_id = fields.Many2one('res.branch',string="Branch", readonly=True , compute= '_get_info' ,store=True,tracking=5)
    department_id = fields.Many2one('hr.department',string="Department", readonly=True , compute= '_get_info' ,store=True,tracking=5)


    # # # # # @api.returns('self')
    # # # # # def _default_employee(self):
    # # # # #     return self.env['hr.employee'].sudo().search([('user_id', '=', self.env.uid)], limit=1)

    # # # # # employee_id = fields.Many2one('hr.employee', 'Employee', index=True,track_visibility='always', default= _default_employee)
    # # # # # branch_id = fields.Many2one('res.branch', related='employee_id.branch_id', string="Branch", readonly=True,store=True ,track_visibility='always')
    # # # # # department_id = fields.Many2one('hr.department', related='employee_id.department_id', string="Department", readonly=True,store=True ,track_visibility='always')
    create_uid = fields.Many2one('res.users',readonly=True, index=True ,string="Create User", default=lambda self: self.env.user)
    write_uid = fields.Many2one('res.users',readonly=True, index=True ,string="Write User", default=lambda self: self.env.user)



    #Fields
    name = fields.Char('Number', copy=False, default=lambda x: _('New'), index=True, readonly=True)
    date = fields.Date('Doc Date', copy=False, index=True, default=fields.Date.context_today, **REQUIRED)
    create_date = fields.Datetime(string="Creation Date", readonly=True)
    write_date = fields.Datetime(string= "Write Date", readonly=True)
    fund_id = fields.Many2one("account.petty.fund","Petty Cash Fund", required=True, index=True,)
    #employee_id = fields.Many2one("hr.employee", "Employee", **REQUIRED)
    desc = fields.Char("Description", **OPTIONAL)
    notes = fields.Text("Notes", **OPTIONAL)
    state = fields.Selection(STATES, "Status", default='draft', readonla=True,index=True,)
    amount = fields.Monetary('Amount', **REQUIRED,track_visibility='always')
    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env['res.company']._company_default_get('account.petty.received'),index=True, **OPTIONAL)
    branch_id = fields.Many2one('res.branch', string='Branch', required=False, default=lambda self: self.env.user.branch_id)
    
    journal_id = fields.Many2one("account.journal", "Journal",default = _default_receipt_journal_id ,store=True ,index=True,**REQUIRED)
    other_account_id = fields.Many2one('account.account', 'Payment Account', default = default_other_account_id,index=True,**REQUIRED)

    move_id = fields.Many2one("account.move", "Journal Entry", readonly=True,index=True,)
    account_id = fields.Many2one('account.account', 'Account',related='fund_id.account_id',domain=[('deprecated', '=', False)],index=True,**REQUIRED)
    # for multi-company
    currency_id = fields.Many2one('res.currency', string='Currency',
        required=True, readonly=True, states={'draft': [('readonly', False)]},index=True,
        default=lambda self: self.env.company.currency_id, track_visibility='always')

    # currency_id = fields.Many2one('res.currency', string='Currency',
        # required=True, readonly=True, states={'draft': [('readonly', False)]},index=True,
        # default=lambda self: self.env.user.company_id.currency_id, track_visibility='always')


    company_currency_id = fields.Many2one('res.currency', related='company_id.currency_id', string="Company Currency", readonly=True,index=True,)
    currency_rate = fields.Float("Exchange Rate", readonly=True, states={'draft': [('readonly', False)]}, digits=(12, 6))
    currency_rate_date = fields.Date("Exchange Rate Date", readonly=True, states={'draft': [('readonly', False)]})
    amount_untaxed_signed = fields.Monetary(string='Untaxed Amount in Company Currency', currency_field='company_currency_id',
        store=True, readonly=True, compute='_amount')
    amount_total_signed = fields.Monetary(string='Total in Currency', currency_field='currency_id',
        store=True, readonly=True, compute='_amount',
        help="Total amount in the currency .")
    amount_total_company_signed = fields.Monetary(string='Total in Company Currency', currency_field='company_currency_id',
        store=True, readonly=True, compute='_amount',
        help="Total amount in the currency .")


    analytic_account_id = fields.Many2one('account.analytic.account', 'Analytic Account',index=True)
    type = fields.Selection([("in","In"),("out","Out")],"Type",default='in',required=True,change_default=True,index=True,)
    payment_id = fields.Many2one("account.payment", "Reference", domain=[('state', 'not in',['cancel']),('pay_received','=', True)],index=True,**OPTIONAL)
    #ref = fields.Char(string='Reference', readonly=True,related='payment_id.name')
    # cash_moves = fields.One2many("account.cash.move", "petty_id", "Cash Moves", **OPTIONAL)

    @api.onchange('currency_id','date')
    def onchange_currency_id(self):
        currency_id = self.currency_id.id
        currency = self.env["res.currency"].browse(currency_id).with_context(date=self.date)
        if currency:
            self.currency_rate = currency.rate
            self.currency_rate_date = currency.date

    
    @api.onchange('payment_id')
    def onchange_payment(self):
        self.amount = self.payment_id.amount
        self.fund_id = self.payment_id.fund_id
        self.currency_id =self.payment_id.currency_id.id,
        self.currency_rate = self.payment_id.currency_rate
        #self.currency_rate_date = self.payment_id.currency_rate_date,

    
    def action_draft(self):
        self.state = 'draft'
        return True

    
    def action_confirmed(self):
        self.state = 'confirmed'
        return True

    
    def action_cancel(self):
        self.write({"state":"canceled"})
        cash_move = self.env['account.cash.move'].search([('petty_id','=',self.id)])
        if cash_move:
            cash_move.update({"state":"canceled"})
        return True

    def check_value_balance(self):
        current_balance =0
        value_balance = self.env['account_petty_fund'].search([('fund_id','=',self.fund_id.id)])
        if value_balance:
            balances = self.env['account_cash_move'].search([('fund_id','=',self.fund_id.id)])
            if balances:
                for balance in balances:
                    if balance.type=="in":
                        current_balance += balance.amount
                    elif balance.type=="out":
                        current_balance -= balance.amount
        if value_balance < current_balance:
            raise UserError(_('You cannot '))
        return True


    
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
        for petty in self:
            currency_id = petty.currency_id.with_context(date=petty.date,type= 'purchase',rate = petty.currency_rate)
            # amount = currency_id.compute(amount, petty.company_id.currency_id)
            # UserError(_('You cannot  %s') % (amount,))
            return currency_id.compute(amount, petty.company_id.currency_id)




    
    def button_calc(self):
        max_amount = self.env['account.petty.fund'].search([('id','=',self.fund_id.id)])
        amt=0.0
        fund_move = self.env["account.cash.move"].search([('fund_id','=',self.fund_id.id)])

        if self.fund_id.initial > 0:
            amt += self.fund_id.initial
        for move in fund_move:
            if move.state!="posted":
                continue
            if move.type=='in':
                amt += move.amount
            elif move.type=='out':
                amt -= move.amount
        # if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
        #     amt += self._convert_amount(self.amount)
        # else:
        #     amt += self.amount

        self.amount = 0
        diff = max_amount.max_amount - amt
        if max_amount.max_amount - amt > 0:

            if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
                self.amount = self._convert_amount(diff)
            else:
                self.amount = diff





    
    def button_posted(self):
        account_name =''

        #add fields Referent by model and id
        aref = 'account.petty.received,%s'%(self.id)

        if self.amount == 0.0:
            raise UserError(_('Not Amount 0.0 '))
        if not self:
            return


        if not account_name:
            seq = self.journal_id.sequence_id.code
            sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
            sequence_id = self.journal_id.sequence_id or False
            if sequence_id:
                name = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
            else:
                raise UserError(_('Please set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
            account_name = name

        max_amount = self.env['account.petty.fund'].search([('id','=',self.fund_id.id)])
        amt=0.0
        fund_move = self.env["account.cash.move"].search([('fund_id','=',self.fund_id.id)])
        if self.fund_id.initial > 0:
            amt += self.fund_id.initial
        # UserError(_('>>>>  %s') % (fund_move,))
        for move in fund_move:
            if move.state!="posted":
                continue
            if move.type=='in':
                amt += move.amount
            elif move.type=='out':
                amt -= move.amount
        if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
            #currency_rate = self.currency_rate
            amt += self._convert_amount(self.amount) # * currency_rate
        else:
            amt += self.amount
        if amt < 0:
            raise UserError(_('Petty cash fund exceeding the maximum rate defined. \n Insufficient Funds!!'))
        if max_amount.max_amount < amt:
            raise UserError(_('Petty cash fund exceeding the maximum rate defined. \n Insufficient Funds!!'))

        #currency_rate = 1.0
        #if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
            #currency_rate = self.currency_rate
        diff_currency =self.currency_id != self.company_id.currency_id
        for obj in self:
            #company_id=obj.company_id.id
            lname = obj.desc or _('Petty Cash Received')
            lref = obj.name

            ## create cash move
            amount = self._convert_amount(obj.amount)
            cash_move_vals = {
                # "petty_id": obj.id,
                "fund_id": obj.fund_id.id,
                "amount": amount,
                "account_id":obj.fund_id.account_id.id,
                "type": obj.type,
                "date": obj.date,
                "name": lref,
                "note": lname,
                "state": "posted",
            }
            
            self.env["account.cash.move"].create(cash_move_vals)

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



                # # # # 'state':'posted',
                'line_ids': [],
            }
            #credit
            amount_cre = self._convert_amount(obj.amount)
            lines_vals={
                "account_id": obj.other_account_id.id,
                "amount_currency": diff_currency and round(obj.amount,2) *-1,
                "currency_id": obj.currency_id.id,
                "debit": 0.0,
                "credit":amount_cre ,
                "name": obj.name,
                "date": obj.date,
            }
            vals['line_ids'].append((0, 0, lines_vals))
            #debit
            amount_de = self._convert_amount(obj.amount)
            lines_vals={
                "account_id": obj.account_id.id,
                "amount_currency": diff_currency and round(obj.amount,2),
                "currency_id": obj.currency_id.id,
                "debit": amount_de,
                "credit": 0.0,
                "name": obj.name,
                "date": obj.date,
            }
            vals['line_ids'].append((0, 0, lines_vals))
            # UserError(_('>>>>  %s') % (vals,))
            move_id=self.env["account.move"].create(vals)
            self.update({"state":"posted",
                         "move_id": move_id.id,
                         "date":move_id.date,
            })
            move_id.action_post()
        return True

    
    def preview_posted(self):
        account_name =''
        if self.amount == 0.0:
            raise UserError(_('Not Amount 0.0 '))
        if not self:
            return
        account_name = '/'

        max_amount = self.env['account.petty.fund'].search([('id','=',self.fund_id.id)])
        amt=0.0
        fund_move = self.env["account.cash.move"].search([('fund_id','=',self.fund_id.id)])
        if self.fund_id.initial > 0:
            amt += self.fund_id.initial
        for move in fund_move:
            if move.state!="posted":
                continue
            if move.type=='in':
                amt += move.amount
            elif move.type=='out':
                amt -= move.amount
        if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
            #currency_rate = self.currency_rate
            amt += self._convert_amount(self.amount)
        else:
            amt += self.amount

        if amt < 0:
            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
        if max_amount.max_amount < amt:
            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))

        #currency_rate = 1.0
        #if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
            #currency_rate = self.currency_rate
        diff_currency =self.currency_id != self.company_id.currency_id
        for obj in self:

            vals={
                "name": account_name,
                #"ref": obj.name,
                #"origin": obj.name,
                "journal_id": obj.journal_id.id,
                "date": obj.date,
                'currency_id': obj.currency_id.id,
                'company_id':obj.company_id.id,
                'branch_id':obj.branch_id and obj.branch_id.id or False,
                'department_id':obj.department_id and obj.department_id.id or False,


                'state':'draft',
                "petty_received_id":obj.id,
                'line_ids': [],
            }
            #credit
            amount_cre = self._convert_amount(obj.amount)
            lines_vals={
                "account_id": obj.other_account_id.id,
                "amount_currency": diff_currency and round(obj.amount,2) *-1,
                "currency_id": obj.currency_id.id,
                "petty_received_id":obj.id,
                "debit": 0.0,
                "credit": amount_cre,
                "name": obj.name,
                "date": obj.date,
            }
            vals['line_ids'].append((0, 0, lines_vals))
            #debit
            amount_de = self._convert_amount(obj.amount)
            lines_vals={
                "account_id": obj.account_id.id,
                "amount_currency": diff_currency and round(obj.amount,2),
                "currency_id": obj.currency_id.id,
                "petty_received_id":obj.id,
                "debit":amount_de,
                "credit": 0.0,
                "name": obj.name,
                "date": obj.date,
            }
            vals['line_ids'].append((0, 0, lines_vals))
            self.env["account.move.preview"].create(vals)
        return True

    
    def button_preview(self):
        if not self.id:
            raise UserError(_('You cannot data.'))
        else:
            move_preview = self.env['account.move.preview'].search([('petty_received_id','=',self.id)])
            move_preview_line = self.env['account.move.preview.lines'].search([('petty_received_id','=',self.id)])
            if not move_preview_line:
                self.preview_posted()
            else:
                move_preview.unlink()
                move_preview_line.unlink()
                self.preview_posted()
        return {
            'name': _('Preview Journal Entries'),
            'view_type': 'form',
            'view_mode': 'tree',
            'res_model': 'account.move.preview.lines',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'target':"new",
            'context':"{'action_id':active_id}",
            'domain': [('petty_received_id', '=', self.id)],
        }


    
    def button_cancel(self):
        return {
            'name': _('Petty Cash Cancel'),
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'petty.cash.cancel',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'multi': True,
            'target': 'new',
            'context':"{'action_id':active_id}",
            #'domain': [('id', 'in', [x.id for x in self.payment_ids])],
        }



    
    def action_button_cancel(self):
        move_obj = self.env['account.move'].browse(self.move_id.id)
        # date_today = fields.Date.today()# datetime.now().strftime("%Y-%m-%d")
        date_today = self.env.context.get('accounting_date') or fields.Date.context_today(self)
        for obj in self:
            if obj.state=='canceled':
                continue
            move = obj.move_id
            if move:
                if move.state=='posted':
                    move_obj.reverse_moves(date_today,move.journal_id)
                else:
                    move_obj.action_reset(date_today,move.journal_id)
        self.action_cancel()
        return True


    @api.model
    def create(self, vals):
        received = super(AccountPettyReceived, self).create(vals)
        if received.amount < 0.0:
            raise UserError(_('Not Amount less than  0.0 '))
        received._set_sequence()

        max_amount = received.env['account.petty.fund'].search([('id','=',received.fund_id.id)])
        amt=0.0
        fund_move = received.env["account.cash.move"].search([('fund_id','=',received.fund_id.id)])
        if received.fund_id.initial > 0:
            amt += received.fund_id.initial
        for move in fund_move:
            if move.state!="posted":
                continue
            if move.type=='in':
                amt += move.amount
            elif move.type=='out':
                amt -= move.amount
        if received.currency_id and received.company_id and received.currency_id != received.company_id.currency_id:
            #currency_rate = self.currency_rate
            amt += self._convert_amount(received.amount)
        else:
            amt += received.amount

        if amt < 0:
            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
        if max_amount.max_amount < amt:
            raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))

        return received

    def _set_sequence(self):
        if not self:
           return
        if not self.name or str(self.name).lower() in ('new', '/', False):
            seq = 'petty.cash.received'
            # if not self.branch_id:
            #     raise UserError(_('Branch ว่าง '))

            branch = self.branch_id or False
            
            if not self.branch_id:
                branch = self.env['res.branch'].search([('company_id','=',self.company_id.id)], limit=1)
                if not branch:
                    raise UserError(_('Error! You cannot create Not Sequence Code Branch Not Null.'))
                else:
                    self.branch_id = branch.id



            sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id),('branch_id','=',branch.id)])
            sequence_id = sequence_id and sequence_id[0] or False
            if sequence_id:
                ref = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
            else:
                raise UserError(_('Please  set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
            self.name = ref
        return True

    
    def unlink(self):
        check = [(obj) for obj in self if obj.state not in ('draft') or (obj.name and obj.name != '/')]
        if check:
            raise UserError(_('You cannot delete. You must cancel only.'))
        else:
            return super(AccountPettyReceived, self).unlink()
