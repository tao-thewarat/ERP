from odoo import models, fields, api, _

class ShipToAddress(models.Model):
    _name = 'ship.to.address'
    _description = 'Ship To Address'
    _order = 'sequence, id'
    _rec_name = 'ship_to'
    
    ship_to = fields.Char(string='Ship To', translate=True, required=True)
    company_id = fields.Many2one(
        'res.company', 
        string='Company', 
        index=True, 
        required=True,
        default=lambda self: self.env.context.get('default_company_id', self.env.company.id)
    )
    address_detail = fields.Text(string='Ship To Address', translate=True)
    active = fields.Boolean('Active', default=True)
    sequence = fields.Integer(string='Sequence', default=10)
    