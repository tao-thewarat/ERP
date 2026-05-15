# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
import odoo.addons.decimal_precision as dp
import time
from odoo.exceptions import UserError, ValidationError
from pprint import pprint as pp

class AccountBankTransfer(models.Model):
    _name = "account.bank.transfer"
    _inherit = ['mail.thread']
    _description = "Bank Transfer"
    _CONTROL = {'draft': [('readonly', False)]}
    _order = 'date desc, id desc'

    def _compute_bank_move_ids(self):
        self.bank_move_count = len(self.bank_move_ids)

    # Reference Fields
    from_bank_book_id = fields.Many2one('account.bank.book', string="From Bank Book",
        index=True, readonly=True, states=_CONTROL, required=False)
    to_bank_book_id = fields.Many2one('account.bank.book', string="To Bank Book",
        index=True, readonly=True, states=_CONTROL, required=False)

    from_bank_account_id = fields.Many2one('account.journal', string="From Bank Account",
        index=True, readonly=True,domain=[('type', '=', 'bank')], states=_CONTROL, required=True)
    to_bank_account_id = fields.Many2one('account.journal', string="To Bank Account",
        index=True, readonly=True,domain=[('type', '=', 'bank')], states=_CONTROL, required=True)


    from_account_id = fields.Many2one('account.account', string="From Account",
        index=True, readonly=True, states=_CONTROL, required=True,domain=[('deprecated', '=', False)])
    to_account_id = fields.Many2one('account.account', string="To Account",
        index=True, readonly=True, states=_CONTROL, required=True,domain=[('deprecated', '=', False)])
    
    # for multi-company    
    # company_id = fields.Many2one('res.company', string='Company', required=True, readonly=True, states=_CONTROL,index=True,
        # default=lambda self: self.env.user.company_id)
    company_id = fields.Many2one('res.company', string='Company', required=True, readonly=True, states=_CONTROL,index=True,
        default=lambda self: self.env.company)
    journal_id = fields.Many2one('account.journal', string='Journal', readonly=True, states=_CONTROL,index=True,)
    bank_moves = fields.One2many('account.bank.move', 'transfer_id', string='Bank Transaction', readonly=True)
    # fee_account_id = fields.Many2one('account.account', string="Fee Account", states=_CONTROL, default=lambda self: self.env.user.company_id.bank_charge_account_id,domain=[('deprecated', '=', False)],index=True,)
    fee_account_id = fields.Many2one('account.account', string="Fee Account", states=_CONTROL,domain=[('deprecated', '=', False)],index=True,)
    bank_move_ids = fields.One2many('account.bank.move', string='Bank Charges', related="bank_moves")
    bank_move_count = fields.Integer(string='# of Bank Charges', compute='_compute_bank_move_ids', readonly=True)

    # Documents
    name = fields.Char(string='Doc No.', required=True, index=True, copy=False, readonly=True, states=_CONTROL,
        default = "/")
    description = fields.Char(string='Description', readonly=True, states=_CONTROL)
    date = fields.Date(string='Doc Date', index=True, copy=False, default=fields.Date.context_today,
        required=True, readonly=True, states=_CONTROL)
    note = fields.Text('Notes', readonly=True, states=_CONTROL)
    state = fields.Selection(
        [('draft', 'Draft')
        ,('posted', 'Posted')
        ,('canceled', 'Cancelled')], readonly=True, index=True, required=True, default = "draft")

    amount = fields.Float(string='Amount', required=True, digits='Account', states=_CONTROL, readonly=True,
        default=lambda self: self._context.get('amount',0.0))
    fee_amount = fields.Float(string='Fee Amount', digits='Account', states=_CONTROL, readonly=True)
    move_id = fields.Many2one("account.move","Journal Entry",readonly=True,index=True)
    vat_lines = fields.One2many('account.tax.line', 'bank_transfer_id', string='VAT Lines', domain=[('tax_id.tax_group_id.tax_type', '=', 'vat')],)
    wht_lines = fields.One2many('account.tax.line', 'bank_transfer_id', string='WHT Lines', domain=[('tax_id.tax_group_id.tax_type', '=', 'wht')],)



    
    @api.constrains('description','amount','from_bank_account_id','to_bank_account_id')
    def _check_action_copy(self):
        if self.description and self.from_bank_account_id and self.to_bank_account_id and self.amount:
            if self.search_count([('description', '=', self.description),('from_bank_account_id', '=', self.from_bank_account_id),('to_bank_account_id', '=', self.to_bank_account_id),('amount', '=', self.amount)]) > 1:
                raise ValidationError(_('ตรวจสอบพบ Transaction (%s) ซ้ำ : Contact admin') % self.name)





    @api.model
    def _get_journal(self):
        res = self.company_id.bank_transfer_journal_id and self.company_id.bank_transfer_journal_id.id or False
        return res

    @api.onchange('from_bank_book_id')
    def _onchange_from_bank_book(self):
        vals = {}
        if self.from_bank_book_id:
            vals = {
                "from_account_id": self.from_bank_book_id.account_id.id,
            }
        return {"value" : vals}

    @api.onchange('to_bank_book_id')
    def _onchange_to_bank_book(self):
        vals = {}
        if self.to_bank_book_id:
            vals = {
                "to_account_id": self.to_bank_book_id.account_id.id,
            }
        return {"value" : vals}


    @api.onchange('from_bank_account_id')
    def _onchange_from_bank_account(self):
        vals = {}
        if self.from_bank_account_id:
            vals = {
                "from_account_id": self.from_bank_account_id.account_id.id,
            }
        return {"value" : vals}

    @api.onchange('to_bank_account_id')
    def _onchange_to_bank_account(self):
        vals = {}
        if self.to_bank_account_id:
            vals = {
                "to_account_id": self.to_bank_account_id.account_id.id,
            }
        return {"value" : vals}

    @api.onchange('company_id')
    def _onchange_company(self):
        vals = {}
        if self.company_id:
            journal_id = self._get_journal()
            vals["journal_id"] = journal_id
        return {"value" : vals}

    
    def _set_sequence(self):
        if not self:
           return
        res = ''
        seq='bank.transfer'
        sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
        sequence_id = sequence_id and sequence_id[0] or False
        if sequence_id:
            res = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
        else:
            raise UserError(_('Plase set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
        return res

    
    def button_cancel(self):
        if not self:
           return

        for bt in self:
            if bt.move_id:
                bt.move_id.reverse_moves()
            for wht in bt.wht_lines:
                wht.button_cancel()
            for vat in bt.vat_lines:
                vat.button_cancel()
            bt.state = 'canceled'
        return True

    # 
    # def button_post_old(self):
    #     if not self:
    #        return
    #     for bt in self:
    #         if not bt.journal_id:
    #             raise UserError(_("No Journal set on the Bank Transfer"))

    #         new_name = bt._set_sequence()[0]
    #         if not new_name:
    #             raise UserError(_("Missing bank transfer sequence"))
    #         bt.name = new_name
    #         journal_id = bt.journal_id.id

    #         to_vals = {
    #                 #"journal_id": bt.company_id.bank_journal_id.id,
    #                 "journal_id": journal_id,
    #                 "transfer_id": bt.id,
    #                 "bank_book_id": bt.to_bank_book_id.id,
    #                 "bank_account_id":bt.to_bank_account_id.id,
    #                 "date": bt.date,
    #                 "account_id": bt.to_account_id.id,
    #                 #"other_account_id": bt.company_id.transfer_account_id.id,
    #                 "other_account_id": bt.to_account_id.id, #temporary
    #                 "company_id": bt.company_id.id,
    #                 "name": '/',
    #                 "origin": bt.name,
    #                 "description": bt.description,
    #                 "type": 'in',
    #                 "subtype": 'transfer',
    #                 "state": 'draft',
    #                 "amount": bt.amount,
    #                     }
    #         to_bank_move = self.env["account.bank.move"].create(to_vals)
    #         to_bank_move.with_context(subtype='transfer', type='in').button_post()

    #         from_vals = {
    #                 #"journal_id": bt.company_id.bank_journal_id.id,
    #                 "journal_id": journal_id,
    #                 "transfer_id": bt.id,
    #                 "bank_book_id": bt.from_bank_book_id.id,
    #                 "bank_account_id": bt.from_bank_account_id.id,
    #                 "date": bt.date,
    #                 "account_id": bt.from_account_id.id,
    #                 #"other_account_id": bt.company_id.transfer_account_id.id,
    #                 "other_account_id": bt.from_account_id.id, #temporary
    #                 "company_id": bt.company_id.id,
    #                 "name": '/',
    #                 "origin": bt.name,
    #                 "description": bt.description,
    #                 "type": 'out',
    #                 "subtype": 'transfer',
    #                 "state": 'draft',
    #                 "amount": bt.amount,
    #                     }

    #         from_bank_move = self.env["account.bank.move"].create(from_vals)
    #         from_bank_move.with_context(subtype='transfer', type='out').button_post()

    #         chareg_vals = {
    #                 #"journal_id": bt.company_id.bank_journal_id.id,
    #                 "journal_id": journal_id,
    #                 "transfer_id": bt.id,
    #                 "bank_book_id": bt.from_bank_book_id.id,
    #                 "date": bt.date,
    #                 "account_id": bt.from_account_id.id,
    #                 #"other_account_id": bt.company_id.bank_charge_account_id.id,
    #                 "other_account_id": bt.from_account_id.id, #temporary
    #                 "company_id": bt.company_id.id,
    #                 "name": '/',
    #                 "origin": bt.name,
    #                 "description": bt.description,
    #                 "type": 'out',
    #                 "subtype": 'charge',
    #                 "state": 'draft',
    #                 "amount": bt.fee_amount,
    #                     }
    #         charge_bank_move = self.env["account.bank.move"].create(chareg_vals)
    #         charge_bank_move.with_context(subtype='charge', type='out').button_post()
    #         bt.create_journal_entry()

    #         bt.state = 'posted'

    #     return True

    
    def button_post(self):
        lines = []

        #add fields Referent by model and id
        aref = 'account.bank.transfer,%s'%(self.id)

        if not self:
           return

        for bt in self:
            if not bt.journal_id:
                raise ValidationError(_('Error'), _('No Journal set on the Bank Transfer'))

            new_name = bt._set_sequence()[0]
            if not new_name:
                raise UserError(_("Missing sequence"))
            bt.name = new_name
            # aref = 'account.bank.transfer,%s'%(bt.id)

            #TODO : try to get move_line descrtion
            #lname = _("Bank Transfer from %s to %s")%(bt.from_bank_book_id.name,bt.to_bank_book_id.name)
            lname = _("Bank Transfer from %s to %s")%(bt.from_bank_account_id.name,bt.to_bank_account_id.name)
            lref = bt.name
            description = bt.description or ''
            company_id = bt.company_id.id
            #self._context.update({'company_id':company_id})

            # find accounting period
            #period_id = self.pool.get('account.period').\
                #find(cr,uid,date=bt.date,context=context)[0]

            vals={
                "account_id": bt.to_account_id.id,
                "debit": bt.amount,
                "credit": 0.0,
                "name": lname,
                "ref": lref,
                "origin": new_name,
                "date": bt.date,
            }
            lines.append((0,0,vals))

            # don't use fee_amount, create at menu "Bank Charge"
            if bt.fee_amount:
                if not bt.fee_account_id:
                    raise ValidationError(_('No Bank Charge Account set on the Bank Transfer'))

                # fee_amount entry
                vals={
                    "account_id": bt.fee_account_id.id,
                    "debit": bt.fee_amount,
                    "credit": 0.0,
                    "name": lname,
                    "ref": lref,
                    "date": bt.date,
                }
                lines.append((0,0,vals))

            # bank_transfer entry
            vals={
                "account_id": bt.from_account_id.id,
                "debit": 0.0,
                "credit": (bt.amount or 0.0)+(bt.fee_amount or 0.0),
                "name": bt.name,
                "name": lname,
                "ref": lref,
                "date": bt.date,
            }
            lines.append((0,0,vals))

            # Create account.move
            vals={
                "ref": lref,
                "description": description,
                "journal_id": bt.journal_id.id,
                #"period_id": period_id,
                "date": bt.date,
                'company_id': company_id,
                'line_ids': lines,
                "origin": bt.name,
                "aref":aref,

            }
            move = self.env["account.move"].create(vals)
            move.post()
            bt.write({"state":"posted","move_id":move.id})
        return True

    
    def preview_post(self):
        lines = []
        for bt in self:
            if not bt.journal_id:
                raise ValidationError(_('Error'), _('No Journal set on the Bank Transfer'))

            new_name = '/'
            if not new_name:
                raise UserError(_("Missing sequence"))
            bt.name = new_name

            #TODO : try to get move_line descrtion
            #lname = _("Bank Transfer from %s to %s")%(bt.from_bank_book_id.name,bt.to_bank_book_id.name)
            lname = _("Bank Transfer from %s to %s")%(bt.from_bank_account_id.name,bt.to_bank_account_id.name)
            lref = bt.name
            description = bt.description or ''
            company_id = bt.company_id.id
            #self._context.update({'company_id':company_id})

            # find accounting period
            #period_id = self.pool.get('account.period').\
                #find(cr,uid,date=bt.date,context=context)[0]

            vals={
                "account_id": bt.to_account_id.id,
                "debit": bt.amount,
                "credit": 0.0,
                "name": lname,
                "ref": lref,
                "date": bt.date,
                "bank_transfer_id":bt.id,
            }
            lines.append((0,0,vals))

            # don't use fee_amount, create at menu "Bank Charge"
            if bt.fee_amount:
                if not bt.fee_account_id:
                    raise ValidationError(_('No Bank Charge Account set on the Bank Transfer'))

                # fee_amount entry
                vals={
                    "account_id": bt.fee_account_id.id,
                    "debit": bt.fee_amount,
                    "credit": 0.0,
                    "name": lname,
                    "ref": lref,
                    "date": bt.date,
                    "bank_transfer_id":bt.id,
                }
                lines.append((0,0,vals))

            # bank_transfer entry
            vals={
                "account_id": bt.from_account_id.id,
                "debit": 0.0,
                "credit": (bt.amount or 0.0)+(bt.fee_amount or 0.0),
                "name": bt.name,
                "name": lname,
                "ref": lref,
                "date": bt.date,
                "bank_transfer_id":bt.id,
            }
            lines.append((0,0,vals))

            # Create account.move
            vals={
                "ref": lref,
                "description": description,
                "journal_id": bt.journal_id.id,
                #"period_id": period_id,
                "date": bt.date,
                'company_id': company_id,
                'line_ids': lines,
                "origin": bt.name,
                "bank_transfer_id":bt.id,
            }
            self.env["account.move.preview"].create(vals)

        return True

    
    def button_preview(self):
        if not self.id:
            raise UserError(_('You cannot data.'))
        else:
            move_preview = self.env['account.move.preview'].search([('bank_transfer_id','=',self.id)])
            move_preview_line = self.env['account.move.preview.lines'].search([('bank_transfer_id','=',self.id)])

            if not move_preview_line:
                self.preview_post()
            else:
                move_preview.unlink()
                move_preview_line.unlink()
                self.preview_post()
        return {
            'name': _('Preview Journal Entries'),
            'view_type': 'form',
            'view_mode': 'tree',
            'res_model': 'account.move.preview.lines',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'target':"new",
            'context':"{'action_id':active_id}",
            'domain': [('bank_transfer_id', '=', self.id)],
        }

    
    def button_draft(self):
        for bt in self:
            raise UserError(_('You cannot Back to Draft . You must cancel only.'))
            # bt.write({"state":"draft"})
        return True

    
    def action_view_bank_move(self):
        bank_move_ids = self.mapped('bank_move_ids')
        action = self.env.ref('ac_account_thai.act_bank_charge').read()[0]
        if len(bank_move_ids) > 1:
            action['domain'] = [('id', 'in', bank_move_ids.ids)]
            action['context'] = {}
        elif len(bank_move_ids) == 1:
            action['views'] = [(self.env.ref('ac_account_thai.view_bank_move_form').id, 'form')]
            action['res_id'] = bank_move_ids.ids[0]
        else:
            action = {'type': 'ir.actions.act_window_close'}
        return action

    
    def unlink(self):
        check = [(obj) for obj in self if obj.state not in ('draft') or (obj.name and obj.name != '/')]
        if check:
            raise UserError(_('You cannot delete. You must cancel only.'))
        else:
            return super(AccountBankTransfer, self).unlink()





