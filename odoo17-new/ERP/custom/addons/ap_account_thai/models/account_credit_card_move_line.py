# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
import odoo.addons.decimal_precision as dp
import time
from pprint import pprint as pp

class AccountCreditCardMoveLine(models.Model):
    _name = "account.credit.card.move.line"
    _description = "Credit Card Transaction Lines"

    
    def _get_currency_rate(self):
        self.currency_rate = self.credit_card_id.currency_rate or 1

    #TODO bank_move_id
    # Reference Fields
    credit_card_move_id = fields.Many2one('account.credit.card.move', string='Credit Card Transaction', readonly=True, ondeleted='cascade', index=True)
    credit_card_id = fields.Many2one('account.credit.card', string='Credit Card', required=True,index=True)
    bank_move_id = fields.Many2one('account.bank.move', string='Bank Charge', readonly=True,index=True)
    credit_card_bank_id = fields.Many2one('res.bank', string='credit_card Bank', compute_sudo=True,index=True,
        related='credit_card_id.bank_id', store=True, readonly=True,)
    bank_book_id = fields.Many2one('account.bank.book', string='Bank Book', compute_sudo=True,index=True,
        related='credit_card_id.bank_book_id', store=True, readonly=True,required=False)
    bank_account_id = fields.Many2one('account.journal', string='Bank Account', compute_sudo=True,index=True,
        related='credit_card_id.bank_account_id', store=True, readonly=True,domain=[('type', '=', 'bank')])
    credit_card_date = fields.Date(string='Doc Date', compute_sudo=True,index=True,
        related='credit_card_id.date_credit_card', store=True, readonly=True,)
    credit_card_state = fields.Selection([('H','On-Hand'),('P','Posted'),('C','Cancelled')], compute_sudo=True,index=True,
        related='credit_card_id.state', store=True, readonly=True,)
    amount = fields.Float(string='Amount', digits=dp.get_precision('Account'),
        related='credit_card_id.amount', store=True, readonly=True,)

    name = fields.Char(string='Description')
    fee_amount = fields.Float(string='Fee Amount', digits=dp.get_precision('Account'))
    currency_rate = fields.Float("Rate", compute="_get_currency_rate")

    @api.onchange("credit_card_id")
    def onchange_credit_card(self):
        self.amount = self.credit_card_id.amount
        self.currency_rate = self.credit_card_id.currency_rate
