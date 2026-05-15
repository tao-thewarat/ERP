from odoo import fields, models, api, _
from odoo.exceptions import UserError

class AccountAssetModifyWizard(models.TransientModel):
    _name = "account.asset.modify.wizard"
    _inherit = ["analytic.mixin"]

    date = fields.Date(required=True, default=lambda self: fields.Date.today())
    profile_id = fields.Many2one(
        comodel_name="account.asset.profile",
        string="Asset Profile",
        change_default=True,
        required=True,
        check_company=True,
    )
    note = fields.Text('Notes')
    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Company",
        required=True,
        readonly=True,
        default=lambda self: self.env.company,
    )
    asset_id = fields.Many2one('account.asset')
    current_method_number = fields.Integer('Current Asset Profile Number of Years', store=False)

    def do_modify(self):
        asset = self.env['account.asset'].browse(self.env.context['active_id'])
        to_return = True
        if asset.method_number > 0:
            filtered_data = filter(lambda x: not x["init_entry"] and not x["move_check"], asset.depreciation_line_ids)
            earliest_depreciation_line = min(
                filtered_data,
                key=lambda x: (
                    x["line_date"],  
                )
            )
            if earliest_depreciation_line.line_date < self.date:
                raise UserError(
                        _(
                            "There are unposted depreciations prior to the selected operation date, "
                            "please deal with them first."
                        )
                    )
            to_return = asset.with_context(do_modify_date=self.date).compute_depreciation_board()
            modify_asset_line = self.env['account.asset.line'].search([('asset_id', '=', asset.id), ('line_date', '=', self.date)])
            if modify_asset_line:
                modify_asset_line.create_move()
                 
        data_update = {
            'analytic_distribution': self.analytic_distribution
        }
        if self.profile_id.id != asset.profile_id.id:
            data_update['profile_id'] = self.profile_id.id

        asset.write(data_update)

        if self.note:
            message = _(
                "Modify Note: %s", self.note
            )
            asset.message_post(body=message)
        return to_return
    
    def default_get(self, fields):
        res = super().default_get(fields)
        asset = self.env['account.asset'].browse(self.env.context['active_id'])
        res['profile_id'] = asset.profile_id.id
        res['analytic_distribution'] = asset.analytic_distribution
        res['asset_id'] = asset.id
        res['current_method_number'] = asset.profile_id.method_number
        return res
