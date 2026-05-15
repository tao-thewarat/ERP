from odoo import fields, models


class AccountAnalyticDistributionModel(models.Model):
    _inherit = 'account.analytic.distribution.model'
    
    department_id = fields.Many2one('hr.department', string='Department')