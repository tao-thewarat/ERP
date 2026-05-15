# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError

import time

class AccountPaymentLine(models.Model):
    _name = 'account.payment.line'
    _description = 'Payment Lines'

    
    payment_id = fields.Many2one('account.payment', ondelete='cascade')
    name = fields.Char(string='Description') # เพิ่มฟิลด์นี้เข้าไป
    
    # เชื่อมกับ Invoice (Optional - ไม่จำเป็นต้องใส่ก็ได้ถ้าคีย์ manual)
    move_id = fields.Many2one(
        'account.move', 
        string='Invoice',
        domain="[('partner_id', '=', parent.partner_id), ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial'))]"
    )

    currency_rate = fields.Float(
        string='Invoice Rate', 
        digits="Manual Currency",
        compute='_compute_invoice_data',
        store=True,
        readonly=False,  # ให้ User แก้ไขเองได้ถ้าต้องการ
        precompute=True,
        help="The rate from the selected invoice or manually entered."
    )
    fwd_rate = fields.Float(
        digits="Manual Currency",
        string='Payment Rate', 
        tracking=True,
        help="Set new currency rate to apply on the invoice\n."
        "This rate will be taken in order to convert amounts between the "
        "currency on the purchase order and last currency",
    )



    total_company_currency = fields.Monetary(
        string='To Pay (THB)',
        compute="_compute_total_company_currency", currency_field="company_currency_id"
    )
    total_company_fwd_currency = fields.Monetary(
        string='Total (THB)',
        compute="_compute_total_company_currency", currency_field="company_currency_id"
    )

    # ฟิลด์สำหรับคำนวณกำไรขาดทุน
    exchange_gain_loss = fields.Monetary(
        string='Gain/Loss',
        compute='_compute_total_company_currency',
        currency_field='company_currency_id',
        help="Positive = Gain, Negative = Loss"
    )
    # ฟิลด์ข้อมูลรายการ
    description = fields.Char(string='Description', required=True)
    # # amount_original = fields.Monetary(string='Original Amount', readonly=True)
    # # amount_residual = fields.Monetary(string='Amount Due', readonly=True)
    # # amount_to_pay = fields.Monetary(string='Amount to Pay', required=True)
    
    amount_original = fields.Monetary(
        string='Original Amount',
        compute='_compute_invoice_data',
        store=True,
        readonly=True
    )
    amount_residual = fields.Monetary(
        string='Amount Due',
        compute='_compute_invoice_data',
        store=True,
        readonly=True
    )
    amount_to_pay = fields.Monetary(
        string='Amount to Pay',
        compute='_compute_invoice_data',
        store=True,
        readonly=False, # อนุญาตให้แก้ไขยอดที่จะจ่ายจริงได้
        precompute=True # ช่วยให้ค่าแสดงผลทันทีตอนเลือก move_id ในโหมด Draft
    )



    currency_id = fields.Many2one(related='payment_id.currency_id')
    company_currency_id = fields.Many2one(
        related='payment_id.company_currency_id',
        string='Company Currency'
    )




    @api.depends('move_id')
    def _compute_invoice_data(self):
        for line in self:
            line.currency_rate = 1.0
            if line.move_id:
                # ดึงค่าจาก Invoice (Account Move)
                line.amount_original = line.move_id.amount_total
                line.amount_residual = line.move_id.amount_residual
                
                # Default ยอดที่จะจ่าย ให้เท่ากับยอดค้างชำระก่อน
                # แต่ถ้ามีการคีย์ค่าไว้แล้ว (และไม่ใช่การเปลี่ยน move_id ใหม่) อาจจะเช็คเงื่อนไขเพิ่มได้
                line.amount_to_pay = line.move_id.amount_residual
            else:
                line.amount_original = 0.0
                line.amount_residual = 0.0
                line.amount_to_pay = 0.0

            # ดึงค่าจาก manual_currency_rate ของ Invoice มาเป็นค่าเริ่มต้น
            if line.move_id and line.move_id.manual_currency_rate:
                rec = line.move_id
                if rec.manual_currency:
                    rate = (
                        rec.manual_currency_rate
                        if rec.type_currency == "inverse_company_rate"
                        else (1.0 / rec.manual_currency_rate)
                    )
                    line.currency_rate = rate


    @api.onchange('account_id')
    def _onchange_account_id(self):
        # ตรวจสอบว่ามีการเลือก account_id และยังไม่มีการพิมพ์ name เอง
        if self.account_id:
            # ดึงชื่อบัญชี (Account Name) มาใส่ในฟิลด์ name
            # เพื่อให้ใน Journal Items แสดง Label ตามชื่อบัญชีนั้นๆ
            self.name = self.account_id.name


    @api.onchange('move_id')
    def _onchange_move_id(self):
        if self.move_id:
            self.description = self.move_id.name
            self.amount_original = self.move_id.amount_total
            self.amount_residual = self.move_id.amount_residual
            self.amount_to_pay = self.move_id.amount_residual
            # ดึง Rate จาก Invoice มาตั้งต้นให้
            self.currency_rate = self.move_id and self.move_id.manual_currency_rate or 1.00


    @api.depends('amount_to_pay', 'currency_rate', 'fwd_rate', 'move_id.type_currency')
    def _compute_total_company_currency(self):
        """Convert total currency to company currency"""
        for rec in self:
            # check manual currency
            total_company_currency = total_company_fwd_currency = gain_loss = 0.0
            pay = rec.payment_id
            if rec.move_id.manual_currency:
                rate = (
                    rec.fwd_rate
                    if rec.move_id.type_currency == "inverse_company_rate"
                    else (1.0 / rec.fwd_rate)
                )
                total_company_fwd_currency = rec.amount_to_pay * rate
                total_company_currency = rec.amount_to_pay * rec.currency_rate
            # default rate currency
            else:
                total_company_fwd_currency = pay.currency_id._convert(
                    rec.amount_to_pay,
                    pay.company_currency_id,
                    pay.company_id,
                    fields.Date.today(),
                )
                total_company_currency = rec.amount_to_pay


            rec.total_company_currency = rec.company_currency_id.round(total_company_currency)
            rec.total_company_fwd_currency = rec.company_currency_id.round(total_company_fwd_currency)
            rec.exchange_gain_loss = rec.company_currency_id.round(total_company_currency - total_company_fwd_currency)





















    # # # @api.depends('invoice_id','currency_id')
    # # # def _get_total(self):
    # # #     for rec in self:
    # # #         amount = amount_untax = 0.0
    # # #         inv = rec.invoice_id
    # # #         if inv:
    # # #             amount_untax = inv.type in ('out_refund','in_refund')  and -inv.amount_untaxed or inv.amount_untaxed
    # # #             amount = inv.type in ('out_refund','in_refund')  and -inv.amount_total or inv.amount_total
    # # #             if rec.currency_id != inv.currency_id:
    # # #                 invoice_currency_id = inv.currency_id.with_context(date=inv.invoice_date,type =inv.type,rate = inv.currency_rate)
    # # #                 if inv.currency_rate_invert not in [0,1]: 
    # # #                     amount_untax = invoice_currency_id._convert(inv.amount_untaxed if inv.type not in ['out_refund','in_refund'] else - inv.amount_untaxed, rec.currency_id, inv.company_id, inv.invoice_date,inv.currency_rate_invert, round=True)  
    # # #                     amount = invoice_currency_id._convert(inv.amount_total if inv.type not in ['out_refund','in_refund'] else - inv.amount_total, rec.currency_id, inv.company_id, inv.invoice_date,inv.currency_rate_invert, round=True)                   
    # # #                 # amount = invoice_currency_id.compute(inv.amount_total if inv.type not in ['out_refund','in_refund'] else - inv.amount_total, rec.currency_id)
    # # #         rec.amount_untaxed = amount_untax
    # # #         rec.amount_total = amount

    
    # # # @api.depends('invoice_id','currency_id')
    # # # def _get_remain(self):
    # # #     for rec in self:
    # # #         amount = 0.0
    # # #         inv = rec.invoice_id
    # # #         if inv:
    # # #             # amount = inv.type in ('out_refund','in_refund')  and -inv.amount_residual or inv.amount_residual
    # # #             amount = inv.amount_residual
    # # #             if rec.currency_id !=  inv.currency_id:
    # # #                 invoice_currency_id = inv.currency_id.with_context(date=inv.invoice_date,type =inv.type,rate = inv.currency_rate)
    # # #                 if inv.currency_rate_invert not in [0,1]: 
    # # #                     # amount = invoice_currency_id.compute(inv.type in ('out_refund','in_refund')  and -inv.amount_residual or inv.amount_residual, rec.currency_id)
    # # #                     amount = invoice_currency_id._convert(inv.amount_residual if inv.type not in ['out_refund','in_refund'] else - inv.amount_residual, rec.currency_id, inv.company_id, inv.invoice_date,inv.currency_rate_invert, round=True)   
    # # #         rec.amount_remain = amount
    # # #         # # rec.amount = amount
    # # # # # # @api.depends('amount')
    # # # # # # def _get_untaxed(self):
    # # # # # #     for rec in self:
    # # # # # #         amount = rec.amount
    # # # # # #         inv = rec.invoice_id

    # # # # # #         if inv:
    # # # # # #             inv_line = inv.invoice
    # # # # # #             taxes = inv_line.tax_ids.compute_all(amount, inv.currency_id, 1, product=None, partner=inv.partner_id)
    # # # # # #             amount = taxes['total_excluded']
    # # # # # #         rec.amount_total= amount


    # # # invoice_id = fields.Many2one('account.move', string='Invoice', ondelete='cascade', index=True)
    # # # payment_id = fields.Many2one('account.payment', string='Payment', readonly=True, ondelete='cascade', index=True)
    # # # bill_line_id = fields.Many2one('account.bill.line', string='Bill Line', ondelete='cascade', index=True)
    # # # # for multi-company
    # # # # currency_id = fields.Many2one('res.currency', string='Currency', required=True, default=lambda self: self.env.user.company_id.currency_id,index=True)
    # # # currency_id = fields.Many2one('res.currency', string='Currency', required=True, default=lambda self: self.env.company.currency_id,index=True)
    # # # account_id = fields.Many2one('account.account', string='Account', domain=[('deprecated', '=', False)],index=True)


    # # # # amount_untaxed = fields.Monetary(string='Untaxed Amount',
    # # # #     store=True, readonly=True, compute='_get_untaxed', tracking=5)
    # # # # amount_untaxed = fields.Monetary(related = "invoice_id.amount_untaxed", string="Untaxed Amount")

    # # # amount_untaxed = fields.Monetary(string='Untaxed Amount',
    # # #     store=True, readonly=True, compute='_get_total', tracking=5)
    # # # amount_total = fields.Monetary(string='Total Amount',
    # # #     store=True, readonly=True, compute='_get_total', tracking=5)
    # # # amount_remain = fields.Monetary(string='Remain. Amount',
    # # #     store=True, readonly=True, compute='_get_remain', tracking=5)
    # # # amount = fields.Monetary(string='Pay Amount')
    # # # partner_id = fields.Many2one('res.partner', string='Partner', index=True)
    # # # state = fields.Selection(related='payment_id.state', string='State', selection=[('draft', 'Draft'), ('posted', 'Posted'), ('sent', 'Sent'), ('reconciled', 'Reconciled')], readonly=True, store=True,index=True)

    # # # branch_id = fields.Many2one('res.branch', string="Branch")
    # # # department_id = fields.Many2one('hr.department',  string="Department")
    # # # project_id = fields.Many2one('project.project')
    # # # # budget_id = fields.Many2one('bill.quantity', string="Budget")
    # # # account_analytic_id = fields.Many2one('account.analytic.account',string='Analytic Account')





    # # # @api.onchange("invoice_id")
    # # # def onchange_invoice(self,inv_id=None,currency_id = None):
    # # #     if not inv_id:
    # # #         return {}
    # # #     #model = self.env[self._context.get('active_model')].browse(self._context.get('active_id', False))
    # # #     inv=self.env["account.move"].browse(inv_id)
    # # #     amount = inv.type in ('out_refund','in_refund')  and -inv.amount_residual or inv.amount_residual
    # # #     # if not self.currency_id:
    # # #     #     if self._context.get('active_model') == 'account.payment':
    # # #     #         if currency_id  !=  inv.currency_id:
    # # #     #             invoice_currency_id = inv.currency_id.with_context(date=inv.invoice_date,type =inv.type,rate = inv.currency_rate)
    # # #     #             amount = invoice_currency_id.compute(inv.type in ('out_refund','in_refund')  and -inv.amount_residual or inv.amount_residual,currency_id)
    # # #     # else:
    # # #     #     invoice_currency_id = inv.currency_id.with_context(date=inv.invoice_date,type =inv.type,rate = inv.currency_rate)
    # # #     #     amount = invoice_currency_id.compute(inv.type in ('out_refund','in_refund')  and -inv.amount_residual or inv.amount_residual,self.currency_id)
    # # #     # account_ids = inv.line_ids.filtered(lambda line: line.account_id.user_type_id.type in ('receivable', 'payable'))

    # # #     vals={
    # # #         "amount": amount,
    # # #         # "account_id": account_ids and account_ids[0].id  ,
    # # #         # "move_line_id": False, #FIXME : use journal entry for both (has invoice and no invoice)
    # # #         # "ref": inv.name,
    # # #         # "date": inv.invoice_date,
    # # #         # "date_due": inv.invoice_date_due,
    # # #         "currency_id": currency_id and currency_id.id or False,
    # # #         "branch_id": inv.branch_id and inv.branch_id.id or False,
    # # #         "department_id": inv.department_id and inv.department_id.id or False,
    # # #         "project_id": inv.project_id and inv.project_id.id or False,
    # # #     }
    # # #     return {"value": vals}

    # # # @api.model
    # # # def create(self, vals):
    # # #     account_payment = super(AccountPaymentLine,self).create(vals)
    # # #     for obj in account_payment:
    # # #         obj.sub_lines.unlink()
    # # #         self._create_sub_lines(obj)
    # # #     return account_payment

    
    # # # def unlink(self):
    # # #     for obj in self:
    # # #         obj.sub_lines.unlink()
    # # #     return super(AccountPaymentLine, self).unlink()

    
    # # # def write(self, vals):
    # # #     res = super(AccountPaymentLine, self).write(vals)
    # # #     for obj in self:
    # # #         if abs(obj.amount) > obj.amount_remain :
    # # #             raise ValidationError('Pay Amount : %s is greater than Remain Amount : %s' % (obj.amount,obj.amount_remain))
    # # #         obj.sub_lines.unlink()
    # # #         self._create_sub_lines(obj)
    # # #     return res

class AccountPaymentCounterpart(models.Model):
    _name = 'account.payment.counterpart'
    _description = 'Payment Counterpart Lines'

    payment_id = fields.Many2one('account.payment', string='Payment')
    account_id = fields.Many2one('account.account', string='Account', required=True)
    partner_id = fields.Many2one('res.partner', string='Partner')
    name = fields.Char(string='Description', required=True)
    wht_tax_id = fields.Many2one(
        comodel_name="account.withholding.tax",
        string="Withholding Tax",
        help="Optional hidden field to keep wht_tax. Useful for case 1 tax only",

    )
    tax_base_amount = fields.Monetary(
        string="Withholding Base",
        help="Based amount for the tax amount",
    )
    # ให้ User กรอกช่องนี้ช่องเดียว
    amount = fields.Monetary(string='Amount', help="Positive for increase, negative for decrease")
    
    # สำหรับรองรับ Multi-currency (ถ้ามี)
    amount_currency = fields.Monetary(string='Amount Currency')
    currency_id = fields.Many2one('res.currency', string='Currency', default=lambda self: self.env.company.currency_id)
    company_id = fields.Many2one('res.company', related='payment_id.company_id')
    analytic_distribution = fields.Json(
            string='Analytic',
            compute='_compute_analytic_distribution',
            store=True,
            readonly=False
        )

    def _onchange_account_id(self):
        # 1. เช็คว่ามีการเลือกบัญชี (account_id)
        # 2. เช็คว่าฟิลด์ name ยังไม่มีค่า (not self.name)
        if self.account_id and not self.name:
            self.name = self.account_id.name

    @api.depends('account_id')
    def _compute_analytic_distribution(self):
        for record in self:
            # หากยังไม่มีค่า ให้เป็นช่องว่างไว้ก่อน หรือดึงค่า Default มาใส่
            if not record.analytic_distribution:
                record.analytic_distribution = {}