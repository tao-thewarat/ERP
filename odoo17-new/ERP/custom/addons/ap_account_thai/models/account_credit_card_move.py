# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
import odoo.addons.decimal_precision as dp
import time
from odoo.exceptions import UserError, ValidationError
from pprint import pprint as pp

class AccountCreditCardMove(models.Model):
    _name = "account.credit.card.move"
    _inherit = ['mail.thread']
    _description = "Credit Card Transaction"
    _CONTROL = {'draft': [('readonly', False)]}
    _order = 'date desc, id desc'

    
    @api.depends('lines.amount', 'fee_amount', 'vat_lines.amount', 'wht_lines.amount')
    def _amount_total(self):
        for rec in self:
            amount_credit_card = amount_credit_card_thb = amount_total_thb = amount_charge = amount_vat = amount_wht = amount_total = 0.0
            for line in rec.lines:
                amount_credit_card += line.credit_card_id.amount
                currency_id =  line.credit_card_id.currency_id.with_context(date=self.date,type= rec.type,rate = line.currency_rate)
                amount_credit_card_thb += currency_id.compute(line.credit_card_id.amount,self.company_id.currency_id)
            for vat in rec.vat_lines:
                amount_vat += vat.amount
            for wht in rec.wht_lines:
                amount_wht += wht.amount
            if rec.fee_amount:
                amount_charge = rec.fee_amount
            if rec.type.startswith('R'): # receive
                amount_total = amount_credit_card - amount_charge - amount_vat - amount_wht
                amount_total_thb = amount_credit_card_thb - amount_charge - amount_vat - amount_wht
            elif rec.type.startswith('P'): # payment
                amount_total = amount_credit_card + amount_charge - amount_vat - amount_wht
                amount_total_thb = amount_credit_card_thb + amount_charge - amount_vat - amount_wht
            rec.amount_wht = amount_wht
            rec.amount_vat = amount_vat
            rec.amount_credit_card = amount_credit_card
            rec.amount_charge = amount_charge
            rec.amount_total = amount_total
            rec.amount_total_thb = amount_total_thb
            rec.amount_credit_card_thb = amount_credit_card_thb

    # Reference Fields
    move_id = fields.Many2one('account.move', string='Journal Entry', readonly=True,index=True,)
    company_id = fields.Many2one('res.company', string='Company', required=True, states=_CONTROL,index=True,)
    partner_id = fields.Many2one('res.partner', string="Partner", index=True, states=_CONTROL)
    bank_book_id = fields.Many2one('account.bank.book', string="Bank Book", index=True, states=_CONTROL, required=False)
    bank_account_id = fields.Many2one('account.journal', string="Bank Account", index=True, states=_CONTROL, required=True,domain=[('type', '=', 'bank')])
    account_id = fields.Many2one('account.account', string="Account",domain=[('deprecated', '=', False)], states=_CONTROL,index=True,)
    from_account_id = fields.Many2one('account.account', string="From Account",domain=[('deprecated', '=', False)], states=_CONTROL,index=True,)
    to_account_id = fields.Many2one('account.account', string="To Account",domain=[('deprecated', '=', False)], states=_CONTROL,index=True,)
    fee_account_id = fields.Many2one('account.account', string="Fee Account",domain=[('deprecated', '=', False)], states=_CONTROL,index=True,)
    other_account_id = fields.Many2one('account.account', string="Other Account",domain=[('deprecated', '=', False)], states=_CONTROL,index=True,)
    journal_id = fields.Many2one('account.journal', string='Journal', readonly=True, states=_CONTROL,index=True,)
    fee_analytic_id = fields.Many2one('account.analytic.account', string='Bank Charge Analytic', readonly=True, states=_CONTROL,index=True,)

    bank_move_ids = fields.One2many('account.bank.move','credit_card_move_id', string='Bank Charges',)
    bank_move_count = fields.Integer(string='# of Bank Charges', compute='_compute_bank_move_ids', readonly=True)

    # Documents
    name = fields.Char(string='Doc No.', required=True, index=True, copy=False, states=_CONTROL)
    date = fields.Date(string='Doc Date', index=True, copy=False, default=fields.Date.context_today, states=_CONTROL)
    type = fields.Selection(
        [('RP', 'Credit Card Receipt Honor')
        ,('PP', 'Credit Card Payment Honor')], index=True, states=_CONTROL)
    state = fields.Selection(
        [('draft', 'Draft')
        ,('posted', 'Posted')
        ,('canceled', 'Cancelled')], readonly=True, index=True, required=True,)
    description = fields.Text(string='Description', copy=False, states=_CONTROL)
    comment = fields.Text('Additional Information', readonly=True, states=_CONTROL)
    lines = fields.One2many('account.credit.card.move.line', 'credit_card_move_id',
        string='Credit Cards Lines', states=_CONTROL, required=True )
    vat_lines = fields.One2many('account.tax.line', 'credit_card_move_id',
        string='VAT Lines', domain=[('tax_id.tax_group_id.tax_type', '=', 'vat')],)
    wht_lines = fields.One2many('account.tax.line', 'credit_card_move_id',
        string='WHT Lines', domain=[('tax_id.tax_group_id.tax_type', '=', 'wht')],)


    fee_amount = fields.Float(string='Fee Amount', digits=dp.get_precision('Account'), states=_CONTROL)
    amount_credit_card = fields.Float(string='Credit Card',
        store=True, readonly=True, compute='_amount_total', track_visibility='always')
    amount_wht = fields.Float(string='WHT',
        store=True, readonly=True, compute='_amount_total', track_visibility='always')
    amount_vat = fields.Float(string='VAT',
        store=True, readonly=True, compute='_amount_total', track_visibility='always')
    amount_charge = fields.Float(string='Charge',
        store=True, readonly=True, compute='_amount_total', track_visibility='always')
    amount_total = fields.Float(string='Total',
        store=True, readonly=True, compute='_amount_total', track_visibility='always')
    amount_total_thb = fields.Float(string='Total (THB)',
        store=True, readonly=True, compute='_amount_total', track_visibility='always')
    amount_credit_card_thb = fields.Float(string='Credit Card (THB)',
        store=True, readonly=True, compute='_amount_total', track_visibility='always')

    credit_card_ids = fields.One2many('account.credit.card', string='Credit Card Domain', compute='onchange_lines')

    
    def _set_sequence(self):
        if not self:
           return
        type = self.type
        if type == 'RP':
            seq='credit card.honor.received'
        elif type == 'PP':
            seq='credit card.honor.payment'
        sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
        sequence_id = sequence_id and sequence_id[0] or False
        if sequence_id:
            res = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
        else:
            raise UserError(_('Plase set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
        return res

    @api.model
    def default_get(self, fields):
        rec = super(AccountCreditCardMove, self).default_get(fields)
        if 'company_id' in fields:
            # for multi-company
            # rec["company_id"] = self.env.user.company_id.id
            rec["company_id"] = self.env.company.id
        if 'name' in fields:
            rec['name'] = "/"
        if 'state' in fields:
            rec['state'] = "draft"
        if 'type' in fields:
            rec['type'] = self._context.get('type', False)
        return rec

    @api.onchange('type', 'bank_account_id')
    def _onchange_bank_book(self):
        from_account_id = to_account_id = False
        if self.bank_account_id:
            book = self.bank_account_id
            if self.type==("RP"):
                to_account_id = book.account_id and book.account_id.id or False
                from_account_id = book.creditcard_account_id and book.creditcard_account_id.id or False
            elif self.type in ("PP"):
                from_account_id = book.account_id.id
                to_account_id = book.creditcard_account_id and book.creditcard_account_id.id or False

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

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super(AccountCreditCardMove, self).fields_view_get(view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        fields=res.get('fields',{})
        if self._context.get('type','') in ('RP'):
            if fields:
                if fields.get('from_account_id'):
                    res['fields']['from_account_id']['string'] =_('Credit Card Account')

                if fields.get('to_account_id'):
                    res['fields']['to_account_id']['string'] =  _('Bank Account')

        if self._context.get('type','') in ('PP'):
            if fields:
                if fields.get('from_account_id'):
                    res['fields']['from_account_id']['string'] = _('Bank Account')

                if fields.get('to_account_id'):
                    res['fields']['to_account_id']['string'] = _('Credit Card Account')
        return res

    
    def create_bank_move(self):
        states={
            'RP': (('H','B','R'),'P'),
            'PP': (('H',),'P'),
        }

        for cm in self:

            # update credit_card state
            #from_states=states[cm.type][0]
            to_state=states[cm.type][1]

            for line in cm.lines:
                cq=line.credit_card_id
                #if cq.state not in from_states:
                    #raise UserError(_("Could not process credit_card %s, invalid status")%cq.number)

                #TODO: check bank move
                #if cm.type in ("RP","PP"):
                    ## create bank move
                    #vals={
                        #"name": cm.name,
                        #"date": cm.date,
                        #"bank_account_id": cm.bank_account_id.id,
                        #"amount": cq.amount,
                        #"type": cm.type in ("RP") and "in" or "out",
                        #"subtype": "transfer",
                        #"state": "posted",
                        #"credit_card_no": cq.number,
                        #"account_id": cm.bank_account_id.account_id.id,
                        #"fee_amount": line.fee_amount,
                        #"move_id": cm.move_id.id,
                        #"notes": line.name or cm.description or '',
                        #"description": line.name or cm.description or '',
                        #"journal_id": cm.journal_id.id,
                    #}

                    #bm= self.env["account.bank.move"].create(vals)
                    #line.write({"bank_move_id":bm.id})
                cq.write({"state":to_state})

        return True

    
    def button_post(self):
        #description mapping
        desc_map={
                "RP":_("Credit Card Receipt Honor"),
                "PP":_("Credit Card Payment Honor"),
            }

        #add fields Referent by model and id
        aref = 'account.credit.card.move,%s'%(self.id)

        for rec in self:
            # Set sequence
            rec.name = rec._set_sequence()[0]

            company_id = rec.company_id.id
            date = rec.date
            lref = rec.name
            lname = rec.description or ( desc_map[rec.type] +":"+ (rec.bank_account_id  and rec.bank_account_id.bank_acc_number or "") )
            partner_id = rec.partner_id.id

            for line in rec.lines:
                if date < line.credit_card_id.date_credit_card:
                    raise UserError(_("Credit Card Honor date is less than credit_card date"))

            if not rec.bank_account_id:
                raise UserError(_("Missing bank account"))

            if not rec.lines:
                raise UserError(_("Missing credit cards lines"))

            # post journal entry
            # FIXME :Which type no need to make entry
            if rec.journal_id:
                company_id = self.company_id.id
                self.with_context(company_id = company_id)

                vals={
                    "journal_id": rec.journal_id.id,
                    "date": date,
                    "ref": rec.name,
                    "origin": rec.name,
                    "aref":aref,
                    "description": rec.description,
                    'company_id':company_id,
                    "vat_lines": [(4,vat.id) for vat in rec.vat_lines],
                    "wht_lines": [(4,wht.id) for wht in rec.wht_lines],
                }
                lines=[]
                move = self.env["account.move"].create(vals)
                rec.write({"move_id":move.id})

                #when journal specified need account_id
                if not rec.to_account_id or not rec.from_account_id:
                    raise UserError(_("Missing account"))
                amount_total = rec.amount_total_thb
                amount_credit_card = rec.amount_credit_card_thb
                #amount_total = rec.amount_total
                #amount_credit_card = rec.amount_credit_card
                fee_amount = rec.amount_charge

                payment = ''
                invoice =''
                advance = ''
                advance_clear = ''
                voucher =''
                for payments in self.lines:
                    if payments.credit_card_id.payment_id:
                        payment =payments.credit_card_id.payment_id.id
                    if payments.credit_card_id.invoice_id:
                        invoice = payments.credit_card_id.invoice_id.id
                    if payments.credit_card_id.advance_id:
                        advance =  payments.credit_card_id.advance_id.id
                    if payments.credit_card_id.advance_clear_id:
                        advance_clear = payments.credit_card_id.advance_clear_id.id
                    if payments.credit_card_id.voucher_id:
                        voucher = payments.credit_card_id.voucher_id.id

                #Only apply for credit_card receive honor
                if rec.other_account_id and rec.type not in ("RP"):
                    raise UserError(_("Process credit card with Other account not yet support for this type !"))

                if rec.other_account_id:
                    amount_total-=rec.amount_wht
                    vals={
                        "move_id": move.id,
                        "account_id": rec.other_account_id.id,
                        "debit":  rec.amount_wht,
                        "credit": 0.0 ,
                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date,
                    }
                    lines.append(vals)

                vals={
                    "move_id": move.id,
                    "account_id": rec.to_account_id.id,
                    "debit": amount_total ,
                    "credit": 0.0,
                    "name": lname,
                    "ref": lref,
                    "partner_id": partner_id,
                    "date": date,
                    "payment_id": payment,
                    "invoice_id": invoice,
                    "advance_id": advance,
                    "advance_clear_id": advance_clear,
                    "voucher_id": voucher,
                }
                lines.append(vals)
                vals={
                    "move_id": move.id,
                    "account_id": rec.from_account_id.id,
                    "debit": 0.0,
                    "credit": amount_credit_card,
                    "name": lname,
                    "ref": lref,
                    "partner_id": partner_id,
                    "date": date,
                }
                lines.append(vals)


                if fee_amount and rec.type not in ("RP"):
                    raise UserError(_("Can't record bank charge for this type of credit card transaction"))

                if fee_amount:
                    if not rec.fee_account_id:
                        raise UserError(_("Missing bank charge account"))
                    vals={
                        "move_id": move.id,
                        "account_id": rec.fee_account_id.id,
                        "debit": fee_amount,
                        "credit": 0.0,
                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date,
                    }
                    lines.append(vals)

                # Make withholding tax entries
                for wht in rec.wht_lines:
                    if not wht.ref and rec.type=='out':
                        raise UserError(_("WHT Doc No Missing"))

                    #wht amount is 0 skip it
                    if not wht.amount:
                        continue
                    vals={
                        "account_id": wht.account_id.id,
                        "debit": rec.type=="RP" and wht.amount or 0.0,
                        "credit": rec.type=="PP" and wht.amount or 0.0,
                        "name": lname,
                        "partner_id": wht.partner_id.id,
                        "ref": lref,
                        "date": date,
                    }
                    lines.append(vals)

                for vat in rec.vat_lines:
                    amt=rec.type=="RP" and vat.amount or -vat.amount
                    amt=rec.type=="PP" and -vat.amount or vat.amount

                    vals={
                        "account_id": vat.account_id.id,
                        "debit": amt>0.0 and amt or 0.0,
                        "credit": amt<0.0 and -amt or 0.0,
                        "name": lname,
                        "ref": lref,
                        "partner_id": vat.partner_id.id,
                        "date": date,
                    }
                    lines.append(vals)

                aml_obj = self.env['account.move.line'].with_context(check_move_validity=False)
                for l in lines:
                    l['move_id']=move.id
                    aml_obj.create(l)

                move.post()

                rec.create_bank_move()

            rec.write({"state":"posted"})
        return True

    
    def preview_post(self):
        desc_map={
                "RP":_("Credit Card Receipt Honor"),
                "PP":_("Credit Card Payment Honor"),
            }
        for rec in self:
            # Set sequence

            company_id = rec.company_id.id
            date = rec.date
            lref = rec.name
            lname = rec.description or ( desc_map[rec.type] +":"+ (rec.bank_account_id  and rec.bank_account_id.bank_acc_number or "") )
            partner_id = rec.partner_id.id

            for line in rec.lines:
                if date < line.credit_card_id.date_credit_card:
                    raise UserError(_("Credit Card Honor date is less than credit_card date"))

            if not rec.bank_account_id:
                raise UserError(_("Missing bank account"))

            if not rec.lines:
                raise UserError(_("Missing credit cards lines"))

            # post journal entry
            # FIXME :Which type no need to make entry
            if rec.journal_id:
                company_id = self.company_id.id
                self.with_context(company_id = company_id)
                vals={
                    "name": '/',
                    "ref":  rec.name,
                    "journal_id":  rec.journal_id.id,
                    "date":  rec.date,
                    'company_id': rec.company_id.id,
                    'state':'posted',
                    "credit_Card_id":  rec.id,
                    #"origin": obj.name,
                    'line_ids': [],
                }

                lines=[]
                move = self.env["account.move.preview"].create(vals)
                #when journal specified need account_id
                if not rec.to_account_id or not rec.from_account_id:
                    raise UserError(_("Missing account"))
                amount_total = rec.amount_total_thb
                amount_credit_card = rec.amount_credit_card_thb
                fee_amount = rec.amount_charge

                #Only apply for credit_card receive honor
                if rec.other_account_id and rec.type not in ("RP"):
                    raise UserError(_("Process credit card with Other account not yet support for this type !"))

                if rec.other_account_id:
                    amount_total-=rec.amount_wht
                    vals={
                        "move_id": move.id,
                        "account_id": rec.other_account_id.id,
                        "debit":  rec.amount_wht,
                        "credit": 0.0 ,
                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date,
                        "credit_Card_id":  rec.id,
                    }
                    lines.append(vals)

                vals={
                    "move_id": move.id,
                    "account_id": rec.to_account_id.id,
                    "debit": amount_total ,
                    "credit": 0.0,
                    "name": lname,
                    "ref": lref,
                    "partner_id": partner_id,
                    "date": date,
                    "credit_Card_id":  rec.id,
                }
                lines.append(vals)
                vals={
                    "move_id": move.id,
                    "account_id": rec.from_account_id.id,
                    "debit": 0.0,
                    "credit": amount_credit_card,
                    "name": lname,
                    "ref": lref,
                    "partner_id": partner_id,
                    "date": date,
                    "credit_Card_id":  rec.id,
                }
                lines.append(vals)


                if fee_amount and rec.type not in ("RP"):
                    raise UserError(_("Can't record bank charge for this type of credit card transaction"))

                if fee_amount:
                    if not rec.fee_account_id:
                        raise UserError(_("Missing bank charge account"))
                    vals={
                        "move_id": move.id,
                        "account_id": rec.fee_account_id.id,
                        "debit": fee_amount,
                        "credit": 0.0,
                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date,
                        "credit_Card_id":  rec.id,
                    }
                    lines.append(vals)

                # Make withholding tax entries
                for wht in rec.wht_lines:
                    if not wht.ref and rec.type=='out':
                        raise UserError(_("WHT Doc No Missing"))

                    #wht amount is 0 skip it
                    if not wht.amount:
                        continue
                    vals={
                        "account_id": wht.account_id.id,
                        "debit": rec.type=="RP" and wht.amount or 0.0,
                        "credit": rec.type=="PP" and wht.amount or 0.0,
                        "name": lname,
                        "partner_id": wht.partner_id.id,
                        "ref": lref,
                        "date": date,
                        "credit_Card_id":  rec.id,
                    }
                    lines.append(vals)
                for vat in rec.vat_lines:
                    amt=rec.type=="RP" and vat.amount or -vat.amount
                    amt=rec.type=="PP" and -vat.amount or vat.amount

                    vals={
                        "account_id": vat.account_id.id,
                        "debit": amt>0.0 and amt or 0.0,
                        "credit": amt<0.0 and -amt or 0.0,
                        "name": lname,
                        "ref": lref,
                        "partner_id": vat.partner_id.id,
                        "date": date,
                        "credit_Card_id":  rec.id,
                    }
                    lines.append(vals)

                aml_obj = self.env['account.move.preview.lines'].with_context(check_move_validity=False)
                for l in lines:
                    l['move_id']=move.id
                    aml_obj.create(l)
        return True

    
    def button_preview(self):
        if not self.id:
            raise UserError(_('You cannot data.'))
        else:
            move_preview = self.env['account.move.preview'].search([('credit_Card_id','=',self.id)])
            move_preview_line = self.env['account.move.preview.lines'].search([('credit_Card_id','=',self.id)])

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
            'domain': [('credit_Card_id', '=', self.id)],
        }


    
    def action_cancel(self):
        for obj in self:
            for line in obj.lines:
                if line.bank_move_id:
                    line.bank_move_id.button_cancel()
                    break # many cheque in 1 je, so revert 1 je

        self.write({"state":"canceled"})
        return True



    
    def button_cancel(self):
        states={
            'RP': (('H'),'P'),
            'PP': (('H',),'P'),
        }

        move_obj = self.env['account.move'].browse(self.move_id.id)
        date_today = fields.Date.today()# datetime.now().strftime("%Y-%m-%d")

        for cm in self:
            from_states=states[cm.type][0]
            to_state=states[cm.type][1]
            for line in cm.lines:
                cq=line.credit_card_id
                if cq.state!=to_state:
                    raise UserError(_("Could not process credit_card %s, invalid status"))
                cq.write({"state": from_states[0]})
            move = cm.move_id
            if move:
                if move.state=='posted':
                    move_obj.reverse_moves(date_today,move.journal_id)
                else:
                    move_obj.action_reset(date_today,move.journal_id)


        self.action_cancel()
        return True

    
    def button_draft(self):

        states={
            'RP': 'H',
            'PP': 'H',
        }
        for cm in self:

            for line in cm.lines:
                # update credit_card state
                cq=line.credit_card_id
                cq.write({'state':states[cm.type]})

        self.write({"state":"draft","move_id":False})
        return True

    def _compute_bank_move_ids(self):
        bank_move_ids = self.env['account.bank.move']
        for obj in self:
            for bank_move in obj.bank_move_ids:
                bank_move_ids += bank_move
        self.bank_move_count = len(self.bank_move_ids)
        #for line in self.lines:
            #if line.bank_move_id:
                #bank_move_ids += line.bank_move_id
        #self.bank_move_ids = bank_move_ids
        #self.bank_move_count = len(self.bank_move_ids)

    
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
            return super(AccountCreditCardMove, self).unlink()

    @api.onchange('lines','lines.credit_card_id')
    def onchange_lines(self):
        for obj in self:
            credit_card_ids = [(line.credit_card_id.id) for line in obj.lines]
            obj.credit_card_ids = credit_card_ids

