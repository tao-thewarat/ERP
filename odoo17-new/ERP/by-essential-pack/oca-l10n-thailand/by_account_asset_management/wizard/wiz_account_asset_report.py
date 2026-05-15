from odoo import _, api, fields, models


class WizAccountAssetReport(models.TransientModel):
    _inherit = "wiz.account.asset.report"
    _description = "Financial Assets report"

    profile_id = fields.Many2one(
        comodel_name="account.asset.profile",
        string="Asset Profile",
    )

    date_range_id = fields.Many2one(comodel_name="date.range", string="Period")

    @api.onchange("date_range_id")
    def onchange_date_range_id(self):
        """Handle date range change."""
        if self.date_range_id:
            self.date_from = self.date_range_id.date_start
            self.date_to = self.date_range_id.date_end

    def xls_export(self):
        report = super(WizAccountAssetReport, self).xls_export()

        """Used Customize Report."""
        report["report_name"] = "by_account_asset_management.asset_report_xls"

        return report
