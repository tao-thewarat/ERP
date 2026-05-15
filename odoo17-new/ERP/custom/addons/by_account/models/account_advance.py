# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
import time

class AccountAdvanceBatch(models.Model):
    _name = "account.advance.batch"
    _description = "Batch Advance"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = "name desc"

    name = fields.Char(string='Batch Name', default='/', copy=False, required=True)
    user_id = fields.Many2one('res.users', "Responsible", tracking=True, default=lambda self: self.env.user)
    advance_ids = fields.One2many('account.advance', 'batch_id', string='Advances')
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirm'),
        ('waiting', 'Waiting Clear'),
        ('done', 'Done'),
        ('cancel', 'Cancelled')], default='draft', copy=False, tracking=True, required=True)

    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', string="Currency", store=True)
    
    amount = fields.Monetary(string='Total Amount', compute='_compute_amount', store=True, currency_field='currency_id')
    journal_id = fields.Many2one('account.journal', string='Journal', required=True, check_company=True)
    default_account_id = fields.Many2one('account.account', string='Account', domain=[('deprecated', '=', False)], check_company=True)
    
    move_id = fields.Many2one('account.move', string='Journal Entry', readonly=True, copy=False)
    partner_id = fields.Many2one('res.partner', string="Partner Employee", domain=[('employee', '=', True)], tracking=True)
    employee_id = fields.Many2one('hr.employee', 'Employee', tracking=True)
    
    @api.depends('advance_ids.amount_total')
    def _compute_amount(self):
        for batch in self:
            batch.amount = sum(batch.advance_ids.mapped('amount_total'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                vals['name'] = self.env['ir.sequence'].next_by_code('advance.batch') or '/'
        return super().create(vals_list)

    def create_payment_methode(self):
        for batch in self:
            for adv in batch.advance_ids:
                adv.action_unmove_create(batch.employee_id.branch_id if hasattr(batch.employee_id, 'branch_id') else False)
            batch.write({'state': 'done'})
        return True

class AccountAdvance(models.Model):
    _name = "account.advance"
    _description = 'Advance'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = "id desc"

    name = fields.Char('Number', copy=False, default='/', readonly=True, index=True)
    date = fields.Date('Date', default=fields.Date.context_today, required=True, tracking=True)
    date_due = fields.Date('Due Date', default=fields.Date.context_today, required=True)
    # เพิ่มฟิลด์นี้เพื่อให้ One2many ใน account.advance.request ใช้งานได้
    advance_request_id = fields.Many2one(
            'account.advance.request', 
            string='Advance Request', 
            ondelete='cascade', 
            index=True
        )
    employee_id = fields.Many2one('hr.employee', 'Employee', required=True, tracking=True)
    company_id = fields.Many2one('res.company', 'Company', required=True, default=lambda self: self.env.company)
    journal_id = fields.Many2one('account.journal', string='Journal', required=True, check_company=True)
    account_id = fields.Many2one('account.account', string='Advance Account', domain=[('deprecated', '=', False)], required=True)
    
    currency_id = fields.Many2one('res.currency', string='Currency', required=True, default=lambda self: self.env.company.currency_id)
    amount_total = fields.Monetary(string='Total', compute='_compute_amount', store=True)
    amount_remaining = fields.Monetary(string='Remaining', compute='_compute_amount_clear', store=True)
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Waiting for Clear'),
        ('done', 'Cleared'),
        ('cancel', 'Cancelled')], string='State', default='draft', tracking=True, index=True)

    lines = fields.One2many('account.advance.line', 'advance_id', string='Lines', copy=True)
    move_id = fields.Many2one('account.move', string='Journal Entry', readonly=True, copy=False)
    batch_id = fields.Many2one('account.advance.batch', string='Batch Advance', copy=False)

    @api.depends('lines.amount')
    def _compute_amount(self):
        for adv in self:
            adv.amount_total = sum(adv.lines.mapped('amount'))

    @api.depends('amount_total', 'state')
    def _compute_amount_clear(self):
        # จำลอง Logic การตัดยอด Clear (ควรปรับตามโมเดล account.advance.clear จริง)
        for adv in self:
            adv.amount_remaining = adv.amount_total 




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






    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                vals['name'] = self.env['ir.sequence'].next_by_code('account.advance') or '/'
        return super().create(vals_list)

    def action_move_create(self):
        self.ensure_one()
        move_vals = {
            'ref': self.name,
            'date': self.date,
            'journal_id': self.journal_id.id,
            'line_ids': [],
        }
        
        # Debit: Advance Account
        move_vals['line_ids'].append((0, 0, {
            'name': self.name,
            'account_id': self.account_id.id,
            'debit': self.amount_total,
            'credit': 0.0,
        }))
        
        # Credit: จะขึ้นอยู่กับ Payment method (ในที่นี้ทำเป็นตัวอย่าง Journal Default Account)
        move_vals['line_ids'].append((0, 0, {
            'name': self.name,
            'account_id': self.journal_id.default_account_id.id,
            'debit': 0.0,
            'credit': self.amount_total,
        }))
        
        move = self.env['account.move'].create(move_vals)
        move.action_post()
        self.write({'move_id': move.id, 'state': 'confirmed'})
        return True
    




class AccountAdvanceLine(models.Model):
    _name = "account.advance.line"
    _description = "Advance Line"

    advance_id = fields.Many2one('account.advance', string='Advance', ondelete='cascade')
    name = fields.Char('Description', required=True)
    amount = fields.Monetary(string="Amount", required=True)
    currency_id = fields.Many2one('res.currency', related='advance_id.currency_id')