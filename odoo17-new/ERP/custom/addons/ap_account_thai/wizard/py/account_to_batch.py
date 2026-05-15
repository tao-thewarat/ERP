# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models


class StockAdvanceToBatch(models.TransientModel):
    _name = 'account.advance.to.batch'
    _description = 'Add account to a batch advance'

    batch_id = fields.Many2one('account.advance.batch', string='Batch Advance', required=True)

    @api.multi
    def attach_advance(self):
        # use active_ids to add picking line to the selected batch
        self.ensure_one()
        advance_ids = self.env.context.get('active_ids')
        return self.env['account.advance'].browse(advance_ids).write({'batch_id': self.batch_id.id})
