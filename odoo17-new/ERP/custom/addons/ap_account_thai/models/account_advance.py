# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import RedirectWarning, UserError, ValidationError
from odoo.addons import decimal_precision as dp

class AccountAdvanceBatch(models.Model):
    _inherit = ['mail.thread']
    _name = "account.advance.batch"
    _description = "Batch Advance"
    _order = "name desc"

    @api.model
    def _default_journal(self):
        if self._context.get('default_journal_id', False):
            return self.env['account.journal'].browse(self._context.get('default_journal_id'))
        journal_id = False
        # for multi-company
        # company = self.env.user.company_id
        company = self.env.company
        journal_id = company.advance_journal_id
        return journal_id


    @api.onchange('advance_ids')
    def onchnage_advance_ids(self):
        if self.advance_ids:
            self.amount = sum([l.amount_total for l in self.advance_ids ])




    
    @api.depends('advance_ids', 'advance_ids.amount_total')
    def _compute_amount(self):
        self.amount = sum([l.amount_total for l in self.advance_ids ])



    # @api.depends('employee_id')
    # def _get_info(self):
    #     for obj in self:
    #         obj.branch_id = obj.department_id = False
    #         if obj.employee_id:
    #             user = obj.employee_id.user_id
    #             if user and user.branch_ids:

    #                 branch_ids = user.branch_ids.filtered(lambda a: a.company_id == self.company_id)
    #                 obj.branch_id = branch_ids[0].id if branch_ids else False
    #             if obj.employee_id.companies and obj.employee_id.department_ids :
    #                 department_ids = obj.employee_id.department_ids 
    #                 obj.department_id = self.env['hr.department'].search([('id', 'in', department_ids.ids), ('company_id', '=', self.env.company.id)], limit=1)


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





    employee_id = fields.Many2one('hr.employee', 'Employee', index=True, default=lambda self: self.env.user.employee_id,track_visibility='onchange' )
    branch_id = fields.Many2one('res.branch',string="Branch", readonly=False , compute= '_get_info' ,store=True,tracking=5)
    department_id = fields.Many2one('hr.department',string="Department", readonly=True , compute= '_get_info' ,store=True,tracking=5)



    name = fields.Char(
        string='Batch Advance Name', default='/',
        copy=False, required=True,
        help='Name of the batch Advance')

    user_id = fields.Many2one('res.users', "Responsible", readonly=True, track_visibility="onchange", default=lambda self: self.env.uid)

    advance_ids = fields.One2many(
        'account.advance', 'batch_id', string='Advances',
        help='List of Advances associated to this batch')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirm'),
        ('waiting', 'Waiting Clear'),
        ('done', 'Done'),
        ('cancel', 'Cancelled')], default='draft',
        copy=False, track_visibility='onchange', required=True)


    default_account_id = fields.Many2one('account.account', string='Account',
        domain=[('deprecated', '=', False)], help="It acts as a default account for debit amount")


    amount = fields.Float(string='Amount',  store=True, readonly=True, compute='_compute_amount', digits=dp.get_precision('Account'))
    move_id = fields.Many2one('account.move', string='Journal Entry',
        readonly=True, index=True, ondelete='restrict', copy=False,
        help="Link to the automatically generated Journal Items.")



    partner_id = fields.Many2one('res.partner', string="Partner Employee", readonly=False, index=True, required=False, domain=[('employee', '=', True)],tracking=5)
    # employee_id = fields.Many2one('hr.employee', 'Employee', index=True,track_visibility='onchange')
    # branch_id = fields.Many2one('res.branch', related='employee_id.branch_id', string="Branch", readonly=True,store=True ,tracking=5)
    # department_id = fields.Many2one('hr.department', related='employee_id.department_id', string="Department", readonly=True,store=True ,tracking=5)



    journal_id = fields.Many2one('account.journal', string='Journal', required=True)
    account_date = fields.Date("Entery Date", readonly=True,index=True, copy=False, default=fields.Date.context_today)

    # for multi-company company = self.env.company
    # company_id = fields.Many2one('res.company',string='Company', store=True, readonly=True,index=True,default=lambda self: self.env.user.company_id)
    company_id = fields.Many2one('res.company',string='Company', store=True, readonly=True,index=True,default=lambda self: self.env.company)
    # company_id = fields.Many2one('res.company',string='Company', store=True, readonly=True,index=True,default=lambda self: self.env.user.company_id)
    company_id = fields.Many2one('res.company',string='Company', store=True, readonly=True,index=True,default=lambda self: self.env.company)
    create_uid = fields.Many2one('res.users',readonly=True, index=True ,string="Create User", default=lambda self: self.env.user)
    write_uid = fields.Many2one('res.users',readonly=True, index=True ,string="Write User", default=lambda self: self.env.user)

    # branch_id = fields.Many2one('res.branch', string='Branch', required=False, default=lambda self: self.env.user.branch_id,track_visibility='onchange')

    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', string="Company Currency", readonly=True,help='Utility field to express amount currency', store=True)
    narration = fields.Text('Notes')
    reference = fields.Char('Ref')


    payment_method_id = fields.Many2one('account.journal', domain=[('at_least_one_outbound', '=', True),
                                   ('type', 'in', ['bank', 'cash'])],string='Payment Method', copy=False)

    payment_method_code = fields.Char(related='payment_method_id.code',
        help="Technical field used to adapt the interface to the payment type selected.", readonly=True)

    cheque = fields.Integer(related='payment_method_id.cheque_no_min', readonly=True)


    cheque_register_id = fields.Many2one('account.cheque.number', domain=[('state','=','N')])

    @api.onchange('payment_method_id')
    def onchnage_payment_method_id(self):
        if self.payment_method_id:
            journal = self.payment_method_id
            company = self.company_id
            self.default_account_id = journal.default_credit_account_id and journal.default_credit_account_id.id or False
            if self.payment_method_id.cheque_no_min > 0 :
                self.default_account_id = company.accrual_advance_account_id and company.accrual_advance_account_id.id or False



    @api.onchange('partner_id')
    def onchnage_user_ids(self):
        if self.user_id:
            emp = self.env['hr.employee'].sudo().search([('address_home_id', '=', self.partner_id.id)], limit=1)
            self.employee_id = emp and emp.id or False



    @api.onchange('amount')
    def onchnage_amount(self):
        total = 0.0
        remain = self.amount
        for line in self.advance_ids:
            if line.amount_total <= remain:
                line.amount_pay = line.amount_total
                remain -= line.amount_pay
            else:
                line.amount_pay = remain
                remain -= line.amount_pay
            total += line.amount_pay


    # 
    # def create_payment_methode(self):
    #     journal = self.payment_method_id
    #     for adv in self.advance_ids:
    #         cash={ "advance_id": adv.id,
    #                 "account_id": journal.default_credit_account_id and journal.default_credit_account_id.id or False,
    #                 "type": 'out' ,
    #                 "amount": adv.amount_total
    #             }

    #         self.env['account.cash.move'].create(cash)
    #     self.write({'state':'confirmed'})
    #     return True






    
    def create_payment_methode(self):
        journal = self.payment_method_id
        branch = self.branch_id
        for adv in self.advance_ids:
            advance = self.env['account.advance'].browse(adv.id)
            advance.action_unmove_create(branch)
        #     cash={ "advance_id": adv.id,
        #             "account_id": journal.default_credit_account_id and journal.default_credit_account_id.id or False,
        #             "type": 'out' ,
        #             "amount": adv.amount_total
        #         }

        #     self.env['account.cash.move'].create(cash)
        self.write({'state':'done'})
        return True


    @api.model
    def create(self, vals):
        if vals.get('name', '/') == '/':
            seq_date = None
            if 'date' in vals:
                seq_date = vals['date']
            vals['name'] = self.env['ir.sequence'].with_context(ir_sequence_date=seq_date).next_by_code('advance.batch') or '/' 
            # vals['name'] = self.env['ir.sequence'].next_by_code('advance.batch') or '/'
        return super(AccountAdvanceBatch, self).create(vals)


    # 
    # @api.depends('crm_monthyear', 'name')
    # def name_get(self):
    #     res = []
    #     for g in self:
    #         key = g.crm_monthyear or ''
    #         name = '%s[%s]' % (g.name,key)
    #         res.append((g.id, name))
    #     return res

    # @api.model
    # def name_search(self, name, args=None, operator='ilike', limit=100):
    #     args = args or []
    #     domain = []
    #     if name:
    #         domain = ['|', ('crm_monthyear', '=ilike', name + '%'), ('name', operator, name)]
    #     header = self.search(domain + args, limit=limit)
    #     return header.name_get()



    
    def confirm_advance(self):
        advances_todo = self.mapped('advance_ids')
        self.write({'state': 'in_progress'})
        return advances_todo.action_assign()

    # 
    # def cancel_advance(self):
    #     self.mapped('advance_ids').action_cancel()
    #     return self.write({'state': 'cancel'})

    # 
    # def print_advance(self):
    #     Advances = self.mapped('Advance_ids')
    #     if not Advances:
    #         raise UserError(_('Nothing to print.'))
    #     return self.env.ref('stock.action_report_advance').with_context(active_ids=Advances.ids, active_model='stock.advance').report_action([])

    # 
    # def done(self):
    #     Advances = self.mapped('Advance_ids').filtered(lambda Advance: Advance.state not in ('cancel', 'done'))
    #     if any(Advance.state not in ('assigned') for Advance in Advances):
    #         raise UserError(_('Some Advances are still waiting for goods. Please check or force their availability before setting this batch to done.'))
    #     for Advance in Advances:
    #         Advance.message_post(
    #             body="<b>%s:</b> %s <a href=#id=%s&view_type=form&model=stock.Advance.batch>%s</a>" % (
    #                 _("Transferred by"),
    #                 _("Batch Advance"),
    #                 Advance.batch_id.id,
    #                 Advance.batch_id.name))

    #     Advance_to_backorder = self.env['stock.Advance']
    #     Advance_without_qty_done = self.env['stock.Advance']
    #     for Advance in Advances:
    #         if all([x.qty_done == 0.0 for x in Advance.move_line_ids]):
    #             # If no lots when needed, raise error
    #             Advance_type = Advance.Advance_type_id
    #             if (Advance_type.use_create_lots or Advance_type.use_existing_lots):
    #                 for ml in Advance.move_line_ids:
    #                     if ml.product_id.tracking != 'none':
    #                         raise UserError(_('Some products require lots/serial numbers, so you need to specify those first!'))
    #             # Check if we need to set some qty done.
    #             Advance_without_qty_done |= Advance
    #         elif Advance._check_backorder():
    #             Advance_to_backorder |= Advance
    #         else:
    #             Advance.action_done()
    #     self.write({'state': 'done'})
    #     if Advance_without_qty_done:
    #         view = self.env.ref('stock.view_immediate_transfer')
    #         wiz = self.env['stock.immediate.transfer'].create({
    #             'pick_ids': [(4, p.id) for p in Advance_without_qty_done],
    #             'pick_to_backorder_ids': [(4, p.id) for p in Advance_to_backorder],
    #         })
    #         return {
    #             'name': _('Immediate Transfer?'),
    #             'type': 'ir.actions.act_window',
    #             'view_type': 'form',
    #             'view_mode': 'form',
    #             'res_model': 'stock.immediate.transfer',
    #             'views': [(view.id, 'form')],
    #             'view_id': view.id,
    #             'target': 'new',
    #             'res_id': wiz.id,
    #             'context': self.env.context,
    #         }
    #     if Advance_to_backorder:
    #         return Advance_to_backorder.action_generate_backorder_wizard()
    #     return True

    # def _track_subtype(self, init_values):
    #     if 'state' in init_values:
    #         return 'stock_Advance_batch.mt_batch_state'
    #     return super(StockAdvanceBatch, self)._track_subtype(init_values)





class AccountAdvance(models.Model):
    _name = "account.advance"
    _description = 'Advance'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = "id desc"

    _CONTROL_STATE={"draft":[("readonly",False)]}
    _REQUIRED = {'required': True, 'readonly': True, 'states': {'draft': [('readonly', False)]}}
    _OPTIONAL = {'required': False, 'readonly': True, 'states': {'draft': [('readonly', False)]}}

    # 
    # @api.depends('clear_ids')
    # def _compute_adv_clear(self):



    #     self.amount_remaining =  sum([clear.recv_total - clear.paid_total for clear in self.clear_ids])
    #     self.amount_clear = amount_clear
    #     self.amount_total = sum(line.amount for line in self.lines)
    #     amount_total_company_signed = self.amount_total
    #     amount_untaxed_signed = self.amount_total
    #     if 
    #     if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
    #         #amount_total_company_signed = self.amount_total * self.currency_rate
    #         #amount_untaxed_signed = self.amount_total * self.currency_rate
    #         currency_id = self.currency_id.with_context(date=self.date,type= 'purchase',rate = self.currency_rate) 
    #         amount_total_company_signed = currency_id.compute(self.amount_total, self.company_id.currency_id)
    #         amount_untaxed_signed = currency_id.compute(self.amount_total, self.company_id.currency_id)
    #     self.amount_total_company_signed = amount_total_company_signed
    #     self.amount_total_signed =  amount_total_company_signed #self.amount_total
    #     self.amount_untaxed_signed = amount_untaxed_signed




    
    @api.depends('lines', 'company_id', 'date')
    def _compute_amount(self):
        for adv in self:
            amount_total = 0.0
            for line in adv.lines:
                amount_total += line.amount

            amount_total_company_signed = amount_total
            amount_untaxed_signed = amount_total
            if adv.currency_id and adv.company_id and adv.currency_id != adv.company_id.currency_id:
                currency_id = adv.currency_id.with_context(date=adv.date,type= 'purchase',rate = adv.currency_rate) 
                amount_total_company_signed = currency_id.compute(amount_total, adv.company_id.currency_id)
                amount_untaxed_signed = currency_id.compute(amount_total, adv.company_id.currency_id)

            adv.amount_total = amount_total
            adv.amount_total_company_signed = amount_total_company_signed
            adv.amount_total_signed =  amount_total_company_signed #self.amount_total
            adv.amount_untaxed_signed = amount_untaxed_signed


    
    @api.depends('clear_ids','clear_ids.recv_total','clear_ids.paid_total')
    def _compute_amount_clear(self):
        for adv in self:
            amount_remaining = adv.amount_total
            amount_clear =0.0

            for clear in adv.clear_ids:
                if clear.state=="posted":
                    amount_remaining -= clear.amount_total + (clear.recv_total - clear.paid_total)
                    amount_clear += clear.recv_total - clear.paid_total


            if amount_remaining <= 0.0:
                amount_remaining = 0.0
            if amount_clear <= 0.0 or amount_remaining == 0.0:
                amount_clear = 0.0
            adv.amount_remaining =  amount_remaining - amount_clear
            adv.amount_clear = amount_clear

    
    @api.depends('cash_moves.amount', 'cheques.amount',  'bank_moves.amount', 'bank_moves.fee_amount')
    def _paid_amount(self):
        for adv in self:
            paid_total = paid_cash = paid_cheque = paid_credit_card =  paid_transfer = fee_amount = 0.0
            for cm in adv.cash_moves:
                paid_cash += self.currency_id.compute(cm.amount, self.company_id.currency_id)
            for cq in adv.cheques:
                paid_cheque += self.currency_id.compute(cq.amount, self.company_id.currency_id)
            for bm in adv.bank_moves:
                paid_transfer += self.currency_id.compute(bm.amount, self.company_id.currency_id)
                fee_amount += self.currency_id.compute(bm.fee_amount, self.company_id.currency_id)

            paid_total = paid_cash + paid_cheque + paid_transfer + paid_credit_card

            adv.paid_cheque = paid_cheque
            adv.paid_cash = paid_cash
            adv.paid_transfer = paid_transfer
            adv.paid_credit_card = paid_credit_card
            adv.paid_total = paid_total
            # adv.amount = paid_total

    @api.model
    def _default_journal(self):
        if self._context.get('default_journal_id', False):
            return self.env['account.journal'].browse(self._context.get('default_journal_id'))
        journal_id = False
        # for multi-company company = self.env.company
        # company = self.env.user.company_id
        company = self.env.company
        journal_id = company.advance_journal_id
        return journal_id

    @api.model
    def _default_currency(self):
        journal = self._default_journal()
        # for multi-company company = self.env.company
        # res = journal.currency_id or journal.company_id.currency_id or self.env.user.company_id.currency_id
        res = journal.currency_id or journal.company_id.currency_id or self.env.company.currency_id
        return res

    @api.model
    def _default_account_id(self):
        # for multi-company company = self.env.company
        # company = self.env.user.company_id
        company = self.env.company
        res = company.advance_account_id  or False
        return res



    def get_count(self):
        for obj in self:
            clear_count = 0
            clear = obj.env['account.advance.clear'].search([('advance_id','=',obj.id)])
            for aucs in clear:
                clear_count += 1
            obj.clear_count = clear_count



    @api.depends('employee_id')
    def _get_info(self):
        for obj in self:
            obj.branch_id = obj.department_id = False
            if obj.employee_id:
                if obj.employee_id.user_id :
                    user_id = obj.employee_id.user_id
                    obj.branch_id = user_id.branch_ids[0].id if user_id.branch_ids else False
                if obj.employee_id.department_id :

                    obj.department_id = obj.employee_id.department_id.id



    employee_id = fields.Many2one('hr.employee', 'Employee', index=True, default=lambda self: self.env.user.employee_id ,track_visibility='always' )
    branch_id = fields.Many2one('res.branch',string="Branch", readonly=True , compute= '_get_info' ,store=True,tracking=5)
    department_id = fields.Many2one('hr.department',string="Department", readonly=True , compute= '_get_info' ,store=True,tracking=5)





    # Fields


    # employee_id = fields.Many2one('hr.employee', 'Employee', index=True, **_REQUIRED,track_visibility='onchange')
    # branch_id = fields.Many2one('res.branch', related='employee_id.branch_id', string="Branch", readonly=True,store=True ,track_visibility='always')
    # department_id = fields.Many2one('hr.department', related='employee_id.department_id', string="Department", readonly=True,store=True ,track_visibility='always')



    name = fields.Char('Number', copy=False, default=lambda x: _('New'), index=True, readonly=True )
    date = fields.Date('Date', copy=False, index=True, default=fields.Date.context_today, **_REQUIRED)
    date_due = fields.Date('Due Date', copy=False, index=True, default=fields.Date.context_today, **_REQUIRED)
    advance_request_id = fields.Many2one('account.advance.request', string='Reference', index=True)
    origin = fields.Char('Source', copy=False, help="Reference of the document that generated this document.", **_OPTIONAL)
    description = fields.Char('Description', copy=False, **_OPTIONAL)
    ref = fields.Char(string='Reference', **_OPTIONAL)
    notes = fields.Text(string='Notes', **_OPTIONAL)
    
    # for multi-company company = self.env.company
    # company_id = fields.Many2one('res.company', 'Company', index=True,default=lambda self: self.env.user.company_id, **_REQUIRED)
    company_id = fields.Many2one('res.company', 'Company', index=True,default=lambda self: self.env.company, **_REQUIRED)
    journal_id = fields.Many2one('account.journal', 'Journal',index=True,related='company_id.advance_journal_id', **_REQUIRED)
    # account_id = fields.Many2one('account.account', 'Advance Account',index=True, related='company_id.advance_account_id',domain=[('deprecated', '=', False)], **_OPTIONAL)
    account_id = fields.Many2one('account.account', string='Advance Account',index=True, domain=[('deprecated', '=', False)], **_OPTIONAL ,default=_default_account_id)

    move_id = fields.Many2one('account.move', string='Journal Entry',
        readonly=True, index=True, ondelete='restrict', copy=False,
        help="Link to the automatically generated Journal Items.")
    move_name = fields.Char(string='Journal Entry Name', readonly=False,
        default=False, copy=False,
        help="Technical field holding the number given to the invoice, automatically set when the invoice is validated then stored to set the same number again if the invoice is cancelled, set to draft and re-validated.")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Waiting for Clear'),
        ('done', 'Cleared'),
        ('cancel', 'Cancelled')], string='State',
        copy=False, default='draft', track_visibility='onchange', index=True)
    amount_untaxed_signed = fields.Monetary(string='Untaxed Amount in Company Currency', currency_field='company_currency_id',
        store=True, readonly=True, compute='_compute_amount')
    amount_total_signed = fields.Monetary(string='Total in Invoice Currency', currency_field='currency_id',
        store=True, readonly=True, compute='_compute_amount',
        help="Total amount in the currency of the invoice, negative for credit notes.")
    amount_total_company_signed = fields.Monetary(string='Total in Company Currency', currency_field='company_currency_id',
        store=True, readonly=True, compute='_compute_amount',
        help="Total amount in the currency of the company, negative for credit notes.")
    currency_id = fields.Many2one('res.currency', string='Currency',
        required=True, readonly=True, states={'draft': [('readonly', False)]},
        default=_default_currency, track_visibility='always')
    company_currency_id = fields.Many2one('res.currency', related='company_id.currency_id', string="Company Currency", readonly=True,index=True)
    currency_rate = fields.Float("Exchange Rate", readonly=True, states={'draft': [('readonly', False)]}, digits=(12, 6))
    currency_rate_date = fields.Date("Exchange Rate Date", readonly=True, states={'draft': [('readonly', False)]})

    clear_ids = fields.One2many('account.advance.clear', 'advance_id', string='Advance Clear')
    lines = fields.One2many('account.advance.line', 'advance_id', ondelete='cascade', string='Lines' ,copy=True)
    amount_total = fields.Monetary(string='Total', store=True, readonly=True, compute='_compute_amount')
    amount_remaining = fields.Monetary(string='Remaining', readonly=True, compute='_compute_amount_clear')
    amount_clear = fields.Monetary(string='Clear', readonly=True,compute='_compute_amount_clear')
    cash_moves = fields.One2many('account.cash.move', 'advance_id', string='Cash',copy=True)
    cheques = fields.One2many('account.cheque', 'advance_id', string='Cheques',copy=True)
    bank_moves = fields.One2many('account.bank.move', 'advance_id', string='Transfer',copy=True)
    # # credit_cards = fields.One2many('account.credit.card', 'advance_id', string='Credit Cards',copy=True)

    paid_cash = fields.Monetary(string='Paid Cash', store=True, readonly=True, compute='_paid_amount', track_visibility='onchange')
    paid_cheque = fields.Monetary(string='Paid Cheque', store=True, readonly=True, compute='_paid_amount', track_visibility='onchange')
    paid_transfer = fields.Monetary(string='Paid Transfer', store=True, readonly=True, compute='_paid_amount', track_visibility='onchange')
    paid_credit_card = fields.Monetary(string='Paid Credit Card', store=True, readonly=True, compute='_paid_amount', track_visibility='onchange')
    paid_total = fields.Monetary(string='Paid Total', store=True, readonly=True, compute='_paid_amount', track_visibility='onchange')
    advance_clear_ids = fields.One2many('account.advance.clear', 'advance_id', string='Clearing')
    clear_count = fields.Integer("Count clear", compute="get_count", default=0)


    amount_pay = fields.Float(string='Amount', required=False, digits=dp.get_precision('Account'))



    batch_id = fields.Many2one(
        'account.advance.batch', string='Batch Advance', oldname="wave_id",
        states={'done': [('readonly', True)], 'cancel': [('readonly', True)]},
        help='Batch associated to this Advance', copy=False)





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

    
    def action_done(self):
        self.state = 'done'
        return True

    
    def action_cancel(self):
        if self.state not in 'draft':
            if self.state in 'confirmed':
                clearing = self.env['account.advance.clear'].search([('advance_id','=',self.id)])
                if clearing:
                    raise UserError(_('Not allow to cancel this document (%s)'%(self.name_get()[0][1])))
                #else:
                    #advance_r = self.env['account.advance.request'].search([('name','=',self.ref)])
                    #if advance_r:
                        #advance_r.update({'state':'draft'})
        self.update({'state':'cancel'})
        return True

    @api.model
    def create(self, vals):
        advance = super(AccountAdvance, self).create(vals)
        advance._set_sequence()
        for cash in advance.cash_moves:
            if cash.fund_id:
                max_amount = advance.env['account.petty.fund'].search([('id','=',cash.fund_id.id)])
                amt= advance._check_func(cash.fund_id,cash.amount,cash.type)
                if amt < 0:
                    raise UserError(_('Petty cash fund exceeding the maximum rate defined.::amt < 0'))
                if max_amount.max_amount < amt:
                    raise UserError(_("Petty cash fund exceeding the maximum rate defined.::max_amount(%d) < amt(%d)") % (max_amount.max_amount, amt))
        return advance

    
    def unlink(self):
        check = [(obj) for obj in self if obj.state not in ('draft') or obj.advance_request_id]
        newbie = [(obj) for obj in self if obj.state =='draft' and  not obj.advance_request_id]
        if check:
            raise UserError(_('You cannot delete. You must cancel only.'))
        elif newbie:
            self.lines.unlink()
            return super(AccountAdvance, self).unlink()
        else:
            raise UserError(_('You cannot delete. Reference not null.'))

    
    def button_posted(self):
        self.action_move_create()
        # self.action_confirmed()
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
        # date_today = fields.Date.today()# datetime.now().strftime("%Y-%m-%d")
        date_today = self.env.context.get('accounting_date') or fields.Date.context_today(self)
        for obj in self:
            if obj.state=='cancel':
                continue
            if self.state in 'done':
                advance = self.env['account.advance.clear'].search([('advance_id','=',self.id)])
                if advance.advance_id:
                    if advance.state in 'posted':
                        raise UserError(_('Not allow to cancel this document (%s)  Already Clear'%(self.name_get()[0][1])))
                    elif advance.state in 'draft':
                        advance.state = 'canceled'


            if len(obj.cash_moves) > 0:
                obj.cash_moves.unlink()
            if len(obj.cheques) > 0:
                obj.cheques.unlink()
            if len(obj.bank_moves) > 0:
                obj.bank_moves.unlink()
            move = obj.move_id
            if move:
                # if move.state=='posted':
                #     move_obj.reverse_moves(date_today,move.journal_id)
                # else:
                #     move_obj.action_reset(date_today,move.journal_id)
              
                if move.state == 'posted':
        
                    move._reverse_moves([{'ref': _('Reversal of %s') % obj.name}], cancel=True)
                elif move.state == 'draft':
                    move.button_cancel()
                else:
                    raise UserError(_('You cannot cancel the Journal Move in the current state!'))   


        self.action_cancel()
        return True

    
    def _get_sequence_event(self):
        config_obj = self.env['account.advance.config']
        config_ids = config_obj.search([], order="id desc")
        config_id = config_ids and config_ids[0] or False

        if not config_id:
            raise osv.except_osv(_("Configuration Error"), _("Missing Advance Config \n You must create setting at Configuration Advance System"))

        if config_id:
            config = config_obj.browse(config_id)
            sequence_event = config.sequence_event
        return sequence_event

    
    def _set_sequence(self):
        for obj in self:
            company_id=obj.company_id.id
            context.update({'company_id':company_id,'process_date':obj.date})
            if not obj.name or obj.name=="/":
                name=self.env["ir.sequence"].get("account.advance")
                obj.write({"name":name})
        return True

    
    def _check_func(self, fund_id,amount,_type):
        amt=0.0
        fund_move = self.env["account.cash.move"].search([('fund_id','=',fund_id.id)])
        
        if fund_id.initial > 0:
            amt += fund_id.initial

        for move in fund_move:
            if move.state!="posted":
                continue
            if move.type=='in':
                amt += move.amount
            elif move.type=='out':
                amt -= move.amount
        if _type == 'in':
            amt += amount
        elif _type=='out':
            amt -= amount
        if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
            #currency_rate = self.currency_rate
            amt = self._convert_amount(amt)# * currency_rate
        return amt


    
    def action_unmove_create(self,branch = False):
        account_name =''
        if not self.batch_id:
           return
        batch = self.batch_id
        if not account_name:
            seq = batch.journal_id.sequence_id.code
            sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
            sequence_id = sequence_id and sequence_id[0] or False
            if sequence_id:
                name = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
            else:
                raise UserError(_('Please set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
            account_name = name


        diff_currency = self.currency_id != batch.company_id.currency_id

        #add fields Referent by model and id
        aref = 'account.advance,%s'%(self.id)
        for obj in self:
            department = obj.employee_id.department_id
            vals={
                "name": account_name,
                "ref": obj.name,
                "journal_id": obj.journal_id.id,
                "date": obj.date,
                'currency_id': obj.currency_id.id,
                'company_id':obj.company_id.id,
                'state':'posted',
                "origin": obj.name,
                "aref":aref,
                'line_ids': [],
                'department_id': department and department.id or False,
                'branch_id': branch and branch.id or False,
            }

            #credit CR accrual  bank
            amount = self._convert_amount(self.amount_total)
            lines_vals={
                "account_id": batch.default_account_id.id,
                "amount_currency":diff_currency and self.amount_total * -1,
                "currency_id": self.currency_id.id,
                "debit": 0.0,
                "credit": amount,
                "name": obj.employee_id and _("Accrual Advance payment for ")+obj.employee_id.name or obj.name,
                "date": obj.date,
            }
            vals['line_ids'].append((0, 0, lines_vals))
            #if cash.fund_id:
            # cash.update({"state":"posted"})

            ##debit
            amount_de = self._convert_amount(self.amount_total)
            lines_vals={
                "account_id": self.account_id.id,
                "amount_currency":diff_currency and self.amount_total,
                "currency_id": self.currency_id.id,
                "debit": amount_de,
                "credit": 0.0,
                "name": obj.employee_id and _("Advance payment for ")+obj.employee_id.name or obj.name,
                "date": obj.date,
            }
            vals['line_ids'].append((0, 0, lines_vals))
            move_id=self.env["account.move"].create(vals)
            self.update({"state":"confirmed",
                         "move_id": move_id.id,
                         'move_name': move_id.name,
                       
            })
        return True





    # ----------------------------------------
    # Business
    # ----------------------------------------

        # def _prepare_move_values(self):

        #     self.ensure_one()
        #     journal = self.sheet_id.bank_journal_id if self.payment_mode == 'company_account' else self.sheet_id.journal_id
        #     account_date = self.sheet_id.accounting_date or self.date
        #     move_values = {
        #         'journal_id': journal.id,
        #         'company_id': self.sheet_id.company_id.id,
        #         'date': account_date,
        #         'ref': self.sheet_id.name,
        #         # force the name to the default value, to avoid an eventual 'default_name' in the context
        #         # to set it to '' which cause no number to be given to the account.move when posted.
        #         'name': '/',
        #     }
        #     return move_values



    
    def action_move_create(self):
        account_name ='/'
        if not self:
           return
        # comment  งดสร้างเลขเอกสารซ้ำซ้อน  18-02-2565
        # # # # # # # if not account_name:
        # # # # # # #     seq = self.journal_id.sequence_id.code
        # # # # # # #     sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
        # # # # # # #     # raise UserError(_('Please set %s ') % ( sequence_id ,))
        # # # # # # #     sequence_id = sequence_id and sequence_id[0] or False
        # # # # # # #     if sequence_id:
        # # # # # # #         name = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
        # # # # # # #     else:
        # # # # # # #         raise UserError(_('Please set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
        # # # # # # #     account_name = name

        #currency_rate = 1.0
        #if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
             #currency_rate = self.currency_rate
        
        #add fields Referent by model and id
        aref = 'account.advance,%s'%(self.id)
        # raise UserError(_('Pleasessssss set %s ') % ( account_name ,))
        
        for obj in self:
            diff_currency = obj.currency_id != obj.company_id.currency_id
            # raise UserError(_('Please set %s   %s ') % ( obj.currency_id ,obj.company_id.currency_id,))
            vals={
                "name": account_name,
                "ref": obj.name,
                "journal_id": obj.journal_id.id,
                "date": obj.date,
                'currency_id': obj.currency_id.id,
                'company_id':obj.company_id.id,
                
                # 'state':'posted',
                "origin": obj.name,
                'branch_id':obj.branch_id and obj.branch_id.id or False,
                'department_id':obj.department_id and obj.department_id.id or False,
                # "aref":aref,
                'line_ids': [],
            }

            # cash payments
            for cash in obj.cash_moves:
                if cash.fund_id:
                    max_amount = obj.env['account.petty.fund'].search([('id','=',cash.fund_id.id)])
                    amt= obj._check_func(cash.fund_id,cash.amount,cash.type)
                    if amt < 0:
                        raise UserError(_('Petty cash fund exceeding the maximum rate defined. :: amt < 0'))
                    if max_amount.max_amount < amt:
                        raise UserError(_("Petty cash fund exceeding the maximum rate defined.::max_amount(%d) < amt(%d)") % (max_amount.max_amount, amt))

                #credit
                amount = obj._convert_amount(cash.amount)
                lines_vals={
                    "account_id": cash.account_id.id,
                    "amount_currency":diff_currency and cash.amount * -1 or 0.0,
                    "currency_id": obj.currency_id.id,
                    'company_currency_id': obj.company_id.currency_id.id,
                    "debit": 0.0,
                    "credit": amount,
                    "name": obj.employee_id and _("Advance payment for ")+obj.employee_id.name or obj.name,
                    "date": obj.date,

                    'branch_id':obj.branch_id and obj.branch_id.id or False,
                    'department_id':obj.department_id and obj.department_id.id or False,
                }
                vals['line_ids'].append((0, 0, lines_vals))
                #if cash.fund_id:
                cash.update({"state":"posted"})


            # # # # for card in obj.credit_cards:
            # # # #     #credit
            # # # #     amount = obj._convert_amount(card.amount)
            # # # #     lines_vals={
            # # # #         "account_id": card.account_id.id,
            # # # #         "amount_currency":diff_currency and card.amount * -1 or 0.0,
            # # # #         "currency_id": obj.currency_id.id,
            # # # #         'company_currency_id': obj.company_id.currency_id.id,
            # # # #         "debit": 0.0,
            # # # #         "credit": amount,
            # # # #         "name": obj.employee_id and _("Advance payment for ")+obj.employee_id.name or obj.name,
            # # # #         "date": obj.date,

            # # # #         'branch_id':obj.branch_id and obj.branch_id.id or False,
            # # # #         'department_id':obj.department_id and obj.department_id.id or False,
            # # # #     }
            # # # #     vals['line_ids'].append((0, 0, lines_vals))
            # # # #     card.update({"name":obj.name})
            # bank transfers
            for trans in obj.bank_moves:
                #credit
                amount = obj._convert_amount(trans.amount+trans.fee_amount)
                lines_vals={
                    "account_id": trans.account_id.id,
                    "amount_currency": diff_currency and trans.amount+(trans.fee_amount or 0.0) * -1 or 0.0,
                    "currency_id": obj.currency_id.id,
                    'company_currency_id': obj.company_id.currency_id.id,
                    "debit": 0.0,
                    "credit": amount,
                    "name": obj.employee_id and _("Advance payment for ")+obj.employee_id.name or obj.name,
                    "date": obj.date,
                    "advance_id": obj.id,

                    'branch_id': obj.branch_id and obj.branch_id.id or False,
                    'department_id':obj.department_id and obj.department_id.id or False,
                }
                vals['line_ids'].append((0, 0, lines_vals))
            # cheque payments
            for cq in obj.cheques:
                #credit
                amount = self._convert_amount(cq.amount)
                lines_vals={
                    "account_id": cq.account_id.id,
                    "amount_currency":diff_currency and cq.amount * -1 or 0.0,
                    "currency_id": self.currency_id.id,
                    'company_currency_id': self.company_id.currency_id.id,
                    "debit": 0.0,
                    "credit": amount,
                    "name": obj.employee_id and _("Advance payment for ")+obj.employee_id.name or obj.name,
                    "date": obj.date,


                    'branch_id':obj.branch_id and obj.branch_id.id or False,
                    'department_id':obj.department_id and obj.department_id.id or False,
                }
                vals['line_ids'].append((0, 0, lines_vals))
                cq.update({'name': obj.name})

            ##debit
            amount_de = self._convert_amount(self.amount_total)
            lines_vals={
                "account_id": obj.account_id.id,
                "amount_currency":diff_currency and self.amount_total or 0.0,
                "currency_id": obj.currency_id.id,
                'company_currency_id': obj.company_id.currency_id.id,
                "debit": amount_de,
                "credit": 0.0,
                "name": obj.employee_id and _("Advance payment for ")+obj.employee_id.name or obj.name,
                "date": obj.date,

                'branch_id':obj.branch_id and obj.branch_id.id or False,
                'department_id':obj.department_id and obj.department_id.id or False,
            }
            vals['line_ids'].append((0, 0, lines_vals))


            move_obj = self.env['account.move'].with_context(check_move_validity=True)
            move_id=move_obj.create(vals)
            
            if self.cash_moves:
                self.cash_moves.update({"state":"posted",'move_id':move_id.id})
            # # # # if self.credit_cards:
            # # # #     self.credit_cards.update({'move_id':move_id.id})
            if self.bank_moves:
                self.bank_moves.update({'move_id':move_id.id})
            if self.cheques:
                self.cheques.update({'move_id':move_id.id})

            move_id.post()  #ระบบจะสร้าง move sequence ให้ที่นี่
            self.update({"state":"confirmed",
                         "move_id": move_id.id,
                         'move_name': move_id.name,
            })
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
        for advance in self:
            # currency_id = advance.currency_id.with_context(date=advance.date,type= 'purchase',rate = advance.currency_rate)
            # diff_balance = self.currency_id._convert(diff_amount_currency, self.company_id.currency_id, self.company_id, self.date)
            currency_id = advance.currency_id.with_context(date=advance.date)
            return currency_id.compute(amount, advance.company_id.currency_id)




    
    def preview_move_create(self):
        account_name =''
        if not self:
           return

        account_name = '/'

        #currency_rate = 1.0
        #if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
             #currency_rate = self.currency_rate
        diff_currency = self.currency_id != self.company_id.currency_id

        for obj in self:
            #company_id=obj.company_id.id
            vals={
                "name": account_name,
                "ref": obj.name,
                "journal_id": obj.journal_id.id,
                "date": obj.date,
                'currency_id': obj.currency_id.id,
                'company_id':obj.company_id.id,
                'state':'posted',
                "advance_id": obj.id,
                #"origin": obj.name,
                'line_ids': [],
            }

            # cash payments
            for cash in obj.cash_moves:
                if cash.fund_id:
                    max_amount = obj.env['account.petty.fund'].search([('id','=',cash.fund_id.id)])
                    amt= obj._check_func(cash.fund_id,cash.amount,cash.type)
                    if amt < 0:
                        raise UserError(_('Petty cash fund exceeding the maximum rate defined.:: amt < 0'))
                    if max_amount.max_amount < amt:
                        # raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                        raise UserError(_("Petty cash fund exceeding the maximum rate defined.::max_amount(%d) < amt(%d)") % (max_amount.max_amount, amt))
                #credit
                amount = self._convert_amount(cash.amount)
                lines_vals={
                    "account_id": cash.account_id.id,
                    "amount_currency":diff_currency and cash.amount * -1,
                    "currency_id": self.currency_id.id,
                    "debit": 0.0,
                    "advance_id": obj.id,
                    "credit": amount,
                    "name": obj.employee_id and _("Advance payment for ")+obj.employee_id.name or obj.name,
                    "date": obj.date,
                }
                vals['line_ids'].append((0, 0, lines_vals))


            # # # # # for card in obj.credit_cards:
            # # # # #     amount = self._convert_amount(card.amount)
            # # # # #     #credit
            # # # # #     lines_vals={
            # # # # #         "account_id": card.account_id.id,
            # # # # #         "amount_currency":diff_currency and card.amount * -1,
            # # # # #         "currency_id": self.currency_id.id,
            # # # # #         "advance_id": obj.id,
            # # # # #         "debit": 0.0,
            # # # # #         "credit": amount,
            # # # # #         "name": obj.employee_id and _("Advance payment for ")+obj.employee_id.name or obj.name,
            # # # # #         "date": obj.date,
            # # # # #     }
            # # # # #     vals['line_ids'].append((0, 0, lines_vals))

            # bank transfers
            for trans in obj.bank_moves:
                amount = self._convert_amount(trans.amount+trans.fee_amount)
                #credit
                lines_vals={
                    "account_id": trans.account_id.id,
                    "amount_currency": diff_currency and trans.amount+(trans.fee_amount or 0.0) * -1,
                    "currency_id": self.currency_id.id,
                    "advance_id": obj.id,
                    "debit": 0.0,
                    "credit": amount,
                    #"credit":round((trans.amount+(trans.fee_amount or 0.0))*currency_rate,2),
                    "name": obj.employee_id and _("Advance payment for ")+obj.employee_id.name or obj.name,
                    "date": obj.date,
                }
                vals['line_ids'].append((0, 0, lines_vals))
            # cheque payments
            for cq in obj.cheques:
                #credit
                amount = self._convert_amount(cq.amount)
                lines_vals={
                    "account_id": cq.account_id.id,
                    "amount_currency":diff_currency and cq.amount * -1,
                    "currency_id": self.currency_id.id,
                    "advance_id": obj.id,
                    "debit": 0.0,
                    "credit":amount,
                    "name": obj.employee_id and _("Advance payment for ")+obj.employee_id.name or obj.name,
                    "date": obj.date,
                }
                vals['line_ids'].append((0, 0, lines_vals))

            ##debit
            amount_de = self._convert_amount(obj.amount_total)
            lines_vals={
                "account_id": self.account_id.id,
                "amount_currency":diff_currency and self.amount_total,
                "currency_id": self.currency_id.id,
                "advance_id": obj.id,
                "debit": amount_de,
                #"debit": round(self.amount_total*currency_rate,2),
                "credit": 0.0,
                "name": obj.employee_id and _("Advance payment for ")+obj.employee_id.name or obj.name,
                "date": obj.date,
            }
            vals['line_ids'].append((0, 0, lines_vals))
            self.env["account.move.preview"].create(vals)
        return True

    
    def button_preview(self):
        if not self.id:
            raise UserError(_('You cannot data.'))
        else:
            move_preview = self.env['account.move.preview'].search([('advance_id','=',self.id)])
            move_preview_line = self.env['account.move.preview.lines'].search([('advance_id','=',self.id)])

            if not move_preview_line:
                self.preview_move_create()
            else:
                move_preview.unlink()
                move_preview_line.unlink()
                self.preview_move_create()
        return {
            'name': _('Preview Journal Entries'),
            'view_type': 'form',
            'view_mode': 'tree',
            'res_model': 'account.move.preview.lines',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'target':"new",
            'context':"{'action_id':active_id}",
            'domain': [('advance_id', '=', self.id)],
        }

    
    def button_get_clear(self):
        return {
            'name': _('Clearing'),
            'view_type': 'form',
            'view_mode': 'tree,form',
            'res_model': 'account.advance.clear',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'domain': [('advance_id', '=', self.id)],
        }


    def _set_sequence(self):
        if not self:
           return

        if not self.name or str(self.name).lower() in ('new', '/', False):
            seq = 'account.advance'
            sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
            sequence_id = sequence_id and sequence_id[0] or False
            if sequence_id:
                name = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
            else:
                raise UserError(_('Please set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
            self.name = name
        return True

    @api.depends('name', 'amount_total')
    def name_get(self):
        result = []
        for obj in self:
            name = '%s [%d%s]' %  (obj.name or '-' ,  obj.amount_total, obj.currency_id.name,)
            result.append((obj.id, name))
        return result


class AccountAdvanceLine(models.Model):
    _name = "account.advance.line"

    advance_id = fields.Many2one('account.advance', 'Advance', required=True,index=True)
    name = fields.Char('Description', required=True,index=True)
    amount = fields.Monetary(string="Amount", required=True)
    analytic_account_id = fields.Many2one('account.analytic.account', 'Analytic Account',index=True)
    currency_id = fields.Many2one('res.currency', related='advance_id.currency_id', store=True, related_sudo=False,index=True)
    company_currency_id = fields.Many2one('res.currency', related='advance_id.company_currency_id', readonly=True, related_sudo=False,index=True)
    currency_id = fields.Many2one('res.currency', string='Currency', required=False,related='advance_id.currency_id',index=True)





    # 
    # def _prepare_advance_clear_line(self, name, product_qty=0.0, price_unit=0.0, taxes_ids=False):
    #     self.ensure_one()
    #     advance = self.advance_id
    #     return {
    #         'name': name,
    #         'product_id': self.product_id.id,
    #         'product_uom': self.product_id.uom_po_id.id,
    #         'product_qty': product_qty,
    #         'price_unit': price_unit,
    #         'taxes_id': [(6, 0, taxes_ids)],
    #         'date_planned': requisition.schedule_date or fields.Date.today(),
    #         'account_analytic_id': self.account_analytic_id.id,
    #         'move_dest_ids': self.move_dest_id and [(4, self.move_dest_id.id)] or []
    #     }

    # advance_clear_id = fields.Many2one('account.advance.clear', 'Advance', required=True,index=True)
    # name = fields.Char('Description', required=True,index=True)
    # account_id = fields.Many2one('account.account', 'Account',required=True,domain=[('deprecated', '=', False)],index=True)
    # analytic_account_id = fields.Many2one('account.analytic.account', 'Analytic Account')
    # amount = fields.Monetary(string="Amount", required=True)
    # have_receipt =fields.Boolean('Receipt',help="HAVE RECEIPT",default = True)
    # partial_type =fields.Boolean('Partial',help="HAVE PARTIAL")
    # type_tax = fields.Char("type tax",compute ="_type_tax")
    # type_wht = fields.Char("type wht",compute ="_type_wht")
    # taxes = fields.Many2many('account.tax', string='Taxes', domain=['|', ('active', '=', False), ('active', '=', True)])
    # amount_untaxed = fields.Monetary(compute = '_get_amount_untaxed',string="Untaxed Amount" ,store = True)
    # tax_amount = fields.Float(compute = '_get_amount_untaxed',string="Untaxed Amount",store = True)
    # wht_amount = fields.Float(compute = '_get_amount_untaxed',string="Untaxed Amount",store = True)
    # product_id = fields.Many2one("product.product","Product",index=True)
    # currency_id = fields.Many2one('res.currency', string='Currency', required=False, related='advance_clear_id.currency_id',index=True)
