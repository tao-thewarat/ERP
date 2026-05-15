# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError

class AccountAdvanceRequest(models.Model):
    _name = "account.advance.request"
    _description = 'Advance Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = "date desc, name desc"

    name = fields.Char(string='Number', copy=False, default='/', readonly=True, index=True)
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today, tracking=True)
    
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, index=True, tracking=True)
    department_id = fields.Many2one('hr.department', string='Department', compute='_compute_department', store=True, readonly=False)
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', string='Currency', required=True, default=lambda self: self.env.company.currency_id)
    
    # One2many: ต้องมีฟิลด์ advance_request_id ในโมเดล account.advance
    advance_ids = fields.One2many('account.advance', 'advance_request_id', string='Advances')
    
    # ส่วนของรายการคำขอ (Lines)
    request_line_ids = fields.One2many('account.advance.request.line', 'advance_request_id', string='Request Lines', copy=True)
    
    amount_total = fields.Monetary(string='Total Amount', compute='_compute_amount', store=True, currency_field='currency_id')
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('approved', 'Approved'),
        ('cancel', 'Cancelled')], string='Status', default='draft', index=True, tracking=True)

    advance_count = fields.Integer(compute='_compute_advance_count')

    @api.depends('employee_id')
    def _compute_department(self):
        for reg in self:
            if reg.employee_id:
                reg.department_id = reg.employee_id.department_id
    
    @api.depends('request_line_ids.amount')
    def _compute_amount(self):
        for request in self:
            request.amount_total = sum(line.amount for line in request.request_line_ids)

    def _compute_advance_count(self):
        for request in self:
            request.advance_count = len(request.advance_ids)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                vals['name'] = self.env['ir.sequence'].next_by_code('account.advance.request') or '/'
        return super().create(vals_list)

    def action_confirm(self):
        self.write({'state': 'confirmed'})

    def action_approve(self):
        self.write({'state': 'approved'})

    def action_view_advance(self):
        self.ensure_one()
        return {
            'name': _('Advances'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.advance',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', self.advance_ids.ids)],
            'context': {'default_advance_request_id': self.id}
        }

class AccountAdvanceRequestLine(models.Model):
    _name = "account.advance.request.line"
    _description = "Advance Request Line"

    advance_request_id = fields.Many2one('account.advance.request', string='Advance Request', ondelete='cascade', index=True)
    name = fields.Char(string='Description', required=True)
    amount = fields.Monetary(string="Amount", required=True)
    currency_id = fields.Many2one('res.currency', related='advance_request_id.currency_id')
    analytic_account_id = fields.Many2one('account.analytic.account', string='Analytic Account')