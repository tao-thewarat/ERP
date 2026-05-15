# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
import odoo.addons.decimal_precision as dp
import time
from pprint import pprint as pp

class AccountChequeMoveLine(models.Model):
    _name = "account.cheque.move.line"
    _description = "Cheque Transaction Lines"


    
    def _get_currency_rate(self):
        for cheque in self:
            cheque.currency_rate = cheque.cheque_id.currency_rate or 1

    #TODO bank_move_id
    # Reference Fields
    cheque_move_id = fields.Many2one('account.cheque.move', string='Cheque Transaction', readonly=True, ondeleted='cascade', index=True)
    cheque_id = fields.Many2one('account.cheque', string='Cheque', required=True,index=True)
    bank_move_id = fields.Many2one('account.bank.move', string='Bank Charge', readonly=True,index=True)
    cheque_bank_id = fields.Many2one('res.bank', string='Cheque Bank', compute_sudo=True,index=True,
        related='cheque_id.bank_id', store=True, readonly=True,)
    bank_book_id = fields.Many2one('account.bank.book', string='Bank Book', compute_sudo=True,index=True,
        related='cheque_id.bank_book_id', store=True, readonly=True,required=False)
    bank_account_id = fields.Many2one('account.journal', string='Bank Account', compute_sudo=True,index=True,
        related='cheque_id.bank_account_id',domain=[('type', '=', 'bank')], store=True, readonly=True,)
    cheque_date = fields.Date(string='Doc Date', compute_sudo=True,index=True,
        related='cheque_id.date_cheque', store=True, readonly=True,)
    cheque_state = fields.Selection([('H','On-Hand'),('P','Posted'),("S","Sold"),('C','Cancelled')], compute_sudo=True,index=True,
        related='cheque_id.state', store=True, readonly=True,)
    amount = fields.Float(string='Amount', digits=dp.get_precision('Account'),
        related='cheque_id.amount', store=True, readonly=True,)

    name = fields.Char(string='Description',index=True)
    fee_amount = fields.Float(string='Fee Amount', digits=dp.get_precision('Account'))
    currency_rate = fields.Float("Rate", compute="_get_currency_rate")

    @api.onchange("cheque_id")
    def onchange_credit_card(self):
        self.amount = self.cheque_id.amount
        self.currency_rate = self.cheque_id.currency_rate
