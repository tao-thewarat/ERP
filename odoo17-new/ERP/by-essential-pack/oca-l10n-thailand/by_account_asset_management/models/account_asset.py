from odoo import models, api

class AccountAssetInherit(models.Model):
    _inherit = "account.asset"

    @api.model
    def _xls_fields_extensions(self):
        """
        Custom/Update list in custom module to add/drop columns or change order
        """
        return [
            "company", #company
            "analytic_distribution", #analytic_distribution
            "account",
            "profile", #profile**
            "partner", #partner
            "parent_name", #parent_name
            "number", #number**
            "tag_number", #tag_number
            "name",
            "code",
            "engineering_code", #engineering_code
            "serial_number", #serial_number
            "acquisition_date", #acquisition_date
            "accounting_date", #accounting_date
            "date_start",
            "last_depre_date", # last depre date
            "method_ex", # computation
            "method_number_ex", # useful life (Month)
            "purchase_value",
            "salvage_value", #switched position
            "depreciation_base", #switched position
            "depreciation_rate", #depreciation_rate**
            "period_start_value", #period_start_value**
            "period_depr", #period_depr**
            "period_end_depr", #period_end_depr**
            "period_end_value", #period_end_value**
            "state", #state**
            "sub_status", #sub_status
            "date_remove", #date_remove**
            "note", #note
        ]

    def action_confirm(self):
        for record in self:
            if record.state == 'draft':
                record.validate()
