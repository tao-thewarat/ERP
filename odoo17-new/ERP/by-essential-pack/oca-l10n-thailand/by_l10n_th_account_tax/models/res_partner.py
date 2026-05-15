from odoo import models, fields, api

class ResPartner(models.Model):
    _inherit = 'res.partner'
    
    vat_branch_name = fields.Text("Tax Branch Name")
