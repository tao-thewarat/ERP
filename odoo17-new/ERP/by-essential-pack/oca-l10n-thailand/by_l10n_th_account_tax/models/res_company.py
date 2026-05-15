from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'
    
    vat_branch_name = fields.Text(string="Tax Branch Name", related='partner_id.vat_branch_name', store=True, readonly=False)