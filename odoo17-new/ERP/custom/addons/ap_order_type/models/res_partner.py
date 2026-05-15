# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    sale_type = fields.Many2one(
        comodel_name='sale.order.type', string='Sale Order Type',
        company_dependent=True)
    purchase_type = fields.Many2one(
        comodel_name='purchase.order.type', string='Purchase Order Type')

    customer_bill_term = fields.Many2one('account.payment.term', company_dependent=True, string='Customer Billing Terms')
    supplier_bill_term = fields.Many2one('account.payment.term', company_dependent=True, string='Supplier Billing Terms')
