# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

import time

from odoo import api, fields, models, _
from odoo.exceptions import UserError
import logging
logger = logging.getLogger(__name__)

class SaleAdvancePaymentInv(models.TransientModel):
    _inherit = "sale.advance.payment.inv"
    _description = "Sales Advance Payment Invoice"

    @api.model
    def default_get(self, fields):
        res = super().default_get(fields)
        if not set(fields) & set(['deposit_taxes_id', 'product_id']):
            return res
        if self._context.get('active_model') == 'sale.order' and self._context.get('active_id', False):
            sale_order = self.env['sale.order'].browse(self._context.get('active_id'))
            tax_ids = self._default_product_id().taxes_id.filtered(lambda x: x.company_id == sale_order.company_id)
            res['deposit_taxes_id'] = tax_ids or False
        return res
    


    # @api.model
    # def _default_deposit_taxes_ids(self):
    #     if self._context.get('active_model') == 'sale.order' and self._context.get('active_id', False):
    #         sale_order = self.env['sale.order'].browse(self._context.get('active_id'))

    #     return self._default_product_id().taxes_id.filtered(lambda x: x.company_id == sale_order.company_id)


    # deposit_taxes_id = fields.Many2many("account.tax", string="Customer Taxes", help="Taxes used for deposits", default=_default_deposit_taxes_ids)

    # Call เรียกสำหรับ invoice ส่วนลด 
    def _prepare_invoice_values(self, order, name, amount, so_line):
        invoice_date = fields.Date.today()
        invoice_vals = {

            # 'invoice_date' : invoice_date,
            'ref': order.client_order_ref,
            'move_type': 'out_invoice',
            'invoice_origin': order.name,
            'invoice_user_id': order.user_id.id,
            'narration': order.note,
            'partner_id': order.partner_invoice_id.id,
            'fiscal_position_id': (order.fiscal_position_id or order.fiscal_position_id.get_fiscal_position(order.partner_id.id)).id,
            'partner_shipping_id': order.partner_shipping_id.id,
            'currency_id': order.pricelist_id.currency_id.id,
            'payment_reference': order.reference,
            'invoice_payment_term_id': order.payment_term_id.id,
            'partner_bank_id': order.company_id.partner_id.bank_ids[:1].id,
            'team_id': order.team_id.id,
            'campaign_id': order.campaign_id.id,
            'medium_id': order.medium_id.id,
            'source_id': order.source_id.id,
            'invoice_line_ids': [(0, 0, {
                'name': name,
                'price_unit': amount,
                'quantity': 1.0,
                'product_id': self.product_id.id,
                'product_uom_id': so_line.product_uom.id,
                'discount': so_line.discount,
                'discount_fix': so_line.discount_fix,
                'global_discount_total' : so_line.global_discount_total,
                'tax_ids': [(6, 0, so_line.tax_id.ids)],
                'sale_line_ids': [(6, 0, [so_line.id])],

                'analytic_tag_ids': [(6, 0, so_line.analytic_tag_ids.ids)],
                'analytic_account_id': order.analytic_account_id.id if not so_line.display_type and order.analytic_account_id.id else False,

            })],
        }

        return invoice_vals






    def _get_advance_details(self, order):
        context = {'lang': order.partner_id.lang}
        if self.advance_payment_method == 'percentage':
            if all(self.product_id.taxes_id.mapped('price_include')):
                # amount = order.amount_total * self.amount / 100
                amount = order.after_discount * self.amount / 100
            else:
                amount = order.after_discount * self.amount / 100
            name = _("Down payment of %s%%") % (self.amount)
        else:
            amount = self.fixed_amount
            # name = _('Down Payment')
            name = _("Down payment of %s") % (amount)
        del context

        return amount, name


    #kitcle สำหรับ Adv ส่วนลดต่างๆ

    def _create_invoice(self, order, so_line, amount):
        # invoice = super(SaleAdvancePaymentInv, self)._create_invoice(order, so_line, amount)

        if (self.advance_payment_method == 'percentage' and self.amount <= 0.00) or (self.advance_payment_method == 'fixed' and self.fixed_amount <= 0.00):
            raise UserError(_('The value of the down payment amount must be positive.'))

        amount, name = self._get_advance_details(order)

        invoice_vals = self._prepare_invoice_values(order, name, amount, so_line)

        if order.fiscal_position_id:
            invoice_vals['fiscal_position_id'] = order.fiscal_position_id.id
        invoice = self.env['account.move'].sudo().create(invoice_vals).with_user(self.env.uid)
        invoice.message_post_with_view('mail.message_origin_link',
                    values={'self': invoice, 'origin': order},
                    subtype_id=self.env.ref('mail.mt_note').id)

        # # if invoice:
        # #     invoice['ks_global_discount_rate'] = order.ks_global_discount_rate
        # #     invoice['ks_global_discount_type'] = order.ks_global_discount_type

        # #     invoice['discount_fix'] = order.discount_fix
        # #     invoice['discount_percent'] = order.discount_percent
            # # invoice['discount_amount'] = order.discount_amount
            # # invoice['discount_total'] = order.discount_total


            # # invoice['department_id'] = order.department_id and order.department_id.id
            # # invoice['project_id'] = order.project_id and order.project_id.id
            # # invoice['branch_id'] = order.branch_id and order.branch_id.id

            # # invoice['sale_id'] = order.id
            # # invoice['invoice_policy'] = order.invoice_policy or False

        sale_orders = self.env['sale.order'].browse(self._context.get('active_ids', []))
        if invoice and len(sale_orders) > 1 and self.advance_payment_method == 'delivered' :

            invoice['discount_fix'] = 0.0
            invoice['discount_percent'] = 0.0
            invoice['discount_amount'] = 0.0
            invoice['discount_total'] = 0.0


        return invoice


    def _prepare_so_line(self, order, analytic_tag_ids, tax_ids, amount):
        context = {'lang': order.partner_id.lang}
        so_values = {
            'name': _('Down Payment: %s') % (time.strftime('%m %Y'),),
            'price_unit': amount,
            'product_uom_qty': 0.0,
            'order_id': order.id,
            'discount': 0.0,
            'product_uom': self.product_id.uom_id.id,
            'product_id': self.product_id.id,
            'analytic_tag_ids': analytic_tag_ids,
            'tax_id': [(6, 0, tax_ids)],
            'is_downpayment': True,
            'sequence': order.order_line and order.order_line[-1].sequence + 1 or 10,
        }
        del context
        return so_values
    ############################################################################################################################
    # # # Wizard จะ called ที่นี่
    ############################################################################################################################

    def create_invoices(self):
        sale_orders = self.env['sale.order'].browse(self._context.get('active_ids', []))
        if self.advance_payment_method == 'delivered':
            # raise UserError(_("Thessssssssssssssssssssssssssroduct."))
            invoice = sale_orders.with_context(check_move_validity=False)._create_invoices(final=self.deduct_down_payments )
            invoice.ks_calculate_discount()




        else:
            # Create deposit product if necessary
            if not self.product_id:
                vals = self._prepare_deposit_product()
                self.product_id = self.env['product.product'].create(vals)
                self.env['ir.config_parameter'].sudo().set_param('sare_deposit_product()le.default_deposit_product_id', self.product_id.id)

            sale_line_obj = self.env['sale.order.line']
            for order in sale_orders:
                amount, name = self._get_advance_details(order)

                if self.product_id.invoice_policy != 'order':
                    raise UserError(_('The product used to invoice a down payment should have an invoice policy set to "Ordered quantities". Please update your deposit product to be able to create a deposit invoice.'))
                if self.product_id.type != 'service':
                    raise UserError(_("The product used to invoice a down payment should be of type 'Service'. Please use another product or update this product."))
                taxes = self.product_id.taxes_id.filtered(lambda r: not order.company_id or r.company_id == order.company_id)
                if self.deposit_taxes_id:
                    taxes = self.deposit_taxes_id
                if order.fiscal_position_id and taxes:
                    tax_ids = order.fiscal_position_id.map_tax(taxes, self.product_id, order.partner_shipping_id).ids
                else:
                    tax_ids = taxes.ids
                analytic_tag_ids = []
                for line in order.order_line:
                    analytic_tag_ids = [(4, analytic_tag.id, None) for analytic_tag in line.analytic_tag_ids]

                so_line_values = self._prepare_so_line(order, analytic_tag_ids, tax_ids, amount)
                so_line_values['name'] = name 
                
                so_line = sale_line_obj.create(so_line_values)
                # raise UserError(_('_________ %s __________%s.') % (so_line_values ,so_line))
                # self._create_invoice(order, so_line, amount)

                invoice = self.with_context(check_move_validity=False)._create_invoice(order, so_line, amount)   ########################################################################################################
                invoice.with_context(check_move_validity=False)._onchange_recompute_dynamic_lines()

     
        #         raise UserError(_('_________ %s __________%s.') % (so_line_values ,so_line))
        invoice.with_context(check_move_validity=False)._onchange_currency()



                # # # # # # # # # # # # invoice.compute_adjust_diff()

        if self._context.get('open_invoices', False):
            return sale_orders.action_view_invoice()
        return {'type': 'ir.actions.act_window_close'}

    def _prepare_deposit_product(self):
        return {
            'name': 'Down payment',
            'type': 'service',
            'invoice_policy': 'order',
            'property_account_income_id': self.deposit_account_id.id,
            'taxes_id': [(6, 0, self.deposit_taxes_id.ids)],
            'company_id': False,
        }

