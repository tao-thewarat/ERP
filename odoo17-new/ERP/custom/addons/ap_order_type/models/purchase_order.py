# Copyright (C) 2015 Camptocamp SA
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
from odoo import api, fields, models , _
from odoo.exceptions import UserError
import dateutil.parser

class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    def _default_order_type(self):
        return self.env['purchase.order.type'].search([], limit=1)


    order_type = fields.Many2one('purchase.order.type',
                                 readonly=False,
                                 string='Type',
                                 ondelete='restrict',
                                 default=_default_order_type)

                                 


    @api.onchange('partner_id')
    def onchange_partner_id(self):
        super(PurchaseOrder, self).onchange_partner_id()
        purchase_type = (self.partner_id.purchase_type or
                         self.partner_id.commercial_partner_id.purchase_type)
        if purchase_type:
            self.order_type = purchase_type


    @api.onchange('order_type')
    def onchange_order_type(self):
        for order in self:
            if order.order_type.payment_term_id:
                order.payment_term_id = order.order_type.payment_term_id.id
            if order.order_type.incoterm_id:
                order.incoterm_id = order.order_type.incoterm_id.id


    # # # # @api.model
    # # # # def _prepare_picking(self):
    # # # #     res = super(PurchaseOrder, self)._prepare_picking()
    # # # #     # stock_type = self.env.ref('ap_order_type.normal_incoming_stock_type')
    # # # #     stock_type = self.env['stock.order.type'].search([('name','=','Incoming')] ,limit=1)
    # # # #     if stock_type:
    # # # #         res['stock_type_id'] = stock_type.id
    # # # #     if self.user_id:
    # # # #         res['user_id'] = self.user_id.id

    # # # #     if not self.origin or self.name not in self.origin.split(', '):
    # # # #         if self.origin:
    # # # #             if self.name:
    # # # #                 res['origin'] = self.name + ' / ' + self.origin 
    # # # #         else:
    # # # #             res['origin'] = self.name  

    # # # #     return res

    @api.model
    def create(self, vals):
        if vals.get('name', 'New') == 'New'and vals.get('order_type'):
            purchase_type = self.env['purchase.order.type'].browse(vals['order_type'])
            if purchase_type.sequence_id:
                sequence_id = purchase_type.sequence_id or False
                if sequence_id:
                    seq_date = None
                    if 'date_order' in vals:
                        seq_date = dateutil.parser.parse(vals['date_order']).date()

                    vals['name'] = sequence_id.with_context(ir_sequence_date=seq_date).next_by_id()  
                else:
                    raise UserError(_('Error! You cannot create Not Sequence Code .'))

            else:
                vals['name'] = self.env['ir.sequence'].next_by_code('purchase.order') or 'New'

        return super(PurchaseOrder, self).create(vals)



    def create_code(self):
        
        purchase_type = self.order_type or False
        # if purchase_type:
        #     if any(line.product_id.type == 'product' for line in self.order_line.filtered(lambda l: l.product_id)):
        #         warning = {
        #                 'title': _('Warning!'),
        #                 'message': _('This Sale Order Type For All Type of Product only!'),
        #             }
        #         return {'warning': warning}                   
        if purchase_type and  purchase_type.code and self.branch_id:
            branch = self.branch_id
            
            sequence_id = self.env['ir.sequence'].search([('code','=',purchase_type.code),('branch_id','=',branch.id)])
            sequence_id = sequence_id and sequence_id[0] or False
            if sequence_id:
                name = sequence_id.next_by_id()
            else:
                raise UserError(_('Error! You cannot create Not Sequence Code Or Branch.'))
        else:
            name = self.env['ir.sequence'].next_by_code('purchase.order') or '/'

        today = fields.Date.today()
        self.write({'date_order': today,'name': name})

        

class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    @api.depends('product_qty', 'product_uom', 'company_id')
    def _compute_price_unit_and_date_planned_and_name(self):

        if not self.product_id:
            return
        result = super(PurchaseOrderLine, self)._compute_price_unit_and_date_planned_and_name()   
        for line in self:
            order = line.order_id
            if order.order_type and order.order_type.tax_ids:
                type_tax_ids = order.order_type.tax_ids
                # taxs = order.type_id.tax_ids
                if line.product_id and line.product_id.taxes_id:
                    tax_ids  = line.product_id.taxes_id

                    # raise UserError(_('  xx %s        %s.') % (type_tax_ids.amount ,tax_ids.amount))
                    # if ( order.type_id.tax_type == 'undue' and not tax_ids[0].amortized_tax_id ) :
                    # if ( order.order_type.tax_type == 'undue') :
                    #     warning = {
                    #             'title': _('Warning!'),
                    #             'message': _('Tax Type of Product is Difference: You must change Order type !'),
                    #         }
                    #     return {'warning': warning} 
                    tx = self.env['account.tax'].browse(tax_ids.ids)
                    if tx.amount == 0 :
                        # # # taxs = [ x.id for x in tax_ids]
                        line.update({'taxes_id': [[6, False, tax_ids.ids]]})
                        return result

                    if tx.amount < type_tax_ids.amount :
                        # # # taxs = [ x.id for x in tax_ids]
                        line.update({'taxes_id': [[6, False, tax_ids.ids]]})
                        return result


                # # taxs = [ x.id for x in type_tax_ids.ids]
                line.update({'taxes_id': [[6, False, type_tax_ids.ids]]})
        return result

