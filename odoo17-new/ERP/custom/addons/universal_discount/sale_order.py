# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
import re

from odoo import fields, models ,api , _
from odoo.exceptions import Warning,UserError

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # opportunity_id = fields.Many2one(
    #     'crm.lead', string='Opportunity', check_company=True,
    #     domain="[('type', '=', 'opportunity'), '|', ('company_id', '=', False), ('company_id', '=', company_id)]")

    # def action_confirm(self):
    #     return super(SaleOrder, self.with_context({k:v for k,v in self._context.items() if k != 'default_tag_ids'})).action_confirm()
    team_user_id = fields.Many2one(string='Leader', related='team_id.user_id',
        help='Technical field used to fit the generic behavior in mail templates.')

    @api.model
    def _find_matching_partner(self):
        if not self.opportunity_id:
            return False

        lead = self.opportunity_id
        Partner = self.env['res.partner']
        if lead.partner_id:  # a partner is set already
            return lead.partner_id.id

        if lead.email_from:  # search through the existing partners based on the lead's email
            partner = Partner.search([('email', '=', lead.email_from)], limit=1)
            return partner.id

        if lead.partner_name:  # search through the existing partners based on the lead's partner or contact name
            partner = Partner.search([('name', 'ilike', '%' + lead.partner_name + '%')], limit=1)
            return partner.id

        if lead.contact_name:
            partner = Partner.search([('name', 'ilike', '%' + lead.contact_name+'%')], limit=1)
            return partner.id

        return False


    def _compute_margin(self, product_id, product_uom_id):
        frm_cur = self.env.user.company_id.currency_id
        to_cur = self.pricelist_id.currency_id
        purchase_price = product_id.standard_price
        if product_uom_id != product_id.uom_id:
            purchase_price = product_id.uom_id._compute_price(purchase_price, product_uom_id)
        ctx = self.env.context.copy()
        ctx['date'] = self.date_order
        price = frm_cur.with_context(ctx).compute(purchase_price, to_cur, round=False)
        return price


    def cmd_disc(self):
        for order in self:
            # disc = order.origin
            disc = "1%2%3$4$"
            disc = disc.replace('$', '$%')
            result = disc.split('%')
            # result = re.split(r"-|%", disc)
            # result = re.split(r"%", disc)

            z = str = False

            # for txt in result:
            #     x = txt.find("$")
            #     if x > 0:
            #         str = float(txt.replace('$', ''))

            z= str=''

            # for txt in result:
            #     x = txt.find("$")
            #     if x < 0:
            #         str = float(x)
            #     else:
            #         str = float(x.replace('$', ''))
            #     z += str
            origin = order.origin
            for txt in result:
                x = txt.find("$")
                if x > 0:
                    str += txt.replace('$', '')
                else:
                    str += txt

 
                # z = z , str(str)

            # order.origin = z


            raise UserError(str)
        






    @api.onchange('opportunity_id')
    def _onchange_opportunity_id(self):
        if not self.opportunity_id:
            return

        opportunity = self.opportunity_id
        partner_id = self._find_matching_partner()
        # action = 'create'
        # # result = self.env['crm.lead'].browse(opportunity.id).handle_partner_assignation(action, partner_id)


        if self.partner_id:
            partner = self.partner_id
        elif opportunity.partner_id:
            partner = opportunity.partner_id
        else:
            partner = partner_id or False

        payment_term = partner.property_supplier_payment_term_id
        currency = partner.property_purchase_currency_id or opportunity.company_id.currency_id

        FiscalPosition = self.env['account.fiscal.position']
        fpos = FiscalPosition.get_fiscal_position(partner.id)
        fpos = FiscalPosition.browse(fpos)

        self.partner_id = partner.id
        self.partner_invoice_id = partner.id
        self.partner_shipping_id = partner.id

        self.user_id = opportunity.user_id.id or self.env.uid

        self.pricelist_id =self.env.ref('product.list0').id

        self.fiscal_position_id = fpos.id
        self.payment_term_id = payment_term.id,
        self.company_id = opportunity.company_id.id

        
        self.currency_id = currency.id
        self.origin = opportunity.name
        self.client_order_ref = opportunity.name # to control vendor bill based on agreement reference
        self.note = opportunity.description
        self.date_order = fields.Datetime.now()
        # self.requested_date = fields.Datetime.now()

        self.note = opportunity.description

        self.discount_percent = opportunity.discount_percent
        self.discount_fix = opportunity.discount_fix

        # Create SO lines if necessary
        cost = 0.0
        order_lines = []
        # # # # # # # # # # # # # # # # # # # for line in opportunity.order_line:
        # # # # # # # # # # # # # # # # # # #     # Compute name
        # # # # # # # # # # # # # # # # # # #     # product_lang = line.product_id.with_context({
        # # # # # # # # # # # # # # # # # # #     #     'lang': partner.lang,
        # # # # # # # # # # # # # # # # # # #     #     'partner_id': partner.id,
        # # # # # # # # # # # # # # # # # # #     # })
        # # # # # # # # # # # # # # # # # # #     # name = product_lang.display_name
        # # # # # # # # # # # # # # # # # # #     # if product_lang.description_purchase:
        # # # # # # # # # # # # # # # # # # #     #     name += '\n' + product_lang.description_sale

        # # # # # # # # # # # # # # # # # # #     # # Compute taxes
        # # # # # # # # # # # # # # # # # # #     # if fpos:
        # # # # # # # # # # # # # # # # # # #     #     taxes_ids = fpos.map_tax(line.product_id.taxes_id.filtered(lambda tax: tax.company_id == opportunity.company_id)).ids
        # # # # # # # # # # # # # # # # # # #     # else:
        # # # # # # # # # # # # # # # # # # #     #     taxes_ids = line.product_id.taxes_id.filtered(lambda tax: tax.company_id == opportunity.company_id).ids
        # # # # # # # # # # # # # # # # # # #     name = line.name
        # # # # # # # # # # # # # # # # # # #     # taxes_ids = line.tax_id.id
        # # # # # # # # # # # # # # # # # # #     taxes_ids = line.product_id.taxes_id.filtered(lambda tax: tax.company_id == opportunity.company_id).ids

        # # # # # # # # # # # # # # # # # # #     # Compute quantity and price_unit
        # # # # # # # # # # # # # # # # # # #     if line.product_uom != line.product_id.uom_id:
        # # # # # # # # # # # # # # # # # # #         product_qty = line.product_uom._compute_quantity(line.product_uom_qty, line.product_id.uom_id)
        # # # # # # # # # # # # # # # # # # #         price_unit = line.product_uom._compute_price(line.price_unit, line.product_id.uom_id)
        # # # # # # # # # # # # # # # # # # #     else:
        # # # # # # # # # # # # # # # # # # #         product_qty = line.product_uom_qty
        # # # # # # # # # # # # # # # # # # #         price_unit = line.price_unit





        # # # # # # # # # # # # # # # # # # #     # Compute price_unit in appropriate currency
        # # # # # # # # # # # # # # # # # # #     if opportunity.company_id.currency_id != currency:
        # # # # # # # # # # # # # # # # # # #         price_unit = opportunity.company_id.currency_id.compute(price_unit, currency)

        # # # # # # # # # # # # # # # # # # #     # Create SO line
        # # # # # # # # # # # # # # # # # # #     order_line_values = line._prepare_order_line(name=name, product_uom_qty=product_qty, price_unit=price_unit,taxes_ids=taxes_ids)


        for line in opportunity.order_line:
            taxes_ids = []
            name = line.name
            if line.tax_id:
                taxes_ids = line.tax_id
   
            # Compute quantity and price_unit  Multi-Unit
            if line.product_uom != line.product_id.uom_id:
                product_qty = line.product_uom._compute_quantity(line.product_uom_qty, line.product_id.uom_id)
                price_unit = line.product_uom._compute_price(line.price_unit, line.product_id.uom_id)
            else:
                product_qty = line.product_uom_qty
                price_unit = line.price_unit

            # Create SO line
            order_line_values = line._prepare_order_line(name=name, product_uom_qty=product_qty, price_unit=price_unit,taxes_ids=taxes_ids)
            # # # # order_line_values['name']  =  line.name
            order_line_values['product_uom']  =  line.product_uom.id
            order_line_values['discount']  =  line.discount

            order_line_values['tax_id']  =  [(6, 0, taxes_ids.ids  if taxes_ids else [])]
            order_lines.append((0, 0, order_line_values))
            print(taxes_ids)




            cost  +=  self._compute_margin(line.product_id ,line.product_uom) * product_qty
            # order_line_values['purchase_price']  =  0


        # # if opportunity and opportunity.description:
        # #     product = self.env.ref('sale.advance_product_0')
        # #     taxes_ids = product.taxes_id.filtered(lambda tax: tax.company_id == opportunity.company_id).ids
        # #     name = opportunity.description
        # #     product_qty = 1
        # #     price_unit = opportunity.expected_revenue

        # #     lines = {
        # #         'name': name,
        # #         'sequence': 0,
        # #         'product_id': product.id,
        # #         'product_uom': product.uom_id.id,
        # #         'product_uom_qty': product_qty,
        # #         'price_unit': price_unit,
        # #         'tax_id': [(6, 0, taxes_ids)],

        # #     }
        # #     # lines['purchase_price']  =  cost
        # #     order_lines.append((0, 0, lines))

        self.order_line = order_lines


