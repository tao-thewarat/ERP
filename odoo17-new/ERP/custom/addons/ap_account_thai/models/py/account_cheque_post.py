# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
import odoo.addons.decimal_precision as dp
import time
from pprint import pprint as pp
from odoo.exceptions import UserError, ValidationError

MAP_CHEQUE_TYPE_CHEQUE_MOVE_TYPE = {
    'in': 'RP',
    'out': 'PP',
}

class AccountChequePost(models.TransientModel):
    _name = "account.cheque.post"
    _inherit = 'account.cheque.move'

    lines = fields.One2many('account.cheque.post.line', 'cheque_post_id', string='Cheques Lines', required=True )

    @api.model
    def default_get(self, fields):
        rec = super(AccountChequePost, self).default_get(fields)
        context = dict(self._context or {})
        active_model = context.get('active_model')
        active_ids = context.get('active_ids')

        # Checks on context parameters
        if not active_model or not active_ids:
            raise UserError(_("Programmation error: wizard action executed without active_model or active_ids in context."))
        if active_model != 'account.cheque':
            raise UserError(_("Programmation error: the expected model for this action is 'account.cheque'. The provided one is '%d'.") % active_model)

        # Checks on received cheques records
        cheques = self.env[active_model].browse(active_ids)
        if any(cheque.state != 'H' for cheque in cheques):
            raise UserError(_("You can only post cheque for on-hand cheques"))
        if any(MAP_CHEQUE_TYPE_CHEQUE_MOVE_TYPE[ch.type] != MAP_CHEQUE_TYPE_CHEQUE_MOVE_TYPE[cheques[0].type] for ch in cheques):
            raise UserError(_("You cannot mix Cheque Receipt and Cheque Payment in a single cheque transaction."))
        if any(ch.bank_book_id != cheques[0].bank_book_id and ch.type == 'out' for ch in cheques):
            raise UserError(_("You cannot mix bank book in a single cheque Cheque Honor (Payment)."))

        rec.update({
            'company_id': self.env.user.company_id.id,
            'name': "/",
            'state': "draft",
            'type': cheques[0].type == 'in' and "RP" or "PP",
        })
        lines = []
        for ch in cheques:
            line= (0,0,{"cheque_id": ch.id,
                        "cheque_bank_id": ch.bank_id and ch.bank_id.id or False,
                        "bank_book_id": ch.bank_book_id and ch.bank_book_id.id or False,
                        "cheque_date": ch.date_cheque,
                        "cheque_state": ch.state,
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
                from_account_id = company.cheque_postdate_in_account_id and company.cheque_postdate_in_account_id.id or False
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
                journal_id = company.in_cheque_journal_id and company.in_cheque_journal_id.id or False
            elif self.type in ("PP"):
                journal_id = company.out_cheque_journal_id and company.out_cheque_journal_id.id or False

        self.fee_account_id = fee_account_id
        self.journal_id = journal_id
        return

    @api.onchange('fee_amount')
    def _onchange_fee_amount(self):
        self._amount_total()
        return

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super(AccountChequePost, self).fields_view_get(view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        fields = res.get('fields',{})
        type = self.env['account.cheque'].browse(self._context.get("active_id")).type
        if type == 'in':
            if fields:
                if fields.get('from_account_id'):
                    res['fields']['from_account_id']['string'] =_('Cheque Account')

                if fields.get('to_account_id'):
                    res['fields']['to_account_id']['string'] =  _('Bank Account')

        if type == 'out':
            if fields:
                if fields.get('from_account_id'):
                    res['fields']['from_account_id']['string'] = _('Bank Account')

                if fields.get('to_account_id'):
                    res['fields']['to_account_id']['string'] = _('Cheque Account')
        return res

    def _get_cheques(self):
        return self.env['account.cheque'].browse(self._context.get('active_ids'))

    def get_cm_vals(self):
        """ Hook for extension """
        res = {
            'journal_id': self.journal_id and self.journal_id.id or False,
            'company_id': self.company_id and self.company_id.id or False,
            'partner_id': self.partner_id and self.partner_id.id or False,
            'bank_book_id': self.bank_book_id and self.bank_book_id.id or False,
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
        cheques = self._get_cheques()
        for ch in cheques:
            line= (0,0,{"cheque_id": ch.id,
                        "cheque_bank_id": ch.bank_id and ch.bank_id.id or False,
                        "bank_book_id": ch.bank_book_id and ch.bank_book_id.id or False,
                        "cheque_date": ch.date_cheque,
                        "cheque_state": ch.state,
                        "amount": ch.amount,
                        })
            lines.append(line)
        res.update({'lines':lines})

        return res

    @api.multi
    def create_cheque_move(self):
        cm = self.env['account.cheque.move'].create(self.get_cm_vals())
        cm.button_post()
        return {'type': 'ir.actions.act_window_close'}

class AccountChequePostLine(models.TransientModel):
    _name = "account.cheque.post.line"
    _inherit = 'account.cheque.move.line'

    cheque_post_id = fields.Many2one('account.cheque.post', string='Cheque Transaction', readonly=True, ondeleted='cascade', index=True)
