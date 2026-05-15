# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError
import odoo.addons.decimal_precision as dp
import time

def convert(rec,amount_to_pay):

    if rec.manual_currency:
        # Use the manual currency rate
        rate = (
            rec.manual_currency_rate
            if rec.type_currency == "inverse_company_rate"
            else (1.0 / rec.manual_currency_rate)
        )
        total_company_currency = amount_to_pay * rate
    else:
        # Default conversion to the company's currency
        total_company_currency = rec.currency_id._convert(
            amount_to_pay,
            rec.company_currency_id,
            rec.company_id,
            fields.Date.today(),
        )

    return total_company_currency


class AccountPaymentLine(models.Model):
    _name = 'account.payment.line'
    _description = 'Payment Lines'

    
    @api.depends('invoice_id','currency_id')
    def _get_total(self):
        for rec in self:
            amount = amount_untax = 0.0
            inv = rec.invoice_id
            if inv:
                amount_untax = inv.type in ('out_refund','in_refund')  and -inv.amount_untaxed or inv.amount_untaxed
                amount = inv.type in ('out_refund','in_refund')  and -inv.amount_total or inv.amount_total
                if rec.currency_id != inv.currency_id:
                    amount_untax = convert(inv,inv.amount_untaxed if inv.type not in ['out_refund','in_refund'] else - inv.amount_untaxed)  
                    amount = convert(inv,inv.amount_total if inv.type not in ['out_refund','in_refund'] else - inv.amount_total)                   

            rec.amount_untaxed = amount_untax
            rec.amount_total = amount

    
    @api.depends('invoice_id','currency_id')
    def _get_remain(self):
        for rec in self:
            amount = 0.0
            inv = rec.invoice_id
            if inv:
                # amount = inv.type in ('out_refund','in_refund')  and -inv.amount_residual or inv.amount_residual
                amount = inv.amount_residual
                if rec.currency_id !=  inv.currency_id:
                    amount = convert(inv,inv.amount_residual if inv.type not in ['out_refund','in_refund'] else - inv.amount_residual)   
            rec.amount_remain = amount
            # # rec.amount = amount
    # # # @api.depends('amount')
    # # # def _get_untaxed(self):
    # # #     for rec in self:
    # # #         amount = rec.amount
    # # #         inv = rec.invoice_id

    # # #         if inv:
    # # #             inv_line = inv.invoice
    # # #             taxes = inv_line.tax_ids.compute_all(amount, inv.currency_id, 1, product=None, partner=inv.partner_id)
    # # #             amount = taxes['total_excluded']
    # # #         rec.amount_total= amount


    invoice_id = fields.Many2one('account.move', string='Invoice', ondelete='cascade', index=True)
    payment_id = fields.Many2one('account.payment', string='Payment', readonly=True, ondelete='cascade', index=True)
    bill_line_id = fields.Many2one('account.bill.line', string='Bill Line', ondelete='cascade', index=True)
    currency_id = fields.Many2one('res.currency', string='Currency', required=True, default=lambda self: self.env.company.currency_id,index=True)
    account_id = fields.Many2one('account.account', string='Account', domain=[('deprecated', '=', False)],index=True)


    amount_untaxed = fields.Monetary(string='Untaxed Amount',
        store=True, readonly=True, compute='_get_total', tracking=5)
    amount_total = fields.Monetary(string='Total Amount',
        store=True, readonly=True, compute='_get_total', tracking=5)
    amount_remain = fields.Monetary(string='Remain. Amount',
        store=True, readonly=True, compute='_get_remain', tracking=5)
    amount = fields.Monetary(string='Pay Amount')
    partner_id = fields.Many2one('res.partner', string='Partner', index=True)
    state = fields.Selection(related='payment_id.state', string='State', selection=[('draft', 'Draft'), ('posted', 'Posted'), ('sent', 'Sent'), ('reconciled', 'Reconciled')], readonly=True, store=True,index=True)

    branch_id = fields.Many2one('res.branch', string="Branch")
    department_id = fields.Many2one('hr.department',  string="Department")
    project_id = fields.Many2one('project.project')
    # budget_id = fields.Many2one('bill.quantity', string="Budget")
    account_analytic_id = fields.Many2one('account.analytic.account',string='Analytic Account')





    @api.onchange("invoice_id")
    def onchange_invoice(self,inv_id=None,currency_id = None):
        if not inv_id:
            return {}
        #model = self.env[self._context.get('active_model')].browse(self._context.get('active_id', False))
        inv=self.env["account.move"].browse(inv_id)
        amount = inv.type in ('out_refund','in_refund')  and -inv.amount_residual or inv.amount_residual
        vals={
            "amount": amount,
            # "account_id": account_ids and account_ids[0].id  ,
            # "move_line_id": False, #FIXME : use journal entry for both (has invoice and no invoice)
            # "ref": inv.name,
            # "date": inv.invoice_date,
            # "date_due": inv.invoice_date_due,
            "currency_id": currency_id and currency_id.id or False,
            "branch_id": inv.branch_id and inv.branch_id.id or False,
            "department_id": inv.department_id and inv.department_id.id or False,
            "project_id": inv.project_id and inv.project_id.id or False,
        }
        return {"value": vals}


    @api.onchange("invoice_id")
    def onchange_invoice(self,inv_id=None,currency_id = None):
        if not inv_id:
            return {}
        #model = self.env[self._context.get('active_model')].browse(self._context.get('active_id', False))
        inv=self.env["account.move"].browse(inv_id)
        amount = inv.type in ('out_refund','in_refund')  and -inv.amount_residual or inv.amount_residual
        wht_amount = inv.type in ('out_refund','in_refund')  and -inv.amount_untaxed or inv.amount_untaxed

        if not self.currency_id:
            if self._context.get('active_model') == 'account.payment':
                if currency_id  !=  inv.currency_id:
                    amount = convert(inv,inv.type in ('out_refund','in_refund')  and -inv.amount_residual or inv.amount_residual)   
                    
                    wht_amount = convert(inv,wht_amount)   
        else:
            amount = convert(inv,inv.type in ('out_refund','in_refund')  and -inv.amount_residual or inv.amount_residual)  

            wht_amount = convert(inv,wht_amount) 

        account_ids = inv.line_ids.filtered(lambda line: line.account_id.account_type in ('asset_receivable', 'liability_payable'))

        vals={
            "amount": amount,
            "amount_total": wht_amount,
            "account_id": account_ids and account_ids[0].id ,
            # # "move_line_id": False, #FIXME : use journal entry for both (has invoice and no invoice)
            # # "ref": inv.number,
            # # "date": inv.date_invoice,
            # # "date_due": inv.date_due,
            "currency_id": currency_id and currency_id.id or False,
            "branch_id": inv.branch_id.id or False,
            "department_id": inv.department_id.id or False,
            "project_id": inv.project_id.id or False,
        }
        return {"value": vals}

    
    def write(self, vals):
        res = super(AccountPaymentLine, self).write(vals)
        for obj in self:
            if abs(obj.amount) > obj.amount_remain :
                raise ValidationError('Pay Amount : %s is greater than Remain Amount : %s' % (obj.amount,obj.amount_remain))
        return res


