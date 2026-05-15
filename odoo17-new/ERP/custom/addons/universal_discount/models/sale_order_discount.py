# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
import uuid

from itertools import groupby
from datetime import datetime, timedelta
from werkzeug.urls import url_encode

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError
from odoo.models import expression
from odoo.tools import float_is_zero, float_compare, formatLang, date_utils, DEFAULT_SERVER_DATETIME_FORMAT
from odoo.addons import decimal_precision as dp
from pprint import pprint as pp


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    EDIT_STATES = {
        'draft': [('readonly', False)],
        'sent': [('readonly', False)],
        'release': [('readonly', False)],
    }

    READONLY_STATES = {
        'sale': [('readonly', True)],
        'cancel': [('readonly', True)],
        'done': [('readonly', True)],
    }

    partner_invoice_id = fields.Many2one(
        'res.partner', string='Invoice Address',
        readonly=False, required=True,
        states=READONLY_STATES,
        domain="['|', ('company_id', '=', False), ('company_id', '=', company_id)]",)
    partner_shipping_id = fields.Many2one(
        'res.partner', string='Delivery Address', readonly=False, required=True,
        states=READONLY_STATES,
        domain="['|', ('company_id', '=', False), ('company_id', '=', company_id)]",)

    discount_percent = fields.Float(string='Discount (%)',  readonly=False, states=READONLY_STATES, digits=dp.get_precision('Discount'), default=0.0)
    discount_amount = fields.Monetary(string='Discount Amount',
                                         readonly=True,
                                         compute='_amount_all', store=True, tracking= 5)
    discount_fix = fields.Monetary(string='Discount Fix',  readonly=False, states=READONLY_STATES, digits=dp.get_precision('Discount'), default=0.0)
    discount_total = fields.Monetary(string='Discount Total',
                                         readonly=True,
                                         compute='_amount_all', store=True, tracking=5)
    after_discount = fields.Monetary(string='Subtotal', digits=dp.get_precision('Discount'), default=0.0, compute='_amount_all')




    @api.depends('order_line.price_total','order_line.after_line_discount' ,'discount_fix' ,'discount_percent')
    def _amount_all(self):
        """
        Compute the total amounts of the SO.
        """
        for obj in self:
            amount_untaxed = amount_tax  =  discount_total = after_discount =  discount_amount = 0.0
            for line in obj.order_line:
                price = line.price_unit - (line.price_unit * (line.discount / 100))
                price -= (line.discount_fix / (line.product_uom_qty if line.product_uom_qty != 0 else 1))
                taxes = line.tax_id.compute_all(price, line.order_id.currency_id, line.product_uom_qty, product=line.product_id, partner=line.order_id.partner_id)
                amount_untaxed += taxes['total_excluded']
                amount_tax += line.price_tax
  
            discount_amount = amount_untaxed * (obj.discount_percent / 100)
            discount_total = discount_amount + obj.discount_fix
            after_discount = amount_untaxed - discount_total

            obj.update_BF_discount()

            obj.update({
                'amount_untaxed': amount_untaxed ,
                'discount_amount': discount_amount ,
                'discount_total': discount_total ,
                'after_discount': after_discount ,
                'amount_tax': amount_tax,
                'amount_total': amount_untaxed - discount_total + amount_tax,

            })

    @api.onchange('discount_percent', 'discount_fix', 'discount_total', 'order_line')
    def _onchange_discount(self):
        for obj in self:
            base = sum(o.after_line_discount for o in obj.order_line)
            discount_amount = base * (obj.discount_percent / 100)
            discount_fix = obj.discount_fix * ((base / obj.amount_untaxed) if obj.amount_untaxed else 0)
            for line in obj.order_line:
                factor = (line.after_line_discount / base) if base else 0
                global_discount_amount = discount_amount * factor
                global_discount_fix = discount_fix * factor
                global_discount_total = global_discount_amount + global_discount_fix
                after_global_discount = line.after_line_discount - global_discount_total
                line.update({
                    'global_discount_amount': global_discount_amount ,
                    'global_discount_fix': global_discount_fix ,
                    'global_discount_total': global_discount_total ,
                    'after_global_discount': after_global_discount,
                })


    def update_BF_discount(self):
        for obj in self:
            base = sum(o.after_line_discount for o in obj.order_line)
            discount_amount = base * (obj.discount_percent / 100)
            discount_fix = obj.discount_fix * ((base / obj.amount_untaxed) if obj.amount_untaxed else 0)
            for line in obj.order_line:
                factor = (line.after_line_discount / base) if base else 0
                global_discount_amount = discount_amount * factor
                global_discount_fix = discount_fix * factor
                global_discount_total = global_discount_amount + global_discount_fix
                after_global_discount = line.after_line_discount - global_discount_total
                line.update({
                    'global_discount_amount': global_discount_amount ,
                    'global_discount_fix': global_discount_fix ,
                    'global_discount_total': global_discount_total ,
                    'after_global_discount': after_global_discount,
                })


    def _get_invoiceable_lines(self, final=False):
        """Return the invoiceable lines for order `self`."""
        down_payment_line_ids = []
        invoiceable_line_ids = []
        pending_section = None
        precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')

        for line in self.order_line:
            if line.display_type == 'line_section':
                # Only invoice the section if one of its lines is invoiceable
                pending_section = line
                continue
            if line.display_type != 'line_note' and float_is_zero(line.qty_to_invoice, precision_digits=precision):
                continue
            if line.qty_to_invoice > 0 or (line.qty_to_invoice < 0 and final) or line.display_type == 'line_note':
                if line.is_downpayment:
                    # Keep down payment lines separately, to put them together
                    # at the end of the invoice, in a specific dedicated section.
                    down_payment_line_ids.append(line.id)
                    continue
                if pending_section:
                    invoiceable_line_ids.append(pending_section.id)
                    pending_section = None
                invoiceable_line_ids.append(line.id)

        return self.env['sale.order.line'].browse(invoiceable_line_ids + down_payment_line_ids)


    
    def _create_invoices(self, grouped=False, final=False, date=None):
        """
        Create the invoice associated to the SO.
        :param grouped: if True, invoices are grouped by SO id. If False, invoices are grouped by
                        (partner_invoice_id, currency)
        :param final: if True, refunds will be generated if necessary
        :returns: list of created invoices
        """
        if not self.env['account.move'].check_access_rights('create', False):
            try:
                self.check_access_rights('write')
                self.check_access_rule('write')
            except AccessError:
                return self.env['account.move']

        # 1) Create invoices.
        invoice_vals_list = []
        invoice_item_sequence = 0 # Incremental sequencing to keep the lines order on the invoice.
        for order in self:
            order = order.with_company(order.company_id)
            current_section_vals = None
            down_payments = order.env['sale.order.line']

            invoice_vals = order._prepare_invoice()
            invoiceable_lines = order._get_invoiceable_lines(final)

            if not any(not line.display_type for line in invoiceable_lines):
                continue

            invoice_line_vals = []
            down_payment_section_added = False
            for line in invoiceable_lines:
                if not down_payment_section_added and line.is_downpayment:
                    # Create a dedicated section for the down payments
                    # (put at the end of the invoiceable_lines)
                    invoice_line_vals.append(
                        (0, 0, order._prepare_down_payment_section_line(
                            sequence=invoice_item_sequence,
                        )),
                    )
                    down_payment_section_added = True
                    invoice_item_sequence += 1
                invoice_line_vals.append(
                    (0, 0, line._prepare_invoice_line(
                        sequence=invoice_item_sequence,
                    )),
                )
                invoice_item_sequence += 1

            invoice_vals['invoice_line_ids'] += invoice_line_vals
            invoice_vals_list.append(invoice_vals)

        if not invoice_vals_list:
            raise self._nothing_to_invoice_error()

        # 2) Manage 'grouped' parameter: group by (partner_id, currency_id).
        if not grouped:
            new_invoice_vals_list = []
            invoice_grouping_keys = self._get_invoice_grouping_keys()
            invoice_vals_list = sorted(
                invoice_vals_list,
                key=lambda x: [
                    x.get(grouping_key) for grouping_key in invoice_grouping_keys
                ]
            )
            for grouping_keys, invoices in groupby(invoice_vals_list, key=lambda x: [x.get(grouping_key) for grouping_key in invoice_grouping_keys]):
                origins = set()
                payment_refs = set()
                refs = set()
                ref_invoice_vals = None
                for invoice_vals in invoices:
                    if not ref_invoice_vals:
                        ref_invoice_vals = invoice_vals
                    else:
                        ref_invoice_vals['invoice_line_ids'] += invoice_vals['invoice_line_ids']
                    origins.add(invoice_vals['invoice_origin'])
                    payment_refs.add(invoice_vals['payment_reference'])
                    refs.add(invoice_vals['ref'])
                ref_invoice_vals.update({
                    'ref': ', '.join(refs)[:2000],
                    'invoice_origin': ', '.join(origins),
                    'payment_reference': len(payment_refs) == 1 and payment_refs.pop() or False,
                })
                new_invoice_vals_list.append(ref_invoice_vals)
            invoice_vals_list = new_invoice_vals_list

        if len(invoice_vals_list) < len(self):
            SaleOrderLine = self.env['sale.order.line']
            for invoice in invoice_vals_list:
                sequence = 1
                for line in invoice['invoice_line_ids']:
                    line[2]['sequence'] = SaleOrderLine._get_invoice_line_sequence(new=sequence, old=line[2]['sequence'])
                    sequence += 1

        moves = self.env['account.move'].sudo().with_context(check_move_validity=False,default_move_type='out_invoice').create(invoice_vals_list)

        # # if final:
        # #     moves.sudo().filtered(lambda m: m.amount_total < 0).action_switch_invoice_into_refund_credit_note()
        # # # for move in moves:
        # # #     move.message_post_with_view('mail.message_origin_link',
        # # #         values={'self': move, 'origin': move.line_ids.mapped('sale_line_ids.order_id')},
        # # #         subtype_id=self.env.ref('mail.mt_note').id
        # # #     )
        return moves















                

class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    price_amount = fields.Monetary(string='Amount', compute='_compute_amount', readonly=True, store=True)
    discount_amount = fields.Monetary(string='Discount Amount', digits='Product Price', compute='_compute_amount')
    discount_fix = fields.Monetary(string='Discount Amount', digits='Product Price', default=0.0)
    discount_total = fields.Monetary(string='Discount Total', digits='Product Price', compute='_compute_amount')
    after_line_discount = fields.Monetary(string='Subtotal', digits='Product Price', compute='_compute_amount')

    global_discount_fix = fields.Monetary(string='Discount Fix', default=0.0)
    global_discount_amount = fields.Monetary(string='Discount Amount', default=0.0)
    global_discount_total = fields.Monetary(string='Discount Total', default=0.0)
    after_global_discount = fields.Monetary(string='After Discount', default=0.0)




    @api.depends('product_uom_qty', 'price_unit', 'tax_id', 'discount', 'discount_fix', 'global_discount_total')
    def _compute_amount(self):
        """
        Compute the amounts of the SO line.
        """
        for line in self:

            # # line.price_amount = line.price_unit * line.product_uom_qty
            # # line.discount_amount = line.price_amount * (line.discount / 100)
            # # line.discount_total = line.discount_amount + line.discount_fix
            # # line.after_line_discount = line.price_amount - line.discount_total
            price = line.price_unit - (line.price_unit * (line.discount / 100))
            price -= (line.discount_fix / (line.product_uom_qty if line.product_uom_qty != 0 else 1))
            # price -= (line.global_discount_total / (line.product_uom_qty if line.product_uom_qty != 0 else 1))






            tax_results = self.env['account.tax'].with_company(line.company_id)._compute_taxes([
                line._convert_to_tax_base_line_dict()
            ])
            totals = list(tax_results['totals'].values())[0]
            amount_untaxed = totals['amount_untaxed']
            amount_tax = totals['amount_tax']

            line.update({
                # # 'discount_amount': line.discount_amount ,
                # # 'discount_total': line.discount_total ,
                # # 'price_unit': line.price_unit ,

                'price_subtotal': amount_untaxed,
                'price_tax': amount_tax,
                'price_total': amount_untaxed + amount_tax,
            })


    # ดึงมาจาก v17
    def _convert_to_tax_base_line_dict(self, **kwargs):
        self.ensure_one()
        line = self
        line.price_amount = line.price_unit * line.product_uom_qty
        line.discount_amount = line.price_amount * (line.discount / 100)
        line.discount_total = line.discount_amount + line.discount_fix
        line.after_line_discount = line.price_amount - line.discount_total
        price = line.price_unit - (line.price_unit * (line.discount / 100))
        price -= (line.discount_fix / (line.product_uom_qty if line.product_uom_qty != 0 else 1))
        price -= (line.global_discount_total / (line.product_uom_qty if line.product_uom_qty != 0 else 1))


        return self.env['account.tax']._convert_to_tax_base_line_dict(
            self,
            partner=self.order_id.partner_id,
            currency=self.order_id.currency_id,
            product=self.product_id,
            taxes=self.tax_id,
            price_unit=price,
            quantity=self.product_uom_qty,
            discount=0.0,
            price_subtotal=self.price_subtotal,
            **kwargs,
        )


    # ดึงมาจาก v17 
    def _get_discount_from_total_discount(self):
        """Calculate the discount percentage from the fixed discount amount."""
        self.ensure_one()
        if not self.discount_total:
            return 0.0

        return ((self.price_unit != 0) and ((self.discount_total) / self.price_unit) * 100 or 0.00 )



    def qo_count(self):
        r = {}
        domain = [
            ('state', 'in', ['draft', 'approve', 'sent', 'release']),
            ('product_id', 'in', self.ids),
        ]
        for group in self.env['sale.order.line'].read_group(domain, ['product_id', 'product_uom_qty'], ['product_id']):
            r[group['product_id'][0]] = group['product_uom_qty']
        for product in self:
            product.sales_count = r.get(product.id, 0)
        return r





    def _prepare_invoice_line(self, **optional_values):
        self.ensure_one()
        res = super()._prepare_invoice_line(**optional_values)

        res.update(
            {
                "discount": self.discount,
                "discount_fix": self.discount_fix,
                "after_global_discount": self.after_global_discount,
                "global_discount_fix": self.global_discount_fix,
                "global_discount_total": self.global_discount_total,
                "global_discount_amount": self.global_discount_amount,
            })
        return res




    # # # @api.onchange('product_id')
    # # # def product_id_change(self):
    # # #     if not self.product_id:
    # # #         return {'domain': {'product_uom': [],'brand_id': []}}

    # # #     vals = {}
    # # #     domain = {'product_uom': [('category_id', '=', self.product_id.uom_id.category_id.id)]}
    # # #     if not (self.product_uom and (self.product_id.uom_id.category_id.id == self.product_uom.category_id.id)):
    # # #         vals['product_uom'] = self.product_id.uom_id

    # # #     product = self.product_id.with_context(
    # # #         lang=self.order_id.partner_id.lang,
    # # #         partner=self.order_id.partner_id.id,
    # # #         quantity=self.product_uom_qty,
    # # #         date=self.order_id.date_order,
    # # #         pricelist=self.order_id.pricelist_id.id,
    # # #         uom=self.product_uom.id
    # # #     )

    # # #     # name = product.name_get()[0][1]
    # # #     name = product.name_template
    # # #     if product.description_sale:
    # # #         name += '\n' + product.description_sale
    # # #     vals['name'] = name
    # # #     vals['brand_id'] = self.product_id.product_tmpl_id.product_brand_id and self.product_id.product_tmpl_id.product_brand_id.id or False

				
    # # #     self._compute_tax_id()

    # # #     if self.order_id.pricelist_id and self.order_id.partner_id:
    # # #         x=self.env['account.tax']._fix_tax_included_price(product.price, product.taxes_id, self.tax_id)
    # # #         vals['price_unit'] = x
    # # #         vals['price_unit_std'] = x
    # # #     if self.order_id.type_id and self.order_id.type_id.route_id:
    # # #         vals['route_id'] = self.order_id.type_id.route_id.id or False
		
    # # #     self.update(vals)
    # # #     return {'domain': domain}
    @api.depends('product_id', 'product_uom', 'product_uom_qty')
    def _compute_price_unit(self):
        res = super()._compute_price_unit()
        self._compute_tax_id()
        return res
            
    # # # # # # # # # # # # # # # # # # # # # @api.onchange('price_unit','price_unit','discount','discount_fix','product_uom_qty')
    # # # # # # # # # # # # # # # # # # # # # def _change_price_unit(self):

    # # # # # # # # # # # # # # # # # # # # #     for line in self:
    # # # # # # # # # # # # # # # # # # # # #         if not line.product_id:
    # # # # # # # # # # # # # # # # # # # # #             return False
    # # # # # # # # # # # # # # # # # # # # #         product_id = line.product_id
    # # # # # # # # # # # # # # # # # # # # #         minprice = product_id.standard_price

    # # # # # # # # # # # # # # # # # # # # #         price = line.price_unit - (line.price_unit * (line.discount / 100))
    # # # # # # # # # # # # # # # # # # # # #         price -= (line.discount_fix / (line.product_uom_qty if line.product_uom_qty != 0 else 1))
    # # # # # # # # # # # # # # # # # # # # #         if price < minprice:
    # # # # # # # # # # # # # # # # # # # # #             if line.discount:
    # # # # # # # # # # # # # # # # # # # # #                 raise ValidationError(_("Unit Price should not be less than Control Price! Minimum = %s  Price = %s Discount=%s%%")% (str(minprice),str(price),str(line.discount_total)))
    # # # # # # # # # # # # # # # # # # # # #             else:
    # # # # # # # # # # # # # # # # # # # # #                 raise ValidationError(_("Unit Price should not be less than Control Price! Minimum = %s  Price = %s")% (str(minprice),str(price)))
    # # # # # # # # # # # # # # # # # # # # #     return


        
    # # # # @api.constrains("product_id", "price_unit", 'discount','discount_fix','product_uom_qty')
    # # # # def _check_price(self):
    # # # #     for line in self.sudo():
    # # # #         if line.product_id:
    # # # #             product_id = line.product_id
    # # # #             minprice = product_id.standard_price

    # # # #             price = line.price_unit - (line.price_unit * (line.discount / 100))
    # # # #             price -= (line.discount_fix / (line.product_uom_qty if line.product_uom_qty != 0 else 1))

    # # # #             if price < minprice:
    # # # #                 if line.discount or line.discount_fix:
    # # # #                     raise ValidationError(_("Unit Price should not be less than Control Price! Minimum = %s  Price = %s Discount=%s%%")% (str(minprice),str(price),str(line.discount_total)))
    # # # #                 else:
    # # # #                     raise ValidationError(_("Unit Price should not be less than Control Price! Minimum = %s  Price = %s")% (str(minprice),str(price)))