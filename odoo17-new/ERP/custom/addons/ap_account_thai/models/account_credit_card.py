# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
import odoo.addons.decimal_precision as dp
from odoo.exceptions import UserError, ValidationError
from pprint import pprint as pp
import time

class AccountCreditCard(models.Model):
    _name = "account.credit.card"
    _inherit = ['mail.thread']
    _description = "Credit Card"
    _order = 'date desc, id desc'

    
    def _get_currency(self):
        if self.payment_id:
            self.currency_rate = self.payment_id.currency_rate or 1
            self.currency_id = self.payment_id.currency_id.id
        elif self.invoice_id:
            self.currency_rate = self.invoice_id.currency_rate or 1
            self.currency_id = self.invoice_id.currency_id.id
        elif self.voucher_id:
            self.currency_rate = self.voucher_id.currency_rate or 1
            self.currency_id = self.voucher_id.currency_id.id
        elif self.advance_id:
            self.currency_rate = self.advance_id.currency_rate or 1
            self.currency_id = self.advance_id.currency_id.id
        elif self.advance_clear_id:
            self.currency_rate = self.advance_clear_id.currency_rate or 1
            self.currency_id = self.advance_clear_id.currency_id.id
        else:
            self.currency_rate = self.currency_rate or 1
            self.currency_id = self.currency_id.id

    @api.model
    def _default_account(self):
        type = self._context.get('type')
        # for multi-company
        # company_id = self.env.user.company_id
        company_id = self.env.company
        account_id = False
        if company_id:
            if type == 'in':
                account_id = company_id.credit_card_postdate_in_account_id.id
            elif  type == 'out':
                account_id = company_id.credit_card_postdate_in_account_id.id
        return self.env['account.account'].browse(account_id)

    def _get_id(self):
        for obj in self:
            credit_card_move_id = obj.env['account.credit.card.move.line'].search([('credit_card_id','=',obj.id)])
            for credit_card_move in credit_card_move_id:
                obj.credit_card_move_id = credit_card_move.credit_card_move_id.id

    # Reference Fields
    payment_id = fields.Many2one('account.payment', string='Payment', ondeleted='cascade',index=True)
    invoice_id = fields.Many2one('account.move', string='Invoice', ondeleted='cascade',index=True)
    voucher_id = fields.Many2one('account.voucher', string='Voucher', ondeleted='cascade',index=True)
    advance_id = fields.Many2one('account.advance', string='Advance', ondeleted='cascade',index=True)
    advance_clear_id = fields.Many2one('account.advance.clear', string='Advance Clear', ondeleted='cascade',index=True)
    move_id = fields.Many2one('account.move', string='Journal Entry', readonly=True,index=True)
    company_id = fields.Many2one('res.company', string='Company', required=True,index=True)

    # Documents
    name = fields.Char(string='Doc No.', required=True, index=True, copy=False, default=_('New'))
    date = fields.Date(string='Doc Date', index=True, copy=False, default=fields.Date.context_today)
    #partner_id = fields.Many2one('res.partner', string="Partner", index=True)
    partner_id = fields.Many2one('res.partner', string='Partner', change_default=True, readonly=True, states={'draft': [('readonly', False)]},
        track_visibility='always',index=True)

    # Credit Card info
    number = fields.Char(string='Credit Card Number', copy=False, required=True)
    type = fields.Selection([('out','Out'),('in','In')], index=True,)
    date_credit_card = fields.Date(string='Credit Card Date', index=True, copy=False, required=True)
    partner_name = fields.Char(string='Name on Credit Card', copy=False)
    bank_book_id = fields.Many2one('account.bank.book', string="Bank Book", index=True, required=False)
    bank_account_id = fields.Many2one('account.journal', string="Bank Account", index=True, required=False,domain=[('type', '=', 'bank')])
    bank_id = fields.Many2one('res.bank', string="Bank", index=True)
    branch = fields.Char(string='Branch')
    account_id = fields.Many2one('account.account', string="Account",domain=[('deprecated', '=', False)], required=True,default=_default_account,index=True)
    #account_id = fields.Many2one('account.account', string="Account",domain=[('deprecated', '=', False)], required=True)
    amount = fields.Float(string='Amount', required=True, digits=dp.get_precision('Account'))
    state = fields.Selection([('H','On-Hand'),('P','Posted'),('C','Cancelled')], readonly=True, index=True, required=True, default='H')
    currency_rate = fields.Float("Rate", compute="_get_currency", default=lambda self: self._context.get("currency_rate"))
    currency_id = fields.Many2one("res.currency","Currency", compute="_get_currency", default=lambda self: self._context.get("currency_id"),index=True)
    credit_card_move_id = fields.Many2one('account.credit.card.move', string='Credit Card Honor',readonly=True,compute="_get_id",index=True)


    @api.model
    @api.onchange("number")
    def check_unique_number(self):
        if self.type=='out' and self.number and self.search([("number","=",self.number)]):
            raise UserError(_(""" Number : "%s" have already on the system""") % self.number)

    @api.model
    def default_get(self, fields):
        rec = super(AccountCreditCard, self).default_get(fields)
        if 'name' in fields:
            rec['name'] = self._context.get("name","/")
        if "partner_id" in fields:
            rec['partner_id']= self._context.get("partner_id", False)
        if 'state' in fields:
            rec['state']='H'
        if 'date' in fields:
            rec["date"] = self._context.get('date',time.strftime("%Y-%m-%d"))
        if 'company_id' in fields:
            # for multi-company
            # rec["company_id"] = self.env.user.company_id.id
            rec["company_id"] = self.env.company.id
        if 'amount' in fields:
            rec["amount"] = self._context.get("amount", 0.0)
        if 'type' in fields:
            rec["type"] = self._context.get("type", False)
        return rec

    def name_get(self):
        vals=[]
        for cq in self:
            vals.append((cq.id,'%s' % (cq.number)))
        return vals

    def button_draft(self):
        if not self.context:
            self.context={}
        for obj in self:
            obj.write({'state':'H'})
        return True

    def button_cancel(self):
        cm_line_obj = self.env['account.credit.card.move.line']
        for obj in self:
            if obj.state=='P':
                cm_line_ids = cm_line_obj.search([('credit_card_id','=',obj.id)])
                credit_card_honor = False
                for line in cm_line_obj.browse([i.id for i in cm_line_ids]):
                    if line.credit_card_move_id.state == 'posted':
                        credit_card_honor = True
                        break

                if credit_card_honor:
                    raise ValidationError(_("""Don't cancel because cheque or credit card is honor with "%s" """) % line.cheque_move_id.name)

            if obj.state=='C':
                continue
            obj.write({'state':'C'})
        return True

    
    def button_get_credit_card_move(self):
        return {
            'name': _('Credit Card Honor'),
            'view_type': 'form',
            'view_mode': 'tree,form',
            'res_model': 'account.credit.card.move',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'domain': [('id', '=', self.credit_card_move_id.id)],
        }

    #@api.onchange("bank_book_id")
    #def onchange_book_bank(self):
        #self.bank_id = self.bank_book_id.bank_id.id
        #self.branch = self.bank_book_id.branch
        #self.account_id = self.bank_book_id.creditcard_account_id.id

    @api.onchange("bank_account_id")
    def onchange_bank_account(self):
        self.bank_id = self.bank_account_id.bank_id.id
        self.branch = self.bank_account_id.branch
        if self.bank_account_id:
            self.account_id = self.bank_account_id.creditcard_account_id.id

    
    def unlink(self):
        raise UserError(_('You cannot delete. You must cancel only.'))

    @api.onchange('partner_id')
    def onchange_partner_id(self):
        for obj in self:
            obj.partner_name = obj.partner_id.display_name


