# -*- coding: utf-8 -*-
import time

from odoo import api, fields, models, _
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT
from odoo.exceptions import UserError, RedirectWarning, ValidationError
from odoo.addons.ac_account_thai.models.num2word import num2word
from odoo.tools import float_is_zero, float_compare, pycompat
from datetime import *
from odoo.tools.safe_eval import safe_eval

TYPE2JOURNAL = {
    # invoice
    'out_invoice': 'sale',
    'in_invoice': 'purchase',
    # credit note
    'out_refund': 'sale',
    'in_refund': 'purchase',
    # debit note
    'out_charge': 'sale',
    'in_charge': 'purchase',
    # deposit
    'out_deposit': 'sale',
    'in_deposit': 'purchase',
    # cash
    'out_cash':'sale',
    'in_cash':'purchase',
}

# mapping invoice type to refund type
TYPE2REFUND = {
    'out_invoice': 'out_refund',        # Customer Invoice  --> Customer Credit Note
    'in_invoice': 'in_refund',          # Vendor Bill       --> Vendor Credit Note
    'out_deposit': 'out_refund',
    'in_deposit': 'in_refund',
    'out_cash':'out_refund',
    'in_cash':'in_refund',
    #'out_refund': 'out_invoice',       # not allow to refund from customer credit note
    #'in_refund': 'in_invoice',         # not allow to refund from vendor credit note
}

TYPE2CHARGE = {
    'out_invoice': 'out_charge',        # Customer Invoice  -- > Customer Debit Note
    'in_invoice': 'in_charge',          # Vendor Bill       --> Vendor Debit Note
}

MAGIC_COLUMNS = ('id', 'create_uid', 'create_date', 'write_uid', 'write_date')


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    @api.multi
    def _prepare_invoice(self):
        """
        Prepare the dict of values to create the new invoice for a sales order. This method may be
        overridden to implement custom invoice generation (making sure to call super() to establish
        a clean extension chain).
        """
        self.ensure_one()
        journal_id = self.env['account.invoice'].default_get(['journal_id'])['journal_id']

        journal_id = None
        company = self.env.user.company_id
        if company:
            journal_id = company.customer_invoice_journal_id

        if not journal_id:
            raise UserError(_('Please define an accounting sale journal for this company.'))
        invoice_vals = {
            'name': self.client_order_ref or '',
            'origin': self.name,
            'type': 'out_invoice',
            'account_id': self.partner_invoice_id.property_account_receivable_id.id,
            'partner_id': self.partner_invoice_id.id,
            'partner_shipping_id': self.partner_shipping_id.id,
            'journal_id': journal_id.id,
            'currency_id': self.pricelist_id.currency_id.id,
            'comment': self.note,
            'payment_term_id': self.payment_term_id.id,
            'fiscal_position_id': self.fiscal_position_id.id or self.partner_invoice_id.property_account_position_id.id,
            'company_id': self.company_id.id,
            'user_id': self.user_id and self.user_id.id,
            'team_id': self.team_id.id,

            'project_id': self.project_id and self.project_id.id,
            'department_id': self.department_id and self.department_id.id
  
        }
        return invoice_vals




class AccountInvoice(models.Model):
    _inherit="account.invoice"
    _order = 'date_invoice desc, id desc'

    # kitcle ###################################3
    @api.model
    def default_get(self, default_fields):
        """ Compute default partner_bank_id field for 'out_invoice' type,
        using the default values computed for the other fields.
        """
        res = super(AccountInvoice, self).default_get(default_fields)

        if not res.get('type', False) == 'out_invoice' or not 'company_id' in res:
            return res

        company = self.env['res.company'].browse(res['company_id'])
        journal_id = False
        if company:
            # invoice
            if inv_type == 'out_invoice':
                journal_id = company.customer_invoice_journal_id
                res['journal_id'] = journal_id
            elif inv_type == 'in_invoice':
                journal_id = company.vendor_bill_journal_id
            
            # credit note
            elif inv_type == 'out_refund':
                journal_id = company.customer_credit_note_journal_id
            elif inv_type == 'in_refund':
                journal_id = company.vendor_credit_note_journal_id
            
            # debit note
            elif inv_type == 'out_charge':
                journal_id = company.customer_debit_note_journal_id
            elif inv_type == 'in_charge':
                journal_id = company.vendor_debit_note_journal_id
            
            # deposit
            elif inv_type == 'out_deposit':
                journal_id = company.customer_deposit_journal_id
            elif inv_type == 'in_deposit':
                journal_id = company.vendor_deposit_journal_id
            
            # cash
            elif inv_type == 'out_cash':
                journal_id = company.customer_cash_journal_id
            elif inv_type == 'in_cash':
                journal_id = company.vendor_cash_journal_id
            else:
                journal_id = False

        # if company.partner_id:
        #     partner_bank_result = self.env['res.partner.bank'].search([('partner_id', '=', company.partner_id.id)],
        #                                                               limit=1)
        #     if partner_bank_result:
        #         res['partner_bank_id'] = partner_bank_result.id
        return res

    @api.multi
    @api.depends('invoice_line_ids.price_subtotal', 'tax_line_ids.amount', 'currency_id', 'company_id', 'date_invoice', 'type', 'vat_lines.amount', 'wht_lines.amount','amount_discount')
    def _compute_amount(self):
        for inv in self:
            amount_untaxed = sum(line.price_subtotal for line in inv.invoice_line_ids)
            amount_subtotal = sum(line.price_subtotal for line in inv.invoice_line_ids)
            inv.amount_untaxed = amount_untaxed
            tax_total = 0.0
            amount_tax = 0.0
            for vat in inv.vat_lines:
                if vat.tax_total and vat.tax_total !=0.0:
                    tax_total = vat.tax_total - vat.amount
                amount_tax += vat.amount + tax_total
            sign = inv.type in ['in_refund', 'out_refund'] and -1 or 1
            inv.amount_tax = amount_tax * sign #sum(line.amount for line in inv.vat_lines)
            inv.amount_wht = sum(line.amount for line in inv.wht_lines) * sign
            if inv.type not in ["in_deposit","out_deposit"]:
                if inv.deposit_line:
                    inv.amount_total = ((inv.amount_untaxed- sum([(l.amount or 0) for l in inv.deposit_line])) - inv.amount_discount) + (inv.amount_tax) - (inv.amount_wht)
                else:
                    inv.amount_total = (inv.amount_untaxed -inv.amount_discount)+ (inv.amount_tax) - (inv.amount_wht)
            else:
                inv.amount_total = (inv.amount_untaxed + inv.amount_tax) - inv.amount_wht
            amount_total_company_signed = inv.amount_total
            amount_untaxed_signed = inv.amount_untaxed
            if inv.currency_id and inv.company_id and inv.currency_id != inv.company_id.currency_id:
                currency_id = inv.currency_id.with_context(date=inv.date_invoice,type=inv.type,rate = inv.currency_rate)
                amount_total_company_signed =  currency_id.compute(inv.amount_total, inv.company_id.currency_id)
                amount_untaxed_signed = currency_id.compute(inv.amount_untaxed, inv.company_id.currency_id)
            inv.amount_total_company_signed = amount_total_company_signed * sign
            inv.amount_total_signed = inv.amount_total * sign
            inv.amount_untaxed_signed = amount_untaxed_signed * sign
            inv.amount_subtotal = ((amount_subtotal-inv.amount_discount)- sum([(l.amount or 0) for l in inv.deposit_line]))

    @api.model
    def _default_journal(self):
        if self._context.get('default_journal_id', False):
            return self.env['account.journal'].browse(self._context.get('default_journal_id'))
        inv_type = self._context.get('type')
        journal_id = None
        company = self.env.user.company_id
        if company:
            # invoice
            if inv_type == 'out_invoice':
                journal_id = company.customer_invoice_journal_id
            elif inv_type == 'in_invoice':
                journal_id = company.vendor_bill_journal_id

            # credit note
            elif inv_type == 'out_refund':
                journal_id = company.customer_credit_note_journal_id
            elif inv_type == 'in_refund':
                journal_id = company.vendor_credit_note_journal_id

            # debit note
            elif inv_type == 'out_charge':
                journal_id = company.customer_debit_note_journal_id
            elif inv_type == 'in_charge':
                journal_id = company.vendor_debit_note_journal_id

            # deposit
            elif inv_type == 'out_deposit':
                journal_id = company.customer_deposit_journal_id
            elif inv_type == 'in_deposit':
                journal_id = company.vendor_deposit_journal_id

            # cash
            elif inv_type == 'out_cash':
                journal_id = company.customer_cash_journal_id
            elif inv_type == 'in_cash':
                journal_id = company.vendor_cash_journal_id
            else:
                journal_id = False

        return journal_id

    @api.multi
    def get_deposit(self):
        for obj in self:
            model_deposit_line = self.env["account.deposit.line"]
            deposit_ids = model_deposit_line.search([('deposit_id','=',obj.id)])
            remain = sum(i.amount for i in model_deposit_line.browse(deposit_ids.ids))
            amount_deposit_line_total = sum((d.amount or 0.00) for d in obj.deposit_line)
            amount_deposit_remain = obj.amount_untaxed - remain if obj.type in ["in_deposit","out_deposit"] else 0
            amount_deposit = amount_deposit_line_total
            obj.amount_deposit_remain = amount_deposit_remain
            obj.amount_deposit = amount_deposit
            obj.amount_deposit_txt = '(%s)%s'%(obj.amount_deposit,obj.currency_id.symbol)
            obj.write({"is_amount_deposit_remain":bool(amount_deposit_remain)})
            for i in obj.deposit_line:
                if i.deposit_remain == i.amount:
                    check = False
                else:
                    check = True
                i.deposit_id.write({'is_amount_deposit_remain':check})

    @api.one
    def _get_discount(self):
        amount_discount = 0.0
        price = 0.0
        for obj in self:
            for line in obj.invoice_line_ids:
                price_untaxed = (line.quantity * line.price_unit)
                price = price_untaxed
                for include in line.invoice_line_tax_ids:
                    if include.price_include==True:
                        price = round(price_untaxed * (100/107),2)
                    elif include.price_include==True and include.tax_group =="vat":
                        price = round((price_untaxed * include.amount)/100,2)
                        price = price_untaxed - price
                amount_discount += price - (price * (1 - (line.discount or 0.0) / 100.0))
                amount_discount += line.price_discount
            obj.amount_discount = amount_discount


    @api.depends('amount_total','amount_wht')
    def _get_amount_word(self):
        for obj in self:
            #obj.amount_word = num2word(obj.amount_total,l='th_TH')
            #obj.amount_word = num2word(obj.amount_total + obj.amount_wht,l='th_TH')
            amount_total = (obj.amount_total + obj.amount_wht)
            if amount_total >= 0:
                obj.amount_word = num2word(amount_total,l='th_TH')
                obj.amount_word_eng = num2word(amount_total,l='en_US')
            else:
                amount = amount_total * -1
                obj.amount_word = 'ติดลบ' + num2word(amount,l='th_TH')
                obj.amount_word_eng = 'minus' + num2word(amount,l='en_US')

    def _get_check_vat(self):
        check_vat = False
        for obj in self:
            for vat in obj.vat_lines:
                if not vat.tax_id.amortized_tax_id:
                    check_vat = True
            obj.check_vat = check_vat

    def _get_doc_no(self):
        check_doc_no = ""
        for obj in self:
            for vat in obj.vat_lines:
                check_doc_no = vat.ref
            obj.check_doc_no = check_doc_no

    @api.model
    def _get_payments_vals(self):
        if not self.payment_move_line_ids:
            return []
        payment_vals = []
        amount = 0.0
        amount_currency =0.0
        currency_id = self.currency_id
        for payment in self.payment_move_line_ids:
            payment_currency_id = False
            if self.type in ('out_invoice', 'in_refund'):
                amount = sum([p.amount for p in payment.matched_debit_ids if p.debit_move_id in self.move_id.line_ids])
                amount_currency = sum(
                    [p.amount_currency for p in payment.matched_debit_ids if p.debit_move_id in self.move_id.line_ids])
                if payment.matched_debit_ids:
                    payment_currency_id = all([p.currency_id == payment.matched_debit_ids[0].currency_id for p in
                                               payment.matched_debit_ids]) and payment.matched_debit_ids[
                                              0].currency_id or False
            elif self.type in ('in_invoice', 'out_refund'):
                amount = sum(
                    [p.amount for p in payment.matched_credit_ids if p.credit_move_id in self.move_id.line_ids])
                amount_currency = sum([p.amount_currency for p in payment.matched_credit_ids if
                                       p.credit_move_id in self.move_id.line_ids])
                if payment.matched_credit_ids:
                    payment_currency_id = all([p.currency_id == payment.matched_credit_ids[0].currency_id for p in
                                               payment.matched_credit_ids]) and payment.matched_credit_ids[
                                              0].currency_id or False
            # get the payment value in invoice currency
            if payment_currency_id and payment_currency_id == self.currency_id:
                amount_to_show = amount_currency
            else:
                amount_to_show = payment.company_id.currency_id.with_context(date=self.date,type = self.type,rate = self.currency_rate).compute(amount,self.currency_id)
            if float_is_zero(amount_to_show, precision_rounding=self.currency_id.rounding):
                continue
            payment_ref = payment.move_id.name
            if payment.move_id.ref:
                payment_ref += ' (' + payment.move_id.ref + ')'
            payment_vals.append({
                'name': payment.name,
                'journal_name': payment.journal_id.name,
                'amount': amount_to_show,
                'currency': currency_id.symbol,
                'digits': [69, currency_id.decimal_places],
                'position': currency_id.position,
                'date': payment.date,
                'payment_id': payment.id,
                'account_payment_id': payment.payment_id.id,
                'invoice_id': payment.invoice_id.id,
                'move_id': payment.move_id.id,
                'ref': payment_ref,
            })
        return payment_vals

    @api.multi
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


    @api.depends("wht_lines")
    def _amount_base_wht(self):
        amount_base_wht=0.0
        for obj in self:
            for wht in obj.wht_lines:
                amount_base_wht += wht.type_tax_use=="purchase" and wht.base or 0.0
            obj.amount_base_wht = amount_base_wht

    @api.one
    @api.depends('invoice_line_ids', 'amount_total', 'date_invoice', 'currency_id','cash_moves.amount','cheques.amount','bank_moves.amount','credit_cards.amount')
    def _compute_payment_difference(self):
        if len(self.invoice_line_ids) == 0:
            return
        payment_difference = 0.0
        if self.invoice_line_ids:
            if self.type in ['in_deposit', 'out_deposit','in_cash','out_cash']:
                amount_to_pay =0.0
                for cm in self.cash_moves:
                    amount_to_pay += cm.amount
                for cq in self.cheques:
                    amount_to_pay += cq.amount
                for cc in self.credit_cards:
                    amount_to_pay += cc.amount
                for trans in self.bank_moves:
                    fee_amount = (trans.fee_amount or 0.0)
                    amount = trans.amount
                    amount_to_pay += fee_amount + amount
                if self.type in ['out_deposit','out_cash']:
                    payment_difference += self.amount_total - amount_to_pay
                elif self.type in ['in_deposit','in_cash']:
                    payment_difference += amount_to_pay - self.amount_total
        self.payment_difference = payment_difference


    def get_is_refund(self):
        for obj in self:
            is_refund = False
            refund = obj.env['account.invoice'].search([('refund_invoice_id','=',obj.id)])
            for refunds in refund:
                is_refund = True
            obj.is_refund = is_refund

    def get_is_payment(self):
        for obj in self:
            is_payment = False
            payment = obj.env['account.payment.line'].search([('invoice_id','=',obj.id)])
            for payments in payment:
                is_payment = True
            obj.is_payment = is_payment

    def get_asset_count(self):
        for obj in self:
            asset_count = 0
            asset = obj.env['account.asset.asset'].search([('invoice_id','=',obj.id)])
            for assets in asset:
                asset_count += 1
            obj.asset_count = asset_count


    @api.model
    def _default_currency(self):
        journal = self._default_journal()
        res = journal.company_id.currency_id or self.env.user.company_id.currency_id
        return res
	
    residual = fields.Monetary(string='Remaining Amount',
        compute='_compute_residual', store=True, help="Remaining amount due.")
    amount_tax = fields.Monetary(string='VAT', store=True, readonly=True, compute='_compute_amount') # replace string
    amount_wht = fields.Monetary(string='WHT', store=True, readonly=True, compute='_compute_amount')
    vat_lines = fields.One2many('account.tax.line', 'invoice_id', string='VAT Lines', domain=['|',('tax_id.tax_group_id.tax_type','=','vat'),("tax_group",'=','vat')], readonly=True, states={'draft': [('readonly', False)]}, copy=True)
    wht_lines = fields.One2many('account.tax.line', 'invoice_id', string='WHT Lines', domain=[('tax_id.tax_group_id.tax_type','=','wht')], readonly=True, states={'draft': [('readonly', False)]}, copy=True )
    manual_vat = fields.Boolean("Manual VAT", states={'draft': [('readonly', False)]}, copy=False)
    manual_wht = fields.Boolean("Manual WHT", states={'draft': [('readonly', False)]}, copy=False)
    comment = fields.Text('Additional Information', readonly=False,)
    date_posted = fields.Date(string='Posted Date',readonly=True, states={'draft': [('readonly', False)]}, default=fields.Date.context_today, index=True)
    date_due_bill_issue = fields.Date(string='Due Date Bill Issue',
            readonly=True, states={'draft': [('readonly', False)]}, index=True)
    date_invoice = fields.Date(string='Invoice Date',
        readonly=True, states={'draft': [('readonly', False)]}, index=True,
        help="Keep empty to use the current date", copy=False, default=fields.Date.context_today)
    is_bill = fields.Boolean("Is Bill", compute="get_is_bill", default=False, store=True)

    manual_number = fields.Boolean("Is Manual",default=False)

    # move_state = fields.Selection(related='move_id.state', string="Status" ,help="Technical field used for usability purposes")

    move_state = fields.Selection(related='move_id.state', string='Status', readonly=True)


    asset_count = fields.Integer("Count Fixed Asset", compute="get_asset_count", default=0)

    type = fields.Selection([
            # invoice
            ('out_invoice','Customer Invoice'),
            ('in_invoice','Vendor Bill'),
            # credit note
            ('out_refund','Customer Credit Note'),
            ('in_refund','Vendor Credit Note'),
            # debit note
            ('out_charge','Customer Debit Note'),
            ('in_charge','Vendor Debit Note'),
            # deposit
            ('out_deposit','Receipt Deposit'),
            ('in_deposit','Payment Deposit'),
            # cash
            ('out_cash','Cash Sale'),
            ('in_cash','Cash Vendor'),
        ], readonly=True, index=True, change_default=True,
        default=lambda self: self._context.get('type', 'out_invoice'),
        track_visibility='always')

    state = fields.Selection([
            ('draft','Draft'),
            ('confirm', 'Confirmed'),
            ('open', 'Open'),
            ('paid', 'Paid'),
            ('cancel', 'Cancelled'),
        ], string='Status', index=True, readonly=True, default='draft',
        track_visibility='onchange', copy=False,
        help=" * The 'Draft' status is used when a user is encoding a new and unconfirmed Invoice.\n"
             " * The 'Pro-forma' status is used when the invoice does not have an invoice number.\n"
             " * The 'Open' status is used when user creates invoice, an invoice number is generated. It stays in the open status till the user pays the invoice.\n"
             " * The 'Paid' status is set automatically when the invoice is paid. Its related journal entries may or may not be reconciled.\n"
             " * The 'Cancelled' status is used when user cancel invoice.")

    cash_moves = fields.One2many('account.cash.move', 'invoice_id', string='Cash',)
    cheques = fields.One2many('account.cheque', 'invoice_id', string='Cheques',)
    bank_moves = fields.One2many('account.bank.move', 'invoice_id', string='Transfer',)
    credit_cards = fields.One2many('account.credit.card', 'invoice_id', string='Credit Cards',)

    #multi currency
    currency_rate = fields.Float("Exchange Rate", readonly=True, states={'draft': [('readonly', False)]}, digits=(12, 6))
    currency_rate_date = fields.Date("Exchange Rate Date", readonly=True, states={'draft': [('readonly', False)]}, index=True,)
    invoice_line_ids = fields.One2many('account.invoice.line', 'invoice_id', string='Invoice Lines', oldname='invoice_line',
        readonly=True, states={'draft': [('readonly', False)], 'confirm': [('readonly', False)]}, copy=True)
    deposit_line = fields.One2many('account.deposit.line', 'invoice_id', string='Invoice Lines',
        readonly=True, states={'draft': [('readonly', False)]}, copy=True)
    amount_deposit_remain = fields.Monetary("Remain. Desposit", compute="get_deposit", default=0)
    amount_deposit = fields.Monetary("Deposit Amount", compute="get_deposit", default=0)
    amount_subtotal = fields.Monetary("Sub Total", compute="_compute_amount", default=0 ,store = True)

    amount_deposit_txt = fields.Char(string="Deposit Amount",compute= 'get_deposit' ,readonly=False)
    is_amount_deposit_remain = fields.Boolean("Is Amount Deposit Remain",default=True)
    tax_invoice_id = fields.Char(string='Tax Invoice No', compute='_get_tax_invioce')
    tax_invoice_date = fields.Date(string='Tax Invoice Date', compute='_get_tax_invioce', index=True)
    amount_discount = fields.Monetary("Discount", default=0,readonly=False)
    amount_word =  fields.Char(string="Amount Word", readonly=True , compute= '_get_amount_word', states={'draft': [('readonly', False)]})
    amount_word_eng =  fields.Char(string="Amount Word Eng", readonly=True , compute= '_get_amount_word', states={'draft': [('readonly', False)]})
    check_vat = fields.Boolean("Check Vat",compute= '_get_check_vat',default=False)
    check_doc_no = fields.Char(string="Doc No.",compute= '_get_doc_no')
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
    amount_base_wht = fields.Monetary(string='WHT Base', readonly=True, compute='_amount_base_wht')
    amount_word_wht =  fields.Char(string="Amount Word Wht", readonly=True , compute= '_get_amount_word_wht')
    partner_wht_id = fields.Many2one("res.partner", "Partner" , compute="_assembly_type_other", readonly=True)
    partner_type = fields.Selection([('customer', 'Customer'), ('supplier', 'Vendor')], index=True,)

    payment_difference = fields.Monetary(compute='_compute_payment_difference', readonly=True)
    payment_difference_handling = fields.Selection([('open', 'Keep open'), ('reconcile', 'Mark invoice as fully paid')], default='open', string="Payment Difference", copy=False,index=True,)
    writeoff_account_id = fields.Many2one('account.account', string="Difference Account", domain=[('deprecated', '=', False)], copy=False)
    writeoff_label = fields.Char(
        string='Journal Item Label',
        help='Change label of the counterpart that will hold the payment difference',
        default='Write-Off')
    bill_line = fields.One2many('account.bill.line', 'invoice_id', string='Bill Lines',readonly=True)
    refund_line = fields.One2many('account.invoice', 'refund_invoice_id', string='Related Refund',readonly=True)
    is_refund = fields.Boolean("Is Refund", compute="get_is_refund", default=False)
    is_payment = fields.Boolean("Is payment", compute="get_is_payment", default=False)

    taxinvoice_no = fields.Char(string='Tax Invoice No.', default='', compute= '_check_doc_type')
    check_doc_type = fields.Char(string='Document Type', default='', compute= '_check_doc_type')

    check_cash = fields.Boolean("Check Cash", compute= '_check_payment_type', default=False)
    check_cheques = fields.Boolean("Check Cheques", compute= '_check_payment_type', default=False)
    check_bank = fields.Boolean("Check Bank", compute= '_check_payment_type', default=False)
    check_credit = fields.Boolean("Check Credit", compute= '_check_payment_type', default=False)

    cash_amount = fields.Float(string='Cash Amount', default=0, compute= '_get_cash_moves')
    bank_amount = fields.Float(string='Bank Amount', default=0, compute= '_get_bank_moves')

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

    voucher_id = fields.Many2one("account.voucher", "Voucher")
    ref_number = fields.Char(string="Ref Number", readonly=True, copy=False)

    @api.returns('self')
    def _default_employee(self):
        return self.env['hr.employee'].sudo().search([('user_id', '=', self.env.uid)], limit=1)

    @api.returns('self')
    def _default_department(self):
        return self.env['hr.employee'].sudo().search([('user_id', '=', self.env.uid)], limit=1).department_id



    employee_id = fields.Many2one('hr.employee', 'Employee', readonly=True, states={'draft': [('readonly', False)]} , default= _default_employee)
    branch_id = fields.Many2one('res.branch', string='Branch', required=False, default=lambda self: self.env.user.branch_id ,track_visibility='always')
    department_id = fields.Many2one('hr.department', 'Department', default= _default_department,track_visibility='always')


    project_id = fields.Many2one('project.project', 'Project', track_visibility='always')
    budget_id = fields.Many2one('bill.quantity', string="Budget")

    @api.onchange('amount_discount')
    def _onchange_discount(self):
        for obj in self:
            for line in obj.invoice_line_ids:
                factor = line.price_subtotal / obj.amount_untaxed if obj.amount_untaxed else 0
                global_discount_total = obj.amount_discount * factor #global_discount_amount + global_discount_fix
                line.update({
                    'global_discount_total': global_discount_total ,
                })

    @api.depends('vat_lines')
    def _check_doc_type(self):
        for obj in self:
            taxinvoice_no = ""
            doc_type = "rec"
            if obj.vat_lines:
                doc_type = "tax"
                for line in obj.vat_lines:
                    if line.tax_id.type_tax_use == 'sale' and not line.tax_id.amortized_tax_id:
                        taxinvoice_no = line.ref if taxinvoice_no == "" else taxinvoice_no

            obj.taxinvoice_no = taxinvoice_no
            obj.check_doc_type = doc_type

    @api.depends('cheques','cash_moves','bank_moves','credit_cards')
    def _check_payment_type(self):
        for obj in self:
            obj.check_cheques = (len(obj.cheques) > 0)
            obj.check_cash = (len(obj.cash_moves) > 0)
            obj.check_bank = (len(obj.bank_moves) > 0)
            obj.check_credit = (len(obj.credit_cards) > 0)

    @api.depends('cash_moves','cash_moves.amount')
    def _get_cash_moves(self):
        for obj in self:
            obj.cash_amount = 0
            for line in obj.cash_moves:
                obj.cash_amount += line.amount

    @api.depends('bank_moves','bank_moves.amount')
    def _get_bank_moves(self):
        for obj in self:
            obj.bank_amount = 0
            for line in obj.bank_moves:
                obj.bank_amount += line.amount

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

    #move_id_Preview = fields.Char(string='Preview Journal Entry')
    @api.model
    def default_get(self,default_fields):
        res = super(AccountInvoice, self).default_get(default_fields)
        res["journal_id"] = self._default_journal().id if self._default_journal() else None
        if self.type in ('out_invoice','out_refund','out_charge'):
            res["partner_type"] = 'customer'
        elif self.type in ('in_invoice','in_refund','in_charge'):
            res["partner_type"] = 'supplier'
        res['account_id'] = res["journal_id"] and self.env['account.journal'].browse(res["journal_id"]).default_credit_account_id.id or False

        return res

    def _get_tax_invioce(self):
        for obj in self:
            check = []
            for line in obj.vat_lines:
                if not check:
                    obj.tax_invoice_id = line.ref
                    obj.tax_invoice_date = line.date

    @api.multi
    def name_get(self):
        TYPES = {
            # invoice
            'out_invoice': _('Customer Invoice'),
            'in_invoice': _('Vendor Bill'),
            # credit note
            'out_refund': _('Customer Credit Note'),
            'in_refund': _('Vendor Credit Note'),
            # debit note
            'out_charge': _('Customer Debit Note'),
            'in_charge': _('Vendor Debit Note'),
            # deposit
            'out_deposit': _('Receipt Deposit'),
            'in_deposit': _('Payment Deposit'),
            # cash
            'out_cash': _('Cash Sale'),
            'in_cash': _('Cash Vendor'),
        }
        result = []
        for inv in self:
            result.append((inv.id, "%s %s" % (inv.number or TYPES[inv.type], inv.name or '')))
        return result

    @api.depends('state', 'journal_id', 'date_invoice')
    def _get_sequence_prefix(self):
        """ computes the prefix of the number that will be assigned to the first invoice/bill/refund of a journal, in order to
        let the user manually change it.
        """
        if not self.env.user._is_admin():
            for invoice in self:
                invoice.sequence_number_next_prefix = False
                invoice.sequence_number_next = ''
            return
        for invoice in self:
            journal_sequence, domain = invoice._get_seq_number_next_stuff()
            invoice.sequence_number_next_prefix = False

    @api.one
    def _set_sequence(self):
        if not self:
           return
        invoice_type = self.type
        journal_type = self.journal_id.type



        TYPE2SEQ = {
            # invoice
            "out_invoice":  "customer.invoices",
            "in_invoice":   "vendor.bill",
            # credit note
            "out_refund":   "customer.credit.note",
            "in_refund":    "vendor.credit.note",
            # debit note
            "out_charge":   "customer.debit.note",
            "in_charge":    "vendor.debit.note",
            # deposit
            "out_deposit":  "customer.deposit",
            "in_deposit":   "vendor.deposit",
            # cash
            "out_cash":  "cash.sales",
            "in_cash":   "cash.vendor",
        }
        seq = TYPE2SEQ[invoice_type] or ""
        if not seq:
            raise UserError(_('Sequence not founded : %s'%(invoice_type)))
        if not self.company_id:
            raise UserError(_('Error! You cannot create Not Sequence Code Company Not Null.'))
        if not self.branch_id:
            raise UserError(_('Error! You cannot create Not Sequence Code Branch Not Null.'))

        sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id),('branch_id','=',self.branch_id.id)])
        sequence_id = sequence_id and sequence_id[0] or False
        if invoice_type in ('out_invoice','out_refund','out_charge') and self.sale_type_id and self.sale_type_id.invoice_code:

            if self.sale_type_id.invoice_code and self.branch_id:
                # branch = self.env['res.branch'].browse(self.branch_id.id)
                
                sequence_id = self.env['ir.sequence'].search([('code','=',self.sale_type_id.invoice_code),('branch_id','=',self.branch_id.id)])
                # sequence_id = sequence_id and sequence_id[0] or False
                if sequence_id:
                    res = sequence_id.with_context(ir_sequence_date=self.date_invoice).next_by_id()
                    return res
                else:
                    raise UserError(_('Error! You cannot create Not Sequence Code Or Branch.'))



        elif invoice_type in ('in_invoice','in_refund','in_charge') and self.purchase_type_id and self.purchase_type_id.invoice_code:

            if self.purchase_type_id.invoice_code and self.branch_id:
                branch = self.env['res.branch'].browse(self.branch_id.id)
                
                sequence_id = self.env['ir.sequence'].search([('code','=',self.purchase_type_id.invoice_code),('branch_id','=',branch.id)])
                sequence_id = sequence_id and sequence_id[0] or False
                if sequence_id:
                    res = sequence_id.with_context(ir_sequence_date=self.date_invoice).next_by_id()
                    return res
                else:
                    raise UserError(_('Error! You cannot create Not Sequence Code Or Branch.'))

            ## obsolete if branch parameter
            # sequence_id =  self.purchase_type_id.inv_sequence_id
            # res = sequence_id.with_context(ir_sequence_date=self.date_invoice).next_by_id()
            # return res

        elif sequence_id:
            res = sequence_id.with_context(ir_sequence_date=self.date_invoice).next_by_id()
            return res

        else:
            raise UserError(_('Please set %s sequence (Sequence Code : %s   %s)'%(seq.replace("."," "),seq,invoice_type)))
        return res

    @api.model
    def create(self, vals):
        onchanges = {
            '_onchange_partner_id': ['account_id', 'payment_term_id', 'fiscal_position_id', 'partner_bank_id'],
            '_onchange_journal_id': ['currency_id'],
        }
        # if not vals.get("date_posted"):
        if not vals.get("date_invoice"):
            vals["date_posted"] =  fields.Date.context_today(self)
        else:
            vals["date_posted"] = vals.get("date_invoice")
        for onchange_method, changed_fields in onchanges.items():
            if any(f not in vals for f in changed_fields):
                invoice = self.new(vals)
                getattr(invoice, onchange_method)()
                for field in changed_fields:
                    if field not in vals and invoice[field]:
                        vals[field] = invoice._fields[field].convert_to_write(invoice[field], invoice)
        #if self.type not in ['in_cash','out_cash']:
            #if not vals.get('account_id',False):
                #raise UserError(_('Configuration error!\nCould not find any account to create the invoice, are you sure you have a chart of account installed?'))
        if vals.get("sale_type_id"):
            sale_type_id = self.env['sale.order.type'].browse(vals['sale_type_id'])
            if sale_type_id.account_id:
                vals["account_id"] =  sale_type_id.account_id.id

        invoice = super(AccountInvoice, self.with_context(mail_create_nolog=True)).create(vals)
        if invoice.type in ('out_invoice','out_refund','out_charge','out_cash'):
            invoice.partner_type = 'customer'
        elif invoice.type in ('in_invoice','in_refund','in_charge','in_cash'):
            invoice.partner_type = 'supplier'

        if invoice.type == 'in_cash':
            invoice.account_id = invoice.journal_id.default_credit_account_id.id
        elif invoice.type == 'out_cash':
            invoice.account_id = invoice.journal_id.default_debit_account_id.id

        #OVERRIDE : check vat & wht lines for compute taxes
        if any(line.invoice_line_tax_ids for line in invoice.invoice_line_ids) and (not invoice.vat_lines or not invoice.wht_lines):
            invoice.compute_taxes()
        #if invoice.invoice_line_ids:
            #invoice.compute_taxes()


        # if invoice.sale_type_id:
        #     if invoice.sale_type_id.account_id:
        #         invoice.account_id = self.sale_type_id.account_id.id


        for cm in invoice.cash_moves:
            if cm.fund_id:
                max_amount = invoice.env['account.petty.fund'].search([('id','=',cm.fund_id.id)])
                amt= invoice._check_func(cm.fund_id,cm.amount,cm.type)
                if amt < 0:
                    raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                if max_amount.max_amount < amt:
                    raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
        return invoice

    @api.multi
    def write(self, vals):
        if 'deposit_line' in vals: #update is check deposit remain
            for d in vals.get("deposit_line"):
                if d[0] == 2:
                    adl = d[1]
                    account_deposit = self.env["account.deposit.line"].browse(adl)
                    account_deposit.deposit_id.write({"is_amount_deposit_remain":True})


        if 'vat_lines' in vals:
            editable = False
            if 'manual_vat' in vals:
                editable = vals['manual_vat']
            else:
                r = self.read(['manual_vat'])[0]
                editable = r['manual_vat']
            if not editable and vals['vat_lines']:
                raise UserError(_('You cannot edit VAT exept you are select "Manual VAT'))

        if 'wht_lines' in vals:
            editable = False
            if 'manual_wht' in vals:
                editable = vals['manual_wht']
            else:
                r = self.read(['manual_wht'])[0]
                editable = r['manual_wht']
            if not editable and vals['wht_lines']:
                raise UserError(_('You cannot edit VAT exept you are select "Manual WHT'))

        #for invoice in self:
            #move_preview = invoice.env['account.move.preview'].search([('invoice_id','=',invoice.id)])
            #if not move_preview:
                #invoice.preview_move_create()

        res = super(AccountInvoice, self).write(vals)
        if 'deposit_line' in vals:
            self.compute_taxes()
        for inv in self:
            if not inv.invoice_line_ids:
                for vat in inv.vat_lines:
                    vat.unlink()
                for wht in inv.wht_lines:
                    wht.unlink()
        return res

    @api.multi
    def unlink(self):
        check = [(obj) for obj in self if obj.state not in ('draft') or (obj.number and obj.number != '/')]
        if check:
            raise UserError(_('You cannot delete. You must cancel only.'))
        else:
            return super(AccountInvoice, self).unlink()

    @api.multi
    def action_cancel(self,number):
        move_obj = self.env['account.move'].browse(self.move_id.id)
        date_cancel = self.env.context.get('accounting_date')

        for obj in self:

            # cancel_date = datetime.strptime(obj.date_cancel,"%Y-%m-%d")
            cancel_date = date_cancel or datetime.strptime(obj.date_invoice,"%Y-%m-%d")

            # if invoice_date.month < cancel_date.month:
            #     if obj.vat_lines or obj.wht_lines:
            # raise UserError(_('You cannot cancel an invoice because it  %s is not in the current month.') % (date_cancel))

            if obj.payment_move_line_ids:
                raise UserError(_('You cannot cancel an invoice which is partially paid. You need to unreconcile related payment entries first.'))
            if obj.state=='canceled':
                continue

            move = obj.move_id
            if obj.state=='open' and move.state=='draft':
                move.post()
                
            if move:
                if move.state=='posted':
                    move_obj.reverse_moves(cancel_date,move.journal_id)
                else:
                    # move_obj.action_reset(date_today,move.journal_id)
                    move_obj.button_cancel()
            for wht in obj.wht_lines:
                wht.button_cancel()
            for vat in obj.vat_lines:
                vat.button_cancel()

            for cq in obj.cheques:
                cq.button_cancel()
            for bm in obj.bank_moves:
                bm.button_cancel()
            for cm in obj.cash_moves:
                cm.button_cancel()
            #for  vat in obj.vat_lines:
                #vat.update({'invoice_id': False})
            #for wht in obj.wht_lines:
                #wht.update({'invoice_id': False})
            obj.write({'state': 'cancel','number':number})
        return True

    @api.multi
    def action_invoice_cancel(self):
        number = self.number
        if self.filtered(lambda inv: inv.state not in ['draft', 'open']):
            if self.type not in ['out_deposit','in_deposit','out_cash','in_cash']:
                raise UserError(_("Invoice must be in draft or open state in order to be cancelled."))
        return self.action_cancel(number)


    @api.multi
    def action_invoice_draft(self):
        number = self.number
        if self.filtered(lambda inv: inv.state != 'cancel'):
            raise UserError(_("Invoice must be cancelled in order to reset it to draft."))
        # go from canceled state to draft state
        self.write({'state': 'draft', 'date': False})
        # Delete former printed invoice
        try:
            report_invoice = self.env['ir.actions.report']._get_report_from_name('account.report_invoice')
        except IndexError:
            report_invoice = False
        if report_invoice and report_invoice.attachment:
            for invoice in self:
                with invoice.env.do_in_draft():
                    invoice.number, invoice.state = invoice.move_name, 'open'
                    attachment = self.env.ref('account.account_invoices').retrieve_attachment(invoice)
                if attachment:
                    attachment.unlink()
        for  vat in self.vat_lines:
            vat.update({'invoice_id': False,'state': 'draft'})
        for wht in self.wht_lines:
            wht.update({'invoice_id': False})
        self.write({'number': number,'move_id': False})
        self.compute_taxes()
        return True


    def _prepare_tax_line_vals(self, line, tax):
        """ Prepare values to create an account.invoice.tax line

        The line parameter is an account.invoice.line, and the
        tax parameter is the output of account.tax.compute_all().
        """
        vals = {
            'invoice_id': self.id,
            'name': tax['name'],
            'tax_id': tax['id'],
            'amount': tax['amount'],
            'base': tax['base'],
            'manual': False,
            'sequence': tax['sequence'],
            'account_analytic_id': tax['analytic'] and line.account_analytic_id.id or False,
            'account_id': self.type in ('out_invoice', 'in_invoice') and (tax['account_id'] or line.account_id.id) or (tax['refund_account_id'] or line.account_id.id),
            'branch_id': line.branch_id and line.branch_id.id or False,
        }
        if not vals.get('account_analytic_id') and line.account_analytic_id and vals['account_id'] == line.account_id.id:
            vals['account_analytic_id'] = line.account_analytic_id.id

        return vals



    @api.multi
    def get_taxes_values(self,asset=None):
        #res = super(AccountInvoice, self).#get_taxes_values()
        res = {}
        sign = self.type in ['in_refund', 'out_refund'] and -1 or 1
        for line in self.invoice_line_ids:
            amount = line.after_global_discount and line.after_global_discount  or line.price_subtotal
            if line.after_global_discount == 0 or not line.after_global_discount:
                line.update({'after_global_discount':line.price_subtotal})
            if asset:
                #taxes = asset.tax_id.compute_all(line.price_subtotal * sign, self.currency_id, 1, line.product_id, self.partner_id,invoice = 'invoice')['taxes']
                taxes = asset.tax_id.compute_all(amount * sign, self.currency_id, 1, line.product_id, self.partner_id,invoice = 'invoice')['taxes']
            else:
                taxes = line.invoice_line_tax_ids.compute_all(amount * sign, self.currency_id, 1, line.product_id, self.partner_id,invoice = 'invoice')['taxes']
            for tax in taxes:
                val = self._prepare_tax_line_vals(line, tax)
                key = self.env['account.tax'].browse(tax['id']).get_grouping_key(val)
                tax_id = self.env['account.tax'].search([('id', '=', val['tax_id'])])
                if key not in res:
                    res[key] = val
                else:
                    res[key]['amount'] += val['amount']
                    res[key]['base'] += val['base']

        tax_grouped = {}
        for line in self.invoice_line_ids:
            price_unit = line.price_unit * (1 - (line.discount or 0.0) / 100.0)
            taxes = line.invoice_line_tax_ids.compute_all(price_unit * sign, self.currency_id, line.sh_sec_qty, line.product_id, self.partner_id)['taxes']
            for tax in taxes:
                val = self._prepare_tax_line_vals(line, tax)
                key = self.env['account.tax'].browse(tax['id']).get_grouping_key(val)

                if key not in tax_grouped:
                    tax_grouped[key] = val
                else:
                    tax_grouped[key]['amount'] += val['amount']
                    tax_grouped[key]['base'] += val['base']
        return tax_grouped



        if self.deposit_line:
            for k,v in res.items():
                tax_id = v.get("tax_id")
                key = self.env['account.tax'].browse(tax_id)
                for line_tax in key:
                    if line_tax.tax_group=='vat':
                        amount_base = self.amount_untaxed -sum([(l.amount or 0) for l in self.deposit_line])
                        taxes = self.env["account.tax"].browse(tax_id).compute_all(amount_base* sign, self.currency_id, 1, None, self.partner_id)['taxes']
                    #elif line_tax.tax_group=='wht':
                        #taxes = self.env["account.tax"].browse(tax_id).compute_all(self.amount_untaxed, self.currency_id, 1, None, self.partner_id)['taxes']
                for tax in taxes:
                    tax.update({"tax_id":tax.get("id"),'account_analytic_id':tax.get("analytic",False)})
                    key = self.env['account.tax'].browse(tax['id']).get_grouping_key(tax)
                    res[key]['amount'] = tax['amount']
                    res[key]['base'] = tax['base']
        return res

    @api.multi
    def compute_taxes(self,asset=None):
        """Function used in other module to compute the taxes on a fresh invoice created (onchanges did not applied)"""
        if asset:
            asset = self.env['account.asset.asset'].search([('number', '=',self.origin)])
        if self.state =='open':
            return

        account_tax_line = self.env['account.tax.line']
        ctx = dict(self._context)
        for invoice in self:
            if invoice.manual_vat:
                return
            # Delete non-manual tax lines
            self._cr.execute("DELETE FROM account_tax_line WHERE invoice_id=%s", (invoice.id,))

            self.invalidate_cache()

            # Generate one tax line per tax, however many invoice lines it's applied to
            tax_grouped = invoice.get_taxes_values(asset)

            # Create new tax lines
            for tax in tax_grouped.values():

                tax.update({
                    "partner_id": invoice.partner_id and invoice.partner_id.id or False,
                    "date": invoice.date_posted and invoice.date_posted or time.strftime(DEFAULT_SERVER_DATETIME_FORMAT),
                    # "date": invoice.date_invoice and invoice.date_invoice or time.strftime(DEFAULT_SERVER_DATETIME_FORMAT),
                    "branch_id": invoice.branch_id and invoice.branch_id.id or False,

                })
                account_tax_line.create(tax)
        # dummy write on self to trigger recomputation
        return self.with_context(ctx).write({'invoice_line_ids': []})


    @api.model
    def line_get_convert(self, line, part):
        return {
            'date_maturity': line.get('date_maturity', False),
            'partner_id': part,
            'name': line['name'],
            'debit': round(line['price'],2) > 0 and round(line['price'],2),
            'credit':round(line['price'],2) < 0 and round(-line['price'],2),
            'account_id': line['account_id'],
            'analytic_line_ids': line.get('analytic_line_ids', []),
            'amount_currency': line['price'] > 0 and abs(line.get('amount_currency', False)) or -abs(line.get('amount_currency', False)),
            'currency_id': line.get('currency_id', False),
            'quantity': line.get('quantity', 1.00),
            'product_id': line.get('product_id', False),
            'product_uom_id': line.get('uom_id', False),
            'analytic_account_id': line.get('account_analytic_id', False),
            'invoice_id': line.get('invoice_id', False),
            'tax_ids': line.get('tax_ids', False),
            'tax_line_id': line.get('tax_line_id', False),
            'analytic_tag_ids': line.get('analytic_tag_ids', False),
            'ref': line.get('ref'),
            'department_id': line.get('department_id', False),
            'branch_id': line.get('branch_id', False),
        }

    @api.model
    def tax_line_move_line_get(self):
        res = []
        # keep track of taxes already processed
        done_taxes = []
        # loop the invoice.tax.line in reversal sequence
        #for tax_line in sorted(self.tax_line_ids, key=lambda x: -x.sequence):
        for tax_line in self.vat_lines:

            if tax_line.amount:
                branch = tax_line.branch_id and tax_line.branch_id.id or False
                # dept = tax_line.department_id and tax_line.department_id.id or False              
                if self.type in ['out_invoice','out_refund']:
                    branch = self.branch_id and self.branch_id.id or False
                    # dept = self.department_id and self.department_id.id or False,

                tax = tax_line.tax_id
                if tax.tax_group == 'wht':
                    continue
                res.append({
                    'invoice_tax_line_id': tax_line.id,
                    'tax_line_id': tax_line.tax_id.id,
                    'type': 'tax',
                    'name': tax_line.name,
                    'price_unit': tax_line.amount * -1 if self.type in ['out_refund','in_refund'] else tax_line.amount,
                    'quantity': 1,
                    'price': tax_line.amount * -1 if self.type in ['out_refund','in_refund'] else tax_line.amount, #tax_line.amount,
                    'account_id': tax_line.account_id.id,
                    'invoice_id': self.id,
                    #'ref': self._set_sequence()[0] if tax_line.tax_id.amortized_tax_id else "", # Set ref tax suspend
                    'tax_ids': [(6, 0, list(done_taxes))] if tax_line.tax_id.include_base_amount else [],
                    # 'department_id':dept,
                    'branch_id':branch,
                    # 'project_id':inv.project_id and inv.project_id.id or False,     
                })
                done_taxes.append(tax.id)
        return res

    @api.multi
    def action_update_origin(self):
        self.move_id.update({'origin': self.number})
        return True

############################################################################################       
############################################################################################

    @api.model
    def invoice_line_move_line_get(self):
        res = []
        for line in self.invoice_line_ids:
            if line.quantity==0:
                continue
            tax_ids = []
            for tax in line.invoice_line_tax_ids:
                tax_ids.append((4, tax.id, None))
                for child in tax.children_tax_ids:
                    if child.type_tax_use != 'none':
                        tax_ids.append((4, child.id, None))
            analytic_tag_ids = [(4, analytic_tag.id, None) for analytic_tag in line.analytic_tag_ids]

            move_line_dict = {
                'invl_id': line.id,
                'type': 'src',
                'name': line.name.split('\n')[0][:64],
                'price_unit': line.price_unit,
                'quantity': line.quantity,
                'price': line.price_subtotal,
                'account_id': line.account_id.id,
                'product_id': line.product_id.id,
                'uom_id': line.uom_id.id,
                'account_analytic_id': line.account_analytic_id.id,
                'tax_ids': tax_ids,
                'invoice_id': self.id,
                'analytic_tag_ids': analytic_tag_ids,

                'department_id':line.department_id and line.department_id.id or False,
                'branch_id':line.branch_id and line.branch_id.id or False,
                # 'project_id':line.project_id and line.project_id.id or False,

            }
            res.append(move_line_dict)
        return res











    @api.multi
    def action_move_create(self):
        """ Creates invoice related analytics and financial move lines """
        account_move = self.env['account.move']

        #add fields Referent by model and id
        aref = 'account.invoice,%s'%(self.id)
        # if self.amount_discount != 0:
        #     raise UserError(_('Please check Discount.'))

        number =False

        if self.type in ['in_deposit','out_deposit','in_cash','out_cash']: #Gen JE Deposit
            if (self.number=='/' or self.number=='new' or self.number is False):
                number = self._set_sequence()[0]
                self.update({"number":number})
            self.action_move_create_deposit()
            return True



        for line in self.invoice_line_ids:
            if line.account_id.user_type_id.name=='Fixed Assets':
                self.env['account.asset.asset'].move_line_get_asset(self)
                number = self._set_sequence()[0]
                self.write({"number":number})
                self._update_tax_vals(self.move_id)
                return True

        if self.type in ('out_invoice','out_refund','in_invoice','in_refund','out_charge','in_charge'): 
            if (self.number=='/' or self.number=='new' or self.number is False):
                number = self._set_sequence()[0]


        for inv in self:
            if not inv.journal_id.sequence_id:
                raise UserError(_('Please define sequence on the journal related to this invoice.'))
            if not inv.invoice_line_ids:
                raise UserError(_('Please create some invoice lines.'))
            if inv.move_id:
                continue

            ctx = dict(self._context, lang=inv.partner_id.lang)

            if not inv.date_invoice:
                inv.with_context(ctx).write({'date_invoice': fields.Date.context_today(self)})
            company_currency = inv.company_id.currency_id

            # create move lines (one per invoice line + eventual taxes and analytic lines)
            iml = inv.invoice_line_move_line_get()
            iml += inv.tax_line_move_line_get()

            diff_currency = inv.currency_id != company_currency
            # create one move line for the total and possibly adjust the other lines amount
            total, total_currency, iml = inv.with_context(ctx).compute_invoice_totals(company_currency, iml)
            #total = round(total_currency * (self.currency_rate or 1),2) # focus currency rate in invoice currency rate

            name = inv.name or '/'
            if inv.payment_term_id:
                amount_deposit = 0.0
                totlines = inv.with_context(ctx).payment_term_id.with_context(currency_id=company_currency.id,type =inv.type,rate = inv.currency_rate).compute(total, inv.date_invoice)[0]
                ctx['date'] = inv.date or inv.date_invoice
                for i, t in enumerate(totlines):
                    amount_deposit = inv.amount_deposit
                    if inv.currency_id != company_currency:
                        if total_currency < 0:
                            amount_currency = total_currency + inv.amount_deposit
                        else:
                            amount_currency =  total_currency - inv.amount_deposit
                        amount_deposit = inv.amount_deposit
                        #inv.amount_deposit = inv.amount_deposit * inv.currency_rate
                        for inv_dep_line in inv.deposit_line:
                            deposit_line = inv_dep_line.deposit_id.invoice_line_ids and inv_dep_line.deposit_id.invoice_line_ids[0]
                            currency = self.currency_id.with_context(date=self.date_invoice,type =self.type,rate = deposit_line.invoice_id.currency_rate)
                            amount_deposit = currency.compute(inv_dep_line.amount,self.company_id.currency_id)
                    else:
                        amount_currency = False

                    # last line: add the diff
                    #res_amount_currency -= amount_currency or 0
                    #if i + 1 == len(totlines):
                        #amount_currency += res_amount_currency

                    iml.append({
                        'type': 'dest',
                        'name': name,
                        'price': t[1] - amount_deposit if inv.type=='out_invoice' else t[1] + amount_deposit,
                        'account_id': inv.account_id.id,
                        'date_maturity': t[0],
                        'amount_currency': diff_currency and amount_currency,
                        'currency_id': diff_currency and inv.currency_id.id,
                        'invoice_id': inv.id,
                        'department_id':inv.department_id and inv.department_id.id or False,
                        'branch_id':inv.branch_id and inv.branch_id.id or False,
                        # 'project_id':inv.project_id and inv.project_id.id or False,
                    })
            else:
                iml.append({
                    'type': 'dest',
                    'name': name,
                    'price': total - inv.amount_deposit if inv.type=='out_invoice' else total + inv.amount_deposit,
                    'account_id': inv.account_id.id,
                    'date_maturity': inv.date_due,
                    'amount_currency': diff_currency and total_currency,
                    'currency_id': diff_currency and inv.currency_id.id,
                    'invoice_id': inv.id,
                    'department_id':inv.department_id and inv.department_id.id or False,
                    'branch_id':inv.branch_id and inv.branch_id.id or False,
                    # 'project_id':inv.project_id and inv.project_id.id or False,
                })

            if inv.amount_deposit:
                for inv_dep_line in inv.deposit_line:
                    deposit_line = inv_dep_line.deposit_id.invoice_line_ids and inv_dep_line.deposit_id.invoice_line_ids[0]
                    #rate = deposit_line.invoice_id.currency_rate
                    currency = self.currency_id.with_context(date=self.date_invoice,type =self.type,rate = deposit_line.invoice_id.currency_rate)
                    amount = currency.compute(inv_dep_line.amount,self.company_id.currency_id) # * rate
                    iml.append({ 
                        'type': 'dest',
                        'name': name,
                        'price': amount if inv.type=='out_invoice' else -amount,
                        'account_id': deposit_line and deposit_line.account_id.id,
                        'date_maturity':  inv_dep_line.invoice_id.date_invoice,  
                        #'amount_currency': diff_currency and total_currency,
                        'amount_currency': diff_currency and inv_dep_line.amount,
                        'currency_id': diff_currency and inv.currency_id.id,
                        'invoice_id': inv.id
                    })

            partner = self.env['res.partner']._find_accounting_partner(inv.partner_id)
            line = [(0, 0, self.line_get_convert(l, partner.id)) for l in iml]
            line = inv.group_lines(iml, line)

            journal = inv.journal_id.with_context(ctx)
            line = inv.finalize_invoice_move_lines(line)

            date = inv.date_posted or inv.date_invoice  or inv.date
            move_vals = {
                'ref': inv.reference or '/',
                'line_ids': line,
                'journal_id': journal.id,
                'date': date,
                'narration': inv.comment,
                'aref':aref,
                'branch_id':inv.branch_id and inv.branch_id.id or False,
                'department_id':inv.department_id and inv.department_id.id or False,
                'project_id':inv.project_id and inv.project_id.id or False,
            }
            ctx['company_id'] = inv.company_id.id
            ctx['invoice'] = inv
            ctx_nolang = ctx.copy()
            ctx_nolang.pop('lang', None)
            move = account_move.with_context(ctx_nolang).create(move_vals)

            # Pass invoice in context in method post: used if you want to get the same
            # account move reference when creating the same invoice after a cancelled one:
			##############################################################################################################################################
			################################################################## kitcle ####################################################################
			##############################################################################################################################################
            status = 'draft'
            # if self.batch_id and inv.date_due <= inv.date_invoice:
            if self.batch_id:   #Unposted JV ทุกกรณี  จาก Dman Batch picking 
                move.unpost()
            else:
                move.post()
                status = 'open'

            # move.post()	
            # Update vals to tax.line
            inv._update_tax_vals(move)

            # make the invoice point to that move
            vals = {
                'move_id': move.id,
                'date': date,
                'move_name': move.name,
            }
            inv.with_context(ctx).write(vals)
            # number = self._set_sequence()[0]  Comment เพราะเลข เบิ้ล

            self.tax_invoice_id = number
            self.write({"number":number,"ref_number":number})
            for vat in self.vat_lines:
                # if vat.tax_id.amortized_tax_id and vat.tax_id.type_tax_use != 'purchase':
                if vat.tax_id.amortized_tax_id:
                    vat.update({'tax_type':'undue','ref':number,'state':status})
                else:
                    vat.update({'tax_type':'due','ref':number,'state':status})
                #เมื่อเกิดใบลด/เพิ่มหนี้ขาย   จะต้องอ้างอิงเอกสารต้นทางเสมอ
                if self.type in ['out_charge','out_refund']:
                    vat.update({'tax_type':'due','ref':self.tax_invoice_id})
                if self.type in ['in_invoice','in_refund','in_charge']:
                    vat.update({'ref':self.reference or '/'})
        return True






    def _set_sequence_wht(self):
        if not self:
           return
        seq = 'wht.purchase'
        sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
        sequence_id = sequence_id and sequence_id[0] or False
        if sequence_id:
            res = sequence_id.with_context(ir_sequence_date=self.date_invoice).next_by_id()
        else:
            raise UserError(_('Plase set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
        return res

    def _check_func(self, fund_id,amount,_type):

        amt=0.0
        fund_move = self.env["account.cash.move"].search([('fund_id','=',fund_id.id)])
        for move in fund_move:
            if move.state!="posted":
                continue
            if move.type=='in':
                amt += move.amount
            elif move.type=='out':
                amt -= move.amount
        if _type == 'in':
            amt += amount
        elif _type=='out':
            amt -= amount
        if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
            currency_rate = self.currency_rate
            if _type == 'in':
                amt += amount * currency_rate
            elif _type=='out':
                amt -= amount * currency_rate
        else:
            if _type == 'in':
                amt += amount
            elif _type=='out':
                amt -= amount
        return amt

    def action_move_create_deposit(self):
        #add fields Referent by model and id
        aref = 'account.invoice,%s'%(self.id)

        move_obj=self.env['account.move']
        aml_obj = self.env['account.move.line'].with_context(check_move_validity=False)

        if not len(self.invoice_line_ids):
            raise UserError(_("Missing invoice Lines"))

        if not self.cash_moves and not self.cheques and not self.bank_moves and not self.credit_cards:
            raise UserError(_("Missing Payment Method"))


        name='/'
        date_invoice = self.date_posted or self.date_invoice
        # date_invoice = self.date_invoice

        #XXX Cannot update context company_id
        company_id = self.company_id.id
        self.with_context(company_id = company_id)

        partner_name = self.partner_id.name
        if self.type in ['out_deposit','in_deposit']:
            lname = _("Deposit from %s ") % partner_name
        elif self.type in ['out_cash','in_cash']:
            lname = _("Cash from %s ") % partner_name

        lref = self.number
        vals={
                "name": name or '/',
                #"ref": self.name,
                "aref":aref,
                "journal_id": self.journal_id.id,
                "date": date_invoice,
                "company_id": self.company_id.id,
            }

        move=move_obj.create(vals)
        inv_number = self.number
        self.write({"move_id":move.id})
        #self.write({"number":inv_number})

        lines = []
        # cash payments
        currency_id = self.currency_id.with_context(date=self.date_invoice,type =self.type,rate = self.currency_rate)
        for cm in self.cash_moves:
            if cm.fund_id:
                max_amount = self.env['account.petty.fund'].search([('id','=',cm.fund_id.id)])
                amt= self._check_func(cm.fund_id,cm.amount,cm.type)
                if amt < 0:
                    raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                if max_amount.max_amount < amt:
                    raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))

            if cm.type=="in":
                #debit = abs(cm.amount) if cm.amount > 0 else 0.0
                #credit = abs(cm.amount) if cm.amount < 0 else 0.0
                debit = currency_id.compute(abs(cm.amount), self.company_id.currency_id) if cm.amount > 0 else 0.0
                credit = currency_id.compute(abs(cm.amount), self.company_id.currency_id) if cm.amount < 0 else 0.0
            else:
                #debit = abs(cm.amount) if cm.amount < 0 else 0.0
                #credit = abs(cm.amount) if cm.amount > 0 else 0.0
                debit = currency_id.compute(abs(cm.amount), self.company_id.currency_id) if cm.amount < 0 else 0.0
                credit = currency_id.compute(abs(cm.amount), self.company_id.currency_id) if cm.amount > 0 else 0.0

            vals={
                "account_id": cm.account_id.id,
                "debit": debit,
                "credit": credit,
                "name": lname,
                "ref": lref,
                "partner_id": self.partner_id.id,
                "date": date_invoice,
                "move_id":move.id,
            }
            lines.append(vals)
            cm.update({"state":'posted'})

        # cheque payments
        for cq in self.cheques:
            if cq.type=="in":
                #debit = abs(cq.amount) if cq.amount > 0 else 0.0
                #credit = abs(cq.amount) if cq.amount < 0 else 0.0
                debit = currency_id.compute(abs(cq.amount), self.company_id.currency_id) if cq.amount > 0 else 0.0
                credit = currency_id.compute(abs(cq.amount), self.company_id.currency_id) if cq.amount < 0 else 0.0
            else:
                #debit = abs(cq.amount) if cq.amount < 0 else 0.0
                #credit = abs(cq.amount) if cq.amount > 0 else 0.0
                debit = currency_id.compute(abs(cq.amount), self.company_id.currency_id) if cq.amount < 0 else 0.0
                credit = currency_id.compute(abs(cq.amount), self.company_id.currency_id) if cq.amount > 0 else 0.0
            vals={
                "account_id": cq.account_id.id,
                "debit": debit,
                "credit": credit,
                "name": lname,
                "ref": lref,
                "partner_id": self.partner_id.id,
                "date": date_invoice,
                "move_id":move.id,
            }
            lines.append(vals)
            cq.write({'name': inv_number})
            #cq.write({'name': inv_number,"state":'posted'})

        # credit_card payments
        for cc in self.credit_cards:
            if cc.type=="in":
                #debit = abs(cc.amount) if cc.amount > 0 else 0.0
                #credit = abs(cc.amount) if cc.amount < 0 else 0.0
                debit = currency_id.compute(abs(cc.amount), self.company_id.currency_id) if cc.amount > 0 else 0.0
                credit = currency_id.compute(abs(cc.amount), self.company_id.currency_id) if cc.amount < 0 else 0.0
            else:
                #debit = abs(cc.amount) if cc.amount < 0 else 0.0
                #credit = abs(cc.amount) if cc.amount > 0 else 0.0
                debit = currency_id.compute(abs(cc.amount), self.company_id.currency_id) if cc.amount < 0 else 0.0
                credit = currency_id.compute(abs(cc.amount), self.company_id.currency_id) if cc.amount > 0 else 0.0
            vals={
                "account_id": cc.account_id.id,
                "debit": debit,
                "credit": credit,
                "name": lname,
                "ref": lref,
                "partner_id": self.partner_id.id,
                "date": date_invoice,
                "move_id":move.id,
            }
            lines.append(vals)
            cc.write({'name': inv_number})
            #cc.write({'name': inv_number,"state":'posted'})

        # for trans in pmt.bank_moves:
        for trans in self.bank_moves:
            fee_amount = (trans.fee_amount or 0.0)
            amount = trans.amount
            if trans.type=="in":
                #debit = abs(amount-fee_amount) if amount > 0 else 0.0
                #credit = abs(amount-fee_amount) if amount < 0 else 0.0
                debit = currency_id.compute(abs(amount-fee_amount), self.company_id.currency_id) if amount > 0 else 0.0
                credit = currency_id.compute(abs(amount-fee_amount), self.company_id.currency_id) if amount < 0 else 0.0
            else:
                #debit = abs(amount+fee_amount) if amount < 0 else 0.0
                #credit = abs(amount+fee_amount) if amount > 0 else 0.0
                debit = currency_id.compute(abs(amount-fee_amount), self.company_id.currency_id) if amount < 0 else 0.0
                credit = currency_id.compute(abs(amount-fee_amount), self.company_id.currency_id) if amount > 0 else 0.0
            vals={
                "account_id": trans.account_id.id,
                "debit" : debit,
                "credit" : credit,
                "name": lname,
                "ref": lref,
                "partner_id": self.partner_id.id,
                "date": date_invoice,
                "move_id":move.id,
            }
            lines.append(vals)
            #trans.update({"state":'posted'})
            if trans.fee_amount:
                #if not trans.fee_account_id:
                bank_charge_acc = self.company_id.bank_charge
                if not bank_charge_acc:
                    raise UserError(_("Missing bank charge Account"))

                # assign analytic only income,expense account with fee_amount
                analytic_id = False
                if bank_charge_acc.user_type.report_type in ('income','expense'):
                    analytic_id = trans.analytic_account_id and trans.analytic_account_id.id or False
                    vals={
                        "account_id": bank_charge_acc.id,
                        "debit": currency_id.compute(trans.fee_amount, self.company_id.currency_id) , #always debit
                        "credit": 0.0,
                        "name": lname,
                        "ref": lref,
                        "date": date_invoice,
                        'analytic_account_id': analytic_id
                    }
                    lines.append(vals)


        # WHT entires
        ref = ''
        for wht in self.wht_lines:
            #ref = wht.ref
            if wht.tax_id.type_tax_use=='purchase' :
                if not ref:
                    ref = self._set_sequence_wht()
                wht.ref = ref
            #elif wht.tax_id.type_tax_use=='sale' :
                #wht.ref = ref
            if not wht.amount:
                continue

            credit = 0.0
            debit  = 0.0

            #payment
            #if self.payment_type=="outbound":
                #if wht.type_tax_use =="sale":
                    #debit = wht.amount
                #else:
                    #credit = wht.amount
            #receive
            #else:
            if wht.tax_id.type_tax_use =="sale":
                debit = wht.amount
            else:
                credit = wht.amount
            vals={
                "account_id": wht.account_id.id,
                "debit": debit,
                "credit": credit,
                "name": lname,
                "ref": lref,
                "partner_id": self.partner_id.id, #FIXME : should leave black
                "date": date_invoice,
                #"move_id":move.id,
            }
            lines.append(vals)

        # VAT and unamortized vat entries
        vat_total=0.0
        rate_diff=0.0
        for vat in self.vat_lines:
            amt=self.type in ["in_deposit","in_cash"] and vat.amount or -vat.amount
            vat_total+=amt
            vals={
                "account_id": vat.account_id.id,
                "debit": amt>0.0 and abs(amt) or 0.0,
                "credit": amt<0.0 and abs(amt) or 0.0,
                "name": lname,
                "ref": lref,
                "partner_id": self.partner_id.id,
                "date": date_invoice,
            }
            lines.append(vals)
            if vat.tax_total and vat.tax_total != 0.0:
                    vals= self.get_invoice_Deposit_move_lines_vat()
                    lines.append(vals)

        # Make write-off entry
        if self.payment_difference and self.payment_difference_handling=='reconcile':
            vals={
                "account_id": self.writeoff_account_id.id,
                "name": lname,
                "partner_id": self.partner_id.id,
                "date": date_invoice,
                'invoice_id':self.id,
            }
            #wo_amt = round(self.payment_difference,2)
            wo_amt =  currency_id.compute(self.payment_difference, self.company_id.currency_id)
            if self.type in ["out_deposit","in_deposit","in_cash","out_cash"]:
                vals["debit"]=wo_amt>0 and abs(wo_amt) or 0.0
                vals["credit"]=wo_amt<0 and abs(wo_amt) or 0.0
            lines.append(vals)

        rate_diff-=vat_total

        for line in self.invoice_line_ids:
            #amt_inv = self.type in ['in_deposit','in_cash'] and line.price_subtotal or -line.price_subtotal
            line_currency_id = line.currency_id.with_context(date=self.date_invoice,type =self.type,rate = self.currency_rate)
            amt_inv = self.type in ['in_deposit','in_cash'] and line_currency_id.compute(line.price_subtotal,self.company_id.currency_id) or line_currency_id.compute(- line.price_subtotal,self.company_id.currency_id)
            vals={
                "account_id": line.account_id.id,
                "debit": amt_inv>0 and abs(amt_inv) or 0.0,
                "credit": amt_inv<0 and abs(amt_inv) or 0.0,
                "name": lname,
                "partner_id": self.partner_id.id,
                "date": date_invoice,
                'move_id':move.id,
                'invoice_id':self.id,
            }
            if self.currency_id != self.company_id.currency_id: #Multi Currency
                amt = line.price_subtotal
                vals["amount_currency"] = vals["credit"] > 0 and - amt or amt
                vals["currency_id"] = self.currency_id.id
                vals["credit"] = round(vals["credit"],2)
                vals["debit"] =round(vals["debit"],2)
            aml_obj.create(vals)

        for l in lines:
            if self.currency_id != self.company_id.currency_id: #Multi Currency
                amt = self.amount_total
                l["amount_currency"] = l["credit"] > 0 and -amt or amt
                #l["amount_currency"] = -l.get("credit") or l.get("debit")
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

        move.post()
        self._update_tax_vals(move)
        self.write({"number":inv_number})
        return move

    @api.multi
    def compute_invoice_totals(self, company_currency, invoice_move_lines):
        total = 0
        total_currency = 0
        for line in invoice_move_lines:
            if self.currency_id != company_currency:
                currency = self.currency_id.with_context(date=self._get_currency_rate_date() or fields.Date.context_today(self),type =self.type,rate = self.currency_rate)
                if not (line.get('currency_id') and line.get('amount_currency')):
                    line['currency_id'] = currency.id
                    line['amount_currency'] = currency.round(line['price'])
                    #line['price'] = line['amount_currency'] * self.currency_rate
                    line['price'] = currency.compute(line['price'], company_currency)
            else:
                line['currency_id'] = False
                line['amount_currency'] = False
                line['price'] = self.currency_id.round(line['price'])
            if self.type in ('out_invoice','out_charge', 'in_refund'):
                total += line['price']
                total_currency += line['amount_currency'] or line['price']
                line['price'] = - line['price']
            else:
                total -= line['price']
                total_currency -= line['amount_currency'] or line['price']
        return total, total_currency, invoice_move_lines


    # def _set_sequence_invoice(self):

    #     if not self:
    #        return
    #     invoice_type = self.type
    #     sequence_id =  False

    #     TYPE2SEQ = {
    #         # invoice
    #         "out_invoice":  "tax.invoice",
    #         "in_invoice":   "in_invoice.ref",
    #         # credit note
    #         "out_refund":   "out_refund.ref",
    #         "in_refund":    "in_refund.ref",
    #         # debit note
    #         "out_charge":   "customer.debit.note",
    #         "in_charge":    "vendor.debit.note",
    #         # # deposit
    #         # "out_deposit":  "customer.deposit",
    #         # "in_deposit":   "vendor.deposit",
    #         # # cash
    #         # "out_cash":  "cash.sales",
    #         # "in_cash":   "cash.vendor",
    #     }
    #     seq = TYPE2SEQ[invoice_type] or ""
    #     if not seq:
    #         raise UserError(_('Sequence not founded : %s'%(invoice_type)))
    #     if not self.company_id:
    #         raise UserError(_('Error! You cannot create Not Sequence Code Company Not Null.'))
    #     if not self.branch_id:
    #         raise UserError(_('Error! You cannot create Not Sequence Code Branch Not Null.'))

    #     sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id),('branch_id','=',self.branch_id.id)])
    #     sequence_id = sequence_id and sequence_id[0] or False
    #     if self.sale_type_id and self.sale_type_id.invoice_code:

    #         if self.sale_type_id.invoice_code and self.branch_id: 
    #             sequence_id = self.env['ir.sequence'].search([('code','=',self.sale_type_id.invoice_code),('branch_id','=',self.branch_id.id)])
    #             if sequence_id:
    #                 res = sequence_id.with_context(ir_sequence_date=self.date_invoice).next_by_id()
    #                 return res
    #             else:
    #                 raise UserError(_('Error! You cannot create Not Sequence Code Or Branch.'))

    #             # if any(line.product_id.type == 'product' for line in self.invoice_line_ids.filtered(lambda l: l.product_id)):
    #             #     warning = {
    #             #             'title': _('Warning!'),
    #             #             'message': _('This Sale Order Type For All Type of Product only!'),
    #             #         }
    #             #     return {'warning': warning} 






        

    @api.one
    def _update_tax_vals(inv, move):
        vals = {'move_id': move.id} # link je with taxes
        for vat in inv.vat_lines:
            if 'deposit' in inv.type:
                if vat.tax_id.type_tax_use !='purchase' :
                    # vals.update({"ref":inv._set_sequence_invoice()})
                    vals.update({"ref":inv.number})
            else:
                if not vat.tax_id.amortized_tax_id and vat.tax_id.type_tax_use != 'purchase':
                    # vals.update({"ref":inv._set_sequence_invoice()})
                    vals.update({"ref":inv.number})
                elif vat.tax_id.amortized_tax_id:
                    # vals.update({"ref":inv._set_sequence()[0]})
                    vals.update({"ref":inv.number})
            vat.write(vals)
        for wht in inv.wht_lines:
            if 'deposit' in inv.type:
                wht.write({'move_id': move.id})
        return True

    @api.multi
    def button_get_payments(self):
        payment = self.env['account.payment']
        payment_line = self.env['account.payment.line'].search([('invoice_id', '=', self.id)])
        #for payment_lines in payment_line:
        #payment_lines = payment_line.payment_id.ids
        #payment = payment.search([('id' ,'in', payment_lines.ids)])
        return {
            'name': _('Payments'),
            'view_type': 'form',
            'view_mode': 'tree,form',
            'res_model': 'account.payment',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'domain': [('lines', 'in', [x.id for x in payment_line])],
        }


    @api.multi
    def action_view_asset(self):
        xml_id = "ac_account_thai.action_account_asset_asset_form_ac_thai"
        if xml_id:
            result = self.env.ref(xml_id).read()[0]
            asset_domain = safe_eval(result['domain'])
            asset_domain.append(('invoice_id', '=',self.id ))
            result['domain'] = asset_domain
            return result
        return True

    @api.multi
    def button_get_invoices(self):
        model_deposit_line = self.env["account.deposit.line"]
        deposit_ids = model_deposit_line.search([('deposit_id','=',self.id)])
        domain_ids = [i.invoice_id.id for i in model_deposit_line.browse(deposit_ids.ids)]
        return {
            'name': _('Invoices'),
            'view_type': 'form',
            'view_mode': 'tree,form',
            'res_model': 'account.invoice',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'domain': [('id', 'in', domain_ids)],
        }

    @api.multi
    def button_get_bill_issue(self):
        #bill = self.env['account.bill']
        #for lines in self.bill_line:
            #bill = bill.browse(lines.bill_id.id)
        return {
            'name': _('Bill Issues'),
            'view_type': 'form',
            'view_mode': 'tree,form',
            'res_model': 'account.bill',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'domain': [('lines', 'in', [x.id for x in self.bill_line])],
        }

    @api.multi
    def button_get_refund(self):
        return {
            'name': _('Related Refund'),
            'view_type': 'form',
            'view_mode': 'tree,form',
            'res_model': 'account.invoice',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'domain': [('id', 'in', [x.id for x in self.refund_line])],
        }
    @api.multi
    def button_confirm(self):
        if not self.date_invoice:
            self.write({"date_invoice":time.strftime("%Y-%m-%d")})

        if (self.number=='/' or self.number=='new' or self.number is False):
            number = self._set_sequence()[0]
            self.write({"number":number})
        for cm in self.cash_moves:
            if cm.fund_id:
                max_amount = self.env['account.petty.fund'].search([('id','=',cm.fund_id.id)])
                amt= self._check_func(cm.fund_id,cm.amount,cm.type)
                if amt < 0:
                    raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                if max_amount.max_amount < amt:
                    raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
        #for cash in self.cash_moves:
            #if cash.fund_id:
                #self.cash_moves.update({"state":"posted"})
        self.write({"state":"confirm"})

    @api.multi
    def register_payment(self, payment_line, writeoff_acc_id=False, writeoff_journal_id=False):
        """ Reconcile payable/receivable lines from the invoice with payment_line """
        line_to_reconcile = self.env['account.move.line'].with_context(check_move_validity=False)
        for inv in self:
            line_to_reconcile += inv.move_id.line_ids.filtered(lambda r: not r.reconciled and r.account_id.internal_type in ('payable', 'receivable'))  
        return (line_to_reconcile + payment_line).reconcile(writeoff_acc_id, writeoff_journal_id)

    @api.model
    def _check_cn(self):
        if self.refund_invoice_id:
            if self.type in ['out_refund', 'in_refund']:
                inv = self.env["account.invoice"].browse(self.refund_invoice_id.id)
                if not inv:
                    raise UserError(_('Please check Refund invoice : %s'%(self.refund_invoice_id.number)))
                amount_total_origin = inv.amount_total
                if self.amount_total > amount_total_origin:
                    raise UserError(_('Cannot validate unbalanced amount from %s'%(self.origin)))

    def update_branch_dept(self):
        if self.invoice_line_ids:
            for l in self.invoice_line_ids:
                if not l.branch_id:
                    l.write({'branch_id' : self.branch_id.id,'department_id' : self.department_id.id})
                # if not l.branch_id:
                #     l.write({'branch_id' : self.branch_id.id,'department_id' : self.department_id.id})



    @api.multi
    def action_invoice_open(self):
        vals = {}
        check_amount_untaxed = sum([(l.price_subtotal or 0) for l in self.invoice_line_ids])
        if check_amount_untaxed < self.amount_deposit:
            raise UserError(_('Please check amount : must be less than %s'%(check_amount_untaxed)))
        #if self.amount_deposit and check_amount_untaxed == self.amount_untaxed:
            #raise UserError(_('Please Compute Taxes'))
        if self.type in ['in_deposit','out_deposit','in_cash','out_cash']:
            for wht in self.wht_lines:
                if wht.tax_id.type_tax_use=='sale':
                    vals = {"ref": wht.ref}

        self.compute_taxes()
        self.update_branch_dept()
        
        if vals:
            self.wht_lines.write(vals)


        # if (self.number=='/' or self.number=='new' or self.number is False):
        #     number = self._set_sequence()[0]
        #     self.write({"number":number})
        self._check_cn() #Check credit note amount

        to_open_invoices = self.filtered(lambda inv: inv.state != 'open')
        if to_open_invoices.filtered(lambda inv: inv.amount_total < 0):
            raise UserError(_("You cannot validate an invoice with a negative total amount. You should create a credit note instead."))
        to_open_invoices.action_date_assign()
        to_open_invoices.action_move_create()
        to_open_invoices.action_update_origin()
        return to_open_invoices.invoice_validate()

    @api.model
    def _refund_cleanup_lines(self, lines):
        """ Convert records to dict of values suitable for one2many line creation

            :param recordset lines: records to convert
            :return: list of command tuple for one2many line creation [(0, 0, dict of valueis), ...]
        """
        result = []
        for line in lines:
            values = {}
            for name, field in line._fields.items():
                if name in MAGIC_COLUMNS:
                    continue
                elif field.type == 'many2one':
                    values[name] = line[name].id
                elif field.type not in ['many2many', 'one2many']:
                    values[name] = line[name]
                elif name == 'invoice_line_tax_ids':
                    tax_amortized = 0
                    tax_unamortized = 0
                    for tax in line[name]:
                        if  tax.amortized_tax_id:
                            tax_amortized = tax.amortized_tax_id.id
                        else:
                            tax_unamortized = tax.id
                    if tax_amortized != 0 and tax_unamortized != 0:
                        taxs = self.env['account.tax'].search([('id', 'in', (tax_amortized,tax_unamortized))])
                        values[name] = [(6, 0, taxs.ids)]
                    elif tax_amortized != 0 and tax_unamortized == 0 :
                        taxs = self.env['account.tax'].search([('id', '=', tax_amortized)])
                        values[name] = [(6, 0, taxs.ids)]
                    elif tax_amortized == 0:
                        values[name] = [(6, 0, line[name].ids)]
            result.append((0, 0, values))
        return result

    @api.model
    def _refund_cleanup_lines_2(self, lines):
        result = []
        for line in lines:
            values = {}
            if line.invoice_id:
                values['account_analytic_id'] = line.account_analytic_id.id
                values['account_id'] = line.account_id.id
                values['amount'] = line.amount
                values['amount_rounding'] = line.amount_rounding
                values['amount_total'] = line.amount_total 
                values['base'] = line.base
                values['company_id'] = line.company_id.id
                values['currency_id'] = line.currency_id.id
                values['display_name'] = line.name
                values['invoice_id'] = line.invoice_id.id
                values['name'] = line.name
                values['sequence'] = 1
                values['tax_id'] = line.tax_id.id

                if line.invoice_id.state =='paid':
                    tax = self.env['account.tax'].browse(line.tax_id.id)
                    if tax.amortized_tax_id:
                        values['account_analytic_id'] = line.account_analytic_id.id
                        values['account_id'] = line.account_id.id
                        values['amount'] = line.amount 
                        values['amount_rounding'] = line.amount_rounding
                        values['amount_total'] = line.amount_total 
                        values['base'] = line.base 
                        values['company_id'] = line.company_id.id
                        values['currency_id'] = line.currency_id.id
                        values['display_name'] = tax.amortized_tax_id.name
                        values['invoice_id'] = line.invoice_id.id
                        values['name'] = tax.amortized_tax_id.name
                        values['sequence'] = 1
                        values['tax_id'] = tax.amortized_tax_id.id
            result.append((0, 0, values))
        return result

    @api.model
    def _prepare_refund(self, invoice, date_invoice=None, date=None, description=None, journal_id=None, refund_type=None):
        """ Prepare the dict of values to create the new credit note from the invoice.
            This method may be overridden to implement custom
            credit note generation (making sure to call super() to establish
            a clean extension chain).

            :param record invoice: invoice as credit note
            :param string date_invoice: credit note creation date from the wizard
            :param integer date: force date from the wizard
            :param string description: description of the credit note from the wizard
            :param integer journal_id: account.journal from the wizard
            :return: dict of value to create() the credit note
        """
        values = {}
        for field in self._get_refund_copy_fields():
            if invoice._fields[field].type == 'many2one':
                values[field] = invoice[field].id
            else:
                values[field] = invoice[field] or False

        values['invoice_line_ids'] = self._refund_cleanup_lines(invoice.invoice_line_ids)

        tax_lines = invoice.tax_line_ids
        values['tax_line_ids'] = self._refund_cleanup_lines_2(tax_lines)

        if journal_id:
            journal = self.env['account.journal'].browse(journal_id)
        elif invoice['type'] == 'in_invoice':
            journal = self.env['account.journal'].search([('type', '=', 'purchase')], limit=1)
        else:
            journal = self.env['account.journal'].search([('type', '=', 'sale')], limit=1)
        values['journal_id'] = journal.id

        if refund_type in ('refund','credit_note','cancel', 'modify'):
        #if refund_type in ('refund','credit_note'):
            values['type'] = TYPE2REFUND[invoice['type']]
        else:
            values['type'] = TYPE2CHARGE[invoice['type']]

        values['date_invoice'] = date_invoice or fields.Date.context_today(invoice)
        values['state'] = 'draft'
        values['number'] = False
        values['origin'] = invoice.number
        values['payment_term_id'] = False
        values['refund_invoice_id'] = invoice.id

        # values['ks_global_discount_rate'] = self.ks_global_discount_rate
        # values['ks_global_discount_type'] = self.ks_global_discount_type
        purchase_type_id = False
        # if TYPE2REFUND[invoice['type']] == 'in_invoice':
        purchase_type_id = self.env.ref('__export__.purchase_order_type_10_c716f5a0')

        if TYPE2CHARGE[invoice['type']] == 'in_invoice':
            purchase_type_id = self.env.ref('__export__.purchase_order_type_11_d92bb47d')

        values['purchase_type_id'] = purchase_type_id and purchase_type_id.id or False






        if date:
            values['date'] = date
        if description:
            values['name'] = description
        return values

    def preview_move_create_deposit(self):
        move_obj=self.env['account.move.preview']
        aml_obj = self.env['account.move.preview.lines']

        if not len(self.invoice_line_ids):
            raise UserError(_("Missing invoice Lines"))

        if not self.cash_moves and not self.cheques and not self.bank_moves and not self.credit_cards:
            raise UserError(_("Missing Payment Method"))
        name='/'
        date_invoice = self.date_invoice

        #XXX Cannot update context company_id
        company_id = self.company_id.id
        self.with_context(company_id = company_id)

        partner_name = self.partner_id.name
        lname = _("Deposit from %s ") % partner_name
        vals={ 
                "name": name or '/',
                #"ref": self.name,
                "journal_id": self.journal_id.id,
                "date": date_invoice,
                "company_id": self.company_id.id,
            }
        move=move_obj.create(vals)
        lines = []
        # cash payments
        currency_id = self.currency_id.with_context(date=self.date_invoice,type =self.type,rate = self.currency_rate)
        for cm in self.cash_moves:
            if cm.fund_id:
                max_amount = self.env['account.petty.fund'].search([('id','=',cm.fund_id.id)])
                amt= self._check_func(cm.fund_id,cm.amount,cm.type)
                if amt < 0:
                    raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
                if max_amount.max_amount < amt:
                    raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))
            if cm.type=="in":
                #debit = abs(cm.amount) if cm.amount > 0 else 0.0
                #credit = abs(cm.amount) if cm.amount < 0 else 0.0
                debit = currency_id.compute(abs(cm.amount), self.company_id.currency_id) if cm.amount > 0 else 0.0
                credit = currency_id.compute(abs(cm.amount), self.company_id.currency_id) if cm.amount < 0 else 0.0
            else:
                #debit = abs(cm.amount) if cm.amount < 0 else 0.0
                #credit = abs(cm.amount) if cm.amount > 0 else 0.0
                debit = currency_id.compute(abs(cm.amount), self.company_id.currency_id) if cm.amount < 0 else 0.0
                credit = currency_id.compute(abs(cm.amount), self.company_id.currency_id) if cm.amount > 0 else 0.0
            vals={
                    "account_id": cm.account_id.id,
                    "debit": debit,
                    "credit": credit,
                    "name": lname,
                    "partner_id": self.partner_id.id,
                    "date": date_invoice,
                    'invoice_id':self.id,
            }
            lines.append(vals)
        for cq in self.cheques:
            if cq.type=="in":
                #debit = abs(cq.amount) if cq.amount > 0 else 0.0
                #credit = abs(cq.amount) if cq.amount < 0 else 0.0
                debit = currency_id.compute(abs(cq.amount), self.company_id.currency_id) if cq.amount > 0 else 0.0
                credit = currency_id.compute(abs(cq.amount), self.company_id.currency_id) if cq.amount < 0 else 0.0
            else:
                #debit = abs(cq.amount) if cq.amount < 0 else 0.0
                #credit = abs(cq.amount) if cq.amount > 0 else 0.0
                debit = currency_id.compute(abs(cq.amount), self.company_id.currency_id) if cq.amount < 0 else 0.0
                credit = currency_id.compute(abs(cq.amount), self.company_id.currency_id) if cq.amount > 0 else 0.0
            vals={
                "account_id": cq.account_id.id,
                "debit": debit,
                "credit": credit,
                "name": lname,
                "partner_id": self.partner_id.id,
                "date": date_invoice,
                'invoice_id':self.id,
            }
            lines.append(vals)
            #cq.write({'name': inv_number})
        for cc in self.credit_cards:
            if cc.type=="in":
                #debit = abs(cc.amount) if cc.amount > 0 else 0.0
                #credit = abs(cc.amount) if cc.amount < 0 else 0.0
                debit = currency_id.compute(abs(cc.amount), self.company_id.currency_id) if cc.amount > 0 else 0.0
                credit = currency_id.compute(abs(cc.amount), self.company_id.currency_id) if cc.amount < 0 else 0.0
            else:
                #debit = abs(cc.amount) if cc.amount < 0 else 0.0
                #credit = abs(cc.amount) if cc.amount > 0 else 0.0
                debit = currency_id.compute(abs(cc.amount), self.company_id.currency_id) if cc.amount < 0 else 0.0
                credit = currency_id.compute(abs(cc.amount), self.company_id.currency_id) if cc.amount > 0 else 0.0
            vals={
                "account_id": cc.account_id.id,
                "debit": debit,
                "credit": credit,
                "name": lname,
                "partner_id": self.partner_id.id,
                "date": date_invoice,
                'invoice_id':self.id,
            }
            lines.append(vals)
            #cc.write({'name': inv_number})
        for trans in self.bank_moves:
            fee_amount = (trans.fee_amount or 0.0)
            amount = trans.amount
            if trans.type=="in":
                #debit = abs(amount-fee_amount) if amount > 0 else 0.0
                #credit = abs(amount-fee_amount) if amount < 0 else 0.0
                debit = currency_id.compute(abs(amount-fee_amount), self.company_id.currency_id) if amount > 0 else 0.0
                credit = currency_id.compute(abs(amount-fee_amount), self.company_id.currency_id) if amount < 0 else 0.0
            else:
                #debit = abs(amount+fee_amount) if amount < 0 else 0.0
                #credit = abs(amount+fee_amount) if amount > 0 else 0.0
                debit = currency_id.compute(abs(amount-fee_amount), self.company_id.currency_id) if amount < 0 else 0.0
                credit = currency_id.compute(abs(amount-fee_amount), self.company_id.currency_id) if amount > 0 else 0.0
            vals={
                "account_id": trans.account_id.id,
                "debit" : debit,
                "credit" : credit,
                "name": lname,
                "partner_id": self.partner_id.id,
                "date": date_invoice,
                'invoice_id':self.id,
            }
            lines.append(vals)
            if trans.fee_amount:
                #if not trans.fee_account_id:
                bank_charge_acc = self.company_id.bank_charge
                if not bank_charge_acc:
                    raise UserError(_("Missing bank charge Account"))

                # assign analytic only income,expense account with fee_amount
                analytic_id = False
                if bank_charge_acc.user_type.report_type in ('income','expense'):
                    analytic_id = trans.analytic_account_id and trans.analytic_account_id.id or False
                    vals={
                        "account_id": bank_charge_acc.id,
                        "debit": currency_id.compute(abs(trans.fee_amount), self.company_id.currency_id), #always debit
                        "credit": 0.0,
                        "name": lname,
                        "date": date_invoice,
                        'analytic_account_id': analytic_id,
                        'invoice_id':self.id,
                    }
                    lines.append(vals)
        ref = ''
        for wht in self.wht_lines:
            #ref = wht.ref
            if wht.tax_id.type_tax_use=='purchase' :
                if not ref:
                    ref = self._set_sequence_wht()
                wht.ref = ref
            #elif wht.tax_id.type_tax_use=='sale' :
                #wht.ref = ref
            if not wht.amount:
                continue

            credit = 0.0
            debit  = 0.0
            if wht.tax_id.type_tax_use =="sale":
                debit = wht.amount
            else:
                credit = wht.amount
            vals={
                "account_id": wht.account_id.id,
                "debit": debit,
                "credit": credit,
                "name": lname,
                "partner_id": self.partner_id.id, #FIXME : should leave black
                "date": date_invoice,
                'invoice_id':self.id,
                #"move_id":move.id,
            }
            lines.append(vals)
        vat_total=0.0
        rate_diff=0.0
        for vat in self.vat_lines:
            amt=self.type in ["in_deposit","in_cash"] and vat.amount or -vat.amount
            vat_total+=amt
            vals={
                "account_id": vat.account_id.id,
                "debit": amt>0.0 and abs(amt) or 0.0,
                "credit": amt<0.0 and abs(amt) or 0.0,
                "name": lname,
                "partner_id": self.partner_id.id,
                "date": date_invoice,
                'invoice_id':self.id,
            }
            lines.append(vals)
            if vat.tax_total and vat.tax_total != 0.0:
                    vals= self.get_invoice_Deposit_move_lines_vat_pre()
                    lines.append(vals)
        # Make write-off entry
        if self.payment_difference and self.payment_difference_handling=='reconcile':
            vals={
                "account_id": self.writeoff_account_id.id,
                "name": lname,
                "partner_id": self.partner_id.id,
                "date": date_invoice,
                'invoice_id':self.id,
            }
            #wo_amt = round(self.payment_difference,2)
            wo_amt =  currency_id.compute(self.payment_difference, self.company_id.currency_id)
            if self.type in ["out_deposit","in_deposit","in_cash","out_cash"]:
                vals["debit"]=wo_amt>0 and abs(wo_amt) or 0.0
                vals["credit"]=wo_amt<0 and abs(wo_amt) or 0.0
            lines.append(vals)

        rate_diff-=vat_total
        for line in self.invoice_line_ids:
            #amt_inv = self.type in ['in_deposit','in_cash'] and line.price_subtotal or -line.price_subtotal
            line_currency_id = line.currency_id.with_context(date=self.date_invoice,type =self.type,rate = self.currency_rate)
            amt_inv = self.type in ['in_deposit','in_cash'] and line_currency_id.compute(line.price_subtotal,self.company_id.currency_id) or line_currency_id.compute(- line.price_subtotal,self.company_id.currency_id)
            vals={
                "account_id": line.account_id.id,
                "debit": amt_inv>0 and abs(amt_inv) or 0.0,
                "credit": amt_inv<0 and abs(amt_inv) or 0.0,
                "name": lname,
                "partner_id": self.partner_id.id,
                "date": date_invoice,
                'move_id':move.id,
                'invoice_id':self.id,
            }
            if self.currency_id != self.company_id.currency_id: #Multi Currency
                amt = line.price_subtotal
                vals["amount_currency"] = vals["credit"] > 0 and - amt or amt
                vals["currency_id"] = self.currency_id.id
                vals["credit"] = vals["credit"]
                vals["debit"] = vals["debit"]
            aml_obj.create(vals)

        for l in lines:
            if self.currency_id != self.company_id.currency_id: #Multi Currency
                amt = self.amount_total
                l["amount_currency"] = vals["credit"] > 0 and -amt or amt
                #l["amount_currency"] = -l.get("credit") or l.get("debit")
                l["currency_id"] = self.currency_id.id
                l["credit"] = l["credit"]
                l["debit"] = l["debit"]
            l['move_id']=move.id
            aml_obj.create(l)
        return move



    @api.multi
    def preview_move_create(self):
        """ Creates invoice related analytics and financial move lines """
        account_move = self.env['account.move.preview']
        if self.type in ['in_deposit','out_deposit','in_cash','out_cash']: #Gen JE Deposit
            self.preview_move_create_deposit()
            return True

        for line in self.invoice_line_ids:
            if line.account_id.user_type_id.name=='Fixed Assets' and self.type =='out_invoice':
                self.env['account.asset.asset'].preview_move_line_get_asset(self)
                return True
            # for line_order in  line.purchase_line_id:
            #     # if self.amount_total != line_order.order_id.amount_total:
            #     if self.amount_total != line_order.order_id.amount_total and self.purchase_type_id.code != 'SERVICE':
            #         raise UserError(_('Amount Total invoice not Balance Amount Total purchase Order.'))
        # if self.amount_discount != 0:
        #     raise UserError(_('Please check Discount.'))

        for inv in self:
            if not inv.journal_id.sequence_id:
                raise UserError(_('Please define sequence on the journal related to this invoice.'))
            if not inv.invoice_line_ids:
                raise UserError(_('Please create some invoice lines.'))
            if inv.move_id:
                continue

            ctx = dict(self._context, lang=inv.partner_id.lang)

            if not inv.date_invoice:
                inv.with_context(ctx).write({'date_invoice': fields.Date.context_today(self)})
            company_currency = inv.company_id.currency_id

            # create move lines (one per invoice line + eventual taxes and analytic lines)
            iml = inv.invoice_line_move_line_get()
            iml += inv.tax_line_move_line_get()

            diff_currency = inv.currency_id != company_currency
            # create one move line for the total and possibly adjust the other lines amount
            total, total_currency, iml = inv.with_context(ctx).compute_invoice_totals(company_currency, iml)
            #total = round(total_currency * (self.currency_rate or 1),2) # focus currency rate in invoice currency rate

            name = inv.name or '/'
            if inv.payment_term_id:
                amount_deposit = 0.0
                totlines = inv.with_context(ctx).payment_term_id.with_context(currency_id=company_currency.id,type =inv.type,rate = inv.currency_rate).compute(total, inv.date_invoice)[0]
                ctx['date'] = inv.date or inv.date_invoice
                for i, t in enumerate(totlines):
                    amount_deposit = inv.amount_deposit
                    if inv.currency_id != company_currency:
                        if total_currency < 0:
                            amount_currency = total_currency + inv.amount_deposit
                        else:
                            amount_currency =  total_currency - inv.amount_deposit
                        for inv_dep_line in inv.deposit_line:
                            deposit_line = inv_dep_line.deposit_id.invoice_line_ids and inv_dep_line.deposit_id.invoice_line_ids[0]
                            currency = self.currency_id.with_context(date=self.date_invoice,type =self.type,rate = deposit_line.invoice_id.currency_rate)
                            amount_deposit = currency.compute(inv_dep_line.amount,self.company_id.currency_id)
                    else:
                        amount_currency = False
                    iml.append({
                        'type': 'dest',
                        'name': name,
                        'price': t[1] - amount_deposit if inv.type=='out_invoice' else t[1] + amount_deposit,
                        'account_id': inv.account_id.id,
                        'date_maturity': t[0],
                        'amount_currency': diff_currency and amount_currency,
                        'currency_id': diff_currency and inv.currency_id.id,
                        'invoice_id': inv.id
                    })
            else:
                iml.append({
                    'type': 'dest',
                    'name': name,
                    'price': total - inv.amount_deposit if inv.type=='out_invoice' else total + inv.amount_deposit,
                    'account_id': inv.account_id.id,
                    'date_maturity': inv.date_due,
                    'amount_currency': diff_currency and total_currency,
                    'currency_id': diff_currency and inv.currency_id.id,
                    'invoice_id': inv.id
                })
            if inv.amount_deposit:
                for inv_dep_line in inv.deposit_line:
                    deposit_line = inv_dep_line.deposit_id.invoice_line_ids and inv_dep_line.deposit_id.invoice_line_ids[0]
                    #rate = deposit_line.invoice_id.currency_rate
                    currency = self.currency_id.with_context(date=self.date_invoice,type =self.type,rate = deposit_line.invoice_id.currency_rate)
                    amount = currency.compute(inv_dep_line.amount,self.company_id.currency_id) # * rate
                    iml.append({
                        'type': 'dest',
                        'name': name,
                        'price': amount if inv.type=='out_invoice' else -amount,
                        'account_id': deposit_line and deposit_line.account_id.id,
                        'date_maturity':  inv_dep_line.invoice_id.date_invoice,
                        #'amount_currency': diff_currency and total_currency,
                        'amount_currency': diff_currency and inv_dep_line.amount,
                        'currency_id': diff_currency and inv.currency_id.id,
                        'invoice_id': inv.id
                    })
            partner = self.env['res.partner']._find_accounting_partner(inv.partner_id)
            line = [(0, 0, self.line_get_convert(l, partner.id)) for l in iml]
            line = inv.group_lines(iml, line)

            journal = inv.journal_id.with_context(ctx)
            line = inv.finalize_invoice_move_lines(line)

            date = inv.date_posted or inv.date or inv.date_invoice
            move_vals = {
                'ref': inv.reference or '///',
                'line_ids': line,
                'journal_id': journal.id,
                'date': date,
                'narration': inv.comment,
            }
            ctx['company_id'] = inv.company_id.id
            ctx['invoice'] = inv
            ctx_nolang = ctx.copy()
            ctx_nolang.pop('lang', None)
            account_move.with_context(ctx_nolang).create(move_vals)

        return True

    @api.multi
    def button_preview(self):
        if not self.id:
            raise UserError(_('You cannot data.'))
        else:
            move_preview = self.env['account.move.preview'].search([('invoice_id','=',self.id)])
            move_preview_line = self.env['account.move.preview.lines'].search([('invoice_id','=',self.id)])
            if not move_preview_line:
                self.preview_move_create()
            else:
                move_preview.unlink()
                move_preview_line.unlink()
                self.preview_move_create()
        return {
            'name': _('Preview Journal Entries'),
            'view_type': 'form',
            'view_mode': 'tree',
            'res_model': 'account.move.preview.lines',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'target':"new",
            'context':"{'action_id':active_id}",
            'domain': [('invoice_id', '=', self.id)],
        }


    @api.multi
    @api.returns('self')
    def refund(self, date_invoice=None, date=None, description=None, journal_id=None, refund_type=None):
        new_invoices = self.browse()
        for invoice in self:
            # create the new invoice

            values = self._prepare_refund(invoice, date_invoice=date_invoice, date=date,
                                    description=description, journal_id=journal_id, refund_type=refund_type)
            # values['purchase_type_id'] = 8
            # values['sale_type_id'] = 13
            raise UserError(_('Nothing to print.'))
            refund_invoice = self.create(values)
            refund_invoice.compute_taxes()
            invoice_type = {
                'out_invoice': ('customer invoices credit note'),
                'in_invoice': ('vendor bill credit note'),
                'out_deposit': ('customer Deposit credit note'),
                'in_deposit': ('vendor Deposit credit note'),
                'out_cash': ('customer Cash credit note'),
                'in_cash': ('vendor Cash credit note'),
            }

            message = _("This %s has been created from: <a href=# data-oe-model=account.invoice data-oe-id=%d>%s</a>") % (invoice_type[invoice.type], invoice.id, invoice.number)
            refund_invoice.message_post(body=message)
            new_invoices += refund_invoice
        return new_invoices

    @api.depends("date_due_bill_issue")
    def get_is_bill(self):
        for obj in self:
            # obj.is_bill = obj.date_due_bill_issue
            obj.is_bill = False

    @api.onchange('date_invoice')
    def onchange_date_invoice(self):
        if self.date_invoice:
            self.date_posted = self.date_invoice


    @api.onchange('currency_id','date_invoice','date_posted')
    def onchange_currency_id(self):
        currency_id = self.currency_id.id
        currency = self.env["res.currency"].browse(currency_id).with_context(date=self.date_invoice,type =self.type,rate = self.currency_rate)
        self.amount_deposit_txt = '(%s)%s'%(self.amount_deposit,self.currency_id.symbol)
        if currency:
            if self.type in ('out_invoice','out_refund','out_charge','out_deposit','received'):
                self.currency_rate = currency.sell_rate
                self.currency_rate_date = currency.date
            else:
                self.currency_rate = currency.rate
                self.currency_rate_date = currency.date

    @api.onchange('partner_id', 'company_id')
    def _onchange_partner_id(self):
        res = super(AccountInvoice, self)._onchange_partner_id()
        company_id = self.company_id.id
        p = self.partner_id if not company_id else self.partner_id.with_context(force_company=company_id)
        type = self.type
        if p:
            rec_account = p.property_account_receivable_id
            pay_account = p.property_account_payable_id
            if not rec_account and not pay_account:
                action = self.env.ref('account.action_account_config')
                msg = _('cannot find a chart of accounts for this company, you should configure it. \nplease go to account configuration.')
                raise redirectwarning(msg, action.id, _('go to the configuration panel'))

            if type in ('out_invoice', 'out_refund','out_charge'):
                self.account_id = rec_account.id
                self.payment_term_id = p.property_payment_term_id.id
                self.payment_method_id = p.sale_payment_method_id.id

             
            else:
                self.account_id = pay_account.id
                self.payment_term_id = p.property_supplier_payment_term_id.id
                self.payment_method_id = p.purchase_payment_method_id.id

            payment_term_immediate = self.env.ref('account.account_payment_term_immediate')
            if self.payment_term_id == payment_term_immediate:
                self.date_due = self.date_invoice

        self.onchange_currency_id()
        return res

    @api.onchange('payment_term_id', 'date_invoice')
    def _onchange_payment_term_date_invoice(self):
        date_invoice = self.date_invoice
        if not date_invoice:
            date_invoice = fields.Date.context_today(self)
        if self.payment_term_id:
            pterm = self.payment_term_id
            pterm_list = pterm.with_context(currency_id=self.company_id.currency_id.id).compute(value=1, date_ref=date_invoice)[0]
            self.date_due = max(line[0] for line in pterm_list)

            payment_term_immediate = self.env.ref('account.account_payment_term_immediate')
            if self.payment_term_id == payment_term_immediate:
                self.date_due = date_invoice

        elif self.date_due and (date_invoice > self.date_due):
            self.date_due = date_invoice

    @api.multi
    def match_order_type(self):
        payment_term_immediate = self.env.ref('account.account_payment_term_immediate')
        if self.payment_term_id != payment_term_immediate:
            pterm = self.payment_term_id
            pterm_list = pterm.with_context(currency_id=self.company_id.currency_id.id).compute(value=1, date_ref=self.date_invoice)[0]
            date_due = max(line[0] for line in pterm_list)

            self.update({'date_due' :date_due })
            mv = self.env['account.move'].browse(self.move_id.id)
            mv.line_ids.update({'date_maturity' :date_due })
            # raise UserError(_('Nothing to  %s  print.'))


    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super(AccountInvoice, self).fields_view_get(view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        if self._context.get('menu_active',False):
            if res.get('toolbar',False):
                if res['toolbar'].get('print',False):
                    printlist = []
                    for ls in res['toolbar']['print']:
                        if ls.get('menu_active',False):
                            if self._context.get('menu_active',False) in ls.get('menu_active','').split(','):
                                printlist.append(ls)
                        else:
                            printlist.append(ls)
                    res['toolbar']['print'] = printlist
        return res
