# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

class AccountPettyPayment(models.Model):
    _name = "account.petty.payment"
    _description = "Petty Cash Payment"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = "date desc, name desc"

    name = fields.Char(string='Number', copy=False, default='/', readonly=True, index=True)
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today, tracking=True)
    
    fund_id = fields.Many2one('account.petty.fund', string='Petty Cash Fund', required=True, tracking=True)
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    
    lines = fields.One2many('account.petty.payment.line', 'petty_id', string='Payment Lines', copy=True)
    
    currency_id = fields.Many2one('res.currency', string='Currency', default=lambda self: self.env.company.currency_id)
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    
    amount_untaxed = fields.Monetary(string='Untaxed Amount', compute='_compute_amounts', store=True)
    amount_tax = fields.Monetary(string='Tax Amount', compute='_compute_amounts', store=True)
    amount_total = fields.Monetary(string='Total Amount', compute='_compute_amounts', store=True)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('posted', 'Posted'),
        ('canceled', 'Canceled')
    ], string='Status', default='draft', index=True, tracking=True)

    move_id = fields.Many2one('account.move', string='Journal Entry', readonly=True, copy=False)

    @api.depends('lines.amount', 'lines.taxes')
    def _compute_amounts(self):
        for record in self:
            untaxed = sum(record.lines.mapped('amount_untaxed'))
            tax = sum(record.lines.mapped('tax_amount'))
            record.amount_untaxed = untaxed
            record.amount_tax = tax
            record.amount_total = untaxed + tax

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                vals['name'] = self.env['ir.sequence'].next_by_code('account.petty.payment') or '/'
        return super().create(vals_list)

    def action_post(self):
        # ใน Odoo 17 การสร้าง Move ต้องระบุ Partner และ Account ให้ชัดเจน
        for record in self:
            if not record.lines:
                raise UserError(_("Please add some lines before posting."))
            
            line_ids = []
            # 1. ขา Debit ค่าใช้จ่าย
            for line in record.lines:
                line_ids.append((0, 0, {
                    'name': line.name or record.name,
                    'account_id': line.account_id.id,
                    'debit': line.amount_untaxed,
                    'credit': 0.0,
                    'partner_id': record.employee_id.address_home_id.id,
                }))
                # ภาษีซื้อ (ถ้ามี)
                if line.tax_amount > 0:
                    # สมมติใช้บัญชีภาษีจาก Tax Definition
                    tax_account = line.taxes[0].invoice_repartition_line_ids.filtered(lambda r: r.repartition_type == 'tax').account_id
                    line_ids.append((0, 0, {
                        'name': _("VAT for %s") % record.name,
                        'account_id': tax_account.id,
                        'debit': line.tax_amount,
                        'credit': 0.0,
                    }))

            # 2. ขา Credit ลดยอดเงินสดย่อย
            line_ids.append((0, 0, {
                'name': record.name,
                'account_id': record.fund_id.account_id.id,
                'debit': 0.0,
                'credit': record.amount_total,
            }))

            move = self.env['account.move'].create({
                'date': record.date,
                'journal_id': record.fund_id.journal_id.id, # ควรมี journal ผูกกับกองทุน
                'ref': record.name,
                'move_type': 'entry',
                'line_ids': line_ids,
            })
            move.action_post()
            record.write({'state': 'posted', 'move_id': move.id})
        return True

class AccountPettyPaymentLine(models.Model):
    _name = "account.petty.payment.line"
    _description = "Petty Cash Payment Line"

    petty_id = fields.Many2one('account.petty.payment', ondelete='cascade')
    product_id = fields.Many2one('product.product', string='Product')
    name = fields.Char(string='Description', required=True)
    account_id = fields.Many2one('account.account', string='Account', required=True)
    amount = fields.Monetary(string='Total Amount (Inc. Tax)')
    taxes = fields.Many2many('account.tax', string='Taxes')
    
    amount_untaxed = fields.Monetary(string='Untaxed', compute='_compute_line_totals', store=True)
    tax_amount = fields.Monetary(string='Tax', compute='_compute_line_totals', store=True)
    currency_id = fields.Many2one(related='petty_id.currency_id')

    @api.depends('amount', 'taxes')
    def _compute_line_totals(self):
        for line in self:
            # ใช้ API มาตรฐานในการแยกภาษี
            taxes = line.taxes.compute_all(line.amount, line.currency_id, 1, product=line.product_id)
            line.amount_untaxed = taxes['total_excluded']
            line.tax_amount = taxes['total_included'] - taxes['total_excluded']