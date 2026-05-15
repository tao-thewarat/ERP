# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError
import odoo.addons.decimal_precision as dp
import time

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
                    invoice_currency_id = inv.currency_id.with_context(date=inv.invoice_date,type =inv.type,rate = inv.currency_rate)
                    if inv.currency_rate_invert not in [0,1]: 
                        amount_untax = invoice_currency_id._convert(inv.amount_untaxed if inv.type not in ['out_refund','in_refund'] else - inv.amount_untaxed, rec.currency_id, inv.company_id, inv.invoice_date,inv.currency_rate_invert, round=True)  
                        amount = invoice_currency_id._convert(inv.amount_total if inv.type not in ['out_refund','in_refund'] else - inv.amount_total, rec.currency_id, inv.company_id, inv.invoice_date,inv.currency_rate_invert, round=True)                   
                    # amount = invoice_currency_id.compute(inv.amount_total if inv.type not in ['out_refund','in_refund'] else - inv.amount_total, rec.currency_id)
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
                    invoice_currency_id = inv.currency_id.with_context(date=inv.invoice_date,type =inv.type,rate = inv.currency_rate)
                    if inv.currency_rate_invert not in [0,1]: 
                        # amount = invoice_currency_id.compute(inv.type in ('out_refund','in_refund')  and -inv.amount_residual or inv.amount_residual, rec.currency_id)
                        amount = invoice_currency_id._convert(inv.amount_residual if inv.type not in ['out_refund','in_refund'] else - inv.amount_residual, rec.currency_id, inv.company_id, inv.invoice_date,inv.currency_rate_invert, round=True)   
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
    # for multi-company
    # currency_id = fields.Many2one('res.currency', string='Currency', required=True, default=lambda self: self.env.user.company_id.currency_id,index=True)
    currency_id = fields.Many2one('res.currency', string='Currency', required=True, default=lambda self: self.env.company.currency_id,index=True)
    account_id = fields.Many2one('account.account', string='Account', domain=[('deprecated', '=', False)],index=True)


    # amount_untaxed = fields.Monetary(string='Untaxed Amount',
    #     store=True, readonly=True, compute='_get_untaxed', tracking=5)
    # amount_untaxed = fields.Monetary(related = "invoice_id.amount_untaxed", string="Untaxed Amount")

    amount_untaxed = fields.Monetary(string='Untaxed Amount',
        store=True, readonly=True, compute='_get_total', tracking=5)
    amount_total = fields.Monetary(string='Total Amount',
        store=True, readonly=True, compute='_get_total', tracking=5)
    amount_remain = fields.Monetary(string='Remain. Amount',
        store=True, readonly=True, compute='_get_remain', tracking=5)
    amount = fields.Monetary(string='Pay Amount')
    partner_id = fields.Many2one('res.partner', string='Partner', index=True)
    state = fields.Selection(related='payment_id.state', string='State', selection=[('draft', 'Draft'), ('posted', 'Posted'), ('sent', 'Sent'), ('reconciled', 'Reconciled')], readonly=True, store=True,index=True)

    sub_lines = fields.One2many('account.payment.linesub', 'payment_line_id', string='Payment Lines Sub')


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
        # if not self.currency_id:
        #     if self._context.get('active_model') == 'account.payment':
        #         if currency_id  !=  inv.currency_id:
        #             invoice_currency_id = inv.currency_id.with_context(date=inv.invoice_date,type =inv.type,rate = inv.currency_rate)
        #             amount = invoice_currency_id.compute(inv.type in ('out_refund','in_refund')  and -inv.amount_residual or inv.amount_residual,currency_id)
        # else:
        #     invoice_currency_id = inv.currency_id.with_context(date=inv.invoice_date,type =inv.type,rate = inv.currency_rate)
        #     amount = invoice_currency_id.compute(inv.type in ('out_refund','in_refund')  and -inv.amount_residual or inv.amount_residual,self.currency_id)
        # account_ids = inv.line_ids.filtered(lambda line: line.account_id.user_type_id.type in ('receivable', 'payable'))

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

    @api.model
    def create(self, vals):
        account_payment = super(AccountPaymentLine,self).create(vals)
        for obj in account_payment:
            obj.sub_lines.unlink()
            self._create_sub_lines(obj)
        return account_payment

    
    def unlink(self):
        for obj in self:
            obj.sub_lines.unlink()
        return super(AccountPaymentLine, self).unlink()

    
    def write(self, vals):
        res = super(AccountPaymentLine, self).write(vals)
        for obj in self:
            if abs(obj.amount) > obj.amount_remain :
                raise ValidationError('Pay Amount : %s is greater than Remain Amount : %s' % (obj.amount,obj.amount_remain))
            obj.sub_lines.unlink()
            self._create_sub_lines(obj)
        return res

    
    def _create_sub_lines(self, vals):
        obj = vals.read()
        #print('>>>>>>>>>>>>>>>>>>>', obj)
        for line in vals:
            if line.invoice_id:
                for inv in line.invoice_id.invoice_line_ids:
                    tot = (line.invoice_id.amount_untaxed + line.invoice_id.amount_tax)
                    factor = line.amount /(tot if tot != 0 else 1)
                    refund = 1 if line.invoice_id.type not in ['out_refund','in_refund'] else -1
                    subtotal = (inv.price_subtotal * factor) # * refund
                    amount = (inv.price_total * factor) # * refund
                    price = (inv.price_subtotal * factor) / (inv.quantity if inv.quantity != 0 else 1)
                    vals = {
                        'payment_id': line.payment_id.id ,
                        'payment_line_id': line.id ,
                        'invoice_id': line.invoice_id.id ,
                        'currency_id': line.currency_id.id ,
                        'account_id': line.account_id.id ,
                        'amount_total': line.amount_total ,
                        'amount_remain': line.amount_remain ,
                        'amount_pay': line.amount ,
                        'name': line.invoice_id.name ,
                        'desc': inv.product_id.display_name or inv.name ,
                        'product_id': inv.product_id.id ,
                        'uom_id': inv.product_uom_id.id ,
                        'quantity': inv.quantity ,
                        'discount': inv.discount ,
                        'price_unit': price ,
                        'price_subtotal': subtotal ,
                        'price_total': amount ,
                        #'price_unit': inv.price_unit ,
                        #'price_subtotal': inv.price_subtotal ,
                        #'price_total': inv.price_total ,
                        }
                    sub = self.env['account.payment.linesub'].create(vals)
            else:
                vals = {
                    'payment_id': line.payment_id.id ,
                    'payment_line_id': line.id ,
                    #'invoice_id': line.invoice_id.id ,
                    'currency_id': line.currency_id.id ,
                    'account_id': line.account_id.id ,
                    'amount_total': line.amount_total ,
                    'amount_remain': line.amount_remain ,
                    'amount_pay': line.amount ,
                    'name': '' ,
                    'desc': line.account_id.name , # line.account_id.display_name
                    #'product_id': inv.product_id.id ,
                    #'uom_id': inv.uom_id.id ,
                    'quantity': 1 ,
                    'discount': 0 ,
                    'price_unit': line.amount ,
                    'price_subtotal': line.amount ,
                    'price_total': line.amount ,
                    }
                sub = self.env['account.payment.linesub'].create(vals)



class AccountPaymentLineSub(models.Model):
    _name = 'account.payment.linesub'

    payment_id = fields.Many2one('account.payment', string='Payment',index=True)
    payment_line_id = fields.Many2one('account.payment.line', string='Payment Lines',index=True)
    invoice_id = fields.Many2one('account.invoice', string='Invoice',index=True)
    bill_line_id = fields.Many2one('account.bill.line', string='Bill Line',index=True)
    currency_id = fields.Many2one('res.currency', string='Currency',index=True)
    account_id = fields.Many2one('account.account', string='Account',index=True)

    name = fields.Char(string='Name')
    desc = fields.Char(string='Description')
    amount_total = fields.Float(string='Total')
    amount_remain = fields.Float(string='Remain')
    amount_pay = fields.Float(string='Amount',)

    product_id = fields.Many2one('product.product', string='Product',index=True)
    uom_id = fields.Many2one('product.uom', string='Unit',index=True)
    price_unit = fields.Float(string='Price')
    quantity = fields.Float(string='Quantity')
    discount = fields.Float(string='Discount',)
    price_subtotal = fields.Float(string='Total')
    price_total = fields.Float(string='Net')

    #state = fields.Selection(related='payment_id.state', string='State',
        #selection=[('draft', 'Draft'), ('posted', 'Posted'), ('sent', 'Sent'), ('reconciled', 'Reconciled')])

