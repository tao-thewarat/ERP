from odoo import models, fields


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    is_by_pass_receipt = fields.Boolean(
        string='Bypass PO receipt creation',
        config_parameter='purchase.is_by_pass_receipt',
    )
