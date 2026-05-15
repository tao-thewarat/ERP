# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError
import odoo.addons.decimal_precision as dp
import time

class AccountCashMove(models.Model):
    _name = 'account.cash.move'
    _description = 'Cash Move'
    _order = 'date desc, id desc'




    REQUIRED = {'required': True, 'readonly': True, 'states': {'draft': [('readonly', False)]}}
    OPTIONAL = {'required': False, 'readonly': True, 'states': {'draft': [('readonly', False)]}}

    payment_id = fields.Many2one('account.payment', string='Payment', readonly=True, ondelete='cascade', index=True)
    invoice_id = fields.Many2one('account.move', string='Invoice', ondeleted='cascade',index=True)
    voucher_id = fields.Many2one('account.move', string='Voucher', ondeleted='cascade',index=True)
    advance_id = fields.Many2one('account.advance', string='Advance', ondeleted='cascade',index=True)
    advance_clear_id = fields.Many2one('account.advance.clear', string='Advance clear', ondeleted='cascade',index=True)
    move_id = fields.Many2one('account.move', string='Journal Entry', readonly=True,index=True )
    petty_id = fields.Many2one("account.petty.payment","Payment",required=False,index=True)
    fund_id = fields.Many2one("account.petty.fund","Petty Cash Fund",index=True)
    name = fields.Char(string='Doc No.', size=64,
        default=lambda self: self._context.get('name',"/"),index=True)
    amount = fields.Float(string='Amount', required=True, digits='Account',default=lambda self: self._context.get('amount',0.0))
    type = fields.Selection([('in','In'), ('out', 'Out')], string='Type', required=True,index=True,
        default=lambda self: self._context.get('type',False))
    note = fields.Text('Notes',)
    
    # for multi-company
    # account_id = fields.Many2one('account.account', string='Account', required=True,domain=[('deprecated', '=', False)],index=True,default=lambda self: self.env.user.company_id.cash_account_id)
    account_id = fields.Many2one('account.account', string='Account', required=True,domain=[('deprecated', '=', False)],index=True,default=lambda self: self.env.company.cash_account_id)
    date = fields.Date(string='Date', required=True,
        default=lambda self: self._context.get('date', time.strftime("%Y-%m-%d")),index=True)
    state = fields.Selection(
        [ ('draft','Draft')
        , ('posted','Post')
        , ('canceled','Canceled')
        ], string='State', required=True, default="draft",index=True)
        
    # for multi-company
    # company_id = fields.Many2one('res.company', string='Company', required=True,index=True,
        # default=lambda self: self.env.user.company_id)
    company_id = fields.Many2one('res.company', string='Company', required=True,index=True,
        default=lambda self: self.env.user.company_id)
        
    # for multi-company
    # currency_id = fields.Many2one("res.currency",string="Currency", default=lambda self: self.env.user.company_id.currency_id,index=True)
    currency_id = fields.Many2one("res.currency",string="Currency", default=lambda self: self.env.company.currency_id,index=True)



    @api.onchange('fund_id')
    def onchange_petty_cash(self):
        if self.fund_id:
            code = self.fund_id.account_id.code
            self.account_id = self.fund_id.account_id
            return {'account_id': [('code', '=', code)]}
        else:
            return {'account_id': []}



    def button_cancel(self):
        if not self:
           return
        self._cr.execute(""" update account_cash_move set state='canceled' where id = %s """%(self.id))
        return True

