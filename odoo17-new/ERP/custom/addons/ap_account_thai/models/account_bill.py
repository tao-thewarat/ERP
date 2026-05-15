# -*- coding: utf-8 -*-
# Copyright (C) 2011 Almacom (Thailand) Ltd.
# All rights reserved.

import time
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.addons.ap_account_thai.models.num2word import num2word


class AccountBill(models.Model):
    _name="account.bill"
    _description="Bill Issues"
    _order = 'date desc, id desc'

    
    def _total(self):
        for bi in self:
            total=0.0
            for line in bi.lines:
                total+=line.amount
            bi.total = round(total,2)

    
    def _get_paid(self):
        for bill in self:
            paid=True
            if not bill.lines:
                paid=False
            for line in bill.lines:
                if not line.paid:
                    paid=False
                    break
            bill.paid=paid
            if paid:
                if bill.state !='cancelled':
                    bill.write({'state':'done'})

    
    def _get_bill_from_bill_line(self):
        self._cr.execute("""
            SELECT bill.id
              FROM account_bill bill, account_bill_line line
             WHERE line.bill_id = bill.id
               AND line.id IN %s
          GROUP BY bill.id
        """,(tuple(self.ids),)) 
        result = map(lambda x:x[0],self._cr.dictfetchall())
        return result

    
    def _get_remain_amount(self):
        remain_amount = 0.0
        for bill in self:
            for line in bill.lines:
                remain_amount += line.invoice_id.amount_residual
            bill.remain_amount = remain_amount

    @api.depends('remain_amount')
    def _get_amount_word(self):
        for obj in self:
            if obj.remain_amount >= 0:
                obj.amount_word = num2word(obj.remain_amount,l='th_TH')
                obj.amount_word_eng = num2word(obj.remain_amount,l='en_US')
            else:
                amount = obj.remain_amount * -1
                obj.amount_word = 'ติดลบ' + num2word(amount,l='th_TH')
                obj.amount_word_eng = 'minus' + num2word(amount,l='en_US')

    def _default_employee(self):
        return self.env.user.employee_id



    @api.depends('employee_id')
    def _get_info(self):
        for obj in self:
            obj.branch_id = obj.department_id = False
            if obj.employee_id:
                user = obj.employee_id.user_id
                if user and user.branch_ids:

                    branch_ids = user.branch_ids.filtered(lambda a: a.company_id == self.company_id)
                    obj.branch_id = branch_ids[0].id if branch_ids else False


    employee_id = fields.Many2one('hr.employee', 'Employee', index=True, default=lambda self: self.env.user.employee_id )
    branch_id = fields.Many2one('res.branch',string="Branch", readonly=False , compute= '_get_info' ,store=True)
    department_id = fields.Many2one('hr.department',string="Department", readonly=False , compute= '_get_info' ,store=True)


    bank_account_id = fields.Many2one('account.journal', string="Bank Account", index=True, required=False,domain=lambda self: self._get_jn_domain())
    bank_id = fields.Many2one('res.bank', string="Bank", index=True)
    branch = fields.Char(string='Branch')
    create_uid = fields.Many2one('res.users',readonly=False, index=True ,string="Create User", default=lambda self: self.env.user)
    write_uid = fields.Many2one('res.users',readonly=False, index=True ,string="Write User", default=lambda self: self.env.user)


    name = fields.Char(string="Bill No.", size=64, default='/', required=True , readonly=False, index=True,copy=False)
    type = fields.Selection([("out","Customer Bill"),("in","Supplier Bill")],string="Type" , default=lambda self: self._context.get("type"),required=True , readonly=False , index=True)
    partner_id = fields.Many2one("res.partner",string="Partner", required=True, readonly=False , index=True)
    #address_invoice_id = fields.Many2one("res.partner",string="Invoice Address" ,required=True)
    partner_invoice_id = fields.Many2one('res.partner', string='Invoice Address', readonly=False , index=True)
    currency_id = fields.Many2one("res.currency",string="Currency", default=lambda self: self.env.company.currency_id, required=True, readonly=False , index=True)
    date = fields.Date(string="Doc Date", default=lambda *a: time.strftime("%Y-%m-%d"), required=True, readonly=False , index=True)
    lines = fields.One2many("account.bill.line","bill_id",string="Bill Lines", readonly=False , copy=False)
    notes = fields.Text(string="Notes", readonly=False , states={'draft': [('readonly', False)]})
    date_collect = fields.Date(string="Collect Date" ,required=True, readonly=False , index=True)
    user_id =  fields.Many2one("res.users",string="User Responsible", default=lambda self: self.env.user, readonly=False , index=True)
 
    company_id = fields.Many2one('res.company',string='Company', default=lambda self: self.env.company.id, required=True, readonly=False , index=True)
    total = fields.Float(string="Total", compute="_total", readonly=False)
    paid = fields.Boolean(string="Paid", compute="_get_paid", readonly=False)
    amount_word =  fields.Char(string="Amount Word", readonly=False , compute= '_get_amount_word', states={'draft': [('readonly', False)]})
    amount_word_eng =  fields.Char(string="Amount Word Eng", readonly=False , compute= '_get_amount_word', states={'draft': [('readonly', False)]})
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('done', 'Done'),
        ('cancelled', 'Cancelled'),
        ], string='Status', readonly=False, copy=False, index=True, default='draft')
    remain_amount = fields.Float(string="Remain Amount", compute="_get_remain_amount", readonly=False)

    def _get_jn_domain(self):
        user = self.env.user
        if user.branch_ids:
            return [('type', '=', 'bank'), '|',('branch_id', '=', user.branch_id.id),('branch_id', 'in', user.branch_ids.ids)]
        else:
            return [('type', '=', 'bank'),('branch_id', '=', user.branch_id.id)]
    
    @api.onchange("bank_account_id")
    def onchange_bank_account(self):
        self.bank_id = self.bank_account_id.bank_id.id
        self.branch = self.bank_account_id.branch


    @api.onchange("bank_account_id")
    def onchange_bank_account(self):
        self.bank_id = self.bank_account_id.bank_id.id
        self.branch = self.bank_account_id.branch



    def _set_sequence(self):
        if not self:
           return
        type = self.type
        if type == 'in':
            seq='vendor.bill.issue'
        elif type == 'out':
            seq='customer.bill.issue'
        sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
        sequence_id = sequence_id or False
        if sequence_id:
            res = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
        else:
            raise UserError(_('Plase set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
        return res

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super(AccountBill, self).fields_view_get(view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        context = self._context
        _type = context and context.get("type")

        if _type and _type == 'out':
            if res.get("fields") and res.get("fields").get("partner_id"):
                res['fields']['partner_id']['string'] = _('Customer')
        elif _type and _type == 'in':
            if res.get("fields") and res.get("fields").get("partner_id"):
                res['fields']['partner_id']['string'] = _('Vendor')
        return res

    # @api.model
    # def copy(self):
    #     raise ValidationError(_('Invalid action !'), _('ระบบไม่อนุญาตให้ทำสำเนาได้'))

    @api.model
    def create(self, vals):
        account_bill = super(AccountBill,self).create(vals)
        account_bill.update_invoice_and_je(None)
        return account_bill

    
    def write(self, vals):
        del_bl_ids = []
        del_invoice_ids = []
        if self.state != 'cancel' and vals.get('lines'):
            del_bl_ids = [i[1] for i in vals.get('lines') if not i[2]]
            del_invoice_ids = [inv.invoice_id.id for inv in self.env["account.bill.line"].browse(del_bl_ids)] if del_bl_ids else []
        account_bill = super(AccountBill,self).write(vals)
        self.update_invoice_and_je(del_invoice_ids)
        return account_bill

    
    def unlink(self):
        # check = [(obj) for obj in self if obj.state not in ('draft') or (obj.name and obj.name != '/')]
        check = [(obj) for obj in self if obj.state not in ('draft')]

        if check:
            raise UserError(_('You cannot delete. You must cancel only.'))
        else:
            return super(AccountBill, self).unlink()

    def update_invoice_and_je(self,del_invoice_ids=[]):
        if del_invoice_ids:
            for inv in self.env["account.move"].browse(del_invoice_ids):
                inv.write({"date_due_bill_issue":None})
                for m in inv.line_ids:
                    if m.account_id.account_type not in ['asset_receivable','liability_payable']:
                        continue
                    m.write({"date_maturity": inv.invoice_date_due or False})
        else:
            for obj in self:
                date_collect = obj.date_collect
                for bl in obj.lines:
                    bl.invoice_id.write({"date_due_bill_issue":date_collect})
                    for m in bl.invoice_id.line_ids:
                        if m.account_id.account_type not in ['asset_receivable','liability_payable']:
                            continue
                        m.write({"date_maturity": date_collect})

    @api.onchange('partner_id')
    def onchange_partner(self):
        partner_id = self.partner_id and self.partner_id.id
        values = {}
        if not partner_id:
            return {}
        res=self.partner_id.address_get(['invoice'])
        values['partner_invoice_id'] = res and res["invoice"]
        self.update(values)

    def button_cancel(self):
        result = self.write({'state': 'cancelled'})
        del_bl_ids = [i.id for i in self.lines]
        del_invoice_ids = [inv.invoice_id.id for inv in self.env["account.bill.line"].browse(del_bl_ids)] if del_bl_ids else []
        self.update_invoice_and_je(del_invoice_ids)
        return result

    def button_confirm(self):
        number = self._set_sequence()
        if not "name" in self.name == "/":
            for invoice in self.lines:
                if invoice.invoice_id.currency_id != self.currency_id:
                    raise UserError(_('Currency does not match !'))
            self.write({'name':number})
            #seq_name = self.type =="out" and "bill.cust" or "bill.supp"
            #sequence_id = self.env['ir.sequence'].search([('code','=',seq_name)])
            #sequence_id = sequence_id and sequence_id[0] or False
            #if sequence_id:
                #res = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
        return self.write({'state': 'confirmed'})


class AccountBillLine(models.Model):
    _name="account.bill.line"

    
    def get_paid(self):
        for obj in self:
            paid=False
            if not obj.invoice_id:
                continue

            if obj.invoice_id.state=="paid":
                paid=True
            elif obj.invoice_id.state!="paid" and obj.invoice_id.type in ('in_refund','out_refund'):
                paid=False
            #if obj.invoice_id.type not in ('in_refund','out_refund'):
                #paid=obj.amount_payment>=obj.amount
            obj.paid = paid

    @api.depends('amount_payment')
    def _get_amount_payment(self):
        for obj in self:
            amt=0.0
            for pmt_line in obj.payment_lines:
                if pmt_line.pmt_id.state=="posted":
                    amt+=pmt_line.amount
            obj.amount_payment = amt

    @api.depends('date')
    def _get_date(self):
        for obj in self:
            date=False

            #if invoice get date from invoice
            invoice=obj.invoice_id
            if invoice:
                date=invoice.invoice_date
            ml= obj.move_line_id
            if ml:
                date=ml.date_created #XXX
            obj.date = date

    @api.depends('due_date')
    def _get_due(self):
        for obj in self:
            date=False

            #if invoice get date from invoice
            invoice=obj.invoice_id
            if invoice:
                date=invoice.date_due
            ml= obj.move_line_id
            if ml:
                date=ml.date_maturity #XXX
            obj.due_date = date

    @api.depends('ref')
    def _get_ref(self):
        for obj in self:
            ref=''

            #if invoice get date from invoice
            invoice=obj.invoice_id
            if invoice:
                ref=invoice.reference or invoice.internal_number #TODO : correct reference for each type

            ml= obj.move_line_id
            if ml:
                ref=ml.ref
            #{{{ copy to ac_honda
            if not ref:
                ref = obj.name
            #}}}

            obj.ref=ref

    @api.depends('residual')
    def _get_residual(self):
        for obj in self:
            residual=0.0

            #if invoice get date from invoice
            invoice=obj.invoice_id
            if invoice:
                residual=invoice.amount_residual

            ml= obj.move_line_id
            if ml:
                residual=abs(ml.debit-ml.credit)

            obj.residual=residual

    @api.depends('amount_unbill')
    def _get_unbill(self):
        for obj in self:
            amount = obj.amount

            """
            cr.execute('''select l.amount
                from account_payment p,account_payment_line l
                where p.id=l.pmt_id and l.bill_line_id=%s and p.state='done' ''',(obj.id,))
            res = cr.fetchone()
            if res:
                amount -=res[0]
            """

            ml = obj.move_line_id
            if ml:
                sign= obj.bill_id.type=='out' and -1 or 1
                amount = ml.amount_remain *sign

            elif obj.invoice_id:
                amount = obj.invoice_id.amount_unbill

            obj.amount_unbill=amount

    @api.depends('amount_total')
    def _get_total(self):
        for obj in self:
            amount = 0.0
            if obj.move_line_id:
                amount = self.onchange_move_line([],obj.move_line_id.id,obj.bill_id.type,full=True)['value']['amount']
            elif obj.invoice_id:
                amount = obj.invoice_id.amount_total
            obj.amount_total = amount

    @api.depends('invoice_id', 'tax_ids', 'amount')
    def _compute_amount(self):
        for line in self:
            taxes = line.tax_ids.compute_all(line.amount_unbill, line.invoice_id.currency_id, 1)
            line.update({
                'amount_tax': sum(t.get('amount', 0.0) for t in taxes.get('taxes', [])),
            })

    bill_id =  fields.Many2one("account.bill",string="Bill Issue",required=True,ondelete="cascade",index=True)
    invoice_id = fields.Many2one("account.move",string="Invoice",ondelete="cascade",index=True)
    date = fields.Date(string='Date',index=True)
    date_due = fields.Date(string='Date Due',index=True)
    ref = fields.Char(size=64,string='Ref')
    residual = fields.Float(string='Residual')
    amount_total = fields.Float(string="Total Amount")
    amount_unbill = fields.Float(string='Unbill')
    amount = fields.Float(string="Bill Amount",required=True)
    paid = fields.Boolean(string="Paid", compute='get_paid')
    payment_lines = fields.One2many("account.payment.line","bill_line_id",string="Payments",readonly=False)
        # ==== Tax fields ====
    tax_ids = fields.Many2many('account.tax', string='Taxes', help="Taxes that apply on the base amount")
    amount_tax = fields.Float(compute='_compute_amount', string='Amount Tax', readonly=False, store=True)
    amount_payment = fields.Float(string="Amount of Payments")
    move_line_id = fields.Many2one("account.move.line",string="Journal Item",index=True)
    account_id = fields.Many2one("account.account",string="Account",domain=[('deprecated', '=', False)],index=True)
    company_id = fields.Many2one('res.company', related='bill_id.company_id', string='Company', store=True, readonly=False, default=lambda self: self.env.company)
    currency_id = fields.Many2one("res.currency", related="company_id.currency_id", string="Currency", required=True, readonly=False , index=True)

    #TODO: Billing for partial payment
    def onchange_move_line(self,ml_id,type,full=False):
        if not ml_id:
            return {}
        ml=self.env["account.move.line"].browse(ml_id)

        if full:
            amount = (ml.debit -ml.credit)
        else:
            amount = ml.amount_remain

        #in Supplier bill
        #out customer bill
        sign= type=='in' and -1 or 1

        vals={
            "account_id": ml.account_id.id,
            "amount":amount*sign,
        }
        return {"value": vals}

    def name_get(self):
        vals=[]
        for obj in self:
            vals.append((obj.id,obj.bill_id.name))
        return vals

    @api.onchange("invoice_id")
    def onchange_invoice(self,inv_id,currency_id = None):
        if not inv_id:
            return {}
        inv=self.env["account.move"].browse(inv_id)
        amount = inv.type in ('out_refund','in_refund')  and -inv.amount_residual or inv.amount_residual  
        destination_account_id = inv.mapped('line_ids.account_id').filtered( lambda account: account.account_type in ('asset_receivable', 'liability_payable'))[0]
        if not self.currency_id:
            if currency_id  !=  inv.currency_id:
                invoice_currency_id = inv.currency_id.with_context(date=inv.invoice_date,type =inv.type,rate = inv.currency_rate)
                amount = invoice_currency_id.compute(inv.type in ('out_refund','in_refund')  and -inv.amount_residual or inv.amount_residual,currency_id)
        else:
            invoice_currency_id = inv.currency_id.with_context(date=inv.invoice_date,type =inv.type,rate = inv.currency_rate)
            amount = invoice_currency_id.compute(inv.type in ('out_refund','in_refund')  and -inv.amount_residual or inv.amount_residual,self.currency_id)
        vals={
            "amount_total": inv.type in ('out_refund','in_refund')  and -inv.amount_total or inv.amount_total,
            # "amount_unbill": inv.type in ('out_refund','in_refund')  and -inv.after_discount or inv.after_discount,
            "amount_unbill": inv.type in ('out_refund','in_refund')  and -inv.amount_total or inv.amount_total,
            #"amount": inv.type in ('out_refund','in_refund')  and -inv.amount_unbill or inv.amount_unbill,
            #"amount": inv.amount_total,
            #"amount": inv.type in ('out_refund','in_refund')  and -inv.residual or inv.residual,
            "amount":amount,
            "account_id":  destination_account_id and destination_account_id.id or False,
            "move_line_id": False, #FIXME : use journal entry for both (has invoice and no invoice)
            "ref": inv.invoice_name,
            "date": inv.invoice_date,
            "date_due": inv.invoice_date_due,
            "currency_id": currency_id and currency_id.id or False,
        }
        return {"value": vals}

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4
