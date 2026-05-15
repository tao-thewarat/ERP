# -*- coding: utf-8 -*-


from odoo import api, exceptions, fields, models, _
from odoo.tools import float_is_zero, float_compare, pycompat
from odoo.tools.misc import formatLang

from odoo.exceptions import AccessError, UserError, RedirectWarning, ValidationError, Warning
from odoo.addons import decimal_precision as dp
import logging

_logger = logging.getLogger(__name__)

# mapping invoice type to journal type
TYPE2JOURNAL = {
    'out_invoice': 'sale',
    'in_invoice': 'purchase',
    'out_refund': 'sale',
    'in_refund': 'purchase',
    # debit note
    'out_charge': 'sale',
    'in_charge': 'purchase',
    # cash
    'out_cash':'sale',
    'in_cash':'purchase',

}

# mapping invoice type to refund type
TYPE2REFUND = {
    'out_invoice': 'out_refund',        # Customer Invoice
    'in_invoice': 'in_refund',          # Vendor Bill
    'out_refund': 'out_invoice',        # Customer Credit Note
    'in_refund': 'in_invoice',          # Vendor Credit Note
    'out_charge': 'out_refund',         # Customer debit note
    'in_charge': 'in_refund',           # Customer debit note
    'out_cash':'out_refund',
    'in_cash':'in_refund',
}

MAGIC_COLUMNS = ('id', 'create_uid', 'create_date', 'write_uid', 'write_date')


class AccountInvoiceLine(models.Model):
    _inherit = "account.invoice.line"

    # @api.one
    # @api.depends('price_unit', 'discount', 'invoice_line_tax_ids', 'quantity',
    #     'product_id', 'invoice_id.partner_id', 'invoice_id.currency_id', 'invoice_id.company_id',
    #     'invoice_id.date_invoice', 'invoice_id.date')
    # def _compute_price(self):
    #     currency = self.invoice_id and self.invoice_id.currency_id or None
    #     price =(self.price_unit * self.quantity) * (1 - (self.discount or 0.0) / 100.0)
    #     # price = price - self.price_discount
    #     taxes = False
    #     if self.invoice_line_tax_ids:
    #         taxes = self.invoice_line_tax_ids.compute_all(price, currency, 1, product=self.product_id, partner=self.invoice_id.partner_id)
    #     self.price_subtotal = price_subtotal_signed = taxes['total_excluded'] if taxes else self.quantity * price
    #     #self.price_subtotal = taxes['total_excluded'] if taxes else self.quantity * price
    #     #self.price_subtotal = self.price_subtotal # * (1 - (self.discount or 0.0) / 100.0)
    #     #self.price_subtotal = self.price_subtotal # - self.price_discount
    #     self.after_global_discount = price_subtotal_signed = self.price_subtotal - self.global_discount_total
    #     self.price_total = taxes['total_included'] if taxes else self.price_subtotal
    #     if self.invoice_id.currency_id and self.invoice_id.currency_id != self.invoice_id.company_id.currency_id:
    #         price_subtotal_signed = self.invoice_id.currency_id.with_context(date=self.invoice_id._get_currency_rate_date(),type=self.invoice_id.type).compute(price_subtotal_signed, self.invoice_id.company_id.currency_id)
    #     sign = self.invoice_id.type in ['in_refund', 'out_refund'] and -1 or 1
    #     self.price_subtotal_signed = price_subtotal_signed * sign
    #     self.after_global_discount_signed = price_subtotal_signed * sign



    @api.one
    @api.depends('price_unit', 'discount', 'invoice_line_tax_ids', 'quantity', 'sh_sec_qty',
        'product_id', 'invoice_id.partner_id', 'invoice_id.currency_id', 'invoice_id.company_id',
        'invoice_id.date_invoice', 'invoice_id.date')
    def _compute_price(self):
        currency = self.invoice_id and self.invoice_id.currency_id or None
        price = self.price_unit * (1 - (self.discount or 0.0) / 100.0)
        taxes = False
        if self.invoice_line_tax_ids:
            taxes = self.invoice_line_tax_ids.compute_all(price, currency, self.sh_sec_qty, product=self.product_id, partner=self.invoice_id.partner_id)
        self.price_subtotal = price_subtotal_signed = taxes['total_excluded'] if taxes else self.sh_sec_qty * price

        self.after_global_discount = price_subtotal_signed = self.price_subtotal - self.global_discount_total
        self.price_total = taxes['total_included'] if taxes else self.price_subtotal
        if self.invoice_id.currency_id and self.invoice_id.currency_id != self.invoice_id.company_id.currency_id:
            price_subtotal_signed = self.invoice_id.currency_id.with_context(date=self.invoice_id._get_currency_rate_date()).compute(price_subtotal_signed, self.invoice_id.company_id.currency_id,True)



        sign = self.invoice_id.type in ['in_refund', 'out_refund'] and -1 or 1
        self.price_subtotal_signed = price_subtotal_signed * sign
        self.after_global_discount_signed = price_subtotal_signed * sign







    @api.depends('invoice_line_tax_ids')
    def _type_tax(self):
        type_tax = ""
        for obj in self:
            if obj.invoice_line_tax_ids:
                for tax in obj.invoice_line_tax_ids:
                    if tax.tax_group == 'vat' :
                        type_tax = "vat"
            obj.type_tax = type_tax
        return type_tax

    @api.depends('invoice_line_tax_ids')
    def _type_wht(self):
        type_wht = ""
        for obj in self:
            if obj.invoice_line_tax_ids:
                for tax in obj.invoice_line_tax_ids:
                    if tax.tax_group in ('wht'):
                        type_wht = "wht"
            obj.type_wht = type_wht
        return type_wht

    @api.depends('analytic_tag_ids')
    def _type_tag(self):
        type_tag = 't'
        for obj in self:
            if obj.analytic_tag_ids:
                type_tag = 'f'
            else:
                type_tag = 't'
        obj.type_tag = type_tag
        return type_tag


    branch_id = fields.Many2one('res.branch', string='Branch')
    department_id = fields.Many2one('hr.department', 'Department')



    type_tax = fields.Char("type tax",compute ="_type_tax")
    type_wht = fields.Char("type wht",compute ="_type_wht")
    type_tag = fields.Char("type tag",compute ="_type_tag",default='t')
    price_discount = fields.Monetary(string='Discount Amt', help="Discount Amount")
    quantity = fields.Float(string='Quantity',digits=dp.get_precision('Product Price'),required=True, default=1)
    asset_id = fields.Many2one("account.asset.asset", "Asset", readonly=True,copy=False, index=True)

    global_discount_fix = fields.Float(string='Discount Fix', default=0.0)
    global_discount_amount = fields.Float(string='Discount Amount', default=0.0)
    global_discount_total = fields.Float(string='Discount Total', default=0.0)
    after_global_discount = fields.Float(string='After Discount', default=0.0)
    after_global_discount_signed = fields.Float(string='After Discount Signed', default=0.0)

    def get_invoice_line_account(self, type, product, fpos, company):
        accounts = product.product_tmpl_id.get_product_accounts(fpos)
        if type in ('out_invoice', 'out_refund', 'out_deposit','out_charge','out_cash'):
            return accounts['income']
        return accounts['expense']

    @api.onchange('product_id')
    def _onchange_product_id(self):
        domain = {}
        if not self.invoice_id:
            return

        part = self.invoice_id.partner_id
        fpos = self.invoice_id.fiscal_position_id
        company = self.invoice_id.company_id
        currency = self.invoice_id.currency_id
        type = self.invoice_id.type
        department = self.invoice_id.department_id
        branch = self.invoice_id.branch_id

        if department and not self.department_id:
            self.department_id = department.id
        if branch and not self.branch_id:
            self.branch = branch.id
        #if type == 'in_cash':
            #self.invoice_id.account_id = self.invoice_id.journal_id.default_credit_account_id.id
        #elif type == 'out_cash':
            #self.invoice_id.account_id = self.invoice_id.journal_id.default_debit_account_id.id

        if type not in ['in_cash','out_cash']:
            if not part:
                warning = {
                        'title': _('Warning!'),
                        'message': _('You must first select a partner!'),
                    }
                return {'warning': warning}

        if not self.product_id:
            if type not in ('in_invoice', 'in_refund','in_charge','in_cash'):
                self.price_unit = 0.0
            domain['uom_id'] = []
        else:
            if part.lang:
                product = self.product_id.with_context(lang=part.lang)
            else:
                product = self.product_id

            self.name = product.partner_ref
            account = self.get_invoice_line_account(type, product, fpos, company)
            if account:
                self.account_id = account.id
            self._set_taxes()

            if type in ('in_invoice', 'in_refund', 'in_charge', 'in_cash'):
                if product.description_purchase:
                    self.name += '\n' + product.description_purchase
            else:
                if product.description_sale:
                    self.name += '\n' + product.description_sale

            if not self.uom_id or product.uom_id.category_id.id != self.uom_id.category_id.id:
                self.uom_id = product.uom_id.id
            domain['uom_id'] = [('category_id', '=', product.uom_id.category_id.id)]

            if company and currency:
                currency_by_date = currency.with_context(dict(self._context or {}, date=self.invoice_id.date_invoice)).rate
                if company.currency_id != currency:
                    if company.currency_id.rate < currency_by_date:
                        self.price_unit = self.price_unit / currency_by_date
                    else:
                        self.price_unit = self.price_unit * currency_by_date

                if self.uom_id and self.uom_id.id != product.uom_id.id:
                    self.price_unit = product.uom_id._compute_price(self.price_unit, self.uom_id)

        return {'domain': domain}

    def _set_taxes(self):
        """ Used in on_change to set taxes and price."""
        if self.invoice_id.type in ('out_invoice', 'out_refund','out_charge', 'out_deposit','out_cash'):
            taxes = self.product_id.taxes_id or self.account_id.tax_ids
        else:
            taxes = self.product_id.supplier_taxes_id or self.account_id.tax_ids

        # Keep only taxes of the company
        company_id = self.company_id or self.env.user.company_id
        taxes = taxes.filtered(lambda r: r.company_id == company_id)

        self.invoice_line_tax_ids = fp_taxes = self.invoice_id.fiscal_position_id.map_tax(taxes, self.product_id, self.invoice_id.partner_id)

        fix_price = self.env['account.tax']._fix_tax_included_price
        if self.invoice_id.type in ('in_invoice', 'in_refund','in_cash'):
            self.price_unit = 0.0
            prec = self.env['decimal.precision'].precision_get('Product Price')
            if not self.price_unit or float_compare(self.price_unit, self.product_id.standard_price, precision_digits=prec) == 0:
                self.price_unit = fix_price(self.product_id.standard_price, taxes, fp_taxes)
        else:
            self.price_unit = fix_price(self.product_id.lst_price, taxes, fp_taxes)

    @api.model
    def create(self, vals):
        res = super(AccountInvoiceLine, self).create(vals)
        res.invoice_id.compute_taxes()
        return res

    @api.multi
    def write(self, vals):
        res = super(AccountInvoiceLine, self).write(vals)
        if 'quantity' in vals or 'price_unit' in vals or 'invoice_line_tax_ids' in vals or 'product_id' in vals or 'currency_id' in vals:
            self.invoice_id.compute_taxes()
        return res
