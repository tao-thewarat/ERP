from odoo import _, api, fields, models

class AccountAssetRemove(models.TransientModel):
    _inherit = "account.asset.remove" 

    removed_reason = fields.Text(string="Reason Removal", required=False)

    def _get_sale(self):
        res = super()._get_sale()
        asset_id = self.env.context.get("active_id")
        asset = self.env["account.asset"].browse(asset_id)
        res['account_sale_id'] = asset.profile_id.account_sale_id.id or False
        return res

    def remove(self):
        res = super().remove()
        asset_id = self.env.context.get("active_id")
        asset = self.env["account.asset"].browse(asset_id)
        if asset:
            asset.write({"removed_reason": self.removed_reason})
        return res
