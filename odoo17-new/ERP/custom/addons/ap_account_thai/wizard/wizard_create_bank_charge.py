# -*- coding: utf-8 -*-
# Copyright (C) 2011-present Almacom (Thailand) Ltd. All rights reserved.

from odoo import api, fields, models, _
import time

class create_bank_charge(models.TransientModel):
    _name="create.bank.charge"
    _description="Wizard create Bank Charge"

    date = fields.Date("Date" ,required=True)
    bank_book_id = fields.Many2one("account.bank.book","Bank Book",required=False)
    bank_account_id = fields.Many2one('account.journal', string="Bank Account", index=True, required=True,domain=[('type', '=', 'bank')])
    amount = fields.Float("Amount",required=True)
    analytic_account_id = fields.Many2one("account.analytic.account","Analytic Account")
    origin = fields.Char("Origin",size=128)
    journal_id = fields.Many2one('account.journal', string='Journal', readonly=True,index=True)

    def default_get(self, fields=None):
        model = self._context.get('active_model')
        obj = self.env[model].browse(self._context.get('active_id'))

        origin = ''
        if model in ('account.payment','account.advance','account.advance.clear','account.bank.transfer','account.bank.move','account.cheque.move','account.credit.card.move'):
            origin = obj.name
        elif model in ('account.invoice'):
            origin = obj.internal_number

        bank_account_id = False
        if model in ('account.bank.move', 'account.cheque.move', 'account.credit.card.move'):
            bank_account_id = obj.bank_account_id and obj.bank_account_id.id or False
        elif model in ('account.bank.transfer'):
            bank_account_id = obj.from_bank_account_id and obj.from_bank_account_id.id or False

        res = {
            'date': obj.date or time.strftime("%Y-%m-%d"),
            'origin': origin,
            'bank_account_id': bank_account_id,
        }
        return res

    def btn_create(self):
        bank_charge_obj = self.env["account.bank.move"]
        bank_charge_ids = []
        for bc in self:
            model = self._context.get('active_model')
            transfer_id = False
            cheque_move_id = False
            credit_card_move_id = False
            journal_id = False
            if model == 'account.bank.transfer':
                transfer_id = self._context.get('active_id')
                model_id = self.env[model].browse(self._context.get('active_id'))
                journal_id = model_id.company_id.bank_transfer_journal_id.id
            elif model =='account.cheque.move':
                cheque_move_id = self._context.get('active_id')
                model_id = self.env[model].browse(self._context.get('active_id'))
                journal_id = model_id.company_id.out_cheque_journal_id.id
            elif model =='account.credit.card.move':
                credit_card_move_id = self._context.get('active_id')
                model_id = self.env[model].browse(self._context.get('active_id'))
                journal_id = model_id.company_id.out_credit_card_journal_id.id
            elif model =='account.bank.move':
                model_id = self.env[model].browse(self._context.get('active_id'))
                journal_id = model_id._get_journal()



            obj = self.env[model].browse(self._context.get('active_id'))
            vals = { "name": '/'
                   , 'date': bc.date or False
                   , 'bank_account_id': bc.bank_account_id and bc.bank_account_id.id or False
                   , 'account_id': bc.bank_account_id.account_id and bc.bank_account_id.account_id.id or False
                   , 'amount': bc.amount or 0.0
                   , 'analytic_account_id': bc.analytic_account_id and bc.analytic_account_id.id or False
                   , 'origin': bc.origin or ''
                   , 'state': 'draft'
                   , 'transfer_id': transfer_id
                   , 'cheque_move_id': cheque_move_id
                   , 'credit_card_move_id': credit_card_move_id
                   # force set type=out, subtype=charge
                   , 'journal_id': journal_id
                   , 'type': 'out'
                   , 'subtype': 'charge'
                   }
            bank_charge = bank_charge_obj.create(vals)
            obj.bank_move_id = bank_charge # update reference
            bank_charge_ids.append(bank_charge.id)

        return {
            'name': 'Bank Charge',
            'view_type': 'form',
            "view_mode": 'tree,form',
            'res_model': 'account.bank.move',
            'type': 'ir.actions.act_window',
            'domain': [('id','in',bank_charge_ids)],
            'context': "{'type':'out','subtype':'charge'}"
        }

