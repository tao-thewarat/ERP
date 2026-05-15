# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

class AccountPettyFund(models.Model):
    _name = "account.petty.fund"
    _description = "Petty Cash Fund"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = "name"

    name = fields.Char(string="Name", required=True, tracking=True)
    code = fields.Char(string="Code", required=True, tracking=True)
    active = fields.Boolean(default=True, help="Set active to false to hide the petty cash fund without removing it.")
    
    # Financial Info
    initial = fields.Float("Initial Balance")
    min_amount = fields.Float("Minimum Amount")
    max_amount = fields.Float(string="Max Amount", required=True, tracking=True)
    account_id = fields.Many2one(
        "account.account", string="Account", 
        domain=[('deprecated', '=', False)], 
        required=True, index=True
    )
    balance = fields.Float(compute='_compute_balance', string="Current Balance", store=False)
    
    # Relations
    employee_id = fields.Many2one(
        'hr.employee', string='Custodian', 
        index=True, tracking=True,
        default=lambda self: self.env.user.employee_id,
        help="Custodian (ผู้รักษาทรัพย์) คือบุคคลที่ได้รับมอบหมายให้ดูแลและรับผิดชอบทรัพย์สินนั้นๆ โดยตรง."
    )
    # # branch_id = fields.Many2one('res.branch', related='employee_id.branch_id', string="Branch", store=True)
    department_id = fields.Many2one('hr.department', related='employee_id.department_id', string="Department", store=True)
    company_id = fields.Many2one(
        'res.company', string='Company', 
        required=True, index=True, 
        default=lambda self: self.env.company
    )

    currency_id = fields.Many2one(
        "res.currency", 
        string="Currency", 
        related='company_id.currency_id', 
         
        store=True
    )

    moves_ids = fields.One2many("account.cash.move", "fund_id", string="Cash Moves")
    notes = fields.Text(string="Notes")

    _sql_constraints = [
        ('code_unique', 'unique(code)', 'The code of the petty cash fund must be unique!')
    ]

    @api.depends('moves_ids.state', 'moves_ids.amount', 'moves_ids.type')
    def _compute_balance(self):
        for fund in self:
            # ใช้ read_group หรือ search_read เพื่อประสิทธิภาพหากข้อมูลเยอะ
            moves = self.env["account.cash.move"].search([
                ('fund_id', '=', fund.id),
                ('state', '=', 'posted')
            ])
            amt_in = sum(moves.filtered(lambda r: r.type == 'in').mapped('amount'))
            amt_out = sum(moves.filtered(lambda r: r.type == 'out').mapped('amount'))
            fund.balance = amt_in - amt_out

    @api.constrains('max_amount')
    def _check_max_amount(self):
        for record in self:
            if record.max_amount > 1000000:
                raise ValidationError(_('Maximum amount allowed is 1,000,000 Bath.'))

    def unlink(self):
        if any(fund.balance != 0 for fund in self):
            raise UserError(_('You cannot delete a fund with an active balance. Please close it first.'))
        return super(AccountPettyFund, self).unlink()