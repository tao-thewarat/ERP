from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
import re

class ResPartner(models.Model):
    _name = 'res.partner.edi.information'
    
    company_id = fields.Many2one('res.company', 'Company', required=True, index=True, domain=lambda self: [('id', 'in', self.env.user.company_ids.ids)])
    edi_company_customer_code = fields.Char(string="HP Code")
    partner_id = fields.Many2one('res.partner', string='Vendor', index=True, required=True)