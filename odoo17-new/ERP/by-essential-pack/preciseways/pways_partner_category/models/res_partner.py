# -*- coding: utf-8 -*-
from odoo import api, fields, models, _

class ResPartner(models.Model):
    _inherit = "res.partner"

    partner_category_id = fields.Many2one('partner.category', string="Category", index=True, ondelete='cascade' )
