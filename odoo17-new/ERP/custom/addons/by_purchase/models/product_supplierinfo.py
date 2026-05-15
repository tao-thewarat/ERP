from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

class SupplierInfo(models.Model):

    _inherit = 'product.supplierinfo'
    
    active = fields.Boolean(default=True)