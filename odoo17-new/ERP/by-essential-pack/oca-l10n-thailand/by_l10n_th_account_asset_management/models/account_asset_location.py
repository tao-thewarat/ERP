from odoo import models, fields, _
from odoo.exceptions import ValidationError

class AccountAssetLocation(models.Model):
    _name = 'account.asset.location'
    _description = 'Asset Location'

    name = fields.Char(string='Name', required=True)
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)

    def action_unlink(self):
        if not self:
            raise ValidationError(_("No records selected to delete."))
        self.unlink()