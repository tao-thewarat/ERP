from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tests.common import Form

class AccountMove(models.Model):
    _inherit = "account.move"

    def _prepare_asset_vals(self, aml):
        ret = super()._prepare_asset_vals(aml)
        ret["bill_no"] = aml.move_id.bill_no or aml.move_id.ref
        ret["acquisition_date"] = aml.move_id.invoice_date or aml.move_id.date
        ret["accounting_date"] = aml.move_id.date
        ret["quantity"] = aml.quantity
        return ret