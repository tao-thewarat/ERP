# -*- coding: utf-8 -*-

from odoo import api, fields, models, _

class AccountBankBook(models.Model):
    _name = "account.bank.book"
    _description = "Bank Book"

    # Reference Fields
    company_id = fields.Many2one('res.company', string='Company', required=True,index=True)
    account_id = fields.Many2one('account.account', string="Account",domain=[('deprecated', '=', False)],index=True )
    postdate_payment_account_id = fields.Many2one('account.account', string="Cheque Postdate Account (Payment)",index=True)
    postdate_receipt_account_id = fields.Many2one('account.account', string="Cheque Postdate Account (Receipt)",index=True)
    creditcard_account_id = fields.Many2one('account.account', string="Credit Card Account",index=True)
    bank_id = fields.Many2one('res.bank', string="Bank", index=True)
    partner_id = fields.Many2one('res.partner', string="Partner", index=True)

    # Bank Book info
    name = fields.Char(string='Name', required=True, index=True, copy=False,)
    acc_number = fields.Char(string='Bank Account Number', copy=False)
    branch = fields.Char(string='Branch Bank Book')

    active = fields.Boolean(default=True, help="Set active to false to hide the bank book without removing it.")

