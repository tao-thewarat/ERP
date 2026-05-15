from odoo import fields, models, api

class AccountAssetLine(models.Model):
    _inherit = "account.asset.line"

    base_group_no_one = fields.Boolean(compute="_compute_base_group_no_one", store=False)

    @api.depends_context('uid')
    def _compute_base_group_no_one(self):
        is_debug_mode = self.user_has_groups('base.group_no_one')
        for rec in self:
            rec.base_group_no_one = is_debug_mode