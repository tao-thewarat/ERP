from odoo import api, models, fields , _

class SaleOrderLine(models.Model):
    _inherit = ['sale.order.line']
    ### ย้ายไป  sale_fixed_discount

    # # # # # subtotal_before_discount = fields.Monetary(
    # # # # #     string="Base Total",
    # # # # #     compute='_compute_amount',
    # # # # #     store=True, precompute=True)
    
    # # # # # discount_amount = fields.Monetary(
    # # # # #     string="Disc Value",
    # # # # #     compute='_compute_amount',
    # # # # #     store=True, precompute=True)

    # # # # # # # # @api.model_create_multi
    # # # # # # # # def create(self, vals_list):
    # # # # # # # #     result = super().create(vals_list)
    # # # # # # # #     result._check_analytic()
    # # # # # # # #     return result
        
    # # # # # # # # def write(self, vals):
    # # # # # # # #     res = super(SaleOrderLine, self).write(vals)
    # # # # # # # #     self._check_analytic()
    # # # # # # # #     return res

    # # # # # # # # def _check_analytic(self):
    # # # # # # # #     lst_line_to_check = self.filtered(lambda line: bool(line.product_id))
    # # # # # # # #     for line in lst_line_to_check:
    # # # # # # # #         line.with_context({'validate_analytic': True})._validate_distribution(**{
    # # # # # # # #             'product': line.product_id.id,
    # # # # # # # #             'business_domain': 'sale_order',
    # # # # # # # #             'company_id': line.company_id.id,
    # # # # # # # #         })


    # # # # # @api.depends('product_uom_qty', 'discount', 'price_unit', 'tax_id')
    # # # # # def _compute_amount(self):
    # # # # #     super(SaleOrderLine, self)._compute_amount()
    # # # # #     for line in self:
    # # # # #         subtotal_before_discount = line.product_uom_qty * line.price_unit
    # # # # #         discount_amount = (subtotal_before_discount * line.discount) / 100
    # # # # #         line.update({
    # # # # #             'subtotal_before_discount': subtotal_before_discount,
    # # # # #             'discount_amount': discount_amount,
    # # # # #         })