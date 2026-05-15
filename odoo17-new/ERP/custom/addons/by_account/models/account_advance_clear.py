# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

class AccountAdvanceClear(models.Model):
    _name = "account.advance.clear"
    _description = 'Advance Clear'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = "id desc"

    name = fields.Char(
        string='Number', 
        copy=False, 
        default='/', 
        readonly=True, 
        index=True
    )
    date = fields.Date(
        string='Date', 
        required=True, 
        default=fields.Date.context_today,
        tracking=True
    )
    employee_id = fields.Many2one(
        'hr.employee', 
        string='Employee', 
        required=True, 
        tracking=True
    )
    advance_id = fields.Many2one(
        'account.advance', 
        string='Advance Ref.', 
        required=True, 
        domain="[('employee_id', '=', employee_id), ('state', '=', 'confirmed')]"
    )
    
    # การใช้ Monetary แทน Float เพื่อรองรับ Currency อัตโนมัติ
    currency_id = fields.Many2one(
        'res.currency', 
        related='advance_id.currency_id', 
        store=True, 
        readonly=True
    )
    
    amount_advance = fields.Monetary(
        string='Advance Amount', 
        related='advance_id.amount_total', 
        currency_field='currency_id'
    )
    
    lines = fields.One2many(
        'account.advance.clear.line', 
        'advance_clear_id', 
        string='Clear Lines', 
        copy=True
    )
    
    amount_untaxed = fields.Monetary(string='Untaxed Amount', compute='_compute_amounts', store=True)
    amount_tax = fields.Monetary(string='Tax', compute='_compute_amounts', store=True)
    amount_total = fields.Monetary(string='Total Clear', compute='_compute_amounts', store=True)
    amount_diff = fields.Monetary(string='Difference', compute='_compute_amounts', store=True)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('posted', 'Posted'),
        ('canceled', 'Canceled')
    ], string='Status', default='draft', index=True, tracking=True)

    company_id = fields.Many2one(
        'res.company', 
        string='Company', 
        required=True, 
        default=lambda self: self.env.company
    )

    @api.depends('lines.amount', 'lines.taxes', 'amount_advance')
    def _compute_amounts(self):
        for record in self:
            untaxed = sum(record.lines.mapped('amount_untaxed'))
            tax = sum(record.lines.mapped('tax_amount'))
            record.amount_untaxed = untaxed
            record.amount_tax = tax
            record.amount_total = untaxed + tax
            record.amount_diff = record.amount_advance - record.amount_total

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                vals['name'] = self.env['ir.sequence'].next_by_code('account.advance.clear') or '/'
        return super().create(vals_list)

    def action_post(self):
        # Logic สำหรับการสร้าง Journal Entry ใน Odoo 17
        for record in self:
            if not record.lines:
                raise UserError(_("Please add clear lines before posting."))
            record.write({'state': 'posted'})
        return True

class AccountAdvanceClearLine(models.Model):
    _name = "account.advance.clear.line"
    _description = "Advance Clear Line"

    advance_clear_id = fields.Many2one('account.advance.clear', ondelete='cascade')
    product_id = fields.Many2one('product.product', string='Product')
    name = fields.Char(string='Description', required=True)
    account_id = fields.Many2one('account.account', string='Account', required=True)
    amount = fields.Monetary(string='Amount (Inc. Tax)')
    taxes = fields.Many2many('account.tax', string='Taxes')
    
    amount_untaxed = fields.Monetary(string='Untaxed', compute='_compute_line_totals', store=True)
    tax_amount = fields.Monetary(string='Tax Amount', compute='_compute_line_totals', store=True)
    currency_id = fields.Many2one(related='advance_clear_id.currency_id')

    @api.depends('amount', 'taxes')
    def _compute_line_totals(self):
        for line in self:
            taxes = line.taxes.compute_all(line.amount, line.currency_id, 1, product=line.product_id)
            line.amount_untaxed = taxes['total_excluded']
            line.tax_amount = taxes['total_included'] - taxes['total_excluded']