from odoo import _, api, fields, models


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    analytic_distribution = fields.Json(
        compute='_compute_analytic_distribution_asset', inverse='_inverse_analytic_distribution', store=True, readonly=False, precompute=True,
        help="Analytic distribution of the move line."
    )

    @api.depends("product_id", "asset_id")
    def _compute_name(self):
        super(AccountMoveLine, self)._compute_name()
        for line in self:
            if (not line.asset_id and  not line.product_id) or line.display_type in ('line_section', 'line_note'):
                continue
            if line.asset_id:
                line.name = line.asset_id.display_name


    @api.depends('asset_id')
    def _compute_analytic_distribution_asset(self):
        for line in self:
            if not line.asset_id or line.display_type in ('line_section', 'line_note'):
                continue
            line.analytic_distribution = line.asset_id and line.asset_id.analytic_distribution or {}

    # # # def _compute_account_id(self):
    # # #     super(AccountMoveLine, self)._compute_account_id()
    # # #     for line in self:
    # # #         if line.asset_id and line.display_type not in ('line_section', 'line_note'):
    # # #             if line.move_id.is_sale_document(include_receipts=True):
    # # #                 line.account_id = line.asset_id.profile_id.account_sale_id or False

    @api.onchange("asset_profile_id")
    def _onchange_asset_profile_id(self):
        super(AccountMoveLine, self)._onchange_asset_profile_id()
        if self.asset_profile_id.account_asset_id and self.move_id.is_sale_document(include_receipts=True): 
            self.account_id = self.asset_profile_id.account_sale_id or False