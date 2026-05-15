# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models


class AccountAnalyticTag(models.Model):
    _inherit = 'account.analytic.tag'

    code = fields.Char(string='Code', index=True, required=True)
    name = fields.Char(string='Analytic Tag', required=True)
    type = fields.Char(string='Tag', default='t')


    @api.multi
    def name_get(self):
        res = []
        for analytic in self:
            name = analytic.name
            if analytic.code:
                name = '['+analytic.code+'] '+name
            res.append((analytic.id, name))
        return res

class AccountAnalyticAccount(models.Model):
    _inherit = 'account.analytic.account'

    code = fields.Char(string='Code', index=True, track_visibility='onchange')
    child_company_id = fields.Many2one('res.company', string='Branch', default=lambda self: self.env.company)
