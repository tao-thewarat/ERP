# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import RedirectWarning, UserError, ValidationError


class AccountAdvanceRequest(models.Model):
    _name = "account.advance.request"
    _description = 'Advance Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = "id desc,name desc"

    _CONTROL_STATE={"draft":[("readonly",False)]}
    _REQUIRED = {'required': True, 'readonly': True, 'states': {'draft': [('readonly', False)]}}
    _OPTIONAL = {'required': False, 'readonly': True, 'states': {'draft': [('readonly', False)]}}

    
    @api.depends('lines', 'company_id', 'date')
    def _compute_amount(self):
        self.amount_total = sum(line.amount for line in self.lines)

    @api.returns('self')
    def _default_department(self):
        return self.env['hr.employee'].sudo().search([('user_id', '=', self.env.uid)], limit=1).department_id


    def get_count(self):
        for obj in self:
            advance_count = 0
            advance = obj.env['account.advance'].search([('advance_request_id','=',obj.id)])
            for aucs in advance:
                advance_count += 1
            obj.advance_count = advance_count


    # # @api.depends('employee_id')
    # # def _get_info(self):
    # #     for obj in self:
    # #         obj.branch_id = obj.department_id = False
    # #         if obj.employee_id:
    # #             user = obj.employee_id.user_id
    # #             if user and user.branch_ids:

    # #                 branch_ids = user.branch_ids.filtered(lambda a: a.company_id == self.company_id)
    # #                 obj.branch_id = branch_ids[0].id if branch_ids else False
    # #             if obj.employee_id.companies and obj.employee_id.department_ids :
    # #                 department_ids = obj.employee_id.department_ids 
    # #                 obj.department_id = self.env['hr.department'].search([('id', 'in', department_ids.ids), ('company_id', '=', self.env.company.id)], limit=1)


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


    employee_id = fields.Many2one('hr.employee', 'Employee', index=True, default=lambda self: self.env.user.employee_id ,track_visibility='always' )
    branch_id = fields.Many2one('res.branch',string="Branch", readonly=True , compute= '_get_info' ,store=True,tracking=5)
    department_id = fields.Many2one('hr.department',string="Department", readonly=True , compute= '_get_info' ,store=True,tracking=5)







    # employee_id = fields.Many2one('hr.employee', 'Employee', index=True, **_REQUIRED,track_visibility='always')
    # branch_id = fields.Many2one('res.branch', related='employee_id.branch_id', string="Branch", readonly=True,store=True ,track_visibility='always')
    # department_id = fields.Many2one('hr.department', related='employee_id.department_id', string="Department", readonly=True,store=True ,track_visibility='always')




    name = fields.Char('Number', copy=False, default=lambda x: _('New'), index=True, readonly=True )
    date = fields.Date('Date', copy=False, index=True, default=fields.Date.context_today, **_REQUIRED)
    date_request = fields.Date('Request Date', copy=False, index=True, default=fields.Date.context_today, **_REQUIRED)
    date_due = fields.Date('Due Date', copy=False, index=True, default=fields.Date.context_today, **_REQUIRED)
    description = fields.Char('Description', copy=False, **_OPTIONAL)
    notes = fields.Text(string='Notes', **_OPTIONAL)
    # employee_id = fields.Many2one('hr.employee', 'Employee', index=True, **_REQUIRED ,track_visibility='onchange')
    # branch_id = fields.Many2one('res.branch', related='employee_id.branch_id', string="Branch", readonly=True,store=True ,track_visibility='always')
    
    # for multi-company company = self.env.company
    # company_id = fields.Many2one('res.company', 'Company', default=lambda self:  self.env.user.company_id, index=True, **_REQUIRED)
    company_id = fields.Many2one('res.company', 'Company', default=lambda self:  self.env.company, index=True, **_REQUIRED)
    # department_id = fields.Many2one('hr.department', 'Department', default= _default_department,track_visibility='always')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submit', 'Waiting For Approved'),
        ('approved', 'Approved'),
        ('cancel', 'Cancelled')], string='State',
        copy=False, default='draft', track_visibility='onchange', index=True)
#    currency_id = fields.Many2one('res.currency', string='Currency',
#        required=True, readonly=True, states={'draft': [('readonly', False)]},
#        track_visibility='always')
    lines = fields.One2many('account.advance.request.line', 'advance_request_id', string='Lines')
    amount_total = fields.Monetary(string='Total', store=True, readonly=True, compute='_compute_amount' ,track_visibility='always')
    advance_id =fields.One2many('account.advance', 'ref', string='Advance')
    # for multi-company company = self.env.company
    # currency_id = fields.Many2one('res.currency', string='Currency', index=True,
        # required=True, readonly=True, states={'draft': [('readonly', False)]},
        # default=lambda self: self.env.user.company_id.currency_id, track_visibility='always')
    currency_id = fields.Many2one('res.currency', string='Currency', index=True,
        required=True, readonly=True, states={'draft': [('readonly', False)]},
        default=lambda self: self.env.company.currency_id, track_visibility='always')
    company_currency_id = fields.Many2one('res.currency', related='company_id.currency_id', string="Company Currency", readonly=True,index=True)
    currency_rate = fields.Float("Exchange Rate", readonly=True, states={'draft': [('readonly', False)]}, digits=(12, 6))
    currency_rate_date = fields.Date("Exchange Rate Date", readonly=True, states={'draft': [('readonly', False)]})
    advance_ids = fields.One2many('account.advance', 'advance_request_id', string='Advance')
    advance_count = fields.Integer("Count Advance", compute="get_count", default=0)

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

    
    def action_cancel(self):
        if self.state not in 'draft':
            if self.state in 'approved':
                advance = self.env['account.advance'].search([('ref','=',self.name)])
                if advance:
                    if advance.state == 'draft':
                        for obj in advance:
                            advance.update({'state':'cancel'})
                            # Delete non-manual tax lines
                            #self._cr.execute("DELETE FROM account_advance_line WHERE advance_id=%s ", (obj.id,))
                            #self._cr.execute("DELETE FROM account_advance WHERE id=%s ", (obj.id,))
                    elif advance.state == 'confirmed':
                        raise UserError(_('Not allow to cancel this document (%s)'%(self.name_get()[0][1])))
                    elif advance.state == 'done':
                        raise UserError(_('Not allow to cancel this document (%s)'%(self.name_get()[0][1])))
        self.update({'state':'cancel'})
        return True

    
    def button_get_advance(self):
        return {
            'name': _('Advance'),
            'view_type': 'form',
            'view_mode': 'tree,form',
            'res_model': 'account.advance',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'domain': [('id', 'in', self.advance_ids.ids)],
        }

        return True

    
    def button_validate(self):
        self.update({'state':'approved'})
        self._create_account_advance()
        return True

    
    def button_submit(self):
        self.update({'state':'submit'})
        return True

    @api.model
    def create(self, vals):
        advance = super(AccountAdvanceRequest, self).create(vals)
        advance._set_sequence()
        return advance

    
    def unlink(self):
        check = [(obj) for obj in self if obj.state not in ('draft') or (obj.name and obj.name != '/')]
        if check:
            raise UserError(_('You cannot delete. You must cancel only.'))
        else:
            return super(AccountAdvanceRequest, self).unlink()

    
    def _create_account_advance(self):
        for obj in self:
            seq = 'account.advance'
            sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
            sequence_id = sequence_id and sequence_id[0] or False
            if sequence_id:
                advance_name = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
            else:
                raise UserError(_('Please set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))

            # raise UserError(_('Please set %s ||| %s' % (str(self.branch_id.id),str(self.department_id.id),)))
            vals = {
                'name': advance_name,
                'date': self.date,
                'date_due': self.date_due,
                'description': self.description,
                'notes': self.notes,
                'employee_id': self.employee_id.id,
                # new
                'branch_id': self.branch_id.id,
                'department_id': self.department_id.id,
                # new end 
                'company_id': self.company_id.id,
                'currency_rate': self.currency_rate,
                'currency_rate_date':  self.currency_rate_date,
                'currency_id': self.currency_id.id,
                'amount_total': self.amount_total,
                'ref': self.name,
                'advance_request_id': self.id,
                'lines': [],
            }
            for line in self.lines:
                line_vals = {'name': line.name,
                             'amount': line.amount,
                }
                vals['lines'].append((0, 0, line_vals))
            advance = self.env['account.advance'].create(vals)
            
            advance.update({'branch_id': self.branch_id.id,
                'department_id': self.department_id.id,})
            
        return advance


    def _set_sequence(self):
        if not self:
           return
        if not self.name or str(self.name).lower() in ('new', '/', False):
            seq = 'advance.request'
            sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
            sequence_id = sequence_id and sequence_id[0] or False
            if sequence_id:
                # seq_date = None
                # if self.date_request:
                #     seq_date = self.date_request
                name = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
            else:
                raise UserError(_('Please set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
            self.name = name
        return True

class AccountAdvanceRequestLine(models.Model):
    _name = "account.advance.request.line"

    advance_request_id = fields.Many2one('account.advance.request', 'Advance Request', required=True,index=True)
    name = fields.Char('Description', required=True)
    amount = fields.Monetary(string="Amount", required=True)
    analytic_account_id = fields.Many2one('account.analytic.account', 'Analytic Account',index=True)
    currency_id = fields.Many2one('res.currency', string='Currency',related='advance_request_id.currency_id' ,required=False,index=True)

