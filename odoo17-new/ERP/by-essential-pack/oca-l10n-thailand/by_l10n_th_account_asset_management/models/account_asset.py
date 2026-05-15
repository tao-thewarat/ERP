from odoo import fields, models, api, _
from odoo.exceptions import ValidationError, UserError
from dateutil.relativedelta import relativedelta

class AccountAsset(models.Model):
    _inherit = "account.asset"
    _order = "date_start desc, number, name"
    _check_company_auto = True
    _rec_name = False
    _rec_names_search = ["number", "name"]


    engineering_code = fields.Char(string="Engineering Code")
    bill_no = fields.Char(string='Bill No.', required=False)
    acquisition_date = fields.Date(string='Acquisition Date', required=True)
    accounting_date = fields.Date(string='Accounting Date', required=True)
    quantity = fields.Float(string='Quantity', required=True)
    tag_number = fields.Char(string='Tag Number', required=False)
    employee = fields.Many2one(
        'hr.employee', string='Employee', required=False)
    location = fields.Many2one(
        'account.asset.location', string='Location', required=False)
    serial_number = fields.Char(string='Serial Number', required=False)
    guarantee_start = fields.Date(string='Guarantee Start', required=False)
    guarantee_end = fields.Date(string='Guarantee End', required=False)
    model = fields.Char(string='Model', required=False)
    brand = fields.Char(string='Brand', required=False)
    maintenance_line_ids = fields.One2many(
        'account.asset.maintenance.line', 'account_asset_id', string='Maintenance Line')
    removed_reason = fields.Text(string="Reason Removal", readonly=True)


    @api.depends("name", "number")
    def _compute_display_name(self):
        super(AccountAsset, self)._compute_display_name()
        for asset in self:
            name = asset.name
            if asset.number:
                name = " - ".join([asset.number, name])
            asset.display_name = name

    # Only accept positive quantity value
    @api.constrains('quantity')
    def _check_quantity(self):
        for asset in self:
            if asset.quantity < 0.0:
                raise ValidationError(_('Quantity must be a positive value'))
    
    # Check that guarantee_end must be later than guarantee_start
    @api.constrains('guarantee_start', 'guarantee_end')
    def _check_guarantee_dates(self):
        for asset in self:
            if asset.guarantee_start and asset.guarantee_end and asset.guarantee_end < asset.guarantee_start:
                raise ValidationError(_('Guarantee End Date must not be less than the Guarantee Start Date.'))
            
    def action_modify(self):
        action = self.env["ir.actions.actions"]._for_xml_id("by_l10n_th_account_asset_management.account_asset_modify_wizard_action")
        return action
  
    def _compute_line_dates(self, table, start_date, stop_date):
        line_dates = super()._compute_line_dates(table, start_date, stop_date)
        if self._context.get('do_modify_date'):
            new_line_dates = []
            modify_date = self._context.get('do_modify_date')
            flag = False
            if modify_date not in line_dates:
                for line_date in line_dates:
                    if line_date > modify_date and not flag:
                        new_line_dates.append(modify_date)
                        flag = True
                    new_line_dates.append(line_date)
                line_dates = new_line_dates
        return line_dates

    def _check_profile_change(self):
        return True

    def _get_sequence_date(self, sequence_by):
        if sequence_by == 'acquisition_date':
            return self.acquisition_date
        if sequence_by == 'accounting_date':
            return self.accounting_date
        if sequence_by == 'asset_start_date':
            return self.date_start
        return None

    def validate(self):
        # res = super().validate()
        for asset in self:
            asset_profile = asset.profile_id
            if (
                asset.number in [False, ""]
                and asset_profile.use_sequence
                and asset_profile.sequence_id
                and asset_profile.sequence_by
            ):
                sequence_date = asset._get_sequence_date(asset_profile.sequence_by)
                asset_profile = asset_profile.with_context(ir_sequence_date=sequence_date)
                asset.number = asset_profile.sequence_id.next_by_id()
        return super().validate()
    
    def unlink(self):
        for record in self:
            if record.state != 'draft':
                raise UserError(_("Only assets in the draft state can be deleted."))
        return super().unlink()