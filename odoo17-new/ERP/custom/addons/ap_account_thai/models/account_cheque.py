# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
import odoo.addons.decimal_precision as dp
from odoo.exceptions import UserError, ValidationError
import time
from pprint import pprint as pp
from odoo.addons.ap_account_thai.models.num2word import num2word

class AccountChequeNumber(models.Model):
    _name = "account.cheque.number"
    _description = "Cheque"
    _rec_name ='number'
    _order = 'batch_number,id,number'


    cheque_id = fields.Many2one('account.cheque', string='Cheque', ondeleted='cascade',index=True,)
    bank_account_id = fields.Many2one('account.journal', string="Bank Account", index=True, required=False,domain=[('type', '=', 'bank')])
    # payment_id = fields.Many2one('account.payment', string='Payment', ondeleted='cascade',index=True,)
    # invoice_id = fields.Many2one('account.invoice', string='Invoice', ondeleted='cascade',index=True,)
    # voucher_id = fields.Many2one('account.voucher', string='Voucher', ondeleted='cascade',index=True,)
    # advance_id = fields.Many2one('account.advance', string='Advance', ondeleted='cascade',index=True,)
    # advance_clear_id = fields.Many2one('account.advance.clear', string='Advance Clear', ondeleted='cascade',index=True,)
    # move_id = fields.Many2one('account.move', string='Journal Entry', readonly=True,index=True,)
    company_id = fields.Many2one('res.company', string='Company', readonly=True, default=lambda self: self.env.company)
    branch_id = fields.Many2one('res.branch', string='Branch', readonly=True, default=lambda self: self.env.user.branch_id)

    # Documents
    # name = fields.Char(string='Doc No.', required=True, index=True, copy=False, default=_('New'))
    # date = fields.Date(string='Doc Date', index=True, copy=False, default=fields.Date.context_today)
    # #partner_id = fields.Many2one('res.partner', string="Partner", index=True)
    # partner_id = fields.Many2one('res.partner', string='Partner', change_default=True, readonly=True, states={'draft': [('readonly', False)]},index=True, track_visibility='always')

    # Cheque info
    number = fields.Char(string='Cheque Number', copy=False, required=True)
    batch_number = fields.Integer(string='Batch Number', copy=False, required=False)
    batch_txt_number = fields.Char(string='Batch Number', copy=False, required=False)
    # type = fields.Selection([('out','Out'),('in','In')], index=True,)
    # date_cheque = fields.Date(string='Cheque Date', index=True, copy=False, required=True)

    state = fields.Selection([('N','Draft'),('P','Posted'),('C','Cancelled')], readonly=True, index=True, required=True, default='N')



    def action_fail(self):
        return self.write({'state': 'C'})

    @api.model
    def copy(self):
        raise ValidationError(_('Invalid action !'), _('ระบบไม่อนุญาตให้ลบระเบียนได้'))


    @api.depends('batch_txt_number', 'number')
    def name_get(self):
        result = []
        for obj in self:
            name = '%s%s' %  (obj.batch_txt_number or '/' ,  obj.number or '-',)
            result.append((obj.id, name))
        return result



class AccountCheque(models.Model):
    _name = "account.cheque"
    _inherit = ['mail.thread']
    _description = "Cheque"
    _order = 'date desc, id desc'

    def _get_amount_word(self):
        for obj in self:
            obj.amount_word = num2word(obj.amount,l='th_TH')

    
    def _get_currency(self):

        for obj in self:
            if obj.payment_id:
                obj.currency_rate = obj.payment_id.currency_rate or 1
                obj.currency_id = obj.payment_id.currency_id.id
            elif obj.invoice_id:
                obj.currency_rate = obj.invoice_id.currency_rate or 1
                obj.currency_id = obj.invoice_id.currency_id.id
            elif obj.voucher_id:
                obj.currency_rate = obj.voucher_id.currency_rate or 1
                obj.currency_id = obj.voucher_id.currency_id.id
            elif obj.advance_id:
                obj.currency_rate = obj.advance_id.currency_rate or 1
                obj.currency_id = obj.advance_id.currency_id.id
            elif obj.advance_clear_id:
                obj.currency_rate = obj.advance_clear_id.currency_rate or 1
                obj.currency_id = obj.advance_clear_id.currency_id.id
            else:
                obj.currency_rate = obj.currency_rate or 1
                obj.currency_id = obj.currency_id.id

    def _get_id(self):
        for obj in self:
            cheque_move_ids = obj.env['account.cheque.move.line'].search([('cheque_id','=',obj.id)])
            obj.cheque_move_id  = cheque_move_ids[0].cheque_move_id and cheque_move_ids[0].cheque_move_id.id or False if cheque_move_ids else False
            # for cheque_move in cheque_move_ids:
            #     obj.cheque_move_id = cheque_move.cheque_move_id.id 

    @api.model
    def _default_account(self):
        type = self._context.get('type')
        company_id = self.env.company
        account_id = False
        if company_id:
            if type == 'in':
                account_id = company_id.cheque_postdate_in_account_id.id
            elif  type == 'out':
                account_id = company_id.cheque_postdate_out_account_id.id
        return self.env['account.account'].browse(account_id)



    # Reference Fields
    payment_id = fields.Many2one('account.payment', string='Payment', ondeleted='cascade',index=True,)
    invoice_id = fields.Many2one('account.move', string='Invoice', ondeleted='cascade',index=True,)
    voucher_id = fields.Many2one('account.move', string='Voucher', ondeleted='cascade',index=True,)
    advance_id = fields.Many2one('account.advance', string='Advance', ondeleted='cascade',index=True,)
    advance_clear_id = fields.Many2one('account.advance.clear', string='Advance Clear', ondeleted='cascade',index=True,)
    move_id = fields.Many2one('account.move', string='Journal Entry', readonly=True,index=True,)
    company_id = fields.Many2one('res.company', string='Company', required=True,index=True,)
    branch_id = fields.Many2one('res.branch', string='Branch', readonly=True, default=lambda self: self.env.user.branch_id)

    # Documents
    name = fields.Char(string='Doc No.', required=True, index=True, copy=False, default=_('New'))
    date = fields.Date(string='Doc Date', index=True, copy=False, default=fields.Date.context_today)
    #partner_id = fields.Many2one('res.partner', string="Partner", index=True)
    partner_id = fields.Many2one('res.partner', string='Partner', readonly=True, states={'draft': [('readonly', False)]},index=True, tracking=4)
    # partner_bank_id = fields.Many2one('res.partner.bank', string="Partner Bank", required=False,domain=lambda self: self._get_bnk_domain())
    partner_bank_id = fields.Many2one('res.bank', string="Bank", required=False)

    # Cheque info
    number = fields.Char(string='Cheque Number', copy=False, required=True)
    type = fields.Selection([('out','Out'),('in','In')], index=True,)
    date_cheque = fields.Date(string='Cheque Date', index=True, copy=False, required=True)
    partner_name = fields.Char(string='Name on Cheque', copy=False)
    bank_book_id = fields.Many2one('account.bank.book', string="Bank Book", index=True, required=False)
    bank_account_id = fields.Many2one('account.journal', string="Bank Account", index=True, required=False,domain=lambda self: self._get_jn_domain())
    bank_id = fields.Many2one('res.bank', string="Bank", index=True)
    transfer_id = fields.Many2one('account.cheque.transfer', string="Bank", index=True)
    branch = fields.Char(string='Branch')
    account_id = fields.Many2one('account.account', string="Account", required=True,domain=[('deprecated', '=', False)],default=_default_account,index=True,)
    amount = fields.Float(string='Amount', required=True, digits=dp.get_precision('Account'))
    state = fields.Selection([('H','On-Hand'),('P','Posted'),("S","Return"),('C','Cancelled'),('V','Void')], readonly=True, index=True, required=True, default='H')
    currency_rate = fields.Float("Rate", compute="_get_currency", default=lambda self: self._context.get("currency_rate"))
    currency_id = fields.Many2one("res.currency","Currency", compute="_get_currency", default=lambda self: self._context.get("currency_id"),index=True)
    amount_word =  fields.Char(string="Amount Word", readonly=True , compute= '_get_amount_word')
    pay_only = fields.Boolean("A/C Payee Only",default=True)
    analytic_account_id = fields.Many2one('account.analytic.account', 'Analytic Account',index=True,)
    notes = fields.Text(string='Notes')
    cheque_move_id = fields.Many2one('account.cheque.move', string='Cheque Honor',readonly=True,compute="_get_id",index=True,)

    # # cheque_number_id = fields.Many2one('account.cheque.number', string='Cheque Booking', required=False , copy=False ,domain=[('state', '=', 'N')],index=True,)
    # number = fields.Integer(related='cheque_number_id.number',string='Cheque Number', required=True, readonly=True)
    cheque_booking_id = fields.Many2one('document.document', string='Cheque Booking', required=False , copy=False ,domain=[('parent_id', '=', False),('active', '=', True)],index=True,)
    cheque_number_id = fields.Many2one('document.document', string='Cheque ID', required=False , copy=False ,domain=[('parent_id', '!=', False),('state', '=', 'N')],index=True,)
    def _get_bnk_domain(self):
        partner = self.partner_id
        if partner:
            return [('partner_id', '=', partner.id)]
        else:
            return []

    def _get_jn_domain(self):
        user = self.env.user
        if user.branch_ids:
            return [('type', '=', 'bank'), '|',('branch_id', '=', user.branch_id.id),('branch_id', 'in', user.branch_ids.ids)]
        else:
            return [('type', '=', 'bank'),('branch_id', '=', user.branch_id.id)]

    # # # @api.onchange('bank_account_id','type')
    # # # def _onchange_bank_account_id(self):
    # # #     if self.bank_account_id:
    # # #         if self.type == 'in':
    # # #             account_id = self.bank_account_id.postdate_receipt_account_id or False
    # # #         elif  self.type == 'out':
    # # #             account_id = self.bank_account_id.postdate_payment_account_id or False   
    # # #         if account_id:
    # # #             self.account_id = account_id.id
    # # #         return {'domain': {'cheque_number_id': [('bank_account_id', '=', self.bank_account_id.id),('state', '=', 'N')]}}


    # # # @api.onchange('cheque_number_id')
    # # # def _onchange_cheque_number_id(self):
    # # #     if self.cheque_number_id:
    # # #         name = '%s%s' %  (self.cheque_number_id.batch_txt_number or '-' ,  self.cheque_number_id.number or '-',)
    # # #         self.number = name
    # # #     if self.type=='out' and self.cheque_number_id and self.search([("cheque_number_id","=",self.cheque_number_id.id)]):
    # # #         raise UserError(_(""" Number : "%s" have already on the system""") % self.cheque_number_id.number)


    @api.onchange('bank_account_id','type')
    def _onchange_bank_account_id(self):
        if self.bank_account_id:
            # if self.type == 'in':
            #     account_id = self.bank_account_id.postdate_receipt_account_id or False
            # elif  self.type == 'out':
            #     account_id = self.bank_account_id.cheque_postdate_out_account_id or False   

            company = self.env.user.company_id
            if self.type == 'in':
                account_id = company and company.postdate_receipt_account_id.id
            else:
                account_id = company and company.cheque_postdate_out_account_id.id or  False

            if account_id:
                self.account_id = account_id
            return {'domain': {
                'cheque_booking_id': [('bank_account_id', '=', self.bank_account_id.id),('parent_id', '=', False),('active', '=', True)],
                'cheque_number_id': [('bank_account_id', '=', self.bank_account_id.id),('state', '=', 'N')]
                
                }}

    @api.onchange('cheque_booking_id')
    def _onchange_cheque_booking_id(self):
        if self.cheque_booking_id:
            return {'domain': {
                'cheque_number_id': [('bank_account_id', '=', self.bank_account_id.id),('state', '=', 'N'),('parent_id', '=', self.cheque_booking_id.id)]
                
                }}





    @api.model
    @api.onchange("number")
    def check_unique_number(self):
        if self.type=='out' and self.number and self.search([("number","=",self.number)]):
            raise UserError(_(""" Number : "%s" have already on the system""") % self.number)

    @api.model
    def default_get(self, fields):
        rec = super(AccountCheque, self).default_get(fields)
        company = self.env.company
        if 'name' in fields:
            rec['name'] = self._context.get("name","/")
        if "partner_id" in fields:
            rec['partner_id']= self._context.get("partner_id", False)
        if 'state' in fields:
            rec['state']='H'
        if 'date_cheque' in fields:
            rec["date_cheque"] = self._context.get('date_cheque',False)
        if 'bank_book_id' in fields:
            rec["bank_book_id"] = self._context.get('bank_book_id',False)
        if 'bank_account_id' in fields:
            rec["bank_account_id"] = self._context.get('bank_account_id',False)
        if 'date' in fields:
            rec["date"] = self._context.get('date',time.strftime("%Y-%m-%d"))
        if 'company_id' in fields:
            rec["company_id"] = company.id
        if 'amount' in fields:
            rec["amount"] = self._context.get("amount", 0.0)
        if 'type' in fields:
            rec["type"] = self._context.get("type", False)
        return rec

    # def name_get(self):
    #     vals=[]
    #     for cq in self:
    #         vals.append((cq.id,'%s' % (cq.number)))
    #     return vals



    @api.depends('name', 'number')
    def name_get(self):
        result = []
        for obj in self:
            name = '%s[%s]' %  (obj.name or 'Draft' ,  obj.number or '-',)
            result.append((obj.id, name))
        return result


    def button_draft(self):
        for obj in self:
            obj.write({'state':'H'})
        return True

    def button_cancel(self):
        cm_line_obj = self.env['account.cheque.move.line']
        for obj in self:
            if obj.state=='P':
                cm_line_ids = cm_line_obj.search([('cheque_id','=',obj.id)])
                cheque_honor = False
                for line in cm_line_obj.browse([i.id for i in cm_line_ids]):
                    if line.cheque_move_id.state == 'posted':
                        cheque_honor = True
                        break

                if cheque_honor:
                    raise ValidationError(_("""Don't cancel because cheque or credit card is honor with "%s" """) % line.cheque_move_id.name)

            if obj.state=='C':
                continue
            obj.write({'state':'C'})
        return True


    def button_get_cheque_move(self):
        return {
            'name': _('Cheque Honor'),
            'view_type': 'form',
            'view_mode': 'tree,form',
            'res_model': 'account.cheque.move',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'domain': [('id', '=', self.cheque_move_id.id)],
        }

    @api.onchange("bank_book_id")
    def onchange_book_bank(self):
        self.bank_id = self.bank_book_id.bank_id.id
        self.branch = self.bank_book_id.branch
        if self.type == 'in':
            account_id = self.bank_book_id.postdate_receipt_account_id.id
        else:
            account_id = self.bank_book_id.postdate_payment_account_id.id
        if self.bank_book_id:
            self.account_id = account_id

    @api.onchange("bank_account_id")
    def onchange_bank_account(self):
        self.bank_id = self.bank_account_id.bank_id.id
        self.branch = self.bank_account_id.branch
        # if self.type == 'in':
        #     account_id = self.bank_account_id.postdate_receipt_account_id.id
        # else:
        #     account_id = self.bank_account_id.postdate_payment_account_id.id
        # if self.bank_account_id:
        #     self.account_id = account_id

    # # # @api.onchange("partner_id")
    # # # def onchange_bank_partner_id(self):
    # # #     for record in self:
    # # #         record.partner_bank_id = record.partner_id.bank_ids[0] if record.partner_id.bank_ids else False

    # def unlink(self):
    #     for chq in self:
    #         if chq.state not in ('H', 'C'):
    #             raise UserError(_('You can not delete Cheque! Try to cancel it before.'))
    #     return super(AccountCheque, self).unlink()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'company_id' in vals:
                self = self.with_company(vals['company_id'])
            if vals.get('name', _("New")) == _("New"):
                seq_date = fields.Datetime.context_timestamp(
                    self, fields.Datetime.to_datetime(vals['date'])
                ) if 'date' in vals else None
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'chq.order', sequence_date=seq_date) or _("New")

    @api.onchange('partner_id')
    def onchange_partner_id(self):
        for obj in self:
            obj.partner_name = obj.partner_id.display_name



