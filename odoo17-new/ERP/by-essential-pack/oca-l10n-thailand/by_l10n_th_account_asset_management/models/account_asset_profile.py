from odoo import _, api, fields, models

class AccountAssetProfile(models.Model):
    _inherit = "account.asset.profile"

    account_sale_id = fields.Many2one(
        comodel_name="account.account",
        string="Asset Sale Account",
        domain="[('deprecated', '=', False), ('company_id', '=', company_id)]",
        check_company=True,
    )
    sequence_by = fields.Selection(
        string='Sequence By',
        selection=[
            ('acquisition_date', 'Acquisition Date'),
            ('accounting_date', 'Accounting Date'),
            ('asset_start_date', 'Asset Start Date'),
        ])