from odoo import models, api, fields, _
from odoo.exceptions import UserError
from functools import lru_cache

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _domain_partner_id(self):
        return [('is_a_vendor', '=', False),('customer_type', 'in', ['lead', 'customer'])]

    partner_id = fields.Many2one(
        comodel_name='res.partner',
        domain=lambda self: self._domain_partner_id()
    )    
    partner_invoice_id = fields.Many2one(
        comodel_name='res.partner',
        domain=lambda self: self._domain_partner_id()
    )
    partner_shipping_id = fields.Many2one(
        comodel_name='res.partner',
        domain=lambda self: self._domain_partner_id()
    )