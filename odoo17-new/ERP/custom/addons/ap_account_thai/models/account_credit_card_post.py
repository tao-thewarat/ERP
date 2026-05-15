# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
import odoo.addons.decimal_precision as dp
import time
from pprint import pprint as pp
from odoo.exceptions import UserError, ValidationError

MAP_CREDIT_CARD_TYPE_credit_card_MOVE_TYPE = {
    'in': 'RP',
    'out': 'PP',
}

class AccountCreditCardPost(models.TransientModel):
    _name = "account.credit.card.post"
    _inherit = 'account.credit.card.move'

    lines = fields.One2many('account.credit.card.post.line', 'credit_card_post_id', string='Credit Cards Lines', required=True )

    @api.model
    def default_get(self, fields):
        rec = super(AccountCreditCardPost, self).default_get(fields)
        context = dict(self._context or {})
        active_model = context.get('active_model')
        active_ids = context.get('active_ids')

        # Checks on context parameters
        if not active_model or not active_ids:
            raise UserError(_("Programmation error: wizard action executed without active_model or active_ids in context."))
        if active_model != 'account.credit.card':
            raise UserError(_("Programmation error: the expected model for this action is 'account.credit.card'. The provided one is '%d'.") % active_model)

        # Checks on received credit_cards records
        credit_cards = self.env[active_model].browse(active_ids)
        if any(credit_card.state != 'H' for credit_card in credit_cards):
            raise UserError(_("You can only post credit card for on-hand credit cards"))
        if any(MAP_CREDIT_CARD_TYPE_credit_card_MOVE_TYPE[ch.type] != MAP_CREDIT_CARD_TYPE_credit_card_MOVE_TYPE[credit_cards[0].type] for ch in credit_cards):
            raise UserError(_("You cannot mix credit card Receipt and credit card Payment in a single credit card transaction."))
        if any(ch.bank_account_id != credit_cards[0].bank_account_id and ch.type == 'out' for ch in credit_cards):
            raise UserError(_("You cannot mix bank book in a single credit card credit card Honor (Payment)."))

        rec.update({
            # for multi-company
            # 'company_id': self.env.user.company_id.id,
            'company_id': self.env.company.id,
            'name': "/",
            'state': "draft",
            'type': credit_cards[0].type == 'in' and "RP" or "PP",
        })
        lines = []
        for ch in credit_cards:
            line= (0,0,{"credit_card_id": ch.id,
                        "credit_card_bank_id": ch.bank_id and ch.bank_id.id or False,
                        "bank_book_id": ch.bank_book_id and ch.bank_book_id.id or False,
                        "bank_account_id": ch.bank_account_id and ch.bank_account_id.id or False,
                        "credit_card_date": ch.date_credit_card,
                        "credit_card_state": ch.state,
                        "amount": ch.amount,
                        })
            lines.append(line)
        rec['lines'] = lines

        return rec

    @api.onchange('type', 'bank_book_id')
    def _onchange_bank_book(self):
        from_account_id = to_account_id = False
        if self.bank_book_id:
            book = self.bank_book_id
            company = book.company_id
            if self.type==("RP"):
                to_account_id = book.account_id and book.account_id.id or False
                from_account_id = company.credit_card_postdate_in_account_id and company.credit_card_postdate_in_account_id.id or False
            elif self.type in ("PP"):
                from_account_id = book.account_id and book.account_id.id or False
                to_account_id = book.postdate_payment_account_id.id

        self.from_account_id = from_account_id
        self.to_account_id = to_account_id
        return

    @api.onchange('type', 'bank_account_id')
    def _onchange_bank_account(self):
        from_account_id = to_account_id = False
        if self.bank_account_id:
            book = self.bank_account_id 
            company = book.company_id
            if self.type==("RP"):
                to_account_id = book.account_id and book.account_id.id or False
                from_account_id = company.credit_card_postdate_in_account_id and company.credit_card_postdate_in_account_id.id or False
            elif self.type in ("PP"):
                from_account_id = book.account_id and book.account_id.id or False
                to_account_id = book.postdate_payment_account_id.id
        
        self.from_account_id = from_account_id
        self.to_account_id = to_account_id
        return

    @api.onchange('company_id', 'type')
    def _onchange_company_id(self):
        journal_id = fee_account_id = False
        if self.company_id:
            company = self.company_id
            fee_account_id = company.bank_charge_account_id and company.bank_charge_account_id.id or False
            if self.type==("RP"):
                journal_id = company.in_credit_card_journal_id and company.in_credit_card_journal_id.id or False
            elif self.type in ("PP"):
                journal_id = company.out_credit_card_journal_id and company.out_credit_card_journal_id.id or False

        self.fee_account_id = fee_account_id
        self.journal_id = journal_id
        return

    @api.onchange('fee_amount')
    def _onchange_fee_amount(self):
        self._amount_total()
        return

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super(AccountCreditCardPost, self).fields_view_get(view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        fields = res.get('fields',{})
        type = self.env['account.credit.card'].browse(self._context.get("active_id")).type
        if type == 'in':
            if fields:
                if fields.get('from_account_id'):
                    res['fields']['from_account_id']['string'] =_('Credit Card Account')

                if fields.get('to_account_id'):
                    res['fields']['to_account_id']['string'] =  _('Bank Account')

        if type == 'out':
            if fields:
                if fields.get('from_account_id'):
                    res['fields']['from_account_id']['string'] = _('Bank Account')

                if fields.get('to_account_id'):
                    res['fields']['to_account_id']['string'] = _('Credit Card Account')
        return res

    def _get_credit_cards(self):
        return self.env['account.credit.card'].browse(self._context.get('active_ids'))

    def get_cm_vals(self):
        """ Hook for extension """
        res = {
            'journal_id': self.journal_id and self.journal_id.id or False,
            'company_id': self.company_id and self.company_id.id or False,
            'partner_id': self.partner_id and self.partner_id.id or False,
            'bank_book_id': self.bank_book_id and self.bank_book_id.id or False,
            'bank_account_id': self.bank_account_id and self.bank_account_id.id or False,
            'account_id': self.account_id and self.account_id.id or False,
            'from_account_id': self.from_account_id and self.from_account_id.id or False,
            'to_account_id': self.to_account_id and self.to_account_id.id or False,
            'fee_account_id': self.fee_account_id and self.fee_account_id.id or False,
            'other_account_id': self.other_account_id and self.other_account_id.id or False,
            'fee_analytic_id': self.fee_analytic_id and self.fee_analytic_id.id or False,
            'name': "/",
            'date': self.date,
            'type': self.type,
            'state': "draft",
            'description': self.description,
            'comment': self.comment,
            'lines': [],
            'fee_amount': self.fee_amount,
        }

        lines = []
        credit_cards = self._get_credit_cards()
        for ch in credit_cards:
            line= (0,0,{"credit_card_id": ch.id,
                        "credit_card_bank_id": ch.bank_id and ch.bank_id.id or False,
                        "bank_book_id": ch.bank_book_id and ch.bank_book_id.id or False,
                        "bank_account_id": ch.bank_account_id and ch.bank_account_id.id or False,
                        "credit_card_date": ch.date_credit_card,
                        "credit_card_state": ch.state,
                        "amount": ch.amount,
                        })
            lines.append(line)
        res.update({'lines':lines})

        return res

    
    def create_credit_card_move(self):
        cm = self.env['account.credit.card.move'].create(self.get_cm_vals())
        cm.button_post()
        return {'type': 'ir.actions.act_window_close'}

class Accountcredit_cardPostLine(models.TransientModel):
    _name = "account.credit.card.post.line"
    _inherit = 'account.credit.card.move.line'

    credit_card_post_id = fields.Many2one('account.credit.card.post', string='Credit Card Transaction', readonly=True, ondeleted='cascade', index=True)
