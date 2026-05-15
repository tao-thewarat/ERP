# -*- coding: utf-8 -*-
from odoo import api, fields, models, _

class PartnerCategory(models.Model):
    _name = "partner.category"
    _description = "Partner Category"
    _rec_name = 'complete_name'

    name = fields.Char(string="Name", required=True)
    complete_name = fields.Char('Complete Name', compute='_compute_complete_name', store=True, recursive=True)
    parent_id = fields.Many2one('partner.category', 'Parent Category', index=True, ondelete='cascade')
    parent_path = fields.Char(index=True)
    child_ids = fields.One2many('partner.category', 'parent_id', 'Child Categories')
    code = fields.Char(string="Partner Category Code", required=True)


    @api.depends('name', 'parent_id.complete_name')
    def _compute_complete_name(self):
        for category in self:
            if category.parent_id:
                category.complete_name = '%s / %s' % (category.parent_id.complete_name, category.name)
            else:
                category.complete_name = category.name
