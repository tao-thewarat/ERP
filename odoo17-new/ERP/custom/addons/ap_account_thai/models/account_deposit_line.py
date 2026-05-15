# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
import odoo.addons.decimal_precision as dp
from odoo.exceptions import UserError, ValidationError
from pprint import pprint as pp
import time

class AccountDepositLine(models.Model):
    _name="account.deposit.line"
    _description = "Deposit Line"

    deposit_id = fields.Many2one("account.move","Deposit",ondelete="cascade",required=True,index=True)# Select for deducted
    invoice_id = fields.Many2one("account.move","Invoice",ondelete="cascade",index=True)# m2o to invoice
    invoice_no = fields.Char(string="Invoice No", compute="onchange_deposit", readonly=True, store=True)
    deposit_date = fields.Date(string="Deposit Date",readonly=True,index=True)
    deposit_total = fields.Float(string="Total Deposit",readonly=True)
    deposit_remain = fields.Float(string="Remain. Deposit",readonly=True)
    currency_id = fields.Many2one("res.currency",string="Currency",readonly=True,index=True)
    analytic_account_id = fields.Many2one("account.analytic.account","Analytic Account",index=True)
    amount = fields.Float("Amount",required=True)#will be amount untaxed


    @api.onchange("deposit_id")
    def onchange_deposit(self):
        inv = self.env["account.move"].browse(self.deposit_id.id)
        self.invoice_no = inv.invoice_name
        self.deposit_date = inv.invoice_date
        self.deposit_total = inv.amount_untaxed
        self.deposit_remain = inv.amount_deposit_remain
        self.amount = inv.amount_deposit_remain

    @api.onchange("amount")
    def onchange_amount(self):
        inv = self.env["account.move"].browse(self.deposit_id.id)
        if self.amount > inv.amount_deposit_remain:
            raise UserError(_('Please check amount : must be less than %s'%(inv.amount_deposit_remain)))
        if self.amount > inv.amount_untaxed_signed:
            raise UserError(_('Please check amount : must be less than %s'%(inv.amount_untaxed)))

    def create(self, vals):
        deposit_id = vals.get("deposit_id")
        if deposit_id:
            inv = self.env["account.move"].browse(deposit_id)
            if vals.get("amount",0) > inv.amount_untaxed:
                raise UserError(_('Please check amount : must be less than %s'%(inv.amount_untaxed)))
            vals["invoice_no"] = inv.invoice_name
            vals["deposit_date"] = inv.invoice_date
            vals["deposit_total"] = inv.amount_untaxed
            vals["deposit_remain"] = inv.amount_deposit_remain
        return super(AccountDepositLine,self).create(vals)
