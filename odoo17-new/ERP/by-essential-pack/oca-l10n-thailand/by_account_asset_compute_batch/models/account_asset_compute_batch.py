from odoo import models, fields, api

class AssetComputeBatch(models.Model):
    _inherit = "account.asset.compute.batch"
    
    date_range_id = fields.Many2one(comodel_name='date.range', string='Period', required=True)
    
    @api.onchange('date_range_id')
    def _onchange_date_rage_id(self):
        for record in self:
            record.date_end = record.date_range_id.date_end