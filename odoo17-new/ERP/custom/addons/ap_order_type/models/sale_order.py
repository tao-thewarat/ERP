# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from datetime import datetime
from odoo import api, fields, models , _
from odoo.exceptions import UserError
import dateutil.parser

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _get_order_type(self):
        return self.env['sale.order.type'].search([], limit=1)

    type_id = fields.Many2one(comodel_name='sale.order.type', required=False, string='Type')
    


    @api.onchange('partner_id')
    def _onchange_partner_id_warning(self):
        res = super(SaleOrder, self)._onchange_partner_id_warning()
        sale_type = (self.partner_id.sale_type or self.partner_id.commercial_partner_id.sale_type)
        if sale_type:
            self.type_id = sale_type
        return res


    @api.depends('partner_id')
    def _compute_partner_invoice_id(self):
        for order in self:
            order.partner_invoice_id = order.partner_id.address_get(['invoice'])['invoice'] if order.partner_id else False

    @api.depends('partner_id')
    def _compute_partner_shipping_id(self):
        for order in self:
            order.partner_shipping_id = order.partner_id.address_get(['delivery'])['delivery'] if order.partner_id else False



    @api.onchange('type_id')
    def onchange_type_id(self):
        for order in self:
            if not order.type_id:
                return
            
            if order.type_id.warehouse_id:
                order.warehouse_id = order.type_id.warehouse_id

            if order.type_id.picking_policy:
                order.picking_policy = order.type_id.picking_policy
            if order.type_id.payment_term_id:
                order.payment_term_id = order.type_id.payment_term_id.id
            if order.type_id.pricelist_id:
                order.pricelist_id = order.type_id.pricelist_id.id
            if order.type_id.incoterm_id:
                order.incoterm = order.type_id.incoterm_id.id

            # Taxids
            if order.type_id.tax_ids:
                tax_ids = order.type_id.tax_ids
                order.order_line.update({'tax_id': [[6, False, tax_ids.ids]]})

        return




    @api.model
    def create(self, vals):
        if vals.get('name', 'New') == 'New'and vals.get('type_id'):
            sale_type = self.env['sale.order.type'].browse(vals['type_id'])
            if sale_type.sequence_id:
                sequence_id = sale_type.sequence_id or False
                if sequence_id:
                    seq_date = None
                    if 'date_order' in vals:
                        # seq_date = fields.Datetime.context_timestamp(self, fields.Datetime.to_datetime(vals['date_order']))
                        seq_date = dateutil.parser.parse(vals['date_order']).date()
                    # if vals.get('date_order'):
                    #     seq_date = fields.Datetime.context_timestamp(self, fields.Datetime.to_datetime(vals['date_order']))
                    # if vals.get('date_order'): 
                    #     t_date= datetime.strptime(vals['date_order'], "%Y-%m-%d %H:%M:%S").date()
                    # else:
                    #     t_date= datetime.now().date()
                    # vals['name'] = sequence_id.with_context(ir_sequence_date=str(t_date)).next_by_id()  
                    vals['name'] = sequence_id.with_context(ir_sequence_date=seq_date).next_by_id()  
                else:
                    raise UserError(_('Error! You cannot create Not Sequence Code .'))

            else:
                vals['name'] = self.env['ir.sequence'].next_by_code('sale.order') or 'New'

        return super(SaleOrder, self).create(vals)


    def _prepare_invoice(self):
        res = super(SaleOrder, self)._prepare_invoice()
        if self.type_id.journal_id:
            res['journal_id'] = self.type_id.journal_id.id
        if self.type_id:
            res['sale_type_id'] = self.type_id.id
        return res




    def action_confirm(self):
        # # self.create_code()
        return super(SaleOrder, self).action_confirm()
        
    def create_code(self):

        # # inv_type  = self.env.ref('ap_order_type.invoice_type')
        sale_type = self.type_id or False
        
        if sale_type and  sale_type.sale_sequence_id :
            branch = self.branch_id
            sequence_id = sale_type.sale_sequence_id
            if sequence_id:
                name = sequence_id.next_by_id(sequence_date=self.date_order)
            else:
                raise UserError(_('Error! You cannot create Not Sequence ID Or Branch.'))
        else:
            name = self.env['ir.sequence'].next_by_code('sale.order') or '/'
        self.write({'name': name})


    def Xcreate_code(self):

        inv_type  = self.env.ref('ap_order_type.invoice_type')
        sale_type = self.type_id or False
        
        # # # if sale_type and inv_type.id == sale_type.id:
        # # #     if any(line.product_id.type == 'product' for line in self.order_line.filtered(lambda l: l.product_id)):
        # # #         warning = {
        # # #                 'title': _('Warning!'),
        # # #                 'message': _('This Sale Order Type For All Type of Product only!'),
        # # #             }
        # # #         return {'warning': warning}                   

        if sale_type and  sale_type.code and self.branch_id:
            branch = self.branch_id
            
            sequence_id = self.env['ir.sequence'].search([('code','=',sale_type.code),('branch_id','=',branch.id)])
            sequence_id = sequence_id and sequence_id[0] or False
            if sequence_id:
                name = sequence_id.next_by_id()
            else:
                raise UserError(_('Error! You cannot create Not Sequence Code Or Branch.'))
        else:
            name = self.env['ir.sequence'].next_by_code('sale.order') or '/'

        today = fields.Date.today()
        self.write({'date_order': today,'name': name})





    # @api.onchange('type_id')
    # def onchange_tax(self):
    #     for order in self :
    #         codes = []
    #         if self.tax_included :
    #             ids = self.env['account.tax'].search([('price_include', '=', True ),('type_tax_use', '=', 'sale' )])

    #         else:
    #   -*/          ids = self.env['account.tax'].search([('price_include', '=', False ),('type_tax_use', '=', 'sale' )])
    #         codes = [ x.id for x in ids.filtered(lambda x: x.tax_group_id.tax_type == 'vat')]
    #         order.order_line.update({'tax_id': [[6, False, codes]]})



class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'



    @api.onchange('product_id', 'product_uom', 'product_uom_qty')
    def _compute_price_unit(self):
        result = super(SaleOrderLine, self)._compute_price_unit()
        taxs = []
        # # # # for line in self:
        # # # #     order = line.order_id
        # # # #     if order.type_id:
        # # # #         # taxs = order.type_id.tax_ids
        # # # #         if line.product_id:
        # # # #             tax_ids  = line.product_id.taxes_id
        # # # #             # if ( order.type_id.tax_type == 'undue' and not tax_ids[0].amortized_tax_id ) :
        # # # #             if ( order.type_id.tax_type == 'undue') :
        # # # #                 warning = {
        # # # #                         'title': _('Warning!'),
        # # # #                         'message': _('Tax Type of Product is Difference: You must change Order type !'),
        # # # #                     }
        # # # #                 return {'warning': warning} 
        # # # #             tx = self.env['account.tax'].browse(tax_ids.ids)[0]
        # # # #             if tx.amount == 0 :
        # # # #                 taxs = [ x.id for x in tax_ids]

        # # # #                 line.update({'tax_id': [[6, False, tax_ids.ids]]})

        # # # #                 return result

        # # # #         taxs = [ x.id for x in order.type_id.tax_ids]
        # # # #         # line.tax_id = [(6, 0, taxs)]
        # # # #         line.update({'tax_id': [[6, False, taxs]]})
        return result





# class SaleAdvancePaymentInv(models.TransientModel):
#     _inherit = "sale.advance.payment.inv"



#     @api.multi
#     def _create_invoice(self, order, so_line, amount):
#         inv_obj = self.env['account.invoice']
#         ir_property_obj = self.env['ir.property']

#         account_id = False
#         if self.product_id.id:
#             account_id = self.product_id.property_account_income_id.id or self.product_id.categ_id.property_account_income_categ_id.id
#         if not account_id:
#             inc_acc = ir_property_obj.get('property_account_income_categ_id', 'product.category')
#             account_id = order.fiscal_position_id.map_account(inc_acc).id if inc_acc else False
#         if not account_id:
#             raise UserError(
#                 _('There is no income account defined for this product: "%s". You may have to install a chart of account from Accounting app, settings menu.') %
#                 (self.product_id.name,))

#         if self.amount <= 0.00:
#             raise UserError(_('The value of the down payment amount must be positive.'))
#         context = {'lang': order.partner_id.lang}
#         if self.advance_payment_method == 'percentage':
#             amount = order.amount_untaxed * self.amount / 100
#             name = _("Down payment of %s%%") % (self.amount,)
#         else:
#             amount = self.amount
#             name = _('Down Payment')
#         del context
#         taxes = self.product_id.taxes_id.filtered(lambda r: not order.company_id or r.company_id == order.company_id)
#         if order.fiscal_position_id and taxes:
#             tax_ids = order.fiscal_position_id.map_tax(taxes).ids
#         else:
#             tax_ids = taxes.ids

#         invoice = inv_obj.create({
#             'name': order.client_order_ref or order.name,
#             'origin': order.name,
#             'type': 'out_invoice',
#             'reference': False,
#             'account_id': order.partner_id.property_account_receivable_id.id,
#             'partner_id': order.partner_invoice_id.id,
#             'partner_shipping_id': order.partner_shipping_id.id,
            
#             'sale_type_id': order.type_id.id,

#             'invoice_line_ids': [(0, 0, {
#                 'name': name,
#                 'origin': order.name,
#                 'account_id': account_id,
#                 'price_unit': amount,
#                 'quantity': 1.0,
#                 'discount': 0.0,
#                 'uom_id': self.product_id.uom_id.id,
#                 'product_id': self.product_id.id,
#                 'sale_line_ids': [(6, 0, [so_line.id])],
#                 'invoice_line_tax_ids': [(6, 0, tax_ids)],
#                 'account_analytic_id': order.analytic_account_id.id or False,
#             })],
#             'currency_id': order.pricelist_id.currency_id.id,
#             'payment_term_id': order.payment_term_id.id,
#             'fiscal_position_id': order.fiscal_position_id.id or order.partner_id.property_account_position_id.id,
#             'team_id': order.team_id.id,
#             'user_id': order.user_id.id,
#             'comment': order.note,
#         })
#         invoice.compute_taxes()
#         invoice.message_post_with_view('mail.message_origin_link',
#                     values={'self': invoice, 'origin': order},
#                     subtype_id=self.env.ref('mail.mt_note').id)
#         return invoice