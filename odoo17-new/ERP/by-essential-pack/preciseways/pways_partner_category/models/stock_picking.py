# -*- coding: utf-8 -*-
from odoo import api, fields, models, _

class StockPicking(models.Model):
    _inherit = "stock.picking"

    partner_category_id = fields.Many2one('partner.category', string="Category", related="partner_id.partner_category_id", store=True)
