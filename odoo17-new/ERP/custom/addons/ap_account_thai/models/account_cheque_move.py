# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
import odoo.addons.decimal_precision as dp
import time
from odoo.exceptions import UserError, ValidationError
from pprint import pprint as pp

class AccountChequeMove(models.Model):
    _name = "account.cheque.move"
    _inherit = ['mail.thread']
    _description = "Cheque Transaction"
    _CONTROL = {'draft': [('readonly', False)]}
    _order = 'date desc, id desc'

    def _compute_bank_move_ids(self):
        bank_move_ids = self.env['account.bank.move']
        for obj in self:
            for bank_move in obj.bank_move_ids:
                bank_move_ids += bank_move
        self.bank_move_count = len(self.bank_move_ids)



    @api.depends('employee_id')
    def _get_info(self):
        for obj in self:
            branch = obj.department_id = False
            user = self.env.user
            company=  self.env.company
            if obj.employee_id:
                user = obj.employee_id.user_id
                if user and user.branch_ids:
                    branch = user.branch_ids.filtered(lambda x: x.company_id == company.id)
                else:
                    branch = self.env['res.branch'].sudo().search([('company_id', '=', company.id)], limit=1)
                obj.branch_id = branch and branch.id or False
                if obj.employee_id.department_id :
                    obj.department_id = obj.employee_id.department_id.id




    @api.model
    def _get_branch(self):
        company=  self.env.company
        return self.env['res.branch'].sudo().search([('company_id', '=', company.id)], limit=1)

    @api.depends('lines.amount', 'fee_amount','vat_lines.amount','wht_lines.amount')
    def _amount_total(self):
        for rec in self:
            amount_total = amount_total_thb = amount_cheque_thb = amount_charge = amount_cheque = amount_vat = amount_wht = 0.0
            amount_vat = sum((v.amount or 0)  for v in rec.vat_lines)
            amount_wht = sum((w.amount or 0)  for w in rec.wht_lines)
            for line in rec.lines:
                amount_cheque += line.cheque_id.amount
                currency_id = line.cheque_id.currency_id.with_context(date=self.date,type= rec.type,rate = line.currency_rate)
                amount_cheque_thb += currency_id.compute(line.cheque_id.amount,self.company_id.currency_id)
            if rec.fee_amount:
                amount_charge = rec.fee_amount
            if rec.type.startswith('R'): # receive
                if rec.type == 'RS':
                    amount_total = amount_cheque  - amount_vat - amount_wht #2565
                    amount_total_thb = amount_cheque_thb  - amount_vat - amount_wht #2565
                else:
                    amount_total = amount_cheque - amount_charge - amount_vat - amount_wht #2565
                    amount_total_thb = amount_cheque_thb - amount_charge - amount_vat - amount_wht #2565
            elif rec.type.startswith('P'): # payment
                amount_total = amount_cheque + amount_charge + amount_vat - amount_wht
                amount_total_thb = amount_cheque_thb + amount_charge + amount_vat - amount_wht
            rec.amount_vat = amount_vat
            rec.amount_wht = amount_wht
            rec.amount_cheque = amount_cheque
            rec.amount_charge = amount_charge
            rec.amount_total = amount_total
            rec.amount_total_thb = amount_total_thb
            rec.amount_cheque_thb = amount_cheque_thb

    # Reference Fields
    move_id = fields.Many2one('account.move', string='Journal Entry', readonly=True,index=True,)
    company_id = fields.Many2one('res.company', string='Company', required=True, states=_CONTROL,index=True,)
    branch_id = fields.Many2one('res.branch', string='Branch', readonly=True, default= _get_branch )



    partner_id = fields.Many2one('res.partner', string="Partner", index=True, states=_CONTROL ,required=False)
    bank_book_id = fields.Many2one('account.bank.book', string="Bank Book", index=True, states=_CONTROL,required=False)
    bank_account_id = fields.Many2one('account.journal', string="Bank Account", index=True,domain=[('type', '=', 'bank')], states=_CONTROL, required=True)
    account_id = fields.Many2one('account.account', string="Account",domain=[('deprecated', '=', False)] ,states=_CONTROL,index=True,)
    from_account_id = fields.Many2one('account.account', string="From Account",domain=[('deprecated', '=', False)], states=_CONTROL,index=True,)
    to_account_id = fields.Many2one('account.account', string="To Account",domain=[('deprecated', '=', False)], states=_CONTROL,index=True,)
    fee_account_id = fields.Many2one('account.account', string="Fee Account",domain=[('deprecated', '=', False)], states=_CONTROL,index=True,)
    other_account_id = fields.Many2one('account.account', string="Other Account",domain=[('deprecated', '=', False)], states=_CONTROL,index=True,)
    journal_id = fields.Many2one('account.journal', string='Journal', readonly=True, states=_CONTROL,index=True)
    fee_analytic_id = fields.Many2one('account.analytic.account', string='Bank Charge Analytic', readonly=True, states=_CONTROL,index=True,)

    bank_move_ids = fields.One2many('account.bank.move','cheque_move_id', string='Bank Charges',)
    bank_move_count = fields.Integer(string='# of Bank Charges', compute='_compute_bank_move_ids', readonly=True)

    # Documents
    name = fields.Char(string='Doc No.', required=True, index=True, copy=False, default=lambda self: _('/'), states=_CONTROL)
    date = fields.Date(string='Doc Date', index=True, copy=False, default=fields.Date.context_today, states=_CONTROL)
    type = fields.Selection(
        [('RP', 'Cheque Receipt Clearing')
        ,('RS','Cheque Receipt Sale')
        ,('PP', 'Cheque Payment Clearing')], index=True, states=_CONTROL)
    state = fields.Selection(
        [('draft', 'Draft')
        ,('posted', 'Posted')
        ,('canceled', 'Cancelled')], readonly=True, index=True, required=True,)
    description = fields.Text(string='Description', copy=False, states=_CONTROL)
    comment = fields.Text('Additional Information', readonly=True, states=_CONTROL)
    lines = fields.One2many('account.cheque.move.line', 'cheque_move_id', string='Cheques Lines', states=_CONTROL, required=True )
    vat_lines = fields.One2many('account.tax.line', 'cheque_move_id', string='VAT Lines', domain=[('tax_id.tax_group_id.tax_type','=','vat')], readonly=True, states={'draft': [('readonly', False)]}, copy=True)
    wht_lines = fields.One2many('account.tax.line', 'cheque_move_id', string='WHT Lines', domain=[('tax_id.tax_group_id.tax_type','!=','vat')], readonly=True, states={'draft': [('readonly', False)]}, copy=True)

    fee_amount = fields.Float(string='Fee Amount', digits=dp.get_precision('Account'), states=_CONTROL)
    amount_vat = fields.Float(string='VAT',
        store=True, readonly=True, compute='_amount_total', tracking=5)
    amount_wht = fields.Float(string='WHT',
        store=True, readonly=True, compute='_amount_total', tracking=5)
    amount_cheque = fields.Float(string='Cheque',
        store=True, readonly=True, compute='_amount_total', tracking=5)
    amount_charge = fields.Float(string='Charge',
        store=True, readonly=True, compute='_amount_total', tracking=5)
    amount_total = fields.Float(string='Total',
        store=True, readonly=True, compute='_amount_total', tracking=5)
    amount_total_thb = fields.Float(string='Total (THB)',
        store=True, readonly=True, compute='_amount_total', tracking=5)
    amount_cheque_thb = fields.Float(string='Cheque (THB)',
        store=True, readonly=True, compute='_amount_total', tracking=5)


    cheque_ids = fields.One2many('account.cheque', string='Cheque Domain', compute='_compute_lines' )
    comment = fields.Text('Additional Information', compute='_compute_lines')
    
    def _set_sequence(self):
        if not self:
           return
        type = self.type
        if type == 'RP':
            seq='cheque.honor.received'
        elif type == 'PP':
            seq='cheque.honor.payment'
        elif type == 'RS':
            seq='cheque.sale.received'
        sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id),('branch_id','=',self.branch_id.id)],limit=1)
        sequence_id = sequence_id or False
        if sequence_id:
            res = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
        else:
            raise UserError(_('Plase set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
        return res



    @api.model
    def default_get(self, fields):
        rec = super(AccountChequeMove, self).default_get(fields)
        company =self.env.company
        if 'company_id' in fields:
            rec["company_id"] = company.id
        if 'name' in fields:
            rec['name'] = "/"
        if 'state' in fields:
            rec['state'] = "draft"
        if 'type' in fields:
            rec['type'] = self._context.get('type', False)
        return rec

    @api.onchange('type', 'bank_book_id')
    def _onchange_bank_book(self):
        from_account_id = to_account_id = False
        if self.bank_book_id:
            book = self.bank_book_id
            company = book.company_id
            if self.type in ("RP","RS"):
                to_account_id = book.account_id and book.account_id.id or False
                from_account_id = company.cheque_return_account_id and company.cheque_return_account_id.id or False
            elif self.type in ("PP"):
                from_account_id = book.account_id and book.account_id.id or False
                to_account_id = company.cheque_postdate_out_account_id and company.cheque_postdate_out_account_id.id or False


        self.from_account_id = from_account_id
        self.to_account_id = to_account_id
        return

    @api.onchange('type', 'bank_account_id' ,'fee_amount')
    def _onchange_bank_account(self):
        from_account_id = to_account_id = other_account_id = False
        if self.bank_account_id:
            book = self.bank_account_id
            company = book.company_id
            if self.type in ("RP"):  
                to_account_id = book.account_id and book.account_id.id or False
                from_account_id = book.postdate_receipt_account_id and book.postdate_receipt_account_id.id or False
            elif self.type in ("RS"):  
                to_account_id = company.cheque_return_account_id and company.cheque_return_account_id.id or False
                from_account_id = book.postdate_receipt_account_id and book.postdate_receipt_account_id.id or False

                if self.fee_amount != 0:  
                    other_account_id = book.account_id and book.account_id.id or False

            elif self.type in ("PP"):
                from_account_id = book.account_id and book.account_id.id or False
                to_account_id = book.postdate_payment_account_id and book.postdate_payment_account_id.id or False


        # if self.fee_amount != 0 and self.type in ("RS"):  
        #     other_account_id = book.account_id and book.account_id.id or False

        self.from_account_id = from_account_id
        self.to_account_id = to_account_id
        self.other_account_id = other_account_id

        return

    @api.onchange('company_id', 'type')
    def _onchange_company_id(self):
        journal_id = fee_account_id = False
        if self.company_id:
            company = self.company_id
            fee_account_id = company.bank_charge_account_id and company.bank_charge_account_id.id or False
            if self.type in ("RP" ,"RS"):
                journal_id = company.in_cheque_journal_id and company.in_cheque_journal_id.id or False
            elif self.type in ("PP"):
                journal_id = company.out_cheque_journal_id and company.out_cheque_journal_id.id or False

        self.fee_account_id = fee_account_id
        self.journal_id = journal_id
        return

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super(AccountChequeMove, self).fields_view_get(view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        fields=res.get('fields',{})
        if self._context.get('type','') in ('RP','RS'):
            if fields:
                if fields.get('from_account_id'):
                    res['fields']['from_account_id']['string'] =_('Cheque Account')

                if fields.get('to_account_id'):
                    res['fields']['to_account_id']['string'] =  _('Bank Account')

        if self._context.get('type','') in ('PP'):
            if fields:
                if fields.get('from_account_id'):
                    res['fields']['from_account_id']['string'] = _('Bank Account')

                if fields.get('to_account_id'):
                    res['fields']['to_account_id']['string'] = _('Cheque Account')
        return res


    def create_bank_move(self):
        states={
            'RP': (('H','B','R'),'P'),
            'PP': (('H',),'P'),
            'RS': (('H',),'S'),
        }

        for cm in self:

            # update cheque state
            from_states=states[cm.type][0]
            to_state=states[cm.type][1]

            for line in cm.lines:
                cq=line.cheque_id
                # if cq.state not in from_states:
                    # raise UserError(_("Could not process cheque %s, invalid status")%cq.number)

                ##TODO: check bank move
                #if cm.type in ("RP","PP"):
                    ## create bank move
                    #vals={
                        #"name": cm.name,
                        #"date": cm.date,
                        #"bank_book_id": cm.bank_book_id.id,
                        #"bank_account_id": cm.bank_account_id.id,
                        #"amount": cq.amount,
                        #"type": cm.type in ("RP") and "in" or "out",
                        #"subtype": "transfer",
                        #"state": "posted",
                        #"cheque_no": cq.number,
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
                "RP":_("Cheque Receipt Honor"),
                "PP":_("Cheque Payment Honor"),
                "RS":_("Cheque Receipt Sale"),
            }

        #add fields Referent by model and id
        aref = 'account.cheque.move,%s'%(self.id)
        count_loop = 0
        for rec in self:
            # raise UserError(_("%s" % (str(self))))
            # Set sequence
            rec.name = rec._set_sequence()

            company_id = rec.company_id.id
            date = rec.date
            lref = rec.name
            lbl =lbl2 = ''
            #lname = rec.description or ( desc_map[rec.type] +":"+ (rec.bank_book_id  and rec.bank_book_id.acc_number or "") )
            lname = rec.description or ( desc_map[rec.type] +":"+ (rec.bank_account_id  and rec.bank_account_id.bank_acc_number or "") )
            if rec.lines:
                lbl = ','.join(rec.lines.mapped('cheque_id.number'))
                lbl2 = ','.join(rec.lines.mapped('cheque_id.payment_id.doc_no'))

            lname = '%s/%s (%s)' % (lbl ,lbl2,lname)
            partner_id = rec.partner_id.id

            for line in rec.lines:
                if date < line.cheque_id.date_cheque:
                    raise UserError(_("Cheque Honor date is less than Cheque date"))

            if not rec.bank_account_id:
                raise UserError(_("Missing bank account"))

            if not rec.lines:
                raise UserError(_("Missing cheques lines"))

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
                    "narration": rec.description,
                    'company_id':company_id,
                    "vat_lines": [(4,vat.id) for vat in rec.vat_lines],
                    "wht_lines": [(4,wht.id) for wht in rec.wht_lines],
                    "name": self.env['ir.sequence'].next_by_code(self.journal_id.sequence_id.code),
                }
                lines=[]
                move = self.env["account.move"].create(vals)
                rec.write({"move_id":move.id})
                
                

                #when journal specified need account_id
                if not rec.to_account_id or not rec.from_account_id:
                    raise UserError(_("Missing account"))
                # amount_total = rec.amount_total_thb
                # amount_cheque = rec.amount_cheque_thb
                amount_total = rec.amount_total
                amount_cheque = rec.amount_cheque
                fee_amount = rec.amount_charge
                payment = False
                invoice = False
                advance = False
                advance_clear = False
                voucher = False
                for payments in self.lines:
                    if payments.cheque_id.payment_id:
                        payment =payments.cheque_id.payment_id.id
                    if payments.cheque_id.invoice_id:
                        invoice = payments.cheque_id.invoice_id.id
                    if payments.cheque_id.advance_id:
                        advance =  payments.cheque_id.advance_id.id
                    if payments.cheque_id.advance_clear_id:
                        advance_clear = payments.cheque_id.advance_clear_id.id
                    if payments.cheque_id.voucher_id:
                        voucher = payments.cheque_id.voucher_id.id
                #Only apply for Cheque receive honor
                # if rec.other_account_id and rec.type not in ("RP","RS"):
                #     raise UserError(_("Process cheque with Other account not yet support for this type !"))

                if rec.other_account_id and rec.amount_wht :
                    amount_total-=rec.amount_wht
                    vals={
                        "move_id": move.id,
                        "account_id": rec.other_account_id.id,
                        "debit":  0.0,
                        "credit": rec.amount_wht ,
                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date,
                    }
                    lines.append(vals)


                # 2565
                if rec.other_account_id and rec.fee_amount :
             
                    vals={
                        "move_id": move.id,
                        "account_id": rec.other_account_id.id,
                        "debit":  0.0,
                        "credit":  rec.fee_amount ,
                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date,
                        # "cheque_move_id":  rec.id,
                    }
                    lines.append(vals)




                if rec.type in ("RP"):
                    vals={
                        "move_id": move.id,
                        "account_id": rec.from_account_id.id,
                        # "debit": 0.0 ,
                        # "credit": amount_total,

                        "debit": rec.type == 0.0,
                        "credit":rec.type== "RP" and rec.amount_cheque or 0.0,

                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date,
                        "payment_id": payment,
                        # "invoice_id": invoice,
                        "advance_id": advance,
                        "advance_clear_id": advance_clear,
                        "voucher_id":voucher,
                    }
                elif rec.type in ("RS"):
                    vals={
                        "move_id": move.id,
                        "account_id": rec.from_account_id.id,
                        # "debit": 0.0 ,
                        # "credit": amount_total,

                        "debit": 0.0,
                        "credit":rec.type== "RS" and amount_total or 0.0,

                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date,
                        "payment_id": payment,
                        # "invoice_id": invoice,
                        "advance_id": advance,
                        "advance_clear_id": advance_clear,
                        "voucher_id":voucher,
                    }
                else:

                    vals={
                        "move_id": move.id,
                        "account_id": rec.from_account_id.id,
                        # "debit": 0.0 ,
                        # "credit": amount_total,

                        "debit": rec.type == 0.0,
                        "credit":rec.type== "PP" and amount_total or 0.0,

                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date,
                        "payment_id": payment,
                        # "invoice_id": invoice,
                        "advance_id": advance,
                        "advance_clear_id": advance_clear,
                        "voucher_id":voucher,
                    }
                lines.append(vals)



                if rec.type in ("RP"):
                    vals={
                        "move_id": move.id,
                        "account_id": rec.to_account_id.id,
                        
                        # "debit": amount_cheque,
                        # "credit": 0.0,

                        "debit": rec.type == "RP" and amount_cheque - rec.fee_amount or 0.0,
                        "credit":rec.type== 0.0,

                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date,
                    }

                elif rec.type in ("RS"):
        
                    vals={
                        "move_id": move.id,
                        "account_id": rec.to_account_id.id,
                        
                        # "debit": amount_cheque,
                        # "credit": 0.0,

                        "debit": rec.type == "RS" and amount_cheque or 0.0,
                        "credit":rec.type== "RP" and amount_cheque or 0.0,

                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date,
                    }   












                else:
                    vals={
                        "move_id": move.id,
                        "account_id": rec.to_account_id.id,
                        
                        # "debit": amount_cheque,
                        # "credit": 0.0,

                        "debit": amount_total or 0.0,
                        "credit":0.0,

                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date,
                    }                 

                lines.append(vals)




                ###########################################################################################################

                # if fee_amount and rec.type not in ("RP","RS"):
                #     raise UserError(_("Can't record bank charge for this type of cheque transaction"))

                

                if fee_amount:
                    if not rec.fee_account_id:
                        raise UserError(_("Missing bank charge account"))

                    if rec.type =="RS":
                        vals={
                            "move_id": move.id,
                            "account_id": rec.fee_account_id.id,
                            # "debit": 0.0,
                            # "credit": fee_amount,

                            "debit": rec.type == "RS" and fee_amount or 0.0,
                            "credit": 0.0,


                            "name": lname,
                            "ref": lref,
                            "partner_id": partner_id,
                            "date": date,
                        }

                    elif rec.type =="RP":
                        vals={
                            "move_id": move.id,
                            "account_id": rec.fee_account_id.id,
                            # "debit": 0.0,
                            # "credit": fee_amount,

                            "debit": rec.type == "RP" and fee_amount or 0.0,
                            "credit":0.0,


                            "name": lname,
                            "ref": lref,
                            "partner_id": partner_id,
                            "date": date,
                        }
                    else:
                        vals={
                            "move_id": move.id,
                            "account_id": rec.fee_account_id.id,
                            # "debit": 0.0,
                            # "credit": fee_amount,

                            "debit":  0.0,
                            "credit":rec.type== "PP" and fee_amount or 0.0,


                            "name": lname,
                            "ref": lref,
                            "partner_id": partner_id,
                            "date": date,
                        }      
                    lines.append(vals)

                # make withholding tax entries
                for wht in rec.wht_lines:
                    if not wht.ref and rec.type=='out':
                        raise UserError(_("WHT Doc No Missing"))

                    #wht amount is 0 skip it
                    if not wht.amount:
                        continue
                    vals={
                        "account_id": wht.account_id.id,
                        "debit": rec.type in ("RP","RS") and wht.amount or 0.0,
                        "credit": rec.type=="PP" and wht.amount or 0.0,
                        "name": lname,
                        "partner_id": wht.partner_id.id,
                        "ref": lref,
                        "date": date,
                    }
                    lines.append(vals)

                for vat in rec.vat_lines:
                    #TODO : config all type of cheque
                    amt=rec.type in ("RP","RS") and vat.amount or -vat.amount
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
                "RP":_("Cheque Receipt Honor"),
                "PP":_("Cheque Payment Honor"),
                "RS":_("Cheque Receipt Sale"),
            }
        for rec in self:
            # Set sequence
            #rec.name = rec._set_sequence()[0]

            company_id = rec.company_id.id
            date = rec.date
            lref = rec.name
            #lname = rec.description or ( desc_map[rec.type] +":"+ (rec.bank_book_id  and rec.bank_book_id.acc_number or "") )
            lname = rec.description or ( desc_map[rec.type] +":"+ (rec.bank_account_id  and rec.bank_account_id.bank_acc_number or "") )
            partner_id = rec.partner_id.id

            for line in rec.lines:
                if date < line.cheque_id.date_cheque:
                    raise UserError(_("Cheque Honor date is less than Cheque date"))

            if not rec.bank_account_id:
                raise UserError(_("Missing bank account"))

            if not rec.lines:
                raise UserError(_("Missing cheques lines"))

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
                    "cheque_move_id":  rec.id,
                    #"origin": obj.name,
                    'line_ids': [],
                }

                lines=[]
                move = self.env["account.move.preview"].create(vals)
                #rec.write({"move_id":move.id})

                #when journal specified need account_id
                if not rec.to_account_id or not rec.from_account_id:
                    raise UserError(_("Missing account"))
                amount_total = rec.amount_total_thb
                amount_cheque = rec.amount_cheque_thb
                fee_amount = rec.amount_charge

                #Only apply for Cheque receive honor
                # if rec.type not in ("RP","RS"):
                #     raise UserError(_("Process cheque with Other account not yet support for this type !"))

                if rec.other_account_id and rec.amount_wht:
                    amount_total-=rec.amount_wht
                    vals={
                        "move_id": move.id,
                        "account_id": rec.other_account_id.id,
                        "debit":  0.0,
                        "credit":  rec.amount_wht ,
                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date,
                        "cheque_move_id":  rec.id,
                    }
                    lines.append(vals)

                if rec.other_account_id and rec.fee_amount :
         
                    vals={
                        "move_id": move.id,
                        "account_id": rec.other_account_id.id,
                        "debit":  0.0,
                        "credit":  rec.fee_amount ,
                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date,
                        "cheque_move_id":  rec.id,
                    }
                    lines.append(vals)



                if rec.type in ("RP"):
    
                    vals={
                        "move_id": move.id,
                        "account_id": rec.from_account_id.id ,    #	1112-02 พักรับเงินฝากกระแสรายวัน SCB HY 727-300737-0
                        # "debit": amount_cheque,
                        # "credit": 0.0,

                        "debit": 0.0,
                        "credit":rec.type== "RP" and amount_cheque or 0.0,


                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date, 
                        "cheque_move_id":  rec.id,
                    }
                elif rec.type in ("RS"):
        
                    vals={
                        "move_id": move.id,
                        "account_id": rec.from_account_id.id ,    #	1112-02 พักรับเงินฝากกระแสรายวัน SCB HY 727-300737-0
                        # "debit": amount_cheque,
                        # "credit": 0.0,

                        "debit": 0.0,
                        "credit":rec.type== "RS" and amount_cheque or 0.0,


                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date, 
                        "cheque_move_id":  rec.id,
                    }             
                else:
                    vals={
                        "move_id": move.id,
                        "account_id": rec.from_account_id.id ,    #	1112-02 พักรับเงินฝากกระแสรายวัน SCB HY 727-300737-0
                        # "debit": amount_cheque,
                        # "credit": 0.0,

                        "debit": rec.type == 0.0,
                        "credit":rec.type== "PP" and amount_cheque or 0.0,


                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date, 
                        "cheque_move_id":  rec.id,
                    }


                    
                lines.append(vals)

                ###############
                if rec.type in ("RP"):
    

                    vals={
                        "move_id": move.id,
                        "account_id": rec.to_account_id.id,
                        # "debit": 0.0 ,
                        # "credit": amount_total,

                        "debit": rec.type == "RP" and rec.amount_total or 0.0,
                        "credit":rec.type== 0.0,


                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date,
                        "cheque_move_id":  rec.id,
                    }

                elif rec.type in ("RS"):


                    # ฝั่งลูกนี้  ต้อง  เดบิท
    

                    vals={
                        "move_id": move.id,
                        "account_id": rec.to_account_id.id,
                        # "debit": 0.0 ,
                        # "credit": amount_total,

                        "debit": rec.type == "RS" and amount_total or 0.0,
                        "credit":0.0,


                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date,
                        "cheque_move_id":  rec.id,
                    }
                else:
                    vals={
                        "move_id": move.id,
                        "account_id": rec.to_account_id.id,
                        # "debit": 0.0 ,
                        # "credit": amount_total,

                        "debit": amount_total or 0.0,
                        "credit":0.0,


                        "name": lname,
                        "ref": lref,
                        "partner_id": partner_id,
                        "date": date,
                        "cheque_move_id":  rec.id,
                    }   

       
                lines.append(vals)




                if fee_amount and rec.type not in ("RP","RS"):
                    raise UserError(_("Can't record bank charge for this type of cheque transaction"))

                if fee_amount:
                    if not rec.fee_account_id:
                        raise UserError(_("Missing bank charge account"))

                    if rec.type in ("RP"):
                    
                        vals={
                            "move_id": move.id,
                            "account_id": rec.fee_account_id.id,
                            # "debit": 0.0,
                            # "credit": fee_amount,

                            "debit": rec.type == "RP" and fee_amount or 0.0,
                            "credit": 0.0,


                            "name": lname,
                            "ref": lref,
                            "partner_id": partner_id,
                            "date": date,
                            "cheque_move_id":  rec.id,
                        }

                    elif rec.type in ("RS"):
                        
                        vals={
                            "move_id": move.id,
                            "account_id": rec.fee_account_id.id,
                            # "debit": 0.0,
                            # "credit": fee_amount,

                            "debit": rec.type == "RS" and fee_amount or 0.0,
                            "credit":rec.type== "RP" and fee_amount or 0.0,


                            "name": lname,
                            "ref": lref,
                            "partner_id": partner_id,
                            "date": date,
                            "cheque_move_id":  rec.id,
                        }
                    else:
                        vals={
                            "move_id": move.id,
                            "account_id": rec.fee_account_id.id,
                            # "debit": 0.0,
                            # "credit": fee_amount,

                            "debit": 0.0,
                            "credit":rec.type== "PP" and fee_amount or 0.0,


                            "name": lname,
                            "ref": lref,
                            "partner_id": partner_id,
                            "date": date,
                            "cheque_move_id":  rec.id,
                        }     
                    lines.append(vals)

                # make withholding tax entries
                for wht in rec.wht_lines:
                    if not wht.ref and rec.type=='out':
                        raise UserError(_("WHT Doc No Missing"))

                    #wht amount is 0 skip it
                    if not wht.amount:
                        continue
                    vals={
                        "account_id": wht.account_id.id,
                        "debit": rec.type in ("RP","RS") and wht.amount or 0.0,
                        "credit": rec.type=="PP" and wht.amount or 0.0,
                        "name": lname,
                        "partner_id": wht.partner_id.id,
                        "ref": lref,
                        "date": date,
                        "cheque_move_id":  rec.id,
                    }
                    lines.append(vals)

                for vat in rec.vat_lines:
                    #TODO : config all type of cheque
                    amt=rec.type in ("RP","RS") and vat.amount or -vat.amount
                    amt=rec.type=="PP" and -vat.amount or vat.amount

                    vals={
                        "account_id": vat.account_id.id,
                        "debit": amt>0.0 and amt or 0.0,
                        "credit": amt<0.0 and -amt or 0.0,
                        "name": lname,
                        "ref": lref,
                        "partner_id": vat.partner_id.id,
                        "date": date,
                        "cheque_move_id":  rec.id,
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
            move_preview = self.env['account.move.preview'].search([('cheque_move_id','=',self.id)])
            move_preview_line = self.env['account.move.preview.lines'].search([('cheque_move_id','=',self.id)])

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
            'domain': [('cheque_move_id', '=', self.id)],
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
            'RS': (('H',),'S'),

        }
        move_obj = self.env['account.move'].browse(self.move_id.id)
        date_today = fields.Date.today()
        for cm in self:
            from_states=states[cm.type][0]
            to_state=states[cm.type][1]
            for line in cm.lines:
                cq=line.cheque_id
                if cq.state!=to_state:
                    raise UserError(_("Could not process cheque %s, invalid status"))
                cq.write({"state": from_states[0]})

            move = cm.move_id
            if move:
                # if move.state=='posted':
                #     move_obj.reverse_moves(date_today,move.journal_id)
                # else:
                #     move_obj.action_reset(date_today,move.journal_id)

                if move.state == 'posted':
            
                    move._reverse_moves([{'ref': _('Reversal of %s') % cm.name}], cancel=True)
                elif move.state == 'draft':
                    move.button_cancel()
                else:
                    raise UserError(_('You cannot cancel the Journal Move in the current state!'))   


        self.action_cancel()
        return True

    
    def button_draft(self):

        states={
            'RP': 'H',
            'PP': 'H',
            'RS': 'H',
        }
        for cm in self:

            for line in cm.lines:
                # update cheque state
                cq=line.cheque_id
                cq.write({'state':states[cm.type]})

        self.write({"state":"draft","move_id":False})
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
            return super(AccountChequeMove, self).unlink()

    # @api.onchange('lines','lines.cheque_id')
    # def onchange_lines(self):
    #     for obj in self:
    #         cheque_ids = []
    #         if obj.lines:
    #             cheque_ids = [(line.cheque_id.id) for line in obj.lines]
    #         obj.cheque_ids = cheque_ids 

    @api.depends('lines','lines.cheque_id')
    def _compute_lines(self):
        for obj in self:
            cheque_ids = []
            if obj.lines:
                cheque_ids = [(line.cheque_id.id) for line in obj.lines if line.cheque_id]
            obj.cheque_ids = cheque_ids or None
            obj.comment = ','.join(obj.mapped('lines.cheque_id.number'))