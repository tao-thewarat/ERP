from odoo import fields, models, _

class AccountAssetMaintenanceLine(models.Model):
    _name = 'account.asset.maintenance.line'

    account_asset_id = fields.Many2one('account.asset', string='Asset', required=True)  
    date = fields.Date(string='Date', required=False)
    reference = fields.Char(string='Reference', required=False)
    description = fields.Char(string='Description', required=False)