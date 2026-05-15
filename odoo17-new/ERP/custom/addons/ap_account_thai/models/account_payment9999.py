# -*- coding: utf-8 -*-
import math
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.osv import expression
from odoo.addons.ap_account_thai.models.num2word import num2word
from datetime import *

def round_up(n, decimals=0):
    multiplier = 10 ** decimals
    return math.ceil(n * multiplier) / multiplier




MAP_INVOICE_TYPE_PARTNER_TYPE = {
    'out_invoice': 'customer',
    'out_refund': 'customer',
    'out_charge': 'customer',
    'in_invoice': 'supplier',
    'in_refund': 'supplier',
    'in_charge': 'supplier',
    'entry':'entry',
}
# Since invoice amounts are unsigned, this is how we know if money comes in or goes out
MAP_INVOICE_TYPE_PAYMENT_SIGN = {
    'out_invoice': 1,
    'in_refund': 1,
    'out_charge': 1,
    'in_invoice': -1,
    'in_charge':-1,
    'out_refund': -1,
}

class AccountPayment(models.Model):
    _name = "account.payment"
    _inherit = ['account.payment','mail.thread']



    
    @api.depends('lines.amount','vat_lines','wht_lines','bank_moves.fee_amount','paid_total','currency_rate')
    def _pay_amount(self):
        amount_vat=0.0
        amount_vatsus=0.0
        amount_wht=0.0
        amount_wht_income=0.0
        amount_inv=0.0
        amount_to_pay=0.0
        amount_to_pay_sys = 0.0
        amount_to_fee=0.0
        amount_base_wht=0.0
        amount_base_vat=0.0
        for rec in self:
            for line in rec.lines:
                # amount_inv += line.amount_remain
                amount_inv += line.amount
                amount_to_pay += line.amount

                if line.invoice_id and line.invoice_id.currency_id != rec.company_id.currency_id:
                    if line.invoice_id.currency_rate_invert not in [0,1]: 
                        amount_to_pay_sys += line.invoice_id.currency_id._convert(line.amount, rec.company_id.currency_id, rec.company_id, rec.payment_date,line.invoice_id.currency_rate_invert, round=True)
                elif line.invoice_id.currency_id != rec.company_id.currency_id:
                    if rec.currency_rate_invert not in [0,1]: 
                        amount_to_pay_sys += rec.currency_id._convert(line.amount, rec.company_id.currency_id, rec.company_id, rec.payment_date,rec.currency_rate_invert, round=True)     
                else:
                    amount_to_pay_sys += line.amount
            bank_currency_id = rec.currency_id
            if rec.bank_moves:
                bank_currency_id = rec.bank_moves[0].bank_account_id.currency_id

                for line in rec.bank_moves:
                    amount_to_fee += line.fee_amount
                

            for wht in rec.wht_lines:
                amount_wht += wht.type_tax_use=="purchase" and wht.amount or 0.0
                amount_base_wht += wht.type_tax_use=="purchase" and wht.base or 0.0
                amount_wht_income += wht.type_tax_use=="sale" and wht.amount or 0.0
            for vat in rec.vat_lines:
                amount_vat += (not vat.tax_id.amortized_tax_id and vat.amount or 0.0 )
                amount_vatsus += (vat.tax_id.amortized_tax_id and vat.amount or 0.0 )
                if vat.tax_id.price_include==False:
                    amount_base_vat=amount_vat - (amount_vatsus * -1)
                #elif vat.tax_id.price_include==True:
                    #amount_to_pay = amount_to_pay * (100/107)

            # kitcle 2566
            if  all(rec.vat_lines.mapped('tax_id.amortized_tax_id')) and rec.amount_vat : 
                amount_base_vat = 0.0


            rec.amount_vat = amount_vat
            rec.amount_vatsus = amount_vatsus
            rec.amount_wht = amount_wht
            rec.amount_wht_income = amount_wht_income
            company = rec.journal_id and rec.journal_id.company_id or self.env.company

            #FIXED: Record does not exist or has been deleted.",null],"exception_type":"missing_error"},"code":200}
            #rec.amount_inv = amount_inv or self.env["account.invoice"].browse(self._context.get("active_id")).amount_residual
            if self._context.get("active_id"):
                #FIXED: Record does not exist or has been deleted.",null],"exception_type":"missing_error"},"code":200}
                #BUT self._context.get("active_id") form hr_expenses# do not .amount_residual
                if self._context.get("active_model") =='account.invoice':
                    rec.amount_inv = amount_inv or self.env["account.invoice"].browse(self._context.get("active_id")).amount_residual
                else:
                    rec.amount_inv = amount_inv
            else:
                rec.amount_inv = amount_inv
            
            rec.amount_base_wht = amount_base_wht
            fee_amount = amount_to_fee

            if rec.currency_id != bank_currency_id:
                if rec.currency_rate_invert not in [0,1]: 
                    fee_amount = bank_currency_id._convert(amount_to_fee, rec.currency_id, company, rec.payment_date,rec.currency_rate_invert, round=True)

            rec.amount_fee = fee_amount
            amount_to_pay_before = amount_to_pay + (rec.payment_type=="outbound" and  amount_wht or -amount_wht) + (rec.payment_type=="inbound" and  amount_wht_income or -amount_wht_income)  + amount_base_vat

            if rec.currency_id != bank_currency_id:
                amount_to_pay_before = amount_to_pay  + amount_base_vat
           
            # # # # amount_to_pay = amount_to_pay + (rec.payment_type=="inbound" and  amount_wht or -amount_wht) + (rec.payment_type=="outbound" and  amount_wht_income or -amount_wht_income) + (rec.payment_type=="outbound" and  fee_amount or -fee_amount) + amount_base_vat
            amount_to_pay_currency = amount_to_pay_sys
            amount_to_pay = amount_to_pay_before
            paid_total = rec.paid_total
            

            if rec.currency_id != company.currency_id:
                if rec.currency_rate_invert not in [0,1]: 
                    paid_total = rec.currency_id._convert(rec.paid_total, company.currency_id, company, rec.payment_date,rec.currency_rate_invert, round=True)     


            rec.amount_to_pay = amount_to_pay


    
    @api.depends('cash_moves.amount', 'payment_type', 'cheques.amount', 'bank_moves.amount', 'bank_moves.fee_amount')
    def _paid_amount(self):
        for rec in self:
            paid_credit_card = paid_total = paid_cheque = paid_cash = paid_transfer = fee= 0.0
            if rec.payment_type == 'inbound':
                sign = 1
                for cm in rec.cash_moves:
                    if cm.type=='out':
                        sign=-1
                    paid_cash+=cm.amount*sign
                for cq in rec.cheques:
                    if cq.type=='out':
                        sign=-1
                    paid_cheque+=cq.amount*sign
                for bm in rec.bank_moves:
                    if bm.type=='out':
                        sign=-1
                    paid_transfer+=bm.amount*sign

                    bank_currency_id = bm.bank_account_id.currency_id
                    fee_amount = bm.fee_amount

                    if rec.currency_id != bank_currency_id:
                        if rec.currency_rate_invert not in [0,1]: 
                            fee_amount = bank_currency_id._convert(bm.fee_amount, rec.currency_id, rec.company_id, rec.payment_date,rec.currency_rate_invert, round=True)

                    fee += fee_amount*sign 


                for cc in rec.credit_cards:
                    if cc.type=='out':
                        sign=-1
                    paid_credit_card+=cc.amount*sign
            elif rec.payment_type == 'outbound':
                sign = 1
                for cm in rec.cash_moves:
                    if cm.type=='in':
                        sign=-1
                    paid_cash+=cm.amount*sign
                for cq in rec.cheques:
                    if cq.type=='in':
                        sign=-1
                    paid_cheque+=cq.amount*sign
                for bm in rec.bank_moves:
                    if bm.type=='in':
                        sign=-1
                    paid_transfer+=bm.amount*sign 
                    bank_currency_id = bm.bank_account_id.currency_id
                    fee_amount = bm.fee_amount

                    if rec.currency_id != bank_currency_id:
                        if rec.currency_rate_invert not in [0,1]: 
                            fee_amount = bank_currency_id._convert(bm.fee_amount, rec.currency_id, rec.company_id, rec.payment_date,rec.currency_rate_invert, round=True)

                    fee += fee_amount*sign 
                for cc in rec.credit_cards:
                    if cc.type=='in':
                        sign=-1
                    paid_credit_card+=cc.amount*sign
            
            paid_total = paid_cash + paid_cheque + paid_transfer + paid_credit_card 
            # raise ValidationError(_('The  %s      %s .') % (paid_total,fee))

            rec.paid_cheque = paid_cheque
            rec.paid_cash = paid_cash
            rec.paid_transfer = paid_transfer
            rec.paid_credit_card = paid_credit_card
            rec.paid_total = paid_total 
            rec.amount = paid_total




    #Core13#####################
    # # # # @api.depends('invoice_ids', 'amount', 'payment_date', 'currency_id', 'payment_type')
    # # # # def _compute_payment_difference(self):
    # # # #     draft_payments = self.filtered(lambda p: p.invoice_ids and p.state == 'draft')
    # # # #     for pay in draft_payments:
    # # # #         payment_amount = -pay.amount if pay.payment_type == 'outbound' else pay.amount
    # # # #         pay.payment_difference = pay._compute_payment_amount(pay.invoice_ids, pay.currency_id, pay.journal_id, pay.payment_date) - payment_amount
    # # # #     (self - draft_payments).payment_difference = 0
    
    @api.depends('lines', 'amount_fee','amount', 'currency_id')
    # @api.depends('lines', 'amount_fee','amount', 'payment_date', 'currency_id')
    def _compute_payment_difference(self):
        if len(self.lines) == 0:
            self.payment_difference = 0
            return

        for line in self.lines:
            payment_difference = 0.0
            if line.invoice_id.move_type in ['in_invoice', 'out_refund']:
                # payment_difference +=  self.amount_to_pay - self.amount  
                payment_difference +=   self.amount - self.amount_to_pay  #Fix 19-03-2021 สลับกันกรณี diff จ่ายขาด
            elif line.invoice_id.move_type in ['in_invoice', 'out_refund']:
                payment_difference += self.amount - self.amount_to_pay 
                # payment_difference += self.amount_to_pay - self.amount 
        self.payment_difference = payment_difference

    

    @api.depends(
        "currency_rate",
        "lines","amount",
        "paid_cheque",
        "paid_cash",
        "paid_transfer",
        "paid_credit_card",
        "payment_difference",
        "amount_wht",
        )
    def _amount_currency(self):
        for obj in self:
            if not obj.lines:
                obj.amount_inv_thb = obj.amount_to_pay_thb = obj.amount_diff_currency =  0.0
                return
            amount_inv_thb = amount_diff_currency = amount_to_pay_thb = 0
            for i in obj.lines:
                invoice_currency_id =i.invoice_id.currency_id.with_context(date=i.invoice_id.invoice_date,type=i.invoice_id.type,rate = i.invoice_id.manual_currency_rate)
                invoice_currency_id_company = i.invoice_id.company_id
                currency_id = obj.currency_id.with_context(date=obj.payment_date,type=obj.payment_type,rate = obj.manual_currency_rate)
                currency_id_company =  obj.company_id and obj.company_id or obj.env.user.company_id
                if i.invoice_id:
                    inv = i.invoice_id

                    # if currency_id != currency_id_company.currency_id:
                    # สกุลเงินหลัก ไม่เท่า สกุลเงินบิล
                    if currency_id_company.currency_id != invoice_currency_id:

                        amount_inv_thb += i.amount_remain 
                        amount_to_pay_thb += i.amount 

                        # # amount_inv_thb += invoice_currency_id._convert(i.amount_remain, invoice_currency_id_company.currency_id, obj.company_id, obj.payment_date,inv.manual_currency_rate, round=True)
                        # # amount_to_pay_thb += invoice_currency_id._convert(i.amount, invoice_currency_id_company.currency_id, obj.company_id, obj.payment_date,inv.manual_currency_rate, round=True)
                    else:
                        amount_inv_thb += i.amount_remain 
                        amount_to_pay_thb += i.amount 
                # if obj.paid_cheque:
                #     amount_to_pay_thb += round(currency_id.compute(obj.paid_cheque,currency_id_company.currency_id),2)
                # if obj.paid_cash:
                #     amount_to_pay_thb += round(currency_id.compute(obj.paid_cash,currency_id_company.currency_id),2)
                # if obj.paid_transfer:
                #     amount_to_pay_thb += round(currency_id.compute(obj.paid_transfer,currency_id_company.currency_id),2)
                # if obj.paid_credit_card:
                #     amount_to_pay_thb += round(currency_id.compute(obj.paid_credit_card,currency_id_company.currency_id),2)
                # if obj.payment_difference:
                #     amount_to_pay_thb += round(currency_id.compute(obj.payment_difference,currency_id_company.currency_id),2)


                amount_to_pay_invoice_rate = obj.amount_to_pay
                amount_to_pay_payment_rate = obj.amount_to_pay  #Fix 19-03-2021   ยอดเดิมคือ amount_to_pay_thb

                if currency_id != currency_id_company.currency_id:
                    if i.invoice_id:
                        if currency_id != invoice_currency_id:
                            if obj.amount_to_pay != obj.amount_inv:
                                amount_to_pay_invoice_rate = invoice_currency_id.compute(obj.amount_to_pay, invoice_currency_id_company.currency_id)
                            else:
                                currency = self.currency_id.with_context(date=self.payment_date,type=self.payment_type,rate = self.currency_rate,late_rate= i.invoice_id.manual_currency_rate)
                                amount = currency.compute(round(obj.amount_to_pay,2), invoice_currency_id)
                                amount_to_pay_invoice_rate = invoice_currency_id.compute(round(amount,2), invoice_currency_id_company.currency_id)
                        else:
                            amount_to_pay_invoice_rate = invoice_currency_id.compute(obj.amount_to_pay, invoice_currency_id_company.currency_id)


            wht = obj.payment_type == 'inbound' and obj.amount_wht or -obj.amount_wht
            amount_paid_thb = obj.paid_cash + obj.paid_transfer + obj.paid_cheque + obj.paid_credit_card  + obj.payment_difference + wht
            if currency_id != currency_id_company.currency_id:
                amount_paid_thb = currency_id._convert(amount_paid_thb, currency_id_company.currency_id, obj.company_id, obj.payment_date,obj.manual_currency_rate, round=True)

            obj.amount_diff_currency =  amount_to_pay_thb - amount_paid_thb
            obj.amount_inv_thb = amount_inv_thb
            obj.amount_to_pay_thb = amount_to_pay_thb  #Fix 27-01-2022  


    
    @api.depends("wht_lines")
    def _assembly_type_other(self):
        partner = False
        for obj in self:
            base_40_1 = base_40_2 = base_40_3 = base_40_4a = base_40_4b_1_1 = base_40_4b_1_2 = base_40_4b_1_3 = base_40_4b_1_4 = base_40_4b_2_1 = base_40_4b_2_2 = base_40_4b_2_3 = base_40_4b_2_4 = base_40_4b_2_5 = base_section_3 = base_other = 0.0
            amount_40_1 = amount_40_2 = amount_40_3 = amount_40_4a = amount_40_4b_1_1 = amount_40_4b_1_2 = amount_40_4b_1_3 = amount_40_4b_1_4 = amount_40_4b_2_1 = amount_40_4b_2_2 = amount_40_4b_2_3 = amount_40_4b_2_4 = amount_40_4b_2_5 = amount_section_3 = amount_other = 0.0
            data_40_1 = data_40_1 = data_40_2 = data_40_3 = data_40_4a = data_40_4b_1_1 = data_40_4b_1_2 = data_40_4b_1_3 = data_40_4b_1_4 = data_40_4b_2_1 = data_40_4b_2_2 = data_40_4b_2_3 = data_40_4b_2_4 = data_40_4b_2_5 = data_section_3 = data_other = ''

            for wht in obj.wht_lines:
                partner = wht.partner_id and wht.partner_id.id or False
                if wht.assessable_type == '40_1':
                    base_40_1 += wht.base
                    amount_40_1 += wht.amount
                    data_40_1 = str(wht.date)+','+str(base_40_1)+','+str(amount_40_1)
                elif wht.assessable_type == '40_2':
                    base_40_2 += wht.base
                    amount_40_2 += wht.amount
                    data_40_2 = str(wht.date)+','+str(base_40_2)+','+str(amount_40_2)
                elif wht.assessable_type == '40_3':
                    base_40_3 += wht.base
                    amount_40_3 += wht.amount
                    data_40_3 = str(wht.date)+','+str(base_40_3)+','+str(amount_40_3)
                elif wht.assessable_type == '40_4a':
                    base_40_4a += wht.base
                    amount_40_4a += wht.amount
                    data_40_4a = str(wht.date)+','+str(base_40_4a)+','+str(amount_40_4a)
                elif wht.assessable_type == '40_4b_1.1':
                    base_40_4b_1_1 += wht.base
                    amount_40_4b_1_1 += wht.amount
                    data_40_4b_1_1 = str(wht.date)+','+str(base_40_4b_1_1)+','+str(amount_40_4b_1_1)
                elif wht.assessable_type == '40_4b_1.2':
                    base_40_4b_1_2 += wht.base
                    amount_40_4b_1_2 += wht.amount
                    data_40_4b_1_2 = str(wht.date)+','+str(base_40_4b_1_2)+','+str(amount_40_4b_1_2)
                elif wht.assessable_type == '40_4b_1.3':
                    base_40_4b_1_3 += wht.base
                    amount_40_4b_1_3 += wht.amount
                    data_40_4b_1_3 = str(wht.date)+','+str(base_40_4b_1_3)+','+str(amount_40_4b_1_3)
                elif wht.assessable_type == '40_4b_1.4':
                    base_40_4b_1_4 += wht.base
                    amount_40_4b_1_4 += wht.amount
                    data_40_4b_1_4 = str(wht.date)+','+str(base_40_4b_1_4)+','+str(amount_40_4b_1_4)
                elif wht.assessable_type == '40_4b_2.1':
                    base_40_4b_2_1 += wht.base
                    amount_40_4b_2_1 += wht.amount
                    data_40_4b_2_1 = str(wht.date)+','+str(base_40_4b_2_1)+','+str(amount_40_4b_2_1)
                elif wht.assessable_type == '40_4b_2.2':
                    base_40_4b_2_2 += wht.base
                    amount_40_4b_2_2 += wht.amount
                    data_40_4b_2_2 = str(wht.date)+','+str(base_40_4b_2_2)+','+str(amount_40_4b_2_2)
                elif wht.assessable_type == '40_4b_2.3':
                    base_40_4b_2_3 += wht.base
                    amount_40_4b_2_3 += wht.amount
                    data_40_4b_2_3 = str(wht.date)+','+str(base_40_4b_2_3)+','+str(amount_40_4b_2_3)
                elif wht.assessable_type == '40_4b_2.4':
                    base_40_4b_2_4 += wht.base
                    amount_40_4b_2_4 += wht.amount
                    data_40_4b_2_4 = str(wht.date)+','+str(base_40_4b_2_4)+','+str(amount_40_4b_2_4)
                elif wht.assessable_type == '40_4b_2.5':
                    base_40_4b_2_5 += wht.base
                    amount_40_4b_2_5 += wht.amount
                    data_40_4b_2_5 = str(wht.date)+','+str(base_40_4b_2_5)+','+str(amount_40_4b_2_5)
                elif wht.assessable_type == 'section_3':
                    base_section_3 += wht.base
                    amount_section_3 += wht.amount
                    data_section_3 += str(wht.date)+','+str(base_section_3)+','+str(amount_section_3)
                elif wht.assessable_type == 'other':
                    base_other += wht.base
                    amount_other += wht.amount
                    data_other = str(wht.date)+','+str(base_other)+','+str(amount_other)+','+str(wht.name)
            obj.assembly_type_other = data_other
            obj.assembly_type_40_1 = data_40_1
            obj.assembly_type_40_2 = data_40_2
            obj.assembly_type_40_3 = data_40_3
            obj.assembly_type_40_4a = data_40_4a
            obj.assembly_type_40_4b_1_1 = data_40_4b_1_1
            obj.assembly_type_40_4b_1_2 = data_40_4b_1_2
            obj.assembly_type_40_4b_1_3 = data_40_4b_1_3
            obj.assembly_type_40_4b_1_4 = data_40_4b_1_4
            obj.assembly_type_40_4b_2_1 = data_40_4b_2_1
            obj.assembly_type_40_4b_2_2 = data_40_4b_2_2
            obj.assembly_type_40_4b_2_3 = data_40_4b_2_3
            obj.assembly_type_40_4b_2_4 = data_40_4b_2_4
            obj.assembly_type_40_4b_2_5 = data_40_4b_2_5
            obj.assembly_type_section_3 = data_section_3
            obj.partner_wht_id = partner

    def _get_amount_word_wht(self):
        for obj in self:
            obj.amount_word_wht = num2word(obj.amount_wht,l='th_TH')

    @api.depends('amount_to_pay','lines')
    def _pay_type(self):
        for obj in self:
            pay_type="out" #Payment
            if (obj.partner_type =="customer" and obj.amount_to_pay>=0 ) or (obj.partner_type =="supplier" and  obj.amount_to_pay<0) :
                pay_type="in" #Receive
            obj.pay_type = pay_type

    _OPTIONAL = {'required': False, 'readonly': True, 'states': {'draft': [('readonly', False)]}}
    _READONRY = {'readonly': True, 'states': {'draft': [('readonly', False)]}}

    # # # # # # @api.returns('self')
    # # # # # # def _default_employee(self):
    # # # # # #     return self.env['hr.employee'].sudo().search([('user_id', '=', self.env.uid),('company_id', '=', self.env.company.id)], limit=1) or False



    @api.depends('employee_id')
    def _get_info(self):
        for obj in self:
            obj.branch_id = obj.department_id = False
            if obj.employee_id:
                user = obj.employee_id.user_id
                if user and user.branch_ids:

                    branch_ids = user.branch_ids.filtered(lambda a: a.company_id == self.company_id)
                    obj.branch_id = branch_ids[0].id if branch_ids else False
               # if obj.employee_id.companies and obj.employee_id.department_ids :
                #    department_ids = obj.employee_id.department_ids
                 #   obj.department_id = self.env['hr.department'].search([('id', 'in', department_ids.ids), ('company_id', '=', self.env.company.id)], limit=1)


    employee_id = fields.Many2one('hr.employee', 'Employee', index=True, **_READONRY, default=lambda self: self.env.user.employee_id ,track_visibility='onchange' )
    branch_id = fields.Many2one('res.branch',string="Branch", readonly=True , compute= '_get_info' ,store=True,tracking=5)
    department_id = fields.Many2one('hr.department',string="Department", readonly=True , compute= '_get_info' ,store=True,tracking=5, default=lambda self: self.env.user.employee_id.department_id)




    # # payment_method_id = fields.Many2one(
        # related='payment_method_line_id.payment_method_id',
        # # 'account.payment.method',
        # # string="Method",
        # # default=2,
    # # )







    doc_no = fields.Char(string='Doc No.', required=True, copy=False, readonly=True, states={'draft': [('readonly', False)]}, index=True, default=lambda self: _('New'))
    # # doc_type = fields.Selection(related='partner_id.source_type', string="Doc Type", store=True, readonly=True)


    # # # # employee_id = fields.Many2one('hr.employee', 'Employee', index=True, **_READONRY,tracking=5, default= _default_employee)
    # # # # branch_id = fields.Many2one('res.branch', string='Branch', required=False, default=lambda self: self.env.user.branch_id)
    # # # # department_id = fields.Many2one('hr.department', related='employee_id.department_id', string="Department", readonly=True,store=True ,tracking=5)

    account_payment_type = fields.Selection([
        ('TR', 'Transfer Oversea'),
        ('PV', 'Vendor Payment'),
        ('PA', 'Payment Account'),
        ('PY', 'Payment Payroll')],
        string='Journal Payment Type',
        readonly=True,
        states={'draft': [('readonly', False)]},
        default='PV')



    lines = fields.One2many('account.payment.line', 'payment_id', string='Payment Lines',**_READONRY)
    vat_lines = fields.One2many('account.tax.line', 'payment_id', string='VAT Lines', domain=[('tax_id.tax_group', '=', 'vat')],)
    wht_lines = fields.One2many('account.tax.line', 'payment_id', string='WHT Lines', domain=[('tax_id.tax_group', '!=', 'vat')],)

    cash_moves = fields.One2many('account.cash.move', 'payment_id', string='Cash',)
    cheques = fields.One2many('account.cheque', 'payment_id', string='Cheques',)
    bank_moves = fields.One2many('account.bank.move', 'payment_id', string='Transfer',)
    credit_cards = fields.One2many('account.credit.card', 'payment_id', string='Credit Cards',)

    manual_vat = fields.Boolean("Manual VAT", states={'draft': [('readonly', False)]}, copy=False)
    manual_wht = fields.Boolean("Manual WHT", states={'draft': [('readonly', False)]}, copy=False)

    amount_vat = fields.Monetary(string='VAT',
        store=True, readonly=True, compute='_pay_amount', tracking=5)
    amount_vatsus = fields.Monetary(string='VAT(Suspended)',
        store=True, readonly=True, compute='_pay_amount', tracking=5)
    amount_wht = fields.Monetary(string='WHT',
        store=True, readonly=True, compute='_pay_amount', tracking=5)
    amount_wht_income = fields.Monetary(string='WHT Income',
        store=True, readonly=True, compute='_pay_amount', tracking=5)
    amount_inv = fields.Monetary(string='Invoice Total',
        store=True, readonly=True, compute='_pay_amount', tracking=5)
    amount_to_pay = fields.Monetary(string='Amount To Pay',
        store=True, readonly=True, compute='_pay_amount', tracking=5)
    amount_fee = fields.Monetary(string='Fee',
        store=True, readonly=True, compute='_pay_amount', tracking=5)


    paid_cash = fields.Monetary(string='Paid Cash',
        store=True, readonly=True, compute='_paid_amount', tracking=5)
    paid_cheque = fields.Monetary(string='Paid Cheque',
        store=True, readonly=True, compute='_paid_amount', tracking=5)
    paid_transfer = fields.Monetary(string='Paid Transfer',
        store=True, readonly=True, compute='_paid_amount', tracking=5)
    paid_credit_card = fields.Monetary(string='Paid Credit Card',
        store=True, readonly=True, compute='_paid_amount', tracking=5)
    paid_total = fields.Monetary(string='Paid Total',
        store=True, readonly=True, compute='_paid_amount', tracking=5)
    pay_type = fields.Char(compute="_pay_type",string="Pay Type")

    pay_received = fields.Boolean("Reimburse",**_OPTIONAL )
    fund_id = fields.Many2one("account.petty.fund","Petty Cash Fund",**_OPTIONAL)
    move_id = fields.Many2one('account.move', string='Journal Entry',
        readonly=True, index=True, ondelete='cascade', copy=False,
        help="Link to the automatically generated Journal Items.")
    journal_id = fields.Many2one('account.journal', string='Payment Journal', required=True, domain=[('type', 'in', ('receipt', 'payment'))],**_READONRY)
    company_id = fields.Many2one('res.company', related='journal_id.company_id', string='Company', readonly=True)
    amount = fields.Monetary(string='Payment Amount',
        compute='_paid_amount', tracking=5)
    state = fields.Selection([('draft', 'Draft')
                            , ('posted', 'Posted')
                            , ('sent', 'Sent')
                            , ('reconciled', 'Reconciled')
                            , ('cancelled', 'Cancelled')], readonly=True, default='draft', copy=False, string="Status",index=True)
    partner_id = fields.Many2one('res.partner', string='Partner', index=True,**_READONRY)
    
    
    payment_date = fields.Date('payment_date')
    payment_difference_handling = fields.Selection([('open', 'Keep open'), ('reconcile', 'Mark invoice as fully paid')], default='open', string="Payment Difference", copy=False)
    
    #multi currency
    # for multi-company
    # currency_id = fields.Many2one('res.currency', string='Currency',index=True, required=True, default=lambda self: self.env.user.company_id.currency_id,**_READONRY)
    currency_id = fields.Many2one('res.currency', string='Currency',index=True, required=True, default=lambda self: self.env.company.currency_id,**_READONRY)
    currency_rate = fields.Float("Rate", readonly=True, states={'draft': [('readonly', False)]}, digits=(12, 10), default=1.0)
    currency_rate_date = fields.Date("Exchange Rate Date", readonly=True, states={'draft': [('readonly', False)]})
    currency_rate_invert = fields.Float("Exchange Rate", readonly=True, states={'draft': [('readonly', False)]}, digits=(12, 10),default=1.0)
    # forward_rate = fields.Boolean("Forward Rate", states={'draft': [('readonly', False)]}, copy=False)
    create_uid = fields.Many2one('res.users',readonly=True, index=True ,string="Create User", default=lambda self: self.env.user)
    write_uid = fields.Many2one('res.users',readonly=True, index=True ,string="Write User", default=lambda self: self.env.user)



    debit_exchange_rate_account_id = fields.Many2one('account.account', string='Loss Exchange Rate Account', domain=[('deprecated', '=', False)],**_READONRY)
    # debit_exchange_rate_account_id = fields.Many2one('account.account', string='Loss Exchange Rate Account', related='company_id.currency_exchange_journal_id.default_debit_account_id',domain=[('deprecated', '=', False)],**_READONRY)
    credit_exchange_rate_account_id = fields.Many2one('account.account', string='Credit Exchange Rate Account', domain=[('deprecated', '=', False)],**_READONRY)
    # credit_exchange_rate_account_id = fields.Many2one('account.account', string='Credit Exchange Rate Account', related='company_id.currency_exchange_journal_id.default_credit_account_id',domain=[('deprecated', '=', False)],**_READONRY)
    # amount_diff_currency = fields.Float("Diff. Currency (THB)", store= True, readonly=True, compute='_amount_currency')
    amount_diff_currency = fields.Float("Diff. Currency (THB)", digits='Product Price', store= False, readonly=True, compute='_amount_currency')

    amount_inv_thb = fields.Float("Invoice Total (THB)", compute="_amount_currency", readonly=True)
    amount_to_pay_thb = fields.Float("Amount To Pay (THB)", compute="_amount_currency", readonly=True)
    assembly_type_40_1 = fields.Char("40_1", compute="_assembly_type_other", readonly=True)
    assembly_type_40_2 = fields.Char("40_2", compute="_assembly_type_other", readonly=True)
    assembly_type_40_3 = fields.Char("40_3", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4a = fields.Char("40_4a", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_1_1 = fields.Char("40_4b_1_1", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_1_2 = fields.Char("40_4b_1_2", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_1_3 = fields.Char("40_4b_1_3", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_1_4 = fields.Char("40_4b_1_4", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_1 = fields.Char("40_4b_2_1", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_2 = fields.Char("40_4b_2_2", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_3 = fields.Char("40_4b_2_3", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_4 = fields.Char("40_4b_2_4", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_5 = fields.Char("40_4b_2_5", compute="_assembly_type_other", readonly=True)
    assembly_type_section_3 = fields.Char("40_4b_section_3", compute="_assembly_type_other", readonly=True)
    assembly_type_other = fields.Char("40_4b_other", compute="_assembly_type_other", readonly=True)
    partner_wht_id = fields.Many2one("res.partner", "Partner" , compute="_assembly_type_other", readonly=True)
    amount_base_wht = fields.Monetary(string='WHT Base', readonly=True, compute='_pay_amount')
    amount_word_wht =  fields.Char(string="Amount Word Wht", readonly=True , compute= '_get_amount_word_wht')
    amount_word =  fields.Char(string="Amount Word", readonly=True , compute= '_get_amount_word')
    amount_word_eng =  fields.Char(string="Amount Word Eng", readonly=True , compute= '_get_amount_word')
    amount_inv_word =  fields.Char(string="Amount Inv Word", readonly=True , compute= '_get_amount_word')
    amount_inv_word_eng =  fields.Char(string="Amount Inv Word Eng", readonly=True , compute= '_get_amount_word')

    taxinvoice_no = fields.Char(string='Tax Invoice No.', default='', compute= '_check_doc_type')
    check_doc_type = fields.Char(string='Document Type', default='', compute= '_check_doc_type')

    amount_base = fields.Float("Amount Base", compute="_amount_detail")
    amount_subtotal = fields.Float("Amount Sub Total", compute="_amount_detail")
    amount_subtax = fields.Float("Amount Sub Tax", compute="_amount_detail")
    amount_subnet = fields.Float("Amount Sub Net", compute="_amount_detail")

    check_cash = fields.Boolean("Check Cash", compute= '_check_payment_type', default=False)
    check_cheques = fields.Boolean("Check Cheques", compute= '_check_payment_type', default=False)
    check_bank = fields.Boolean("Check Bank", compute= '_check_payment_type', default=False)
    check_credit = fields.Boolean("Check Credit", compute= '_check_payment_type', default=False)

    cheque_number1 = fields.Char(string='Cheque Number 1', default='', compute= '_get_cheques')
    cheque_date1 = fields.Date(string='Cheque Date 1', default=False, compute= '_get_cheques')
    cheque_bank1 = fields.Char(string='Cheque Bank 1', default='', compute= '_get_cheques')
    cheque_branch1 = fields.Char(string='Cheque Branch 1', default='', compute= '_get_cheques')
    cheque_amount1 = fields.Float(string='Cheque Amount 1', default=0, compute= '_get_cheques')

    cheque_number2 = fields.Char(string='Cheque Number 2', default='', compute= '_get_cheques')
    cheque_date2 = fields.Date(string='Cheque Date 2', default=False, compute= '_get_cheques')
    cheque_bank2 = fields.Char(string='Cheque Bank 2', default='', compute= '_get_cheques')
    cheque_branch2 = fields.Char(string='Cheque Branch 2', default='', compute= '_get_cheques')
    cheque_amount2 = fields.Float(string='Cheque Amount 2', default=0, compute= '_get_cheques')

    credit_number1 = fields.Char(string='Credit Number 1', default='', compute= '_get_credit_cards')
    credit_date1 = fields.Date(string='Credit Date 1', default=False, compute= '_get_credit_cards')
    credit_bank1 = fields.Char(string='Credit Bank 1', default='', compute= '_get_credit_cards')
    credit_branch1 = fields.Char(string='Credit Branch 1', default='', compute= '_get_credit_cards')
    credit_amount1 = fields.Float(string='Credit Amount 1', default=0, compute= '_get_credit_cards')

    credit_number2 = fields.Char(string='Credit Number 2', default='', compute= '_get_credit_cards')
    credit_date2 = fields.Date(string='Credit Date 2', default=False, compute= '_get_credit_cards')
    credit_bank2 = fields.Char(string='Credit Bank 2', default='', compute= '_get_credit_cards')
    credit_branch2 = fields.Char(string='Credit Branch 2', default='', compute= '_get_credit_cards')
    credit_amount2 = fields.Float(string='Credit Amount 2', default=0, compute= '_get_credit_cards')

    count_move = fields.Float("Count Move", compute="_compute_move")
    amount_debit = fields.Float("Amount Debit", compute="_compute_move")
    amount_credit = fields.Float("Amount Credit", compute="_compute_move")

    sub_lines = fields.One2many('account.payment.linesub', 'payment_id', string='Payment Lines Sub')
    multi_customer = fields.Boolean("Multi Customer", default=False)

    ref = fields.Char(string='ref', default='', compute= '_get_credit_cards')



    
    reciept_tax = fields.Selection(
        [ ('reciept','Reciept')
        , ('reciept/tax','Reciept/Tax')
        ], string='Reciept/Tax',default='reciept')

    accounting_date = fields.Date(string='Accounting Date', default=fields.Date.context_today, required=True, copy=False)

    project_id = fields.Many2one('project.project')
    # budget_id = fields.Many2one('bill.quantity', string="Budget")
    account_analytic_id = fields.Many2one('account.analytic.account',string='Analytic Account')

    payment_difference = fields.Monetary(compute='_compute_payment_difference', readonly=True)





    @api.depends('lines','lines.amount')
    def _amount_detail(self):
        for obj in self:
            amount_base = amount_subtotal = amount_subtax = 0
            for line in obj.lines:
                amount_base += line.amount
                if line.invoice_id:
                    tot = (line.invoice_id.amount_untaxed + line.invoice_id.amount_tax)
                    factor = line.amount / (tot if tot != 0 else 1)
                    refund = 1 if line.invoice_id.type not in ['out_refund','in_refund'] else -1
                    amount_subtotal += (line.invoice_id.amount_untaxed * factor) # * refund
                    amount_subtax += (line.invoice_id.amount_tax * factor) # * refund
                else:
                    amount_subtotal += line.amount
            for line in obj.vat_lines:
                amount_subtax += line.amount
            obj.amount_base = amount_base
            obj.amount_subtotal = amount_subtotal
            obj.amount_subtax = amount_subtax
            obj.amount_subnet = amount_subtotal + amount_subtax

    @api.depends('vat_lines')
    def _check_doc_type(self):
        for obj in self:
            taxinvoice_no = ""
            doc_type = "rec"
            if obj.vat_lines:
                doc_type = "tax"
                for line in obj.vat_lines:
                    if line.tax_id.type_tax_use == 'sale' and not line.tax_id.amortized_tax_id:
                        taxinvoice_no = line.ref

            obj.taxinvoice_no = taxinvoice_no
            obj.check_doc_type = doc_type

    @api.depends('cheques','cash_moves','bank_moves')
    def _check_payment_type(self):
        for obj in self:
            obj.check_cheques = (len(obj.cheques) > 0)
            obj.check_cash = (len(obj.cash_moves) > 0)
            obj.check_bank = (len(obj.bank_moves) > 0)
            obj.check_credit = (len(obj.credit_cards) > 0)

    @api.depends('amount_base','amount_subnet')
    def _get_amount_word(self):
        for obj in self:
            if obj.amount_base >= 0:
                obj.amount_word = num2word(obj.amount_base,l='th_TH')
                obj.amount_word_eng = num2word(obj.amount_base,l='en_US')
            else:
                amount = obj.amount_base * -1
                obj.amount_word = 'ติดลบ' + num2word(amount,l='th_TH')
                obj.amount_word_eng = 'minus' + num2word(amount,l='en_US')
            if obj.amount_subnet >= 0:
                obj.amount_inv_word = num2word(obj.amount_subnet,l='th_TH')
                obj.amount_inv_word_eng = num2word(obj.amount_subnet,l='en_US')
            else:
                amount = obj.amount_subnet * -1
                obj.amount_inv_word = 'ติดลบ' + num2word(amount,l='th_TH')
                obj.amount_inv_word_eng = 'minus' + num2word(amount,l='en_US')

    
    @api.depends('cheques','cheques.number','cheques.date_cheque','cheques.bank_id','cheques.amount')
    def _get_cheques(self):
        for obj in self:
            obj.cheque_number1 = obj.cheque_number2 = ""
            obj.cheque_date1 = obj.cheque_date2 = False
            obj.cheque_bank1 = obj.cheque_bank2 = ""
            obj.cheque_branch1 = obj.cheque_branch2 = ""
            obj.cheque_amount1 = obj.cheque_amount2 = n = 0
            for line in obj.cheques:
                if n == 0:
                    obj.cheque_number1 = line.number
                    obj.cheque_date1 = line.date_cheque
                    obj.cheque_bank1 = line.bank_id.name
                    obj.cheque_branch1 = line.branch
                    obj.cheque_amount1 = line.amount
                elif n == 1:
                    obj.cheque_number2 = line.number
                    obj.cheque_date2 = line.date_cheque
                    obj.cheque_bank2 = line.bank_id.name
                    obj.cheque_branch2 = line.branch
                    obj.cheque_amount2 = line.amount
                n += 1

    
    @api.depends('credit_cards','credit_cards.number','credit_cards.date_credit_card','credit_cards.bank_id','credit_cards.amount')
    def _get_credit_cards(self):
        for obj in self:
            obj.credit_number1 = obj.credit_number2 = ""
            obj.credit_date1 = obj.credit_date2 = False
            obj.credit_bank1 = obj.credit_bank2 = ""
            obj.credit_branch1 = obj.credit_branch2 = ""
            obj.credit_amount1 = obj.credit_amount2 = n = 0
            for line in obj.credit_cards:
                if n == 0:
                    obj.credit_number1 = line.number
                    obj.credit_date1 = line.date_credit_card
                    obj.credit_bank1 = line.bank_id.name
                    obj.credit_branch1 = line.branch
                    obj.credit_amount1 = line.amount
                elif n == 1:
                    obj.credit_number2 = line.number
                    obj.credit_date2 = line.date_credit_card
                    obj.credit_bank2 = line.bank_id.name
                    obj.credit_branch2 = line.branch
                    obj.credit_amount2 = line.amount
                n += 1

    @api.depends('move_id','move_id.line_ids')
    def _compute_move(self):
        for obj in self:
            debit = credit = count = 0
            if obj.move_id:
                for line in obj.move_id.line_ids:
                    debit += line.debit
                    credit += line.credit
                count = len(obj.move_id.line_ids)
            obj.amount_debit = debit
            obj.amount_credit = credit
            obj.count_move = count

    
    def _set_sequence(self):
        if not self:
           return
        type = self.payment_type
        doc = self.reciept_tax
        if type == 'transfer':
            seq = 'account.payment.transfer'
        else:
            if self.partner_type == 'customer':
                if type == 'inbound' and doc == 'reciept' :
                    seq = 'customer.receipt'
                if type == 'inbound' and doc == 'reciept/tax' :
                    seq = 'customer.receipt.tax'

                if type == 'outbound':
                    # การ CN  จะออกเป็น TaxInvoice เสมอ
                    seq = 'account.payment.customer.refund'
            if self.partner_type == 'supplier':
                if type == 'inbound':
                    seq = 'account.payment.supplier.refund'
                if type == 'outbound':
                    seq = 'vendor.payment'
        sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
        sequence_id = sequence_id and sequence_id[0] or False
        if sequence_id:
            res = sequence_id.with_context(ir_sequence_date=self.payment_date).next_by_id()
        else:
            raise UserError(_('Plase set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
        raise UserError(_('Plase set %s '%(str(res))))
        return res


    def _set_sequence_doc(self):
        if not self:
           return
        type = self.payment_type
        doc = self.reciept_tax
        seq = ''
        if type == 'transfer':
            seq = 'doc.payment.transfer'
        else:
            if self.partner_type == 'customer':
                if type == 'inbound':
                    seq = 'doc.customer.receipt'
                if type == 'outbound':
                    seq = 'doc.customer.receipt.refund'
            if self.partner_type == 'supplier':
                if type == 'inbound':
                    seq = 'doc.vendor.payment.refund'
                if type == 'outbound':
                    seq = 'doc.vendor.payment'
        sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)] ,limit = 1)
        sequence_id =  sequence_id and sequence_id[0] or False
        if sequence_id:
            # res = sequence_id.with_context(ir_sequence_date=self.payment_date).next_by_id()
            res = sequence_id.next_by_code(seq)
        else:
            raise UserError(_('Plase set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))

        return res


    
    @api.constrains('amount')
    def _check_amount(self):
        for record in self:
            if not record.amount >= 0.0:
                raise ValidationError(_('The payment amount must be strictly positive.'))



    def _compute_journal_domain_and_types(self):
        journal_type = []
        domain = []
        if self.currency_id.is_zero(self.amount):
            # In case of payment with 0 amount, allow to select a journal of type 'general' like
            # 'Miscellaneous Operations' and set this journal by default.
            journal_type = ['general']
            #self.payment_difference_handling = 'reconcile'
        else:
            if self.payment_type == 'inbound':
                journal_type = ['receipt']
                # domain.append(('at_least_one_inbound', '=', True))
            else:
                journal_type = ['payment']
                # commend for odoo15
                # domain.append(('at_least_one_outbound', '=', True))
        return {'domain': domain, 'journal_types': set(journal_type)}

    @api.onchange('currency_id','payment_date','currency_rate_invert')
    def onchange_currency_id(self):
        currency_id = self.currency_id.id
        for line in self.lines:
            line.currency_id = self.currency_id.id
        #currency = self.env["res.currency"].browse(currency_id).with_context(date=self.date,type =self.payment_type)
        currency = self.env["res.currency"].browse(currency_id).with_context(date=self.payment_date)
        currency_rate = 1
        if currency:
            if self.payment_type == 'inbound':
                # self.currency_rate = currency.sell_rate
                currency_rate = currency.rate

                #self.currency_rate_date =currency.date
            else:
                currency_rate = currency.sell_rate
                #self.currency_rate_date =currency.date
            self.currency_rate =currency_rate
            if self.currency_rate_invert not in [0,1]:
                self.currency_rate = 1/currency_rate
                # self.currency_rate_date = currency.date  or self.payment_date   

    # ||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||
 


    @api.onchange('amount')
    def _onchange_amount(self):
        jrnl_filters = self._compute_journal_domain_and_types()

        if self.payment_type == 'inbound':
            journal_types = ['receipt']
            self.payment_method_id = self.env.ref('account.account_payment_method_manual_in').id
        else:
            journal_types = ['payment']
            self.payment_method_id = self.env.ref('account.account_payment_method_manual_out').id
        domain_on_types = [('type', 'in', list(journal_types))]

        if self.journal_id.type not in journal_types:
            self.journal_id = self.env['account.journal'].search(domain_on_types, limit=1)
        return {'domain': {'journal_id': jrnl_filters['domain'] + domain_on_types}}


    # # commend check odoo15
    # # @api.onchange('journal_id')
    # # def _onchange_journal(self):
        # # if self.journal_id:
            # # self.currency_id = self.journal_id.currency_id or self.company_id.currency_id
            # # # Set default payment method (we consider the first to be the default one)
            # # # payment_methods = self.payment_type == 'inbound' and self.journal_id.inbound_payment_method_ids or self.journal_id.outbound_payment_method_ids
            # # # Odoo 15
            # # # payment_methods = self.payment_type == 'inbound'
            # # payment_methods = self.payment_type in ('outbound', 'transfer') and 'outbound' or 'inbound'
            # # self.payment_method_id = payment_methods and payment_methods[0] or False
            # # # Set payment method domain (restrict to methods enabled for the journal and to selected payment type)
            # # payment_type = self.payment_type in ('outbound', 'transfer') and 'outbound' or 'inbound'
            # # # return {'domain': {'payment_method_id': [('payment_type', '=', payment_type), ('id', 'in', payment_methods.ids)]}}
            # # # Odoo 15
            # # return {'domain': {'payment_method_id': [('payment_type', '=', payment_type)]}}
        # # return {}

    # # commend check odoo15
    # # @api.onchange('payment_type')
    # # def _onchange_payment_type(self): 
        # # if not self.lines:
            # # # Set default partner type for the payment type
            # # if self.payment_type == 'inbound':
                # # self.partner_type = 'customer'
                # # self.payment_method_id = self.env.ref('account.account_payment_method_manual_in').id
            # # elif self.payment_type == 'outbound':
                # # self.partner_type = 'supplier'
                # # self.payment_method_id = self.env.ref('account.account_payment_method_manual_out').id
        # # # Set payment method domain
        # # res = self._onchange_journal()
        # # if not res.get('domain', {}):
            # # res['domain'] = {}
        
        # # # commend for odoo15
        # # # res['domain']['journal_id'] = self.payment_type == 'inbound' and [('at_least_one_inbound', '=', True)] or [('at_least_one_outbound', '=', True)]
        
        # # # res['domain']['journal_id'] = self.payment_type == 'inbound' and [('at_least_one_inbound', '=', True)]
        # # res['domain']['journal_id'] = [('at_least_one_inbound', '=', True)]
        # # # raise ValidationError(_("%s ||| %s" % (str(res['domain']['journal_id']),str(res['domain']),)))
        # # if self.payment_type == 'inbound':
            # # # res['domain']['journal_id'].append(('type', '=', 'receipt'))
            # # # new code 
            # # res['domain']['journal_id'] = self.payment_type == 'inbound' and [('at_least_one_inbound', '=', True),('type', '=', 'receipt')]
        # # elif self.payment_type == 'outbound':
            # # # res['domain']['journal_id'].append(('type', '=', 'payment'))
            # # # res['domain'] = [('type', '=', 'payment')]
            # # # new code 
            # # res['domain']['journal_id'] = [('at_least_one_outbound', '=', True),('type', '=', 'payment')]
        # # else:
            # # # res['domain']['journal_id'].append(('type', '=', 'general'))
            # # # new code 
            # # res['domain']['journal_id'] = self.payment_type == 'inbound' and [('at_least_one_inbound', '=', True),('type', '=', 'general')]
        # # # raise ValidationError(_("%s ||| %s" % (str(res['domain']['journal_id']),str(res['domain']),)))
        # # return res

# commend for odoo15
    # # @api.onchange('payment_type')
    # # def _onchange_payment_type_toaccount(self):
        # # # for multi-company
        # # # company = self.env.user.company_id
        # # company = self.env.company
        # # if self.payment_type == 'inbound':
            # # self.writeoff_account_id = company.diff_income_account_id and company.diff_income_account_id.id or False
        # # elif self.payment_type == 'outbound':
            # # self.writeoff_account_id = company.diff_expense_account_id and company.diff_expense_account_id.id or False
        # # else:
            # # self.writeoff_account_id = False



    @api.onchange('paid_total')
    def _onchange_amount_to_pay(self): 
        self.amount = self.paid_total
        return

    @api.onchange("payment_difference")
    def _onchange_difference(self):
        for obj in self:
            if obj.amount != obj.amount_to_pay:
                if obj.payment_difference != 0 and obj.amount != 0:
                    obj.payment_difference_handling = 'reconcile'
                else:
                    obj.payment_difference_handling = 'open'
            else:
                obj.payment_difference_handling = 'open'

    @api.onchange("currency_rate","payment_difference")
    def _onchange_currency_rate(self):
        for obj in self:
            if obj.lines:
                for i in obj.lines:
                    currency_id = obj.currency_id.with_context(date=obj.payment_date,type=obj.payment_type,rate = obj.currency_rate)
                    currency_id_company =  obj.company_id and obj.company_id or obj.env.user.company_id 
                    invoice_currency_id =i.invoice_id.currency_id.with_context(date=i.invoice_id.invoice_date,type=i.invoice_id.type,rate = i.invoice_id.currency_rate)
                    invoice_currency_id_company = i.invoice_id.company_id
                    #amount_to_pay_thb = currency_id.compute(obj.amount_to_pay,currency_id_company.currency_id)
                    amount_to_pay_thb = 0.0
                    amount_to_pay_invoice_rate = obj.amount_to_pay
                    amount_to_pay_payment_rate = 0.0
                    if currency_id != currency_id_company.currency_id:
                        if i.invoice_id:
                            if currency_id != invoice_currency_id:
                                if obj.amount_to_pay != obj.amount_inv:
                                    amount_to_pay_invoice_rate = invoice_currency_id.compute(obj.amount_to_pay, invoice_currency_id_company.currency_id)
                                else:
                                    currency = self.currency_id.with_context(date=self.payment_date,type=self.payment_type,rate = self.currency_rate,late_rate= i.invoice_id.currency_rate)
                                    amount = currency.compute(round(obj.amount_to_pay,2), invoice_currency_id)
                                    amount_to_pay_invoice_rate = invoice_currency_id.compute(round(amount,2), invoice_currency_id_company.currency_id)
                            else:
                                amount_to_pay_invoice_rate = invoice_currency_id.compute(obj.amount_to_pay, invoice_currency_id_company.currency_id)
                    # # # if obj.paid_cheque:
                    # # #     amount_to_pay_thb += round(currency_id.compute(obj.paid_cheque,currency_id_company.currency_id),2)
                    # # # if obj.paid_cash:
                    # # #     amount_to_pay_thb += round(currency_id.compute(obj.paid_cash,currency_id_company.currency_id),2)
                    # # # if obj.paid_transfer:
                    # # #     amount_to_pay_thb += round(currency_id.compute(obj.paid_transfer,currency_id_company.currency_id),2)
                    # # # if obj.paid_credit_card:
                    # # #     amount_to_pay_thb += round(currency_id.compute(obj.paid_credit_card,currency_id_company.currency_id),2)
                    # # # if obj.payment_difference:
                    # # #     amount_to_pay_thb += round(currency_id.compute(obj.payment_difference,currency_id_company.currency_id),2)

                    amount_to_pay_payment_rate = amount_to_pay_thb #currency_id.compute(obj.amount_to_pay,currency_id_company.currency_id)
                    amount_diff_currency = 0
                if not [i.invoice_id.id for i in obj.lines if i.invoice_id.id]:
                    amount_diff_currency = 0
                elif amount_to_pay_invoice_rate != amount_to_pay_payment_rate:
                    #2
                    amount_diff_currency = round(amount_to_pay_invoice_rate,2) -round(amount_to_pay_payment_rate,2)
                # self.amount_diff_currency =  amount_diff_currency

    # @api.onchange('lines','lines.amount')
    def _onchange_lines(self):
        taxes = []
        account_tax_line_obj = self.env['account.tax.line']


        if not self.lines:
            if self.wht_lines:
                self.wht_lines.unlink()

            if self.vat_lines:
                self.vat_lines.unlink()
            return


        reverse_taxes = self.get_taxes_values()
        for tax in reverse_taxes:
            account_tax_line_obj.create(tax)
            taxes = self._get_taxes_amortized(tax)
        wht = self._get_wht_amortized()
        wht = account_tax_line_obj.group_partner(wht, self.currency_id)

        if [acc.get("account_id") for acc in wht if not acc.get("account_id")]:
            raise UserError(_("Please select account in WHT Taxes."))
        # # # if not taxes:
        # # #     raise UserError(_("Please taxestaxestaxes."))
        taxes = account_tax_line_obj.group_partner(taxes, self.currency_id)
        # invoices = [i.invoice_id.id for i in self.lines if i.invoice_id]
        invoices = self.mapped('lines.invoice_id')
        if invoices and taxes and not self.manual_vat:
            # raise UserError(_("Please taxestaxestaxes.  %s") % (str(reverse_taxes) ,str(taxes) ))
            self.vat_lines = reverse_taxes + taxes
            self.vat_lines.update({'department_id' : self.department_id and self.department_id.id or False})
        if not self.manual_wht:
            # self.wht_lines = wht
            taxes = []
            self.wht_lines.unlink()
            for tax in wht:
                taxes.append((0, 0, tax))
            self.wht_lines = taxes
            self.wht_lines.update({'department_id' : self.department_id and self.department_id.id or False})
        return

    @api.onchange("partner_id")
    def onchange_partner_id(self):
        for line in self.lines:
            line.partner_id = self.partner_id


    @api.model
    def default_get(self, fields):
        rec = super(AccountPayment, self).default_get(fields)
        # commend for odoo15
        # invoice_defaults = self.resolve_2many_commands('invoice_ids', rec.get('invoice_ids'))
        invoice_defaults = False
        if self._context.get('active_model') == 'account.move':
            invoice_defaults = self.env['account.move'].browse(self._context.get('active_ids', []))
        if invoice_defaults and len(invoice_defaults) == 1:
            invoice = invoice_defaults[0]
            destination_account_id = invoice.mapped('line_ids.account_id').filtered( lambda account: account.user_type_id.type in ('receivable', 'payable', 'expense'))[0]
            # raise UserError('%s' %(str(invoice['type'])))

            rec.update({
                'currency_id': invoice['currency_id'] and invoice['currency_id'].id or False,
                'payment_type': invoice['type'].startswith('out') and 'inbound' or 'outbound',
                'partner_id': invoice['commercial_partner_id'] and invoice['commercial_partner_id'].id or False,
                'partner_type': MAP_INVOICE_TYPE_PARTNER_TYPE[invoice['type']],
                # 'partner_type': MAP_INVOICE_TYPE_PARTNER_TYPE['out_invoice'],
                # 'communication': invoice['invoice_payment_ref'] or invoice['ref'] or invoice['name'],
                # commend for odoo15
                # 'communication':  invoice['ref'] or invoice['name'],
                'currency_rate': invoice['currency_rate'],
                'branch_id': invoice['branch_id'] and invoice['branch_id'].id or False,
                'department_id': invoice['department_id'] and invoice['department_id'].id or False
            })
            lines=[(0,0,{"invoice_id": invoice['id'],
                        "account_id": destination_account_id and destination_account_id.id or False,
                        "amount_total": 'refund' not in invoice['type'] and invoice['amount_total'] or -invoice['amount_total'],
                        "amount_remain": 'refund' not in invoice['type'] and invoice['amount_residual'] or -invoice['amount_residual'],
                        "amount": 'refund' not in invoice['type'] and invoice['amount_residual'] or -invoice['amount_residual'],
                        "branch_id": invoice['branch_id'] and invoice['branch_id'].id or False,
                        "department_id": invoice['department_id'] and invoice['department_id'].id or False

                                })]
            rec['lines'] = lines
        elif invoice_defaults and len(invoice_defaults) > 1:
            context = dict(self._context or {})
            active_model = context.get('active_model')
            active_ids = context.get('active_ids')

            # Checks on context parameters
            if not active_model or not active_ids:
                raise UserError(_("Programmation error: wizard action executed without active_model or active_ids in context."))
            if active_model != 'account.move':
                raise UserError(_("Programmation error: the expected model for this action is 'account.move'. The provided one is '%d'.") % active_model)

            # Checks on received invoice records
            invoices = self.env[active_model].browse(active_ids)
            if any(invoice.state != 'open' for invoice in invoices):
                raise UserError(_("You can only register payments for open invoices"))
            if any(inv.commercial_partner_id != invoices[0].commercial_partner_id for inv in invoices):
                raise UserError(_("In order to pay multiple invoices at once, they must belong to the same commercial partner."))
            if any(MAP_INVOICE_TYPE_PARTNER_TYPE[inv.type] != MAP_INVOICE_TYPE_PARTNER_TYPE[invoices[0].type] for inv in invoices):
                raise UserError(_("You cannot mix customer invoices and vendor bills in a single payment."))
            if any(inv.currency_id != invoices[0].currency_id for inv in invoices):
                raise UserError(_("In order to pay multiple invoices at once, they must use the same currency."))

            #total_amount = sum(inv.amount_residual * MAP_INVOICE_TYPE_PAYMENT_SIGN[inv.type] for inv in invoices)
            # communication = ' '.join([ref for ref in invoices.mapped('reference') if ref])

            rec.update({
                'currency_id': invoices[0].currency_id.id,
                #'payment_type': total_amount > 0 and 'inbound' or 'outbound',
                'payment_type': invoices[0].type.startswith('out') and 'inbound' or 'outbound',
                'partner_id': invoices[0].commercial_partner_id.id,
                'partner_type': MAP_INVOICE_TYPE_PARTNER_TYPE[invoices[0].type],
                # 'communication': communication,
                'branch_id': invoices[0].branch_id and invoices[0].branch_id.id or False,
                'department_id': invoices[0].department_id and invoices[0].department_id.id or False,

            })

            lines = []
            for invoice in invoice_defaults:
                line=(0,0,{"invoice_id": invoice['id'],
                            "account_id": destination_account_id and destination_account_id.id or False,
                            "amount_total": 'refund' not in invoice['type'] and invoice['amount_total'] or -invoice['amount_total'],
                            "amount_remain": 'refund' not in invoice['type'] and invoice['amount_residual'] or -invoice['amount_residual'],
                            "amount": 'refund' not in invoice['type'] and invoice['amount_residual'] or -invoice['amount_residual'],
                            "branch_id": invoice['branch_id'] and invoice['branch_id'][0] or False,
                            "department_id": invoice['department_id'] and invoice['department_id'][0] or False
                                    })
                lines.append(line)
            rec['lines'] = lines
   
        return rec

    @api.model
    def _set_sequence_invoice(self):
        if not self:
           return
        seq = 'tax.invoice'
        sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
        sequence_id = sequence_id and sequence_id[0] or False
        if sequence_id:
            res = sequence_id.with_context(ir_sequence_date=self.payment_date).next_by_id()
        else:
            raise UserError(_('Plase set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
        return res

    
    def _update_payment_to_move(rec, move):
        for vat in rec.vat_lines:
            if not vat.tax_id.amortized_tax_id and vat.type_tax_use == 'sale':
                # vat.write({"ref":rec._set_sequence_invoice(),"tax_type":'due'})
                #kitcle
                vat.write({"ref":rec.name,"tax_type":'due'})
            elif vat.tax_id.amortized_tax_id:
                amount_vat = vat.amount + vat.base
                for i in vat.payment_id.lines: # Set ref tax suspend
                    if abs(i.amount) == abs(amount_vat):
                        vat.write({"ref":i.invoice_id.invoice_name,"tax_type":'undue'})
                        break
            vat.write({'move_id':move.id,'state':'open'})
        for wht in rec.wht_lines:
            wht.write({'move_id':move.id,'state':'open'})
        for cash in rec.cash_moves:
            cash.write({'move_id':move.id})
        for cheque in rec.cheques:
            cheque.write({'move_id':move.id})
        for bank in rec.bank_moves:
            bank.write({'move_id':move.id})
        for credit_card in rec.credit_cards:
            credit_card.write({'move_id':move.id})
        return True




 ######Core 13 ###########################
    def _prepare_payment_moves(self):

        all_move_vals = []
        for payment in self:
            company_currency = payment.company_id.currency_id
            move_names = payment.move_name.split(payment._get_move_name_transfer_separator()) if payment.move_name else None

            # Compute amounts.
            write_off_amount = payment.payment_difference_handling == 'reconcile' and -payment.payment_difference or 0.0
            if payment.payment_type in ('outbound', 'transfer'):
                counterpart_amount = payment.amount
                liquidity_line_account = payment.journal_id.default_debit_account_id
            else:
                counterpart_amount = -payment.amount
                liquidity_line_account = payment.journal_id.default_credit_account_id

            # Manage currency.
            if payment.currency_id == company_currency:
                # Single-currency.
                balance = counterpart_amount
                write_off_balance = write_off_amount
                counterpart_amount = write_off_amount = 0.0
                currency_id = False
            else:
                # Multi-currencies.
                balance = payment.currency_id._convert(counterpart_amount, company_currency, payment.company_id, payment.payment_date)
                write_off_balance = payment.currency_id._convert(write_off_amount, company_currency, payment.company_id, payment.payment_date)
                currency_id = payment.currency_id.id

            # Manage custom currency on journal for liquidity line.
            if payment.journal_id.currency_id and payment.currency_id != payment.journal_id.currency_id:
                # Custom currency on journal.
                if payment.journal_id.currency_id == company_currency:
                    # Single-currency
                    liquidity_line_currency_id = False
                else:
                    liquidity_line_currency_id = payment.journal_id.currency_id.id
                liquidity_amount = company_currency._convert(
                    balance, payment.journal_id.currency_id, payment.company_id, payment.payment_date)
            else:
                # Use the payment currency.
                liquidity_line_currency_id = currency_id
                liquidity_amount = counterpart_amount

            # Compute 'name' to be used in receivable/payable line.
            rec_pay_line_name = ''
            if payment.payment_type == 'transfer':
                rec_pay_line_name = payment.name
            else:
                if payment.partner_type == 'customer':
                    if payment.payment_type == 'inbound':
                        rec_pay_line_name += _("Customer Payment")
                    elif payment.payment_type == 'outbound':
                        rec_pay_line_name += _("Customer Credit Note")
                elif payment.partner_type == 'supplier':
                    if payment.payment_type == 'inbound':
                        rec_pay_line_name += _("Vendor Credit Note")
                    elif payment.payment_type == 'outbound':
                        rec_pay_line_name += _("Vendor Payment")
                if payment.invoice_ids:
                    rec_pay_line_name += ': %s' % ', '.join(payment.invoice_ids.mapped('name'))

            # Compute 'name' to be used in liquidity line.
            if payment.payment_type == 'transfer':
                liquidity_line_name = _('Transfer to %s') % payment.destination_journal_id.name
            else:
                liquidity_line_name = payment.name

            # ==== 'inbound' / 'outbound' ====

            move_vals = {
                'date': payment.payment_date,
                'ref': self.doc_no,
                # 'narration': payment.communication or False,
                'journal_id': payment.journal_id.id,
                'currency_id': payment.journal_id.currency_id.id or payment.company_id.currency_id.id,
                'partner_id': payment.partner_id.id,
                'line_ids': [
                    # Receivable / Payable / Transfer line.
                    (0, 0, {
                        'name': rec_pay_line_name,
                        'amount_currency': counterpart_amount + write_off_amount if currency_id else 0.0,
                        'currency_id': currency_id,
                        'debit': balance + write_off_balance > 0.0 and balance + write_off_balance or 0.0,
                        'credit': balance + write_off_balance < 0.0 and -balance - write_off_balance or 0.0,
                        'date_maturity': payment.payment_date,
                        'partner_id': payment.partner_id.commercial_partner_id.id,
                        'account_id': payment.destination_account_id.id,
                        'payment_id': payment.id,
                    }),
                    # Liquidity line.
                    (0, 0, {
                        'name': liquidity_line_name,
                        'amount_currency': -liquidity_amount if liquidity_line_currency_id else 0.0,
                        'currency_id': liquidity_line_currency_id,
                        'debit': balance < 0.0 and -balance or 0.0,
                        'credit': balance > 0.0 and balance or 0.0,
                        'date_maturity': payment.payment_date,
                        'partner_id': payment.partner_id.commercial_partner_id.id,
                        'account_id': liquidity_line_account.id,
                        'payment_id': payment.id,
                    }),
                ],
            }
            if write_off_balance:
                # Write-off line.
                move_vals['line_ids'].append((0, 0, {
                    'name': payment.writeoff_label,
                    'amount_currency': -write_off_amount,
                    'currency_id': currency_id,
                    'debit': write_off_balance < 0.0 and -write_off_balance or 0.0,
                    'credit': write_off_balance > 0.0 and write_off_balance or 0.0,
                    'date_maturity': payment.payment_date,
                    'partner_id': payment.partner_id.commercial_partner_id.id,
                    # commend for odoo15
                    # 'account_id': payment.writeoff_account_id.id,
                    'payment_id': payment.id,
                }))

            if move_names:
                move_vals['name'] = move_names[0]

            all_move_vals.append(move_vals)

            # ==== 'transfer' ====
            if payment.payment_type == 'transfer':
                journal = payment.destination_journal_id

                # Manage custom currency on journal for liquidity line.
                if journal.currency_id and payment.currency_id != journal.currency_id:
                    # Custom currency on journal.
                    liquidity_line_currency_id = journal.currency_id.id
                    transfer_amount = company_currency._convert(balance, journal.currency_id, payment.company_id, payment.payment_date)
                else:
                    # Use the payment currency.
                    liquidity_line_currency_id = currency_id
                    transfer_amount = counterpart_amount

                transfer_move_vals = {
                    'date': payment.payment_date,
                    'ref': self.doc_no,
                    # 'narration': payment.communication,
                    'partner_id': payment.partner_id.id,
                    'journal_id': payment.destination_journal_id.id,
                    'line_ids': [
                        # Transfer debit line.
                        (0, 0, {
                            'name': payment.name,
                            'amount_currency': -counterpart_amount if currency_id else 0.0,
                            'currency_id': currency_id,
                            'debit': balance < 0.0 and -balance or 0.0,
                            'credit': balance > 0.0 and balance or 0.0,
                            'date_maturity': payment.payment_date,
                            'partner_id': payment.partner_id.commercial_partner_id.id,
                            'account_id': payment.company_id.transfer_account_id.id,
                            'payment_id': payment.id,
                        }),
                        # Liquidity credit line.
                        (0, 0, {
                            'name': _('Transfer from %s') % payment.journal_id.name,
                            'amount_currency': transfer_amount if liquidity_line_currency_id else 0.0,
                            'currency_id': liquidity_line_currency_id,
                            'debit': balance > 0.0 and balance or 0.0,
                            'credit': balance < 0.0 and -balance or 0.0,
                            'date_maturity': payment.payment_date,
                            'partner_id': payment.partner_id.commercial_partner_id.id,
                            'account_id': payment.destination_journal_id.default_credit_account_id.id,
                            'payment_id': payment.id,
                        }),
                    ],
                }

                if move_names and len(move_names) == 2:
                    transfer_move_vals['name'] = move_names[1]

                all_move_vals.append(transfer_move_vals)
        return all_move_vals





    # เอามาจาก v15  v15 only
    # # # def _prepare_move_line_default_vals(self, write_off_line_vals=None):

    # # #     self.ensure_one()
    # # #     write_off_line_vals = write_off_line_vals or {}

    # # #     if not self.outstanding_account_id:
    # # #         raise UserError(_(
    # # #             "You can't create a new payment without an outstanding payments/receipts account set either on the company or the %s payment method in the %s journal.",
    # # #             self.payment_method_line_id.name, self.journal_id.display_name))

    # # #     # Compute amounts.
    # # #     write_off_amount_currency = write_off_line_vals.get('amount', 0.0)

    # # #     if self.payment_type == 'inbound':
    # # #         # Receive money.
    # # #         liquidity_amount_currency = self.amount
    # # #     elif self.payment_type == 'outbound':
    # # #         # Send money.
    # # #         liquidity_amount_currency = -self.amount
    # # #         write_off_amount_currency *= -1
    # # #     else:
    # # #         liquidity_amount_currency = write_off_amount_currency = 0.0

    # # #     write_off_balance = self.currency_id._convert(
    # # #         write_off_amount_currency,
    # # #         self.company_id.currency_id,
    # # #         self.company_id,
    # # #         self.date,
    # # #     )
    # # #     liquidity_balance = self.currency_id._convert(
    # # #         liquidity_amount_currency,
    # # #         self.company_id.currency_id,
    # # #         self.company_id,
    # # #         self.date,
    # # #     )
    # # #     counterpart_amount_currency = -liquidity_amount_currency - write_off_amount_currency
    # # #     counterpart_balance = -liquidity_balance - write_off_balance
    # # #     currency_id = self.currency_id.id

    # # #     if self.is_internal_transfer:
    # # #         if self.payment_type == 'inbound':
    # # #             liquidity_line_name = _('Transfer to %s', self.journal_id.name)
    # # #         else: # payment.payment_type == 'outbound':
    # # #             liquidity_line_name = _('Transfer from %s', self.journal_id.name)
    # # #     else:
    # # #         liquidity_line_name = self.payment_reference

    # # #     # Compute a default label to set on the journal items.

    # # #     payment_display_name = self._prepare_payment_display_name()

    # # #     default_line_name = self.env['account.move.line']._get_default_line_name(
    # # #         _("Internal Transfer") if self.is_internal_transfer else payment_display_name['%s-%s' % (self.payment_type, self.partner_type)],
    # # #         self.amount,
    # # #         self.currency_id,
    # # #         self.date,
    # # #         partner=self.partner_id,
    # # #     )

    # # #     line_vals_list = [
    # # #         # Liquidity line.
    # # #         {
    # # #             'name': liquidity_line_name or default_line_name,
    # # #             'date_maturity': self.date,
    # # #             'amount_currency': liquidity_amount_currency,
    # # #             'currency_id': currency_id,
    # # #             'debit': liquidity_balance if liquidity_balance > 0.0 else 0.0,
    # # #             'credit': -liquidity_balance if liquidity_balance < 0.0 else 0.0,
    # # #             'partner_id': self.partner_id.id,
    # # #             'account_id': self.outstanding_account_id.id,
    # # #         },
    # # #         # Receivable / Payable.
    # # #         {
    # # #             'name': self.payment_reference or default_line_name,
    # # #             'date_maturity': self.date,
    # # #             'amount_currency': counterpart_amount_currency,
    # # #             'currency_id': currency_id,
    # # #             'debit': counterpart_balance if counterpart_balance > 0.0 else 0.0,
    # # #             'credit': -counterpart_balance if counterpart_balance < 0.0 else 0.0,
    # # #             'partner_id': self.partner_id.id,
    # # #             'account_id': self.destination_account_id.id,
    # # #         },
    # # #     ]
    # # #     if not self.currency_id.is_zero(write_off_amount_currency):
    # # #         # Write-off line.
    # # #         line_vals_list.append({
    # # #             'name': write_off_line_vals.get('name') or default_line_name,
    # # #             'amount_currency': write_off_amount_currency,
    # # #             'currency_id': currency_id,
    # # #             'debit': write_off_balance if write_off_balance > 0.0 else 0.0,
    # # #             'credit': -write_off_balance if write_off_balance < 0.0 else 0.0,
    # # #             'partner_id': self.partner_id.id,
    # # #             'account_id': write_off_line_vals.get('account_id'),
    # # #         })
    # # #     # kitcle 2567
    # # #     line_vals_list = []
    # # #     return line_vals_list


    # # kitcle v15
    def post(self):
        

        for rec in self:
            rec._check_invoice_balance()

            if rec.state != 'draft':
                raise UserError(_("Only a draft payment can be posted. Trying to post a payment in state %s.") % rec.state)
            for line in rec.lines:
                if line.invoice_id and line.invoice_id.state != 'posted':
                    raise ValidationError(_("The payment cannot be processed because the invoice is not open!"))
                
                if self.partner_type == 'customer':
                    sale_type = line.invoice_id.sale_type_id
                    if sale_type and sale_type.tax_type == 'undue':
                        rec.write({'reciept_tax':'reciept/tax'})

            rec.btn_compute_taxes()

            # check vat balance first
            rec._check_vat_balance()

            # Create the journal entry
            amount = rec.amount * (rec.payment_type in ('outbound', 'transfer') and 1 or -1)
            journal = rec.journal_id
            company_currency = rec.company_id.currency_id

            move = rec.with_context(check_move_validity=False , check_payment_validity=True, payment_doc=rec.doc_no,payment_type = rec.payment_type)._create_payment_entry(rec.move_id,amount)
            # # move = rec.move_id

            
            rec._update_payment_to_move(move)
            # commend for odoo15
            # move.filtered(lambda m: m.journal_id.post_at != 'bank_rec').post()
            move.post()
            invoice_ids = rec.mapped('lines.invoice_id')
            # commend for odoo15
            # rec.update({'state': 'posted', 'move_id': move.id, 'move_name': move.name ,'invoice_ids': [(6, 0, invoice_ids.ids)]})
            rec.update({'state': 'posted', 'move_id': move.id })

            if rec.payment_type in ('inbound', 'outbound'):

                # 2023 20231110  update kitcle
                # payment_amount = 0
                if rec.amount == 0:
                    for line in rec.move_line_ids:
                        line.write({'reconciled' : False})


                
                rec_lines = rec.lines.filtered(lambda x: x.invoice_id and  x.amount != 0)
                move_lines = self.env['account.move.line']
                if rec_lines:
                    for line in rec_lines:
                        
                        invoice_move = line.invoice_id.mapped('line_ids').filtered(lambda r: not r.reconciled and r.account_id.reconcile == True)
                        # commend for odoo15
                        # payment_move = line.payment_id.move_line_ids.filtered(lambda r: not r.reconciled and r.account_id.reconcile == True and r.payment_line_id.id == line.id)
                        


                        ################## 2566 ทำให้รองรับสกุลต่างประเทศ #############################


                        amount_to_pay = line.amount
                        foreign = False
                        if line.invoice_id and line.invoice_id.currency_id != rec.company_id.currency_id:
                            if line.invoice_id.currency_rate_invert not in [0,1]: 
                                amount_to_pay = line.invoice_id.currency_id._convert(line.amount, rec.company_id.currency_id, rec.company_id, rec.payment_date,line.invoice_id.currency_rate_invert, round=True)
                                foreign = True

                        ###########################################################################



                        # commend for odoo15
                        # if len(payment_move) > 1:
                            # codes = payment_move.mapped('account_id.name')
                            # origin = ','.join(list(codes))
                            # raise ValidationError(_('Invoice %s ตรวจพบมีรายการ Reconciled  payment_move มากกว่า 1 \n โปรดตรวจสอบผังบัญชี %s ') % (line.invoice_id.name ,payment_move))
                        # move_lines |= (invoice_move + payment_move) 
                        # if invoice_move and payment_move and len(rec_lines) > 0:
                            # if self.payment_type == 'inbound':
                                # res = self.env['account.partial.reconcile'].create({
                                    # 'amount': abs(amount_to_pay),
                                    # 'amount_currency': abs(line.amount) if foreign else 0.0,
                                    # 'currency_id': line.invoice_id.currency_id.id,
                                    # 'debit_move_id': invoice_move[0].id,
                                    # 'credit_move_id': payment_move.id,
                                # })
                            # else:
                                # res = self.env['account.partial.reconcile'].create({
                                    # 'amount': abs(amount_to_pay),
                                    # 'amount_currency': abs(line.amount) if foreign else 0.0,
                                    # 'currency_id': line.invoice_id.currency_id.id,
                                    # 'debit_move_id': payment_move.id,
                                    # 'credit_move_id': invoice_move[0].id,
                                # })

                        # raise ValidationError(_('reconcile %s xxxxxxxxxinv %s  pmv %s ') % (move_lines,invoice_move,payment_move))
                    # move_lines.filtered(lambda x: not x.reconciled).reconcile()




            elif rec.payment_type == 'transfer':
                # ==== 'transfer' ====
                move.mapped('line_ids')\
                    .filtered(lambda line: line.account_id == rec.company_id.transfer_account_id)\
                    .reconcile()

        return True


    def button_reconcile(self):
        for rec in self:
            move = rec.move_id
            if rec.payment_type in ('inbound', 'outbound'):

                # # (move[0] + rec.invoice_ids).line_ids.filtered(lambda line: not line.reconciled and line.account_id.reconcile == True and not (line.account_id == line.payment_id.writeoff_account_id and line.name == line.payment_id.writeoff_label))\
                # #     .reconcile()

                # # # if rec.payment_type in ('inbound', 'outbound'):
                # # #     # ==== 'inbound' / 'outbound' ====
                # # #     # if rec.invoice_ids:
                # # #     invoice_ids = rec.lines.mapped('invoice_id')

                # # #     for l in rec.lines:
                # # #         invoices = l.invoice_id
                # # #         (move[0] + l.invoice_id).line_ids.filtered(lambda line: not line.reconciled and line.account_id.reconcile == True and not (line.account_id == line.payment_id.writeoff_account_id and line.name == line.payment_id.writeoff_label))\
                # # #             .reconcile()
                # # #         # # # (move[0] + rec.invoice_ids).line_ids.filtered(lambda line: not line.reconciled and line.account_id.reconcile == True and not (line.account_id == line.payment_id.writeoff_account_id and line.name == line.payment_id.writeoff_label))\
                # # #         # # #     .reconcile()
                # # #         # # # # (move[0]).line_ids.filtered(lambda line: not line.reconciled and line.account_id == rec.destination_account_id and not (line.account_id == line.payment_id.writeoff_account_id and line.name == line.payment_id.writeoff_label))\
                # # #         # # # #     .reconcile()
                
                
                # 2023 update
                # payment_amount = 0
                if rec.amount == 0:
                    for line in rec.move_line_ids:
                        line.write({'reconciled' : False})


                
                rec_lines = rec.lines.filtered(lambda x: x.invoice_id and  x.amount != 0)
                move_lines = self.env['account.move.line']
                if rec_lines:
                    for line in rec_lines:
                        
                        invoice_move = line.invoice_id.mapped('line_ids').filtered(lambda r: not r.reconciled and r.account_id.reconcile == True)
                        payment_move = line.payment_id.move_line_ids.filtered(lambda r: not r.reconciled and r.account_id.reconcile == True and r.payment_line_id.id == line.id)


                        ################## 2566 ทำให้รองรับสกุลต่างประเทศ #############################


                        amount_to_pay = line.amount
                        foreign = False
                        if line.invoice_id and line.invoice_id.currency_id != rec.company_id.currency_id:
                            if line.invoice_id.currency_rate_invert not in [0,1]: 
                                amount_to_pay = line.invoice_id.currency_id._convert(line.amount, rec.company_id.currency_id, rec.company_id, rec.payment_date,line.invoice_id.currency_rate_invert, round=True)
                                foreign = True

                        ###########################################################################




                        if len(payment_move) > 1:
                            codes = payment_move.mapped('account_id.name')
                            origin = ','.join(list(codes))
                            raise ValidationError(_('Invoice %s ตรวจพบมีรายการ Reconciled  payment_move มากกว่า 1 \n โปรดตรวจสอบผังบัญชี %s ') % (line.invoice_id.name ,origin))
                        move_lines |= (invoice_move + payment_move) 
                        if invoice_move and payment_move and len(rec_lines) > 0:
                            if self.payment_type == 'inbound':
                                res = self.env['account.partial.reconcile'].create({
                                    'amount': abs(amount_to_pay),
                                    'amount_currency': abs(line.amount) if foreign else 0.0,
                                    'currency_id': line.invoice_id.currency_id.id,
                                    'debit_move_id': invoice_move[0].id,
                                    'credit_move_id': payment_move.id,
                                })
                            else:
                                res = self.env['account.partial.reconcile'].create({
                                    'amount': abs(amount_to_pay),
                                    'amount_currency': abs(line.amount) if foreign else 0.0,
                                    'currency_id': line.invoice_id.currency_id.id,
                                    'debit_move_id': payment_move.id,
                                    'credit_move_id': invoice_move[0].id,
                                })

                        # raise ValidationError(_('reconcile %s xxxxxxxxxinv %s  pmv %s ') % (move_lines,invoice_move,payment_move))
                    # move_lines.filtered(lambda x: not x.reconciled).reconcile()




            elif rec.payment_type == 'transfer':
                # ==== 'transfer' ====
                move.mapped('line_ids')\
                    .filtered(lambda line: line.account_id == rec.company_id.transfer_account_id)\
                    .reconcile()

            return True    



    # 
    # def button_details(self):
    #     context = self.env.context.copy()
    #     view_id = self.env.ref('ac_account_thai.account_payment_msg_form').id
    #     context['view_buttons'] = True
    #     # context['parent'] = self.bill_quantity_id.id
    #     view = {
    #         'name': _('Details'),
    #         'view_type': 'form',
    #         'view_mode': 'form',
    #         'res_model': 'account.payment',
    #         'view_id': view_id,
    #         'type': 'ir.actions.act_window',
    #         'target': 'new',
    #         'readonly': True,
    #         'res_id': self.id,
    #         'context': context
    #     }
    #     return view

    # @api.onchange('lines')
    # def lines_change(self):

    #     for rec in self:
    #         for line in rec.lines:
    #             if self.partner_type == 'customer':
    #                 sale_type = line.invoice_id.sale_type_id
    #                 if sale_type and sale_type.tax_type == 'undue':
    #                     # rec.write({'reciept_tax':'reciept/tax'})

    #                     warning = {
    #                             'title': _('Warning!'),
    #                             'message': _('You must change Receipt type To Tax Receipt !'),
    #                         }
    #                     return {'warning': warning} 





    
    def create_payment(self):
        for rec in self:
            for index,line in enumerate(rec.lines):
                if not line.invoice_id:
                    line.write({'invoice_id':rec.invoice_ids[index].id})
                if not line.account_id:
                    line.write({'account_id':rec.invoice_ids[index].account_id.id})
            rec.btn_compute_taxes()
            rec.post() # auto post
        if len(self)==1:
            return {
                'name': _('Payments'),
                'view_type': 'form',
                'view_mode': 'form',
                'res_model': 'account.payment',
                'res_id': rec.id,
                'view_id': False,
                'type': 'ir.actions.act_window',
            }

    def _check_invoice_balance(self):
        for rec in self:
            currencies = set()
            if rec.lines:
                for line in rec.lines.filtered(lambda l: l.invoice_id):
                    invoice = line.invoice_id
                    # amount_residual = invoice.amount_residual
                
                    # for line in invoice.line_ids:
                    #     if line.currency_id:
                    #         currencies.add(line.currency_id)

                    # currency = len(currencies) == 1 and currencies.pop() or invoice.company_id.currency_id
                    # is_paid = currency and currency.is_zero(amount_residual) or not amount_residual

                    # Compute 'invoice_payment_state'.
                    # if invoice.invoice_payment_state == 'paid':
                        # raise ValidationError(_('Invoice %s  was already paid ') % (invoice.invoice_name ,))
                    
                    # elif invoice.invoice_payment_state == 'in_payment':
                    # ยอดจ่ายมากกว่ายอดตั้งหนี้คงเหลือ
                        # if invoice.amount_residual < line.amount:
                             # raise ValidationError(_('Invoice %s  was already paid ') % (invoice.invoice_name ,))
                             
                    # Odoo 15  -------------------------------
                    if invoice.payment_state == 'paid':
                        raise ValidationError(_('Invoice %s  was already paid ') % (invoice.invoice_name ,))

                    elif invoice.payment_state == 'in_payment':
                        # ยอดจ่ายมากกว่ายอดตั้งหนี้คงเหลือ
                        if invoice.amount_residual < line.amount:
                            raise ValidationError(_('Invoice %s  was already paid ') % (invoice.invoice_name ,))
                            
                    # Odoo 15 --------------------------------------

        return True

    def _check_vat_balance(self):
        for rec in self:
            if rec.manual_vat:
                return True

            diff = round(sum(rec.mapped('vat_lines.amount')),2)
            if diff != 0.0 :
                raise ValidationError(_('Amount of VAT is not balance %s , %s  diff %s') % (rec.amount_vatsus ,rec.amount_vat,diff))
            # if rec.amount_vatsus and rec.amount_vat:
            #     diff = rec.amount_vatsus + rec.amount_vat
            #     if diff != 0.0:
            #         raise ValidationError(_('Amount of VAT is not balance %s , %s') % (rec.amount_vatsus ,rec.amount_vat))
        return True



    def _set_sequence_wht(self):
        if not self:
           return
        seq = 'wht.purchase'
        
        sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
        sequence_id = sequence_id and sequence_id[0] or False
        if sequence_id:
            res = sequence_id.with_context(ir_sequence_date=self.payment_date).next_by_id()
        else:
            raise UserError(_('Plase set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
        return res

    
    def _check_func(self, fund_id,amount,_type):
        amt=0.0
        fund_move = self.env["account.cash.move"].search([('fund_id','=',fund_id.id)])
        if fund_id.initial > 0:
            amt += fund_id.initial
        for move in fund_move:
            if move.state!="posted":
                continue
            if move.type=='in':
                amt += move.amount
            elif move.type=='out':
                amt -= move.amount
        if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
            currency_rate = self.currency_rate
            if _type == 'in':
                amt += amount * currency_rate
            elif _type=='out':
                amt -= amount
        else:
            if _type == 'in':
                amt += amount
            elif _type=='out':
                amt -= amount

        return fund_id.balance


    #kitcle
    
    def _create_payment_entry(self,move, amount):
        # move_obj=self.env['account.move']
        
        move_obj = self.env['account.move'].with_context(default_type='entry')
        aml_obj = self.env['account.move.line'].with_context(check_move_validity=False)

        if not len(self.lines):
            raise UserError(_("Missing invoice to make payment"))

        if self.amount_inv and not self.paid_total:
            if self.amount_to_pay:
                raise UserError(_("Missing Payment Method"))

        name='/'
        # payment_date = self.payment_date  ---obsolete
        payment_date = self.accounting_date
        company_id = self.company_id.id
        self.with_context(company_id = company_id)
        aref = 'account.payment,%s'%(self.id)
        partner_name = self.partner_id.name
        # lname = self.communication or (self.payment_type=="inbound" and _("Received from %s ") % partner_name or _("Paid to %s ") % partner_name)
        # odoo 15
        lname = ""

        ##########ยกมาจาก Core13 #######################
        payment = self
        rec_pay_line_name = ''
        currency_id = payment.currency_id


        company_currency = payment.company_id.currency_id
        # move_names = payment.move_name.split(payment._get_move_name_transfer_separator()) if payment.move_name else None
        # odoo 15

        # Compute amounts.
        write_off_amount = payment.payment_difference_handling == 'reconcile' and -payment.payment_difference or 0.0
        if payment.payment_type in ('outbound', 'transfer'):
            counterpart_amount = payment.amount
            # commend for odoo15
            # liquidity_line_account = payment.journal_id.default_debit_account_id
        else:
            counterpart_amount = -payment.amount
            # commend for odoo15
            # liquidity_line_account = payment.journal_id.default_credit_account_id

        # Manage currency.
        if payment.currency_id == company_currency:
            # Single-currency.
            balance = counterpart_amount
            write_off_balance = write_off_amount
            counterpart_amount = write_off_amount = 0.0
            currency_id = company_currency
        else:
            # Multi-currencies.
            balance = payment.currency_id._convert(counterpart_amount, company_currency, payment.company_id, payment.payment_date)
            write_off_balance = payment.currency_id._convert(write_off_amount, company_currency, payment.company_id, payment.payment_date)
            currency_id = payment.currency_id.id





        if payment.payment_type == 'transfer':
            rec_pay_line_name = payment.name
        else:
            if payment.partner_type == 'customer':
                if payment.payment_type == 'inbound':
                    rec_pay_line_name += _("Customer Payment")
                elif payment.payment_type == 'outbound':
                    rec_pay_line_name += _("Customer Credit Note")
            elif payment.partner_type == 'supplier':
                if payment.payment_type == 'inbound':
                    rec_pay_line_name += _("Vendor Credit Note")
                elif payment.payment_type == 'outbound':
                    rec_pay_line_name += _("Vendor Payment")
            if payment.lines:
                rec_pay_line_name += ': %s' % ', '.join(payment.lines.mapped('invoice_id.name'))
        #################################################

        lref = self.name
        vals={
                "name": name or '/',
                "ref": self.doc_no,
                # commend for odoo15
                # "narration": self.communication or False,
                "origin": self.name,
                "aref":aref,
                "journal_id": self.journal_id.id,
                "date": payment_date,
                "company_id": self.company_id.id,
                "branch_id": self.branch_id and self.branch_id.id or False,
                "department_id": self.department_id and self.department_id.id or False,
                "project_id": self.project_id and self.project_id.id or False,
                
                
            }

        # # # # # # # # # # # # # # move=move_obj.create(vals)
        
        

        lines = []
        # cash payments
        for cash in self.cash_moves:
            if cash.fund_id:
                max_amount = self.env['account.petty.fund'].search([('id','=',cash.fund_id.id)])
                amt= self._check_func(cash.fund_id,cash.amount,cash.type)
                # raise UserError(_('Petty cash fund exceeding the maximum rate defined.1 %s') % (amt))
                if amt < 0:
                    raise UserError(_('Petty cash fund exceeding the maximum rate defined.1 %s') % (amt))
                if max_amount.max_amount < amt:
                    raise UserError(_('Petty cash fund exceeding the maximum rate defined.2'))

            if cash.type=="in":
                debit = abs(cash.amount) if cash.amount > 0 else 0.0
                credit = abs(cash.amount) if cash.amount < 0 else 0.0
            elif cash.type=="out":
                debit = abs(cash.amount) if cash.amount < 0 else 0.0
                credit = abs(cash.amount) if cash.amount > 0 else 0.0
            currency_id = self.currency_id.with_context(date=self.payment_date,type =self.payment_type,rate = self.currency_rate)
            amount_currency = 0
            if currency_id != self.company_id.currency_id:
                amount_currency = cash.amount
                currency_rate_invert = self.currency_rate_invert or 1.0
                
                if currency_rate_invert not in [0,1]:
                    debit = currency_id._convert(debit, self.company_id.currency_id, self.company_id, self.payment_date,currency_rate_invert, round=True)
                    credit = currency_id._convert(credit, self.company_id.currency_id, self.company_id, self.payment_date,currency_rate_invert, round=True)
            vals={
                "amount_currency": credit > 0 and - amount_currency or amount_currency,
                "account_id": cash.account_id.id,
                "debit": debit,
                "credit": credit,
                "name": lname,
                "ref": lref,
                "payment_id": self.id,
                "partner_id": self.partner_id.id,
                "date": payment_date,
                'currency_id': currency_id.id or False,

                'department_id':self.department_id.id or False,            
                'project_id':self.project_id.id or False,    
                'branch_id':self.branch_id.id or False,  


            }
            lines.append(vals)
            cash.update({"state":"posted"})

        # cheque payments
        for cq in self.cheques:
            if cq.type=="in":
                debit = abs(cq.amount) if cq.amount > 0 else 0.0
                credit = abs(cq.amount) if cq.amount < 0 else 0.0
            else:
                debit = abs(cq.amount) if cq.amount < 0 else 0.0
                credit = abs(cq.amount) if cq.amount > 0 else 0.0
            currency_id = self.currency_id.with_context(date=self.payment_date,type =self.payment_type,rate = self.currency_rate)
            amount_currency = 0
            if currency_id != self.company_id.currency_id:
                amount_currency = cq.amount
                currency_rate_invert = self.currency_rate_invert or 1.0
                
                if currency_rate_invert not in [0,1]:
                    debit = currency_id._convert(debit, self.company_id.currency_id, self.company_id, self.payment_date,currency_rate_invert, round=True)
                    credit = currency_id._convert(credit, self.company_id.currency_id, self.company_id, self.payment_date,currency_rate_invert, round=True)

            vals={
                "amount_currency": credit > 0 and - amount_currency or amount_currency,
                "account_id": cq.account_id.id,
                "debit": debit,
                "credit": credit,
                "name": lname,
                "ref": lref,
                "payment_id": self.id,
                "partner_id": self.partner_id.id,
                "date": payment_date,
                'currency_id': currency_id.id or False,


                'department_id':self.department_id.id or False,            
                'project_id':self.project_id.id or False,    
                'branch_id':self.branch_id.id or False,  
            }  
            lines.append(vals)
            # cq.write({'name':self.name})

            if cq.type=="out" and cq.cheque_number_id:
                cq.cheque_number_id.write({'state':'P'})


        # credit_card payments
        for cc in self.credit_cards:
            if cc.type=="in":
                debit = abs(cc.amount) if cc.amount > 0 else 0.0
                credit = abs(cc.amount) if cc.amount < 0 else 0.0
            else:
                debit = abs(cc.amount) if cc.amount < 0 else 0.0
                credit = abs(cc.amount) if cc.amount > 0 else 0.0
            currency_id = self.currency_id.with_context(date=self.payment_date,type =self.payment_type,rate = self.currency_rate)
            amount_currency = 0
            if currency_id != self.company_id.currency_id:
                amount_currency =cc.amount
                debit = currency_id.compute(debit,self.company_id.currency_id)
                credit = currency_id.compute(credit,self.company_id.currency_id)
            vals={
                "amount_currency": credit > 0 and - amount_currency or amount_currency,
                "account_id": cc.account_id.id,
                "debit": debit,
                "credit": credit,
                "name": lname,
                "ref": lref,
                "payment_id": self.id,
                "partner_id": self.partner_id.id,
                "date": payment_date,

                'department_id':self.department_id.id or False,            
                'project_id':self.project_id.id or False,    
                'branch_id':self.branch_id.id or False,  
            }  
            lines.append(vals)
            cc.write({'name':self.name})

        # for trans in pmt.bank_moves:
        for trans in self.bank_moves:
            fee_amount = (trans.fee_amount or 0.0)
            amount = trans.amount
            # # # if trans.type=="in":
            # # #     debit = abs(amount-fee_amount) if amount > 0 else 0.0
            # # #     credit = abs(amount-fee_amount) if amount < 0 else 0.0
            # # # else:
            # # #     debit = abs(amount+fee_amount) if amount < 0 else 0.0
            # # #     credit = abs(amount+fee_amount) if amount > 0 else 0.0
            if trans.type=="in":
                debit = abs(amount) if amount > 0 else 0.0
                credit = abs(amount) if amount < 0 else 0.0
            else:
                debit = abs(amount) if amount < 0 else 0.0
                credit = abs(amount) if amount > 0 else 0.0


            currency_id = self.currency_id.with_context(date=self.payment_date,type =self.payment_type,rate = self.currency_rate)
            fee_amount_cr = fee_amount_dr = fee_amount
            amount_currency = 0.0 
            
     
            if currency_id != self.company_id.currency_id:
                
                bank_currency_id = trans.bank_account_id.currency_id or self.company_id.currency_id
                if currency_id != bank_currency_id:
                    currency_rate_invert = self.currency_rate_invert or 1.0
                 
                    if currency_rate_invert not in [0,1]:
                        fee_amount = bank_currency_id._convert(trans.fee_amount, bank_currency_id, self.company_id, self.payment_date,self.currency_rate_invert, round=True)
                        if trans.type=="in":#ฝั่งขาย
                            amount = currency_id._convert(abs(amount), bank_currency_id, self.company_id, self.payment_date,currency_rate_invert, round=True) - fee_amount
                        else:
                            amount = currency_id._convert(abs(amount), bank_currency_id, self.company_id, self.payment_date,currency_rate_invert, round=True) + fee_amount
                        amount_currency = bank_currency_id._convert(amount, currency_id, self.company_id, self.payment_date,currency_rate_invert, round=True)

            else:
                # amount -= fee_amount  #หักค่าธรรมเนียมก่อน   ได้สุทธิ
                if trans.type=="in": #ฝั่งขาย
                    amount -= fee_amount
                else:
                    amount += fee_amount
                amount_currency = amount 

            amount= trans.type=="in" and amount or -amount
            # fee_amount= trans.type=="in" and fee_amount or -fee_amount
            fee_amount= trans.type=="in" and fee_amount or fee_amount

            vals={
                "amount_currency": trans.type=="in" and amount > 0 and - amount_currency or amount_currency,
                "account_id": trans.account_id.id,

                'debit': amount > 0.0 and amount or 0.0,
                'credit': amount < 0.0 and -amount or 0.0,

                "name": lname,
                "ref": lref,
                "payment_id": self.id,
                "partner_id": self.partner_id.id,
                "date": payment_date,
                'currency_id': currency_id.id or False,

                'department_id':self.department_id.id or False,            
                'project_id':self.project_id.id or False,    
                'branch_id':self.branch_id.id or False,  
            }
            lines.append(vals)
            if trans.fee_amount:
                #if not trans.fee_account_id:
                bank_charge_acc = trans.charge_account_id or False
                if not bank_charge_acc:
                    raise UserError(_("Missing bank charge Account \n กรุณาใส่ผังบัญชี Bank Charge"))
                analytic_id = False
                currency_id = self.currency_id.with_context(date=self.payment_date,type =self.payment_type,rate = self.currency_rate)
                amount_currency = trans.fee_amount
                bank_currency_id = trans.bank_account_id.currency_id

                # analytic_id = trans.analytic_account_id and trans.analytic_account_id.id or False
                vals={
                    "amount_currency": credit > 0 and - amount_currency or amount_currency,
                    "account_id": bank_charge_acc.id,
                    # "debit": fee_amount , #always debit
                    # "credit": 0.0,
                    'debit': fee_amount > 0.0 and fee_amount or 0.0,
                    'credit': fee_amount < 0.0 and -fee_amount or 0.0,

                    "name": lname,
                    "ref": lref,
                    "payment_id": self.id,
                    "date": payment_date,
                    'analytic_account_id': analytic_id,
                    'currency_id': bank_currency_id.id or self.company_id.currency_id.id or False ,

                    'department_id':self.department_id.id or False,            
                    'project_id':self.project_id.id or False,    
                    'branch_id':self.branch_id.id or False,  
                     
                }
                lines.append(vals)
        # WHT entires
        wht_ref = ''
        for wht in self.wht_lines:
            if wht.type_tax_use == 'purchase' :

                if wht_ref == '':
                    wht_ref = self._set_sequence_wht()
                    # # # # wht_ref = wht._set_sequence()   #แยกเอกสารตาม Tax Type
                wht.ref = wht_ref

            if not wht.amount:
                continue

            credit = 0.0
            debit  = 0.0

            #payment
            # # # if self.payment_type=="outbound":
            # # #     if wht.type_tax_use =="sale":
            # # #         debit = wht.amount
            # # #     else:
            # # #         credit = wht.amount
            # # # #receive
            # # # else:
            # # #     if wht.type_tax_use =="sale":
            # # #         debit = wht.amount
            # # #     else:
            # # #         credit = wht.amount


            #2567 THS  team
            # ===============================================================

            if self.payment_type=="outbound":
                debit = wht.amount > 0.0 and wht.amount or 0.0
                credit = wht.amount < 0.0 and -wht.amount or 0.0
            #receive
            else:
                credit = wht.amount > 0.0 and wht.amount or 0.0
                debit = wht.amount < 0.0 and -wht.amount or 0.0

            # ===============================================================


            vals={
                "account_id": wht.account_id.id,
                "debit": debit,
                "credit": credit,
                "name": lname,
                "ref": lref,
                "payment_id": self.id,
                "partner_id": self.partner_id.id, #FIXME : should leave black
                "date": payment_date,
                'currency_id': company_currency.id or False,


                'department_id':wht.department_id.id or self.department_id.id or False,            
                'project_id':wht.project_id.id or self.project_id.id or False,    
                'branch_id':wht.branch_id.id or self.branch_id.id or False,  
            }
            lines.append(vals)

        # VAT and unamortized vat entries
        vat_total=0.0
        rate_diff=0.0
        if  any(self.vat_lines.mapped('tax_id.amortized_tax_id')) : 
            for vat in self.vat_lines:
                amt=self.payment_type == "outbound" and vat.amount or -vat.amount
                vat_total+=amt
                vals={
                    "account_id": vat.account_id.id,
                    "debit": amt>0.0 and abs(amt) or 0.0,
                    "credit": amt<0.0 and abs(amt) or 0.0,
                    "name": lname,
                    "ref": lref,
                    "payment_id": self.id,
                    "partner_id": self.partner_id.id,
                    "date": payment_date,
                    'currency_id': company_currency.id or False,

                    'department_id':vat.department_id.id or self.department_id.id or False,            
                    'project_id':vat.project_id.id or self.project_id.id or False,    
                    'branch_id':vat.branch_id.id or self.branch_id.id or False,  
                }
                lines.append(vals)
     

            #ปรับปรุงระบบ v13 #คอมเมนตๅไว้   ระบบใหม่จะไม่ดึงมาจาก ฝาแฝด  จะ loop  เอาที่ vat_lines
            # # # if vat.tax_id.amortized_tax_id and vat.amount:
            # # #     amortized_tax_id = vat.tax_id.amortized_tax_id 
            # # #     amortized_account_id  = amortized_tax_id.mapped('invoice_repartition_line_ids.account_id') 
            # # #     amortized_account_id = amortized_account_id or amortized_tax_id.account_id 
            # # #     amt=self.payment_type == "outbound" and -vat.amount or vat.amount
            # # #     vals={
            # # #         "account_id": amortized_account_id and amortized_account_id.id,
            # # #         # "debit": amt<0.0 and abs(amt) or 0.0,
            # # #         # "credit": amt>0.0 and abs(amt) or 0.0,
            # # #         "debit": amt>0.0 and abs(amt) or 0.0,
            # # #         "credit": amt<0.0 and abs(amt) or 0.0,
            # # #         "name": lname,
            # # #         "ref": lref,
            # # #         "payment_id": self.id,
            # # #         "partner_id": self.partner_id.id,
            # # #         "date": payment_date,
            # # #         'department_id':vat.department_id.id or self.department_id.id or False,            
            # # #         'project_id':vat.project_id.id or self.project_id.id or False,    
            # # #         'branch_id':vat.branch_id.id or self.branch_id.id or False,  
            # # #     }
            # # #     lines.append(vals)


            # if vat.tax_total and vat.tax_total != 0.0:
            #     vals= self.get_payment_move_lines_vat(self.id)
            #     lines.append(vals)
        rate_diff-=vat_total
        amount_total = amount_currency = amt_currency = 0.0
        # Make entries in payable/receivable account 1 payment : 1 invoice
        department_id = project_id = branch_id = partner_id = False
        inv = False
        payment_lines = self.lines.filtered( lambda l: l.invoice_id)
        for line in payment_lines:
            inv = line.invoice_id
            if not department_id and line.department_id:
                department_id = line.department_id.id or False
            if not project_id and line.project_id:
                project_id = line.project_id.id or False
            if not branch_id and line.branch_id:
                branch_id = line.branch_id.id or False
            

            if inv:
                amt_inv = self.payment_type == 'outbound' and line.amount or -line.amount
                amount_currency +=  self.payment_type == 'outbound' and line.amount or -line.amount
                currency_id = self.currency_id.with_context(date=self.payment_date,type =self.payment_type,rate = self.currency_rate)



                if inv and currency_id != self.company_id.currency_id:
                    if inv.currency_rate_invert not in [0,1]:
                        amt_inv = inv.currency_id._convert(amt_inv, self.company_id.currency_id, inv.company_id, self.payment_date,inv.currency_rate_invert, round=True)
                elif not inv and currency_id != self.company_id.currency_id:
                    if self.currency_rate_invert not in [0,1]:
                        amt_inv = self.currency_id._convert(amt_inv, self.company_id.currency_id, self.company_id, self.payment_date,self.currency_rate_invert, round=True) 
                # amount_total += amt_inv
                amount_total = amt_inv
            # amount_currency = amount_total #2565
            # account_id = self.mapped('lines.account_id').filtered( lambda account: account.user_type_id.type in ('receivable', 'payable'))[0]
            # account_id = self.mapped('lines.account_id').filtered( lambda account: account.user_type_id.type in ('receivable', 'payable', 'expense'))[0]
            # account_id = self.mapped('lines.account_id').filtered( lambda account: account.user_type_id.internal_group in ('receivable', 'payable', 'expense'))[0]
            account_id = line.account_id
            payment_line = payment_lines and payment_lines[0] or False
            vals={
                "account_id": account_id.id or self.destination_account_id.id ,
                "amount_currency": self.payment_type == 'outbound' and amount_currency or -amount_currency ,
                # "debit": amt_inv>0 and abs(amt_inv) or 0.0,
                # "credit": amt_inv<0 and abs(amt_inv) or 0.0,
                "debit": amount_total>0 and abs(amount_total) or 0.0,
                "credit": amount_total<0 and abs(amount_total) or 0.0,
                "name": rec_pay_line_name,
                "ref": lref,
                "partner_id": self.partner_id.id,
                "payment_id": self.id,
                "payment_line_id": line.id or False,
                # "invoice_id": inv and inv.id or False,
                "date": payment_date,
                'move_id':move.id,

                'department_id':department_id ,            
                'project_id':project_id ,    
                'branch_id':branch_id ,    
            }

            vals["currency_id"] =  currency_id.id or False
            if inv:
                lines.append(vals)

        for line in self.lines.filtered( lambda l: not l.invoice_id):
            amt_inv = self.payment_type == 'outbound' and line.amount or -line.amount
            amount_currency =  self.payment_type == 'outbound' and line.amount or -line.amount
            currency_id = self.currency_id.with_context(date=self.payment_date,type =self.payment_type,rate = self.currency_rate)

            if currency_id != self.company_id.currency_id:
                if self.currency_rate_invert not in [0,1]:
                    amt_inv = self.currency_id._convert(amt_inv, self.company_id.currency_id, self.company_id, self.payment_date,self.currency_rate_invert, round=True) 
            amount_total = amt_inv


            vals={
                "account_id": line.account_id.id or False,
                "amount_currency": amount_currency,
                "debit": amount_total>0 and abs(amount_total) or 0.0,
                "credit": amount_total<0 and abs(amount_total) or 0.0,
                "name": lname,
                "ref": lref,
                "partner_id": self.partner_id.id,
                "payment_id": self.id,
                # "invoice_id": line.invoice_id.id,
                "date": payment_date,
                'currency_id': currency_id.id or False,
                'move_id':move.id,

                'department_id':line.department_id.id or self.department_id.id or False,            
                'project_id':line.project_id.id or self.project_id.id or False,    
                'branch_id':line.branch_id.id or self.branch_id.id or False,    
            }

            vals["currency_id"] = currency_id.id or False
            lines.append(vals)

        # Make write-off entry
        if self.payment_difference and self.payment_difference_handling=='reconcile':

            vals={
                "account_id": self.writeoff_account_id.id,
                "name": lname,
                "ref": lref,
                "partner_id": self.partner_id.id,
                "date": payment_date,
                "payment_id":self.id,

                'department_id':self.department_id.id or False,            
                'project_id':self.project_id.id or False,    
                'branch_id':self.branch_id.id or False,  
                "amount_currency": 0.0,
            }
            wo_amt = round(self.payment_difference,2)
            currency_id = self.currency_id.with_context(date=self.payment_date,type =self.payment_type,rate = self.currency_rate)
            if currency_id != self.company_id.currency_id:
                vals["amount_currency"] = wo_amt
                currency_rate_invert = self.currency_rate_invert or 1.0
                
                if currency_rate_invert not in [0,1]:
                    wo_amt = currency_id._convert(wo_amt, self.company_id.currency_id, self.company_id, self.payment_date,currency_rate_invert, round=True)

            if self.payment_type=="inbound": #ฝั่งขาย
                vals["debit"]=wo_amt<0 and abs(wo_amt) or 0.0
                vals["credit"]=wo_amt>0 and abs(wo_amt) or 0.0
            else:
                vals["debit"]=wo_amt>0 and abs(wo_amt) or 0.0
                vals["credit"]=wo_amt<0 and abs(wo_amt) or 0.0
            lines.append(vals)

        #Exchange rate and have diff amount # กำไรขาดทุนจากการปริวัตร   เงินตรา
        if self.amount_diff_currency and self.amount_diff_currency != 0:
            amt_diff = round(self.amount_diff_currency,2)
            if self.payment_type == 'inbound':
                debit = amt_diff>0 and abs(amt_diff) or 0.0
                credit = amt_diff<0 and abs(amt_diff) or 0.0
            else:
                debit = amt_diff<0 and abs(amt_diff) or 0.0
                credit = amt_diff>0 and abs(amt_diff) or 0.0
            company_currency_id = False
            debit_exchange_rate_account_id  = credit_exchange_rate_account_id = False


        if self.amount_diff_currency != 0:
            
            # raise UserError(_('_____________%s.' % (self.amount_diff_currency)))
            amt_diff = round(self.amount_diff_currency,2)
            if self.payment_type == 'inbound':
                debit = amt_diff>0 and abs(amt_diff) or 0.0
                credit = amt_diff<0 and abs(amt_diff) or 0.0
            else:
                debit = amt_diff<0 and abs(amt_diff) or 0.0
                credit = amt_diff>0 and abs(amt_diff) or 0.0
            company_currency_id = False


            if self.currency_id != self.company_id.currency_id:#Multi Currency
                company_currency_id = self.company_id.currency_id.id
                if self.payment_type == 'outbound':
                    exchange_rate_account_id = self.debit_exchange_rate_account_id.id or debit_exchange_rate_account_id  if amt_diff<0 else self.credit_exchange_rate_account_id.id or credit_exchange_rate_account_id
                else:
                    exchange_rate_account_id = self.debit_exchange_rate_account_id.id or debit_exchange_rate_account_id  if amt_diff>0 else self.credit_exchange_rate_account_id.id or credit_exchange_rate_account_id


           
            if self.currency_id != self.company_id.currency_id:#Multi Currency
                company_currency_id = self.company_id.currency_id.id
                vals={
                    "account_id": exchange_rate_account_id,
                    "debit": round(debit,2),
                    "credit": round(credit,2),
                    "name": lname,
                    "ref": lref,
                    "partner_id": self.partner_id.id,
                    "date": payment_date,
                    "payment_id":self.id,
                    'move_id':move.id,
                    'currency_id':company_currency_id,
                    "amount_currency": 0.0,

                    'department_id':self.department_id.id or False,            
                    'project_id':self.project_id.id or False,    
                    'branch_id':self.branch_id.id or False,  

                }
                if self.currency_id != self.company_id.currency_id:#Multi Currency บังคับต้องต่างสกุลกันเท่านั้น
                    lines.append(vals)
                # aml_obj.create(vals)

        # # # # # # for l in lines:
        # # # # # #     if self.currency_id != self.company_id.currency_id: #Multi Currency
        # # # # # #         # l["amount_currency"] = round(l["amount_currency"],2) # l["amount_currency"]
        # # # # # #         #l["amount_currency"] = inv and inv.type in ["out_refund","in_refund"] and -l["amount_currency"] or l["amount_currency"]
        # # # # # #         # l["currency_id"] = self.currency_id.id
        # # # # # #         l["credit"] = round(l["credit"],3)
        # # # # # #         l["debit"] = round(l["debit"],3)
        # # # # # #     l['move_id']=move.id
        # # # # # #     aml_obj.create(l)


        # # # # # #     if self.cash_moves:
        # # # # # #         self.cash_moves.update({'move_id':move.id})
        # # # # # #     if self.credit_cards:
        # # # # # #         self.credit_cards.update({'move_id':move.id})
        # # # # # #     if self.bank_moves:
        # # # # # #         self.bank_moves.update({'move_id':move.id})
        # # # # # #     if self.cheques:
        # # # # # #         self.cheques.update({'move_id':move.id})



        check_amount = sum(round(l["debit"],2) - round(l["credit"],2)  for l in lines)
        if check_amount > 0 :
            l1 = 0
            for l in lines:  
                l["credit"] = round(l["credit"],2)
                if l1 == 0 :
                    l["credit"] = round(l["credit"],2) + abs(check_amount) 
                l["debit"] = round(l["debit"],2)
                if self.currency_id != self.company_id.currency_id: #Multi Currency
                    l["amount_currency"] = l["amount_currency"]
                    l["currency_id"] = self.currency_id.id
                    l["credit"] = round(l["credit"],2)
                    l["debit"] = round(l["debit"],2)
                l['move_id']=move.id
                aml_obj.create(l)
                l1 += 1
        elif check_amount < 0 :
            l1 = 0
            for l in lines: 
                l["debit"] = round(l["debit"],2)
                if l1 == 0 :
                    l["debit"] = round(l["debit"],2) + abs(check_amount) 
                l["credit"] = round(l["credit"],2)
                if self.currency_id != self.company_id.currency_id: #Multi Currency
                    l["amount_currency"] = l["amount_currency"]
                    l["currency_id"] = self.currency_id.id
                    l["credit"] = round(l["credit"],2)
                    l["debit"] = round(l["debit"],2)
                l['move_id']=move.id
                aml_obj.create(l)
                l1 += 1

        else:

            for l in lines:
                l["credit"] = round(l["credit"],2)
                l["debit"] = round(l["debit"],2)
                if self.currency_id != self.company_id.currency_id: #Multi Currency
                    l["amount_currency"] = l["amount_currency"]
                    l["currency_id"] = self.currency_id.id
                    l["credit"] = round(l["credit"],2)
                    l["debit"] = round(l["debit"],2)
                l['move_id']=move.id
                aml_obj.create(l)

        if self.cash_moves:
            self.cash_moves.update({'move_id':move.id})
        if self.credit_cards:
            self.credit_cards.update({'move_id':move.id})
        if self.bank_moves:
            self.bank_moves.update({'move_id':move.id})
        if self.cheques:
            self.cheques.update({'move_id':move.id})


        return move

    
    def _compute_reverse_taxes(self):
        tax_line_obj = self.env['account.tax.line']
        for pmt in self:
            # substract unamortization vat
            for line in self.lines:
                inv = line.invoice_id
                ratio = 0.0
                try:
                    ratio = line.amount / inv.amount_total
                except:
                    ratio = 0.0

                # search vat lines in invoice
                # don't care vat line without amount
                self._cr.execute("""
                    SELECT tl.id, tl.base, tl.amount
                      FROM account_tax_line tl,account_tax t
                     WHERE tl.tax_id = t.id
                       AND t.tax_group = 'vat'
                       AND t.amortized_tax_id IS NOT NULL
                       AND tl.invoice_id = %s
                       AND tl.amount != 0.0
                """,(inv.id,))
                lines = self._cr.dictfetchall()

                for line in lines:
                    if inv.type in ('out_invoice','in_invoice'):
                        default={
                            "invoice_id": False,
                            "payment_id": pmt.id,
                            "base": -line["base"]*ratio,
                            "amount": -line["amount"]*ratio,
                        }
                        tax_line_obj.browse(line["id"]).copy(default)

                    if inv.type in ('in_refund','out_refund'):
                        default={
                            "invoice_id": False,
                            "payment_id": pmt.id,
                            "base": line["base"]*ratio,
                            "amount": line["amount"]*ratio,
                        }
                        tax_line_obj.browse(line["id"]).copy(default)
        return True

    
    def compute_all(self, price_unit, currency=None, quantity=1.0, partner=None,invoice = None):
        if len(self) == 0:
            # for multi-company
            # company_id = self.env.user.company_id
            company_id = self.env.company
        else:
            company_id = self[0].company_id
        if not currency:
            currency = company_id.currency_id
        taxes = []
        prec = currency.decimal_places

        round_tax = False if company_id.tax_calculation_rounding_method == 'round_globally' else True
        if 'round' in self.env.context:
            round_tax = bool(self.env.context['round'])

        if not round_tax:
            prec += 5

        base_values = self.env.context.get('base_values')
        if not base_values:
            total_excluded = total_included = base = round(price_unit * quantity, prec)
        else:
            total_excluded, total_included, base = base_values

        for tax in self.sorted(key=lambda r: r.sequence):
            if tax.amount_type == 'group':
                children = tax.children_tax_ids.with_context(base_values=(total_excluded, total_included, base))
                ret = children.compute_all(price_unit, currency, quantity, partner)
                total_excluded = ret['total_excluded']
                base = ret['base'] if tax.include_base_amount else base
                total_included = ret['total_included']
                tax_amount = total_included - total_excluded
                taxes += ret['taxes']
                continue

            #if invoice:
                #tax_amount = tax._compute_amount_total(base, price_unit, quantity,  partner)
            #else:
            tax_amount = tax._compute_amount(base, price_unit, quantity, partner)

            if not round_tax:
                tax_amount = round(tax_amount, prec)
            else:
                tax_amount = currency.round(tax_amount)

            if tax.price_include:
                total_excluded -= tax_amount
                #base -= tax_amount
            else:
                total_included += tax_amount

            # Keep base amount used for the current tax
            tax_base = base

            if tax.include_base_amount:
                base += tax_amount

            taxes.append({
                #'id': tax.id,
                'name': tax.with_context(**{'lang': partner.lang} if partner else {}).name,
                'amount': tax_amount,
                'base': tax_base,
                'base_ref': invoice.id,
                'date': self.payment_date,
                'partner_id': partner.id,
                'payment_id': self.id,
                'account_id': tax.account_id.id,
                'tax_group': tax.tax_group,
                'tax_id': tax.amortized_tax_id and tax.amortized_tax_id.id or tax.id,
                'type_tax_use': tax.type_tax_use,
            })

        return {
            'taxes': sorted(taxes, key=lambda k: k['sequence']),
        }

    
    def btn_compute_taxes(self):
        account_tax_line_obj = self.env['account.tax.line']
        for rec in self:
            taxes =[]
            to_delete = []
            # Search tax line to delete
            if not rec.manual_vat:
                for line in rec.vat_lines:
                    to_delete.append(line.id)
            if not rec.manual_wht:
                for line in rec.wht_lines:
                    to_delete.append(line.id)
            # Delete tax line that need to automatic create( not manual create)
            if to_delete:
                self._cr.execute("DELETE FROM account_tax_line WHERE id in %s", (tuple(to_delete),))
            # Get tax line
            invoices = [i.invoice_id.id for i in rec.lines if i.invoice_id]
            if not rec.manual_vat and invoices:
                reverse_taxes = rec.get_taxes_values() #rec._get_reverse_axes()
                if invoices:
                    for tax in reverse_taxes:
                        tax_line = account_tax_line_obj.create(tax)
                        tax_line.write({'department_id' : rec.department_id and rec.department_id.id or False  })
                        taxes = rec._get_taxes_amortized(tax)
            else:
                reverse_taxes = rec._get_reverse_taxes()
                if invoices:
                    reverse_taxes = rec._get_reverse_taxes()
                taxes = rec._get_taxes()
            if not rec.manual_wht and invoices:
                #taxes_wht = rec._get_wht_amortized()
                #wht =account_tax_line_obj.group_partner(taxes_wht, self.currency_id)
                taxes += rec._get_wht_amortized()
            else:
                #taxes_wht = rec._get_wht()
                #wht =account_tax_line_obj.group_partner(taxes_wht, self.currency_id)
                taxes += rec._get_wht()


        taxes = account_tax_line_obj.group_partner(taxes, self.currency_id)

        invoices = [i.invoice_id.id for i in rec.lines if i.invoice_id]
        if invoices: #check for direct payment
            for tax in taxes:
            

                tax_line = account_tax_line_obj.create(tax)
                tax_line.write({'department_id' : rec.department_id and rec.department_id.id or False  })




    def get_taxes_values(self):
        taxes =[]
     
        for line in self.lines:
            price = 0.0
            invoice = line.invoice_id
            if not invoice:
                continue
            ratio = 1
            partner = self.partner_id and self.partner_id or line.partner_id
            if line.amount != invoice.amount_total+invoice.amount_wht:
                amount_total = invoice.amount_total and invoice.amount_total+invoice.amount_wht or 0
                ratio = amount_total and (line.amount/(amount_total)) or 1 #division by Zero error

            groups ={}
            for line_invoice in invoice.invoice_line_ids:
                line_invoice_line_tax_id = list(set(line_invoice.tax_ids))

                for cnt,l in enumerate(line_invoice_line_tax_id):
                    if l.tax_group=='vat':
                        groups.setdefault(l,[]).append(line_invoice)
            if groups:
                for tax_id,invoice_lines in groups.items():
                    if tax_id.amortized_tax_id:
                        if tax_id.price_include:
                            # Copy from STD account.invoice.line
                            price = float(sum([ (line.price_unit * (1 - (line.discount or 0.0) / 100.0) * line.quantity) for line in invoice_lines])) * ratio
                            # price = float(sum([line.after_global_discount for line in invoice_lines])) * ratio

                        else:
                            # price = float(sum([ line.after_global_discount for line in invoice_lines])) * ratio
                            price = float(sum([ (line.price_unit * (1 - (line.discount or 0.0) / 100.0) * line.quantity) for line in invoice_lines])) * ratio
                        taxes += tax_id.compute_amortized_tax(price, self.currency_id, 1,  partner = partner,payment = self,invoice = invoice)['taxes']
                    else:
                        continue

        
        return taxes

    def _prepare_tax_line_vals(self, line, tax):
        vals = {
            'payment_id': self.id,
            'name': tax['name'],
            'tax_id': tax['id'],
            'amount': tax['amount'],
            'base': tax['base'],
            'manual': False,
            'sequence': tax['sequence'],
            'account_analytic_id': tax['analytic'] and line.account_analytic_id.id or False,
            'account_id': tax['account_id'] ,
        }
        # If the taxes generate moves on the same financial account as the invoice line,
        # propagate the analytic account from the invoice line to the tax line.
        # This is necessary in situations were (part of) the taxes cannot be reclaimed,
        # to ensure the tax move is allocated to the proper analytic account.
        #if not vals.get('account_analytic_id') and line.account_analytic_id and vals['account_id'] == line.account_id.id:
            #vals['account_analytic_id'] = line.account_analytic_id.id

        return vals

    def _prepare_lines(self, datas):
        lines = datas['lines']
        partner_id = datas['partner_id']
        partner_name = datas['partner_name']
        ratio = datas['ratio']
        payment_id = datas['payment_id']
        tax_id_no = datas['tax_id_no']
        invoice_id = datas['invoice_id']
        pmt = datas['payment']
        inv = datas['invoice']

        tax_lines=[]
        for tax in lines:
            assessable_type = False
            if tax['type_tax_use'] == 'purchase':
                assessable_type = 'other'

            val={}
            partner = self.env["res.partner"].browse(partner_id)
            val['tax_id'] = tax['id']
            val['name'] = tax['name']
            val['type_tax_use'] = tax['type_tax_use']
            val['amount'] = tax['amount']
            val['base'] = tax['price_unit']
            val['date'] = pmt.payment_date
            val["partner_id"] = partner_id
            val["tax_id_no"] = tax_id_no
            val["partner_name"] = partner_name
            val["tax_group"] = tax['tax_group']
            val["account_id"] = tax['account_id']
            val["wht_type"] = partner.wht_type
            val["assessable_type"] = assessable_type


            # {{{ Cast only id
            if isinstance(invoice_id, (int)):
                if inv:
                    # for reference 1:1 ( for inv,payment)
                    val["base_ref"] =  inv.ref or False
            if isinstance(payment_id, (int)):
                val['payment_id'] = payment_id

            if tax['tax_group'] == "wht":
                val["wht_payee"] = "wht"
                val["state"] = "draft"

            #val["base"] *= ratio
            #val["amount"] *= ratio

            tax_lines.append(val)
        return tax_lines


    def _get_reverse_taxes(self):
        tax_line_obj = self.env['account.tax.line']
        res = []
        for pmt in self:
            if pmt.manual_vat:
                continue

            # substract unamortization vat
            for line in self.lines:
                inv = line.invoice_id
                ratio = 1.0
                #try:
                    #ratio = line.amount / inv.amount_total
                #except:
                    #ratio = 1.0
                #ratio = ratio or 1.0

                # search vat lines in invoice
                # don't care vat line without amount
                query = """
                    SELECT tl.id, tl.base, tl.amount
                      FROM account_tax_line tl,account_tax t
                     WHERE tl.tax_id = t.id
                       AND t.tax_group = 'vat'
                       AND t.amortized_tax_id IS NOT NULL
                       AND tl.amount != 0.0
                """
                if inv.id:
                    query += "AND tl.invoice_id = %s"%inv.id
                self._cr.execute(query)
                lines = self._cr.dictfetchall()

                for line in lines:
                    if inv.type in ('out_invoice','in_invoice'):
                        default={
                            "invoice_id": False,
                            "payment_id": isinstance(pmt.id, (int)) and pmt.id or False,
                            "base": -line["base"]*ratio,
                            "amount": -line["amount"]*ratio,
                        }

                    if inv.type in ('in_refund','out_refund'):
                        default={
                            "invoice_id": False,
                            "payment_id": isinstance(pmt.id, (int)) and pmt.id or False,
                            "base": line["base"]*ratio,
                            "amount": line["amount"]*ratio,
                        }
                    if not inv: #Direct payment
                        default={
                            "invoice_id": False,
                            "payment_id": isinstance(pmt.id, (int)) and pmt.id or False,
                            "base": line["base"],
                            "amount": line["amount"],
                        }
                    tax = tax_line_obj.browse(line["id"])
                    val = {
                        'name': tax.name,
                        'tax_id': tax.tax_id.id,
                        'amount': default['amount'],
                        'base': default['base'],
                        'base_ref':  inv.ref or False,
                        'account_id': tax.account_id.id,
                        'partner_id': inv.partner_id.id,
                        'date': tax.date,
                        'tax_group': tax.tax_group,
                        'payment_id': isinstance(pmt.id, (int)) and pmt.id or False,
                        'type_tax_use': tax.type_tax_use,
                    }
                    res.append(val)
        return res

    def _get_wht_amortized(self):
        tax_lines = []
        for pmt in self:
            # # if pmt.manual_wht:
            # #     continue

            # substract unamortization vat
            for line in self.lines:
                inv = line.invoice_id
                price = 0.0
                ratio = 1
                # if line.amount != inv.amount_total+inv.amount_wht:
                #     # amount_total = inv.amount_total and inv.amount_total+inv.amount_wht or 0
                #     amount_total = inv.after_discount or 0
                #     # amount_total = inv.amount_total and inv.amount_total or 0
                #     ratio = amount_total and (line.amount/amount_total) or 1 #division by Zero error
                    
                #     raise UserError(_('XXXXXXXXXXXXXXXXXxx  %s  .  %s / %s') % (ratio ,line.amount ,amount_total,))
                partner_id = pmt.partner_id and pmt.partner_id or line.partner_id

                # compute WHT (from invoice.line)
                groups = {}
                for line in inv.invoice_line_ids:
                    line_invoice_line_tax_id = list(set(line.tax_ids))

                    for cnt,l in enumerate(line_invoice_line_tax_id):
                        if l.tax_group != 'vat':
                            groups.setdefault(l,[]).append(line)

                if groups:
                    for tax,invoice_lines in groups.items():
                        lines=[]

                        if tax.price_include:
                            # Copy from STD account.invoice.line
                            price = float(sum([ (line.price_unit * (1 - (line.discount or 0.0) / 100.0) * line.quantity) for line in invoice_lines])) * ratio
                        else:
                            price = float(sum([ line.price_subtotal for line in invoice_lines])) * ratio
                            #price = amt * (100/107)

                        tax_vals = tax.compute_all(price)
                        tax_vals['taxes'][0].update({"price_unit":tax_vals['taxes'][0]['base']})
                        tax_vals['taxes'][0].update({"usage":False})
                        tax_vals['taxes'][0].update({"tax_group":tax.tax_group})
                        tax_vals['taxes'][0].update({"type_tax_use":tax.type_tax_use})
                        lines += tax_vals['taxes']

                        tax_datas = {
                            'lines' : lines,
                            'payment' : pmt,
                            'invoice' : inv,

                            'payment_id' : pmt.id,
                            'invoice_id' : inv.id,
                            'tax_id_no' : partner_id.vat,
                            'partner_id' : partner_id.id,
                            'partner_name' : partner_id.name,
                            'ratio' : ratio,
                            'state' : 'draft',
                        }
                        tax_lines += self._prepare_lines(tax_datas)

        return tax_lines


    def _get_taxes_amortized(self,vat_line):
        tax_lines = [] 
        for pmt in self:
            # # if pmt.manual_wht:
            # #     continue

            # substract unamortization vat
            for line in self.lines:
                inv = line.invoice_id
                price = 0.0
                ratio = 1
                if line.amount != inv.amount_total+inv.amount_wht:
                    amount_total = inv.amount_total and inv.amount_total+inv.amount_wht or 0
                    ratio = amount_total and (line.amount/amount_total) or 1 #division by Zero error
                partner_id = pmt.partner_id and  pmt.partner_id or line.partner_id

                # compute WHT (from invoice.line)
                groups = {} 
                for line in inv.invoice_line_ids:
                    line_invoice_line_tax_id = list(set(line.tax_ids))

                    for cnt,l in enumerate(line_invoice_line_tax_id):
                        if l.tax_group=='vat':
                            groups.setdefault(l,[]).append(line)

                if groups:
                    for tax,invoice_lines in groups.items():
                        if tax.amortized_tax_id:
                            lines=[]

                            if tax.amortized_tax_id.price_include:
                                # Copy from STD account.invoice.line
                                price = float(sum([ (line.price_unit * (1 - (line.discount or 0.0) / 100.0) * line.quantity) for line in invoice_lines])) * ratio
                            else:
                                price = float(sum([ line.price_subtotal for line in invoice_lines])) * ratio
                                #price = amt * (100/107)

                            tax_vals = tax.amortized_tax_id.compute_all(price)
                            tax_vals['taxes'][0].update({"price_unit":tax_vals['taxes'][0]['base']})
                            tax_vals['taxes'][0].update({"usage":False})
                            tax_vals['taxes'][0].update({"tax_group":tax.amortized_tax_id.tax_group})
                            tax_vals['taxes'][0].update({"type_tax_use":tax.amortized_tax_id.type_tax_use})
                            lines += tax_vals['taxes']

                            tax_datas = {
                                'lines' : lines,
                                'payment' : pmt,
                                'invoice' : inv,

                                'payment_id' : pmt.id,
                                'invoice_id' : inv.id,
                                'tax_id_no' : partner_id.vat,
                                'partner_id' : partner_id.id,
                                'partner_name' : partner_id.name,
                                'ratio' : ratio,
                            }
                            tax_lines += self._prepare_lines(tax_datas)
        return tax_lines

    def _get_taxes(self):
        tax_lines = []
        for pmt in self:
            if pmt.manual_vat:
                continue

            # substract unamortization vat
            for line in self.lines:
                inv = line.invoice_id
                sign = 1
                if inv.type in ('out_refund','in_refund'):
                    sign = -1

                ratio = inv.amount_total and (line.amount/inv.amount_total) or 1 #division by Zero error
                partner_id = pmt.partner_id
                for cnt,vat in enumerate(inv.vat_lines):
                    vat_id = vat.tax_id.amortized_tax_id

                    #If vat is not amortized vat it will be skipped
                    if vat.tax_group=='vat' and not vat_id:
                        continue

                    # don't create vat line without amount
                    if vat.amount == 0.0:
                        continue

                    lines=[{
                        'id': vat_id.id,
                        'account_id': vat_id.account_id.id,
                        'name': vat_id.name_get()[0][1],
                        'amount': vat.amount * sign,
                        'price_unit': vat.base* sign,
                        'sequence': vat_id.sequence,
                        'tax_group': vat_id.tax_group,
                        'type_tax_use': vat_id.type_tax_use,
                        'usage': False
                    }]

                    #XXX: should not return  browse object
                    tax_datas = {
                        'lines' : lines,
                        'payment' : pmt,
                        'invoice' : inv,

                        'payment_id' : pmt.id,
                        'invoice_id' : inv.id,
                        'tax_id_no' : partner_id.vat,
                        'partner_id' : partner_id.id,
                        'partner_name' : partner_id.name,
                        'ratio' : ratio,
                    }
                    tax_lines += self._prepare_lines(tax_datas)

        return tax_lines

    def _get_wht(self):
        tax_lines = []
        for pmt in self:
            # # if pmt.manual_wht:
            # #     continue

            # substract unamortization vat
            for line in self.lines:
                inv = line.invoice_id

                ratio = inv.amount_total and (line.amount/inv.amount_total) or 1 #division by Zero error
                partner_id = pmt.partner_id

                # compute WHT (from invoice.line)
                groups = {}
                for line in inv.invoice_line_ids:
                    line_invoice_line_tax_id = list(set(line.tax_ids))

                    for cnt,l in enumerate(line_invoice_line_tax_id):
                        if l.tax_group != 'vat':
                            groups.setdefault(l,[]).append(line)

                if groups:
                    for tax,invoice_lines in groups.items():
                        lines=[]

                        if tax.price_include:
                            # Copy from STD account.invoice.line
                            price = float(sum([ (line.price_unit * (1 - (line.discount or 0.0) / 100.0) * line.quantity) for line in invoice_lines]))
                        else:
                            price = float(sum([ line.price_subtotal for line in invoice_lines]))

                        tax_vals = tax.compute_all(price)
                        tax_vals['taxes'][0].update({"price_unit":tax_vals['taxes'][0]['base']})
                        tax_vals['taxes'][0].update({"usage":False})
                        tax_vals['taxes'][0].update({"tax_group":tax.tax_group})
                        tax_vals['taxes'][0].update({"type_tax_use":tax.type_tax_use})
                        lines += tax_vals['taxes']

                        tax_datas = {
                            'lines' : lines,
                            'payment' : pmt,
                            'invoice' : inv,

                            'payment_id' : pmt.id,
                            'invoice_id' : inv.id,
                            'tax_id_no' : partner_id.vat,
                            'partner_id' : partner_id.id,
                            'partner_name' : partner_id.name,
                            'ratio' : ratio,
                            'state' : 'draft',
                        }

                        tax_lines += self._prepare_lines(tax_datas)

        return tax_lines


    # @api.onchange('payment_difference','payment_difference_handling')
    # def _onchange_writeoff_account_id(self):
    #     for payment in self:
    #         if (payment.payment_difference > 0 and payment.payment_difference <= 1) and payment.payment_difference_handling == 'reconcile':
    #             # account = self.env['account.account'].search([('code', '=', '4100-10')], limit=1)
    #             # payment.writeoff_account_id = account.id if account else False
    #             payment.writeoff_account_id = False




    
    def button_cancel_payment(self):
        date = fields.Date.today()
        cancel_date = self._context.get('default_date')
        for rec in self:
            # if rec.wht_lines:
            #     for wht in rec.wht_lines:
            #         wht.button_cancel()

            # if rec.vat_lines:
            #     for vat in rec.vat_lines:
            #         vat.button_cancel()

            if rec.cash_moves:
                for cm in rec.cash_moves:
                    cm.button_cancel()
            if rec.cheques:
                for cq in rec.cheques:
                    cq.button_cancel() 
                    # cq.action_cancel 

            if rec.bank_moves:
                for bm in rec.bank_moves:
                    bm.button_payment_cancel()

            # if rec.credit_cards:

            #     for cc in rec.credit_cards:
            #         cc.button_cancel()

            # cancel_date = datetime.strptime(rec.date_cancel,"%Y-%m-%d")
            # invoice_date = datetime.strptime(rec.payment_date,"%Y-%m-%d")

            # if invoice_date.month < cancel_date.month:
            #     if rec.vat_lines or rec.wht_lines:
            #         raise UserError(_('You cannot cancel an payment because it is not in the current month.'))

            if rec.move_id:
                rec.move_id.reverse_moves(cancel_date)
            if rec.invoice_ids: 
                rec.write({'invoice_ids': [(6, 0, [])]})





            if rec.reconciled_invoices_count > 0:
                rec.mapped('move_id.line_ids').remove_move_reconcile()
            if rec.fund_id:
                petty_re = self.env['account.petty.received'].search([('payment_id','=',self.id)])
                if petty_re.state=='posted':
                    raise UserError(_('Not allow to cancel this document Petty Cash Received (%s)'%(petty_re.name)))
                    return

            rec.state = 'cancelled'

    
    def preview_payment_entry(self, amount):
        move_obj=self.env['account.move.preview']
        aml_obj = self.env['account.move.preview.lines'].with_context(check_move_validity=False)

        if not len(self.lines):
            raise UserError(_("Missing invoice to make payment"))

        if self.amount_inv and not self.paid_total:
            if self.amount_to_pay:
                raise UserError(_("Missing Payment Method"))

        name='/'
        payment_date = self.payment_date
        accounting_date = self.accounting_date

        #XXX Cannot update context company_id
        company_id = self.company_id
        company_currency = company_id.currency_id
        self.with_context(company_id = company_id)

        partner_name = self.partner_id.name
        # commend for odoo15
        # lname = self.communication or (self.payment_type=="inbound" and _("Received from %s ") % partner_name or _("Paid to %s ") % partner_name)
        lref = self.name
        vals={ 
                "name": name or '/',
                #"ref": self.name,
                #"origin": self.name,
                "payment_id": self.id,
                "journal_id": self.journal_id.id,
                # "date": payment_date,
                "date": accounting_date,
                "company_id": self.company_id.id,
            }

        move=move_obj.create(vals)
        #self.write({"move_id":move.id})

        lines = []
        # cash payments
        for cash in self.cash_moves:
            if cash.fund_id:
                max_amount = self.env['account.petty.fund'].search([('id','=',cash.fund_id.id)])
                amt= self._check_func(cash.fund_id,cash.amount,cash.type)
                if amt < 0:
                    raise UserError(_('Petty cash fund exceeding the maximum rate defined.3'))
                if max_amount.max_amount < amt:
                    raise UserError(_('Petty cash fund exceeding the maximum rate defined.4'))

            if cash.type=="in":
                debit = abs(cash.amount) if cash.amount > 0 else 0.0
                credit = abs(cash.amount) if cash.amount < 0 else 0.0
            elif cash.type=="out":
                debit = abs(cash.amount) if cash.amount < 0 else 0.0
                credit = abs(cash.amount) if cash.amount > 0 else 0.0
            currency_id = self.currency_id.with_context(date=self.payment_date,type =self.payment_type,rate = self.currency_rate)
            amount_currency = 0
            if currency_id != self.company_id.currency_id:
                amount_currency = cash.amount
                debit = currency_id.compute(debit,self.company_id.currency_id)
                credit = currency_id.compute(credit,self.company_id.currency_id)
            vals={
                "amount_currency": credit > 0 and  - amount_currency or amount_currency,
                "account_id": cash.account_id.id or False,
                "debit": debit,
                "credit": credit,
                # "name": lname,
                "ref": lref,
                "payment_id": self.id,
                "partner_id": self.partner_id.id,
                "date": payment_date,
            }
            lines.append(vals)
        # cheque payments
        for cq in self.cheques:
            if cq.type=="in":
                debit = abs(cq.amount) if cq.amount > 0 else 0.0
                credit = abs(cq.amount) if cq.amount < 0 else 0.0
            else:
                debit = abs(cq.amount) if cq.amount < 0 else 0.0
                credit = abs(cq.amount) if cq.amount > 0 else 0.0
            currency_id = self.currency_id.with_context(date=self.payment_date,type =self.payment_type,rate = self.currency_rate)
            amount_currency = 0
            if currency_id != self.company_id.currency_id:
                amount_currency = cq.amount
                debit = currency_id.compute(debit,self.company_id.currency_id)
                credit = currency_id.compute(credit,self.company_id.currency_id)
            vals={
                "amount_currency": credit > 0 and - amount_currency or amount_currency,
                "account_id": cq.account_id.id,
                'currency_id': currency_id.id or False,
                "debit": debit,
                "credit": credit,
                # "name": lname,
                "ref": lref,
                "payment_id": self.id,
                "partner_id": self.partner_id.id,
                "date": payment_date,
            }
            lines.append(vals)
        # credit_card payments
        for cc in self.credit_cards:
            if cc.type=="in":
                debit = abs(cc.amount) if cc.amount > 0 else 0.0
                credit = abs(cc.amount) if cc.amount < 0 else 0.0
            else:
                debit = abs(cc.amount) if cc.amount < 0 else 0.0
                credit = abs(cc.amount) if cc.amount > 0 else 0.0
            currency_id = self.currency_id.with_context(date=self.payment_date,type =self.payment_type,rate = self.currency_rate)
            amount_currency = 0
            if currency_id != self.company_id.currency_id:
                amount_currency = cc.amount
                debit = currency_id.compute(debit,self.company_id.currency_id)
                credit = currency_id.compute(credit,self.company_id.currency_id)
            vals={
                "amount_currency": credit > 0 and - amount_currency or amount_currency,
                "account_id": cc.account_id.id,
                "debit": debit,
                "credit": credit,
                # "name": lname,
                "ref": lref,
                "payment_id": self.id,
                "partner_id": self.partner_id.id,
                "date": payment_date,
            }
            lines.append(vals)
        # for trans in pmt.bank_moves:
        for trans in self.bank_moves:
            fee_amount = (trans.fee_amount or 0.0)
            amount = trans.amount
            # # # if trans.type=="in":
            # # #     debit = abs(amount-fee_amount) if amount > 0 else 0.0
            # # #     credit = abs(amount-fee_amount) if amount < 0 else 0.0
            # # # else:
            # # #     debit = abs(amount+fee_amount) if amount < 0 else 0.0
            # # #     credit = abs(amount+fee_amount) if amount > 0 else 0.0
            if trans.type=="in":
                debit = abs(amount) if amount > 0 else 0.0
                credit = abs(amount) if amount < 0 else 0.0
            else:
                debit = abs(amount) if amount < 0 else 0.0
                credit = abs(amount) if amount > 0 else 0.0


            currency_id = self.currency_id.with_context(date=self.payment_date,type =self.payment_type,rate = self.currency_rate)
            fee_amount_cr = fee_amount_dr = fee_amount
            amount_currency = 0.0 
            
     
            if currency_id != self.company_id.currency_id:
                
                bank_currency_id = trans.bank_account_id.currency_id or self.company_id.currency_id
                if currency_id != bank_currency_id:
                    currency_rate_invert = self.currency_rate_invert or 1.0
                 
                    if currency_rate_invert not in [0,1]:
                        fee_amount = bank_currency_id._convert(trans.fee_amount, bank_currency_id, self.company_id, self.payment_date,self.currency_rate_invert, round=True)
                        if trans.type=="in":#ฝั่งขาย
                            amount = currency_id._convert(abs(amount), bank_currency_id, self.company_id, self.payment_date,currency_rate_invert, round=True) - fee_amount
                        else:
                            amount = currency_id._convert(abs(amount), bank_currency_id, self.company_id, self.payment_date,currency_rate_invert, round=True) + fee_amount
                        amount_currency = bank_currency_id._convert(amount, currency_id, self.company_id, self.payment_date,currency_rate_invert, round=True)

            else:
                # amount -= fee_amount  #หักค่าธรรมเนียมก่อน   ได้สุทธิ

                if trans.type=="in": #ฝั่งขาย
                    amount -= fee_amount
                else:
                    amount += fee_amount

                amount_currency = amount 


            amount= trans.type=="in" and amount or -amount
            # fee_amount= trans.type=="in" and fee_amount or -fee_amount
            fee_amount= trans.type=="in" and fee_amount or fee_amount


            vals={
                "amount_currency": trans.type=="in" and amount > 0 and - amount_currency or amount_currency,
                "account_id": trans.account_id.id,
                # "debit" : debit-fee_amount_dr,
                # "credit" : credit-fee_amount_cr,

                'debit': amount > 0.0 and amount or 0.0,
                'credit': amount < 0.0 and -amount or 0.0,

                # "name": lname,
                "ref": lref,
                "payment_id": self.id,
                "partner_id": self.partner_id.id,
                "date": payment_date,
                'currency_id': currency_id.id or False
            }
            lines.append(vals)
            if trans.fee_amount:
                #if not trans.fee_account_id:
                bank_charge_acc = self.company_id.bank_charge_account_id
                if not bank_charge_acc:
                    raise UserError(_("Missing bank charge Account"))
                analytic_id = False
                currency_id = self.currency_id.with_context(date=self.payment_date,type =self.payment_type,rate = self.currency_rate)
                amount_currency = trans.fee_amount
                bank_currency_id = trans.bank_account_id.currency_id

                # analytic_id = trans.analytic_account_id and trans.analytic_account_id.id or False
                vals={
                    "amount_currency": credit > 0 and - amount_currency or amount_currency,
                    "account_id": bank_charge_acc.id,
                    # "debit": fee_amount , #always debit
                    # "credit": 0.0,
                    'debit': fee_amount > 0.0 and fee_amount or 0.0,
                    'credit':fee_amount < 0.0 and -fee_amount or 0.0,

                    # "name": lname,
                    "ref": lref,
                    "payment_id": self.id,
                    "date": payment_date,
                    'analytic_account_id': analytic_id,
                    'currency_id': bank_currency_id.id or self.company_id.currency_id.id or False
                }
                lines.append(vals)


        # WHT entires
        wht_ref = ''
        for wht in self.wht_lines:
            if wht.type_tax_use == 'purchase' :  
                #wht.ref = self._set_sequence_wht()
                if wht_ref == '':
                    wht_ref = self._set_sequence_wht()
                wht.ref = wht_ref

            if not wht.amount:
                continue

            credit = 0.0
            debit  = 0.0

            #payment
            if self.payment_type=="outbound":
                debit = wht.amount > 0.0 and wht.amount or 0.0
                credit = wht.amount < 0.0 and -wht.amount or 0.0
            #receive
            else:
                credit = wht.amount > 0.0 and wht.amount or 0.0
                debit = wht.amount < 0.0 and -wht.amount or 0.0
            vals={
                "account_id": wht.account_id.id,
                "debit": debit,
                "credit": credit,
                # "name": lname,
                "ref": lref,
                "payment_id": self.id,
                "partner_id": self.partner_id.id, #FIXME : should leave black
                "date": payment_date,
                'currency_id': company_currency.id or False,
            }
            lines.append(vals)  

        vat_total=0.0
        rate_diff=0.0
        # kitcle 2566
        if  any(self.vat_lines.mapped('tax_id.amortized_tax_id')) :  
            for vat in self.vat_lines:
                amt=self.payment_type == "outbound" and vat.amount or -vat.amount
                amt = round_up(amt, 2) 


                vat_total+= amt 
                vals={
                    "account_id": vat.account_id.id,
                    "debit": amt>0.0 and abs(amt) or 0.0,
                    "credit": amt<0.0 and abs(amt) or 0.0,
                    # "name": lname,
                    "ref": lref,
                    "payment_id": self.id,
                    "partner_id": self.partner_id.id,
                    "date": payment_date,
                    'currency_id': company_currency.id or False,
                }
                
                lines.append(vals)

            #ปรับปรุงระบบ v13  เปลี่ยนมาใช้ loop เอา ทั้งหมด รองรับ suspensd vat  2022-01-27
            # # # # # if vat.tax_id.amortized_tax_id and vat.amount:
            # # # # #     amortized_tax_id = vat.tax_id.amortized_tax_id 
            # # # # #     amortized_account_id  = amortized_tax_id.mapped('invoice_repartition_line_ids.account_id') 
            # # # # #     amortized_account_id = amortized_account_id or amortized_tax_id.account_id 
            # # # # #     amt=self.payment_type == "outbound" and -vat.amount or vat.amount
            # # # # #     vals={
            # # # # #         "account_id": amortized_account_id and amortized_account_id.id,
            # # # # #         # "debit": amt<0.0 and abs(amt) or 0.0,
            # # # # #         # "credit": amt>0.0 and abs(amt) or 0.0,
            # # # # #         "debit": amt>0.0 and abs(amt) or 0.0,
            # # # # #         "credit": amt<0.0 and abs(amt) or 0.0,
            # # # # #         "name": lname,
            # # # # #         "ref": lref,
            # # # # #         "payment_id": self.id,
            # # # # #         "partner_id": self.partner_id.id,
            # # # # #         "date": payment_date,

            # # # # #     }
            # # # # #     lines.append(vals)


        rate_diff-=vat_total
        # Make entries in payable/receivable account 1 payment : 1 invoice
        amount_total = amount_currency = 0.0
        inv = False
        for line in self.lines.filtered( lambda l: l.invoice_id):
            inv = line.invoice_id
            if inv:
                amt_inv = self.payment_type == 'outbound' and line.amount or -line.amount
                amount_currency +=  self.payment_type == 'outbound' and line.amount or -line.amount
                currency_id = self.currency_id.with_context(date=self.payment_date,type =self.payment_type,rate = self.currency_rate)


                if inv and currency_id != self.company_id.currency_id:
                    if inv.currency_rate_invert not in [0,1]:
                        amt_inv = inv.currency_id._convert(amt_inv, self.company_id.currency_id, inv.company_id, self.payment_date,inv.currency_rate_invert, round=True)
                elif not inv and currency_id != self.company_id.currency_id:
                    if self.currency_rate_invert not in [0,1]:
                        amt_inv = inv.currency_id._convert(amt_inv, self.company_id.currency_id, inv.company_id, self.payment_date,self.currency_rate_invert, round=True) 
                amount_total = amt_inv
            # amount_currency = amount_total #2565
            # account_id = self.mapped('lines.account_id').filtered( lambda account: account.user_type_id.type in ('receivable', 'payable'))[0]
            # account_id = self.mapped('lines.account_id').filtered( lambda account: account.user_type_id.type in ('receivable', 'payable', 'expense'))[0]
            account_id = line.account_id
            vals={
                "account_id": account_id.id or self.destination_account_id.id ,
                "amount_currency": amount_currency,
                # "debit": amt_inv>0 and abs(amt_inv) or 0.0,
                # "credit": amt_inv<0 and abs(amt_inv) or 0.0,
                "debit": amount_total>0 and abs(amount_total) or 0.0,
                "credit": amount_total<0 and abs(amount_total) or 0.0,
                # "name": lname,
                "ref": lref,
                "partner_id": self.partner_id.id,
                "payment_id": self.id,
                "invoice_id": inv and inv.id or False,
                "date": payment_date,
                'currency_id': currency_id.id or False,
                'move_id':move.id,
            }

            vals["currency_id"] = currency_id.id or False
            if inv:
                lines.append(vals)

        for line in self.lines.filtered( lambda l: not l.invoice_id):
            amt_inv = self.payment_type == 'outbound' and line.amount or -line.amount
            amount_currency =  self.payment_type == 'outbound' and line.amount or -line.amount
            currency_id = self.currency_id.with_context(date=self.payment_date,type =self.payment_type,rate = self.currency_rate)

            if currency_id != self.company_id.currency_id:
                if self.currency_rate_invert not in [0,1]:
                    amt_inv = self.currency_id._convert(amt_inv, self.company_id.currency_id, self.company_id, self.payment_date,self.currency_rate_invert, round=True) 
            amount_total = amt_inv

            vals={
                "account_id": line.account_id.id or False,
                "amount_currency": amount_currency,
                # "debit": amt_inv>0 and abs(amt_inv) or 0.0,
                # "credit": amt_inv<0 and abs(amt_inv) or 0.0,
                "debit": amount_total>0 and abs(amount_total) or 0.0,
                "credit": amount_total<0 and abs(amount_total) or 0.0,
                # "name": lname,
                "ref": lref,
                "partner_id": self.partner_id.id,
                "payment_id": self.id,
                # "invoice_id": line.invoice_id.id,
                "date": payment_date,
                'currency_id': currency_id.id or False,
                'move_id':move.id,
            }

            vals["currency_id"] = currency_id.id or False
            lines.append(vals)


        # Make write-off entry
        if self.payment_difference and self.payment_difference_handling=='reconcile':
            vals={
            # commend for odoo15
                # "account_id": self.writeoff_account_id.id,
                # "name": lname,
                "ref": lref,
                "partner_id": self.partner_id.id,
                "date": payment_date,
                "payment_id":self.id,
                #"amount_currency": 0.0,
            }
            wo_amt = round(self.payment_difference,2)
            currency_id = self.currency_id.with_context(date=self.payment_date,type =self.payment_type,rate = self.currency_rate)
            if currency_id != self.company_id.currency_id:
                wo_amt = currency_id.compute(wo_amt,self.company_id.currency_id)
                vals["amount_currency"] = self.payment_difference
            if self.payment_type=="inbound":
                vals["debit"]=wo_amt<0 and abs(wo_amt) or 0.0
                vals["credit"]=wo_amt>0 and abs(wo_amt) or 0.0
            else:
                vals["debit"]=wo_amt>0 and abs(wo_amt) or 0.0
                vals["credit"]=wo_amt<0 and abs(wo_amt) or 0.0
            lines.append(vals)

            # if self.payment_type=="inbound": #ฝั่งขาย
            #     vals["debit"]=wo_amt<0 and abs(wo_amt) or 0.0
            #     vals["credit"]=wo_amt>0 and abs(wo_amt) or 0.0
            # else:
            #     vals["debit"]=wo_amt>0 and abs(wo_amt) or 0.0
            #     vals["credit"]=wo_amt<0 and abs(wo_amt) or 0.0



        #Exchange rate and have diff amount
        debit_exchange_rate_account_id  = False  #self.company_id.currency_exchange_journal_id and self.company_id.currency_exchange_journal_id.default_debit_account_id.id or False
        credit_exchange_rate_account_id  = False #self.company_id.currency_exchange_journal_id and self.company_id.currency_exchange_journal_id.default_credit_account_id.id or False



        if self.amount_diff_currency != 0:
            
            # raise UserError(_('_____________%s.' % (self.amount_diff_currency)))
            amt_diff = round(self.amount_diff_currency,2)
            if self.payment_type == 'inbound':
                debit = amt_diff>0 and abs(amt_diff) or 0.0
                credit = amt_diff<0 and abs(amt_diff) or 0.0
            else:
                debit = amt_diff<0 and abs(amt_diff) or 0.0
                credit = amt_diff>0 and abs(amt_diff) or 0.0
            company_currency_id = False


            if self.currency_id != self.company_id.currency_id:#Multi Currency
                company_currency_id = self.company_id.currency_id.id
                vals={
                    "account_id": self.debit_exchange_rate_account_id.id or debit_exchange_rate_account_id  if amt_diff>0 else self.credit_exchange_rate_account_id.id or credit_exchange_rate_account_id,
                    "debit": debit,
                    "credit": credit,
                    # "name": lname,
                    "ref": lref,
                    "partner_id": self.partner_id.id,
                    "date": payment_date,
                    "payment_id":self.id,
                    'move_id':move.id,
                    'currency_id':company_currency_id,
                    "amount_currency": amt_diff > 0 and - amt_diff or amt_diff,
                }
                if self.currency_id != self.company_id.currency_id:#Multi Currency บังคับต้องต่างสกุลกันเท่านั้น
                    lines.append(vals)
                    # aml_obj.create(vals)


        check_amount = sum(round(l["debit"],2) - round(l["credit"],2)  for l in lines)
        # raise UserError(_('You cannot data.___ %s') % (check_amount))
        if check_amount != 0:
            vals={
                "account_id": self.debit_exchange_rate_account_id.id or debit_exchange_rate_account_id  if check_amount >0 else self.credit_exchange_rate_account_id.id or credit_exchange_rate_account_id,
                "debit": 0 if check_amount > 0  else abs(check_amount) ,
                "credit": abs(check_amount) if check_amount > 0  else 0 ,


                "name": 'xxxxxxxx',
                "ref": lref,
                "partner_id": self.partner_id.id,
                "date": payment_date,
                "payment_id":self.id,
                'move_id':move.id,
                'currency_id':self.company_id.currency_id.id,
                "amount_currency": 0,
            }
            # lines.append(vals)

        check_amount = sum(round(l["debit"],2) - round(l["credit"],2)  for l in lines)
        if check_amount > 0 :
            l1 = 0
            for l in lines:  
                l["credit"] = round(l["credit"],2)
                if l1 == 0 :
                    l["credit"] = round(l["credit"],2) + abs(check_amount) 
                l["debit"] = round(l["debit"],2)
                if self.currency_id != self.company_id.currency_id: #Multi Currency
                    # # l["amount_currency"] = l["amount_currency"]
                    l["currency_id"] = self.currency_id.id
                    l["credit"] = round(l["credit"],2)
                    l["debit"] = round(l["debit"],2)
                l['move_id']=move.id
                aml_obj.create(l)
                l1 += 1
        elif check_amount < 0 :
            l1 = 0
            for l in lines: 
                l["debit"] = round(l["debit"],2)
                if l1 == 0 :
                    l["debit"] = round(l["debit"],2) + abs(check_amount) 
                l["credit"] = round(l["credit"],2)
                if self.currency_id != self.company_id.currency_id: #Multi Currency
                    # # # l["amount_currency"] = l["amount_currency"]
                    l["currency_id"] = self.currency_id.id
                    l["credit"] = round(l["credit"],2)
                    l["debit"] = round(l["debit"],2)
                l['move_id']=move.id
                aml_obj.create(l)
                l1 += 1

        else:

            for l in lines:
                l["credit"] = round(l["credit"],2)
                l["debit"] = round(l["debit"],2)
                if self.currency_id != self.company_id.currency_id: #Multi Currency
                    l["amount_currency"] = l["amount_currency"]
                    l["currency_id"] = self.currency_id.id
                    l["credit"] = round(l["credit"],2)
                    l["debit"] = round(l["debit"],2)
                l['move_id']=move.id
                aml_obj.create(l)
   

        return move
    
    def button_preview(self):
        if not self.id:
            raise UserError(_('You cannot data.'))
        else:
            self._check_invoice_balance()
            move_preview = self.env['account.move.preview'].search([('payment_id','=',self.id)])
            move_preview_line = self.env['account.move.preview.lines'].search([('payment_id','=',self.id)])
            
            if not move_preview:
                self.btn_compute_taxes()
                self._check_vat_balance()
                amount = self.amount * (self.payment_type in ('outbound', 'transfer') and 1 or -1)
                self.preview_payment_entry(amount)
            else:
                move_preview.unlink()
                move_preview_line.unlink()
                self.btn_compute_taxes()
                self._check_vat_balance()
                amount = self.amount * (self.payment_type in ('outbound', 'transfer') and 1 or -1)
                self.preview_payment_entry(amount)
        return {
            'name': _('Preview Journal Entries'),
            'view_type': 'form',
            'view_mode': 'tree',
            'res_model': 'account.move.preview.lines',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'target':"new",
            'context':"{'action_id':active_id}",
            'domain': [('payment_id', '=', self.id)],
        }

    # def action_draft(self):
    #     moves = self.mapped('move_line_ids.move_id')
    #     moves_posted = moves.filtered(lambda move: move.state == 'posted')
    #     if moves_posted:
    #         for move in moves_posted:
    #             move.button_draft()
    #             move.with_context(force_delete=True).unlink()
    #     else:
    #         for move in moves:
    #     #     raise UserError(_('Nothing : Journal and Unreconcile Already Draft'))
    #             move.with_context(force_delete=True).unlink()
    #     for pm in self.lines:
    #         pm.unlink()
    #     self.write({'state': 'draft', 'invoice_ids': [(6, 0, [])]})

    
    def action_draft(self):
        moves = self.mapped('move_line_ids.move_id')
        moves.filtered(lambda move: move.state == 'posted').button_draft()

        self.mapped('move_line_ids').unlink()
        # self._cr.execute("DELETE FROM account_move WHERE id=%s", (moves.id,))



        
        for pm in self.lines:
            pm.unlink()

        self.write({'state': 'draft', 'invoice_ids': [(6, 0, [])]})



    def _create_account_petty_received(self):
        if self.partner_type =="supplier":
            if self.pay_received == True:
                max_amount = self.env['account.petty.fund'].search([('id','=',self.fund_id.id)])
                amt=0.0
                fund_move = self.env["account.cash.move"].search([('fund_id','=',self.fund_id.id)])
                if self.fund_id.initial > 0:
                    amt += self.fund_id.initial
                for move in fund_move:
                    if move.state!="posted":
                        continue
                    if move.type=='in':
                        amt += move.amount
                    elif move.type=='out':
                        amt -= move.amount
                if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
                    currency_rate = self.currency_rate
                    amt += self.amount * currency_rate
                else:
                    amt += self.amount

                if amt < 0:
                    raise UserError(_('Petty cash fund exceeding the maximum rate defined.5'))
                if max_amount.max_amount >= amt:
                    payment = self.env['account.petty.received'].search([('payment_id','=',self.id)])
                    if not payment:
                        seq = 'petty.cash.received'
                        sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
                        sequence_id = sequence_id and sequence_id[0] or False
                        if sequence_id:
                            name = sequence_id.with_context(ir_sequence_date=self.payment_date).next_by_id()
                        else:
                            raise UserError(_('Please set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
                        vals = {
                            'name': name,
                            'date': self.payment_date,
                            'amount': self.amount,
                            'currency_id':self.currency_id.id,
                            'currency_rate':self.currency_rate,
                            'currency_rate_date':self.currency_rate_date,
                            'amount_total_signed': self.amount * self.currency_rate,
                            'obj.amount_total_company_signed': self.amount * self.currency_rate,
                            'obj.amount_untaxed_signed': self.amount * self.currency_rate,
                            'fund_id': self.fund_id.id,
                            'payment_id': self.id,
                            'state': 'draft'
                        }
                        pay = self.env['account.petty.received'].create(vals)
                elif max_amount.max_amount < amt:
                    raise UserError(_('Petty cash fund exceeding the maximum rate defined 6.'))
        return True



    @api.model
    def create(self, vals):
        # raise UserError(_('  %s    ') % (vals))
        account_payment = super(AccountPayment,self).create(vals)
        account_payment._pay_amount() #trigger for compute invoice total
        account_payment._create_account_petty_received()
        if vals.get('doc_no', _('New')) == _('New'):
            name = account_payment._set_sequence_doc()
            account_payment.update({'doc_no' : name})

        # raise UserError(_('  %s            %s  .') % ( name, account_payment['doc'],))

        for cash in account_payment.cash_moves:
            if cash.fund_id:
                max_amount = account_payment.env['account.petty.fund'].search([('id','=',cash.fund_id.id)])
                amt= account_payment._check_func(cash.fund_id,cash.amount,cash.type)


                if amt < 0:
                    raise UserError(_('Petty cash fund exceeding the maximum rate defined 7.'))
                if max_amount.max_amount < amt:
                    raise UserError(_('Petty cash fund exceeding the maximum rate defined 7.'))
        if account_payment.pay_received == True:
            amt=0.0
            max_amount = account_payment.env['account.petty.fund'].search([('id','=',account_payment.fund_id.id)])
            fund_move = account_payment.env["account.cash.move"].search([('fund_id','=',account_payment.fund_id.id)])
            if account_payment.fund_id.initial > 0:
                amt += account_payment.fund_id.initial
            for move in fund_move:
                if move.state!="posted":
                    continue
                if move.type=='in':
                    amt += move.amount
                elif move.type=='out':
                    amt -= move.amount
            if account_payment.currency_id and account_payment.company_id and account_payment.currency_id != account_payment.company_id.currency_id:
                currency_rate = account_payment.currency_rate
                amt += account_payment.amount * currency_rate
            else:
                amt += account_payment.amount

            if amt < 0:
                raise UserError(_('Petty cash fund exceeding the maximum rate defined 9.'))
            if max_amount.max_amount < amt:
                raise UserError(_('Petty cash fund exceeding the maximum rate defined 10.'))

        return account_payment



    
    def write(self, vals):
        res = super(AccountPayment, self.with_context(skip_account_move_synchronization=True)).write(vals)
        res = super().write(vals)
        invoice = False
        for pm in self:
            for line in pm.lines:
                invoice = line.invoice_id.id
            if 'vat_lines' in vals:
                editable = False
                if 'manual_vat' in vals:
                    editable = vals['manual_vat']
                else:
                    r = self.read(['manual_vat'])[0]
                    editable = r['manual_vat']
                if not editable and vals['vat_lines'] and not invoice:
                    raise UserError(_('You cannot edit VAT exept you are select "Manual VAT'))
            if 'wht_lines' in vals:
                editable = False
                if 'manual_wht' in vals:
                    editable = vals['manual_wht']
                else:
                    r = self.read(['manual_wht'])[0]
                    editable = r['manual_wht']
                if not editable and vals['wht_lines'] and not invoice:
                    raise UserError(_('You cannot edit VAT exept you are select "Manual VAT'))

            pm._create_account_petty_received()
            if 'lines' in vals:
                # raise UserError(_('amount_to_pay'))
                pm.btn_compute_taxes()
        return res


    def _get_move_display_name(self, show_ref=False):

        self.ensure_one()
        name = ''
        if self.state == 'draft':
            name += {
                'customer': _('Draft Invoice Payment'),
                'supplier': _('Draft Bill Payment'),
            }[self.partner_type]
            name += ' '
        if not self.name or self.name == '/':
            name += '(* %s)' % str(self.id)
        else:
            name += self.name
        # return name 
        return name + (show_ref and self.doc_no != self.name and ' (%)' % (self.doc_no)  or '')




    # # def name_get(self):
    # #     return [(payment.id, payment.name or payment.doc_no or _('Draft Payment')) for payment in self]


    @api.depends('name','doc_no', 'state')
    def name_get(self):
        result = []
        for payment in self:
            name = payment._get_move_display_name(show_ref=False)
            result.append((payment.id, name))
        return result


    @api.model
    def _name_search(self, name, args=None, operator='ilike', limit=100, name_get_uid=None):
        if operator == 'ilike':
            domain = ['|', '|',
                    ('name', 'ilike', name),
                    ('doc_no', 'ilike', name),
                    ('move_id', 'ilike', name)]
            return self._search(expression.AND([domain, args]), limit=limit, access_rights_uid=name_get_uid)

        return super()._name_search(name, args=args, operator=operator, limit=limit, name_get_uid=name_get_uid)

    def unlink(self):
        check = [(obj) for obj in self if obj.state not in ('draft')]
        if check and not self._context.get('force_reconcile'):
            raise UserError(_('You cannot delete. You must cancel only.'))
        else:
            return super(AccountPayment, self).unlink()

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super(AccountPayment, self).fields_view_get(view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        if self._context.get('menu_active',False):
            if res.get('toolbar',False):
                if res['toolbar'].get('print',False):
                    printlist = []
                    for ls in res['toolbar']['print']:
                        if ls.get('menu_active',False):
                            if self._context.get('menu_active',False) not in ls.get('menu_active','').split(','):
                                printlist.append(ls)
                        else:
                            printlist.append(ls)
                    res['toolbar']['print'] = printlist
        return res




    def create_print(self):
        # alias_domain = self.env['ir.config_parameter'].sudo().get_param('web.report.url')
        # for multi-company
        # company = self.env.user.company_id
        company = self.env.company
        alias_domain = company.jasperserv
        context = dict(self._context or {})
        active_ids = context.get('active_ids', []) or []
        parm = ','.join(map(str, active_ids)) 
        if active_ids == []:
            # active_id = context.get('active_id', []) or []
            # parm = ','.join(map(str, active_id)) 
            parm= str(self.id)
        if not alias_domain:
            # http://192.168.100.41:8080/jasperserver/flow.html?_flowId=viewReportFlow&j_acegi_security_check&j_username=jasperadmin&j_password=jasperadmin&&decorate=no&reportUnit=
            # where po.id = any( $P{IDS}::int[])
            raise UserError(_('alias_domain'))
        url = alias_domain + '/prod/account/payment_wht&IDS=%7B' + parm + '%7D&output=pdf'


        client_action = {'type': 'ir.actions.act_url',
                         'name': 'Purchase Order',
                         'target': 'current',
                         'url': url,
                         }
        # open_barcode = self.print_purchase_barcode(alias_domain,parm)
        return client_action

    @api.constrains('payment_method_line_id')
    def _check_payment_method_line_id(self):
        ''' Ensure the 'payment_method_line_id' field is not null.
        Can't be done using the regular 'required=True' because the field is a computed editable stored one.
        '''
        for pay in self:
            # raise ValidationError(_("check odoo15 %s === > %s ||| %s" % (str(pay.payment_method_line_id),str(pay),str(pay.payment_type),)))
            if not pay.payment_method_line_id:
                # raise ValidationError(_("Please define a payment method line on your payment."))
                # raise ValidationError(_("check odoo15 %s" % str(pay.payment_method_line_id)))
                # raise ValidationError(_("check odoo15 %s === > %s ||| %s" % (str(pay.payment_method_line_id),str(pay),str(pay.payment_type),)))
                x = 1
                
                
    @api.depends('available_payment_method_line_ids')
    def _compute_payment_method_line_id(self):
        ''' Compute the 'payment_method_line_id' field.
        This field is not computed in '_compute_payment_method_line_fields' because it's a stored editable one.
        '''
        # raise ValidationError(_("%s" % str(self.available_payment_method_line_ids)))
        for pay in self:
            available_payment_method_lines = pay.available_payment_method_line_ids
            
            
            
            # Select the first available one by default.
            pay.payment_method_line_id = pay.payment_method_line_id
            if pay.payment_method_line_id in available_payment_method_lines:
                pay.payment_method_line_id = pay.payment_method_line_id
            elif available_payment_method_lines:
                pay.payment_method_line_id = available_payment_method_lines[0]._origin
            # else:
                # pay.payment_method_line_id = False
            

    @api.depends('payment_type', 'journal_id', 'currency_id')
    def _compute_payment_method_line_fields(self):
        for pay in self:
            # raise ValidationError(_("a %s" % str(self.available_payment_method_line_ids)))
            pay.available_payment_method_line_ids = pay.journal_id._get_available_payment_method_lines(pay.payment_type)
            to_exclude = pay._get_payment_method_codes_to_exclude()
            if to_exclude:
                pay.available_payment_method_line_ids = pay.available_payment_method_line_ids.filtered(lambda x: x.code not in to_exclude)
            if pay.payment_method_line_id.id not in pay.available_payment_method_line_ids.ids:
                # In some cases, we could be linked to a payment method line that has been unlinked from the journal.
                # In such cases, we want to show it on the payment.
                pay.hide_payment_method_line = False
            else:
                pay.hide_payment_method_line = len(pay.available_payment_method_line_ids) == 1 and pay.available_payment_method_line_ids.code == 'manual'







    def _prepare_move_line_default_vals(self, write_off_line_vals=None):
        ''' Prepare the dictionary to create the default account.move.lines for the current payment.
        :param write_off_line_vals: Optional dictionary to create a write-off account.move.line easily containing:
            * amount:       The amount to be added to the counterpart amount.
            * name:         The label to set on the line.
            * account_id:   The account on which create the write-off.
        :return: A list of python dictionary to be passed to the account.move.line's 'create' method.
        '''
        self.ensure_one()
        write_off_line_vals = write_off_line_vals or {}

        # if not self.outstanding_account_id:
            # raise UserError(_(
                # "%s",
                # self.outstanding_account_id))
        if not self.outstanding_account_id:
            if self.payment_type == 'inbound':
                self.outstanding_account_id = (self.journal_id.company_id.account_journal_payment_debit_account_id)
            elif self.payment_type == 'outbound':
                self.outstanding_account_id = (self.journal_id.company_id.account_journal_payment_credit_account_id)
            else:
                self.outstanding_account_id = False
                
            # raise UserError(_("%s , ",self.outstanding_account_id,self.journal_id.company_id.account_journal_payment_credit_account_id))        

        # Compute amounts.
        write_off_amount_currency = write_off_line_vals.get('amount', 0.0)

        if self.payment_type == 'inbound':
            # Receive money.
            liquidity_amount_currency = self.amount
        elif self.payment_type == 'outbound':
            # Send money.
            liquidity_amount_currency = -self.amount
            write_off_amount_currency *= -1
        else:
            liquidity_amount_currency = write_off_amount_currency = 0.0

        write_off_balance = self.currency_id._convert(
            write_off_amount_currency,
            self.company_id.currency_id,
            self.company_id,
            self.date,
        )
        liquidity_balance = self.currency_id._convert(
            liquidity_amount_currency,
            self.company_id.currency_id,
            self.company_id,
            self.date,
        )
        counterpart_amount_currency = -liquidity_amount_currency - write_off_amount_currency
        counterpart_balance = -liquidity_balance - write_off_balance
        currency_id = self.currency_id.id

        if self.is_internal_transfer:
            if self.payment_type == 'inbound':
                liquidity_line_name = _('Transfer to %s', self.journal_id.name)
            else: # payment.payment_type == 'outbound':
                liquidity_line_name = _('Transfer from %s', self.journal_id.name)
        else:
            liquidity_line_name = self.payment_reference

        # Compute a default label to set on the journal items.

        payment_display_name = self._prepare_payment_display_name()

        default_line_name = self.env['account.move.line']._get_default_line_name(
            _("Internal Transfer") if self.is_internal_transfer else payment_display_name['%s-%s' % (self.payment_type, self.partner_type)],
            self.amount,
            self.currency_id,
            self.date,
            partner=self.partner_id,
        )

        line_vals_list = [
            # Liquidity line.
            {
                'name': liquidity_line_name or default_line_name,
                'date_maturity': self.date,
                'amount_currency': liquidity_amount_currency,
                'currency_id': currency_id,
                'debit': liquidity_balance if liquidity_balance > 0.0 else 0.0,
                'credit': -liquidity_balance if liquidity_balance < 0.0 else 0.0,
                'partner_id': self.partner_id.id,
                'account_id': self.outstanding_account_id.id,
            },
            # Receivable / Payable.
            {
                'name': self.payment_reference or default_line_name,
                'date_maturity': self.date,
                'amount_currency': counterpart_amount_currency,
                'currency_id': currency_id,
                'debit': counterpart_balance if counterpart_balance > 0.0 else 0.0,
                'credit': -counterpart_balance if counterpart_balance < 0.0 else 0.0,
                'partner_id': self.partner_id.id,
                'account_id': self.destination_account_id.id,
            },
        ]
        if not self.currency_id.is_zero(write_off_amount_currency):
            # Write-off line.
            line_vals_list.append({
                'name': write_off_line_vals.get('name') or default_line_name,
                'amount_currency': write_off_amount_currency,
                'currency_id': currency_id,
                'debit': write_off_balance if write_off_balance > 0.0 else 0.0,
                'credit': -write_off_balance if write_off_balance < 0.0 else 0.0,
                'partner_id': self.partner_id.id,
                'account_id': write_off_line_vals.get('account_id'),
            })
        return line_vals_list




class AccountPaymentMethodLine(models.Model):
    _inherit = "account.payment.method.line"



    payment_method_id = fields.Many2one(
        string='Payment Method',
        comodel_name='account.payment.method',
        domain="[]",
        required=True
    )