# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
import odoo.addons.decimal_precision as dp
import time
from odoo.exceptions import UserError, ValidationError
from pprint import pprint as pp

class AccountChequeTransfer(models.Model):
    _name="account.cheque.transfer"
    _inherit = ['mail.thread']
    _order="date desc"
    _description = "Bank Transfer"

    _CONTROL_DRAFT={'draft':[('readonly',False)]}



    
    @api.depends('cheques')
    def _amount(self):
        for obj in self:
            amount=0.0
            for cheque in obj.cheques:
                amount+=cheque.amount
            obj.amount= amount

    name = fields.Char("Doc No",required=True,readonly=True,default=lambda x: _('/'),index=True)
    origin = fields.Char("Origin",readonly=True)
    date = fields.Date("Date",required=True,states=_CONTROL_DRAFT,readonly=True,index=True,default=fields.Date.context_today)
    date_transfer = fields.Date("Date Transfer",required=True,states=_CONTROL_DRAFT,index=True,readonly=True,default=fields.Date.context_today)
    state = fields.Selection([("draft","Draft"),("posted","Posted"),("canceled","Canceled")],"Status",required=True,readonly=True,default='draft',index=True,)
    description = fields.Char("Description",readonly=True,states=_CONTROL_DRAFT)
    type = fields.Selection([
                ('internal','Internal'),
                ],"Type",required=True,states=_CONTROL_DRAFT,readonly=True, default='internal',index=True)
    cheques = fields.One2many("account.cheque","transfer_id","Cheques",readonly=True,states=_CONTROL_DRAFT)
    child_ids = fields.One2many("account.cheque.transfer","parent_id","Transfers",readonly=True,states=_CONTROL_DRAFT)
    parent_id = fields.Many2one("account.cheque.transfer","Parent Transfer",index=True)
    bank_book_id = fields.Many2one("account.bank.book","To Bank Book",readonly=True,states=_CONTROL_DRAFT,required=False,index=True)
    bank_account_id = fields.Many2one("account.journal","To Bank Account",readonly=True,states=_CONTROL_DRAFT,domain=[('type', '=', 'bank')],index=True)
    # for multi-company
    # company_id = fields.Many2one('res.company', 'Company',readonly=True,required=True,default=lambda self: self.env.user.company_id,index=True)
    company_id = fields.Many2one('res.company', 'Company',readonly=True,required=True,default=lambda self: self.env.company,index=True)
    journal_id = fields.Many2one("account.journal","Journal",states=_CONTROL_DRAFT,required=True,index=True)
    move_id = fields.Many2one("account.move","Journal Entry",readonly=True,index=True)
    to_company_id = fields.Many2one('res.company', 'To Company',readonly=True,states=_CONTROL_DRAFT,index=True)
    to_bank_book_id = fields.Many2one("account.bank.book","Bank Book",readonly=True,states=_CONTROL_DRAFT,index=True)
    partner_id = fields.Many2one('res.partner', string="Partner", index=True)
    amount = fields.Float(compute = "_amount",string="Transfer Amount")
    analytic_account_id = fields.Many2one('account.analytic.account', 'Analytic Account',index=True)
    notes = fields.Text(string='Notes')



    @api.model
    def create(self,vals):
        Transfer = super(AccountChequeTransfer,self).create(vals)
        #Transfer._set_sequence()
        return Transfer

    def _set_sequence(self):
        if not self:
           return
        if not self.name or str(self.name).lower() in ('new', '/', False):
            seq = 'account.cheque.transfer'
            sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
            sequence_id = sequence_id and sequence_id[0] or False
            if sequence_id:
                ref = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
            else:
                raise UserError(_('Please set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
            self.name = ref
        return True


    def button_cancel(self):
        move_obj = self.env['account.move'].browse(self.move_id.id)
        date_today = fields.Date.today()#datetime.now().strftime("%Y-%m-%d")
        for obj in self:
            if obj.state=='canceled':
                continue
            if obj.cheques.state !='H':
                raise UserError(_('Not allow to cancel this Paid Cheques state Not in Draft '))
            move = obj.move_id
            #actually need to revert move if it posted
            if move:
                if move.state=='posted':
                    move_obj.reverse_moves(date_today,move.journal_id)
                else:
                    move_obj.action_reset(date_today,move.journal_id)

            obj.write({"state":"canceled"})
            obj.cheques.write({"state":"C"})
        return True

 
    def button_draft(self):
        self.write({"state":"draft","move_id": False})
        return True


    def button_post(self):
        move_obj=self.env['account.move']

        #add fields Referent by model and id
        aref = 'account.cheque.transfer,%s'%(self.id)

        for obj in self:
            obj._set_sequence()

            if not obj.amount:
                raise UserError(_("Cannot transfer Cheque becuase amount is Zero"))

            #company_id=obj.company_id.id
            date=obj.date_transfer
            lref=obj.name
            lname = obj.description or _('Cheque Transfer')
            partner_id=obj.partner_id.id


            if not obj.bank_account_id.account_id:
                raise UserError(_("Missing Bank Account"))
            account_name =''
            if not self:
               return
            if not account_name:
                seq = obj.journal_id.sequence_id.code
                sequence_id = obj.env['ir.sequence'].search([('code','=',seq),('company_id','=',obj.company_id.id)])
                sequence_id = sequence_id and sequence_id[0] or False
                if sequence_id:
                    name = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
                else:
                    raise UserError(_('Please set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
                account_name = name

            for cheque in obj.cheques:
                #cheque_account_id = cheque.account_id.id
                cr_account_id = cheque.account_id.id
                if not cr_account_id:
                    cr_account_id = obj.company_id.cq_postdate_out and obj.company_id.cq_postdate_out.id or False

                if not cr_account_id:
                    raise UserError(_("Missing postdate cheque payment account"))

                if obj.type=="internal":
                    dr_account_id = obj.bank_account_id.account_id.id

                vals={
                    "name": account_name,
                    "ref": obj.name,
                    "origin": obj.name,
                    "aref":aref,
                    "journal_id": obj.journal_id.id,
                    "date": date,
                    'company_id':obj.company_id.id,
                    'state':'posted',
                    'line_ids': [],
                }
                #CR
                lines_vals={
                    "account_id": cr_account_id,
                    "debit": 0.0,
                    "credit": obj.amount,
                    "ref": lref,
                    "name": lname,
                    "partner_id":partner_id,
                    "date": date,
                }
                vals['line_ids'].append((0, 0, lines_vals))
                #DR
                lines_vals={
                    "account_id": dr_account_id,
                    "debit": obj.amount,
                    "credit": 0.0,
                    "ref": lref,
                    "name": lname,
                    "partner_id":partner_id,
                    "date": date,
                }
                vals['line_ids'].append((0, 0, lines_vals))

                move_id = move_obj.create(vals)

                obj.write({"move_id":move_id.id,"state":"posted"})

                cheque.update({'move_id': move_id.id,'date':date,'name':obj.name})
                obj.create_bank_move(obj,move_id)
        return True


    def create_bank_move(self,obj,move_id=False):
        ## create bank move
        if obj.type=="internal":
            for cheque in obj.cheques:
                vals={
                    "name": obj.name,
                    "date": obj.date_transfer or obj.date,
                    "bank_book_id": obj.bank_book_id.id,
                    "bank_account_id": obj.bank_account_id.id,
                    "amount": cheque.amount,
                    "type":  obj.type!="in" and "in" or "out",
                    "subtype": "transfer",
                    "state": "posted",
                    "cheque_no": cheque.number,
                    "account_id": obj.bank_account_id.account_id.id,
                    "move_id":move_id.id,
                }
                self.env["account.bank.move"].create(vals)
        return True

