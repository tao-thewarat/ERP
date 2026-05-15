# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _
from datetime import *
import calendar
from dateutil.relativedelta import *

class AssetDepreciationConfirmationWizard(models.TransientModel):
    _inherit = "asset.depreciation.confirmation.wizard"



    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env['res.company']._company_default_get('fixed.asset'),)
    period_id = fields.Many2one("account.fixed.asset.period", "Period", index=True)
    journal_id = fields.Many2one('account.journal', 'Journal',related='company_id.journal_id', required=True)


    def _get_monthrange(self, date_obj):
        days = calendar.monthrange(date_obj.year, date_obj.month)[1]
        return days

    @api.multi
    def asset_compute(self):
        self.ensure_one()
        #created_move_ids = self.env['account.asset.asset'].compute_generated_entries(self.date, asset_type=context.get('asset_type'))
        #asset_obj = self.env['account.asset.asset']
        #asset_month_line_obj = self.env['account.asset.depreciation.line']

        ds = datetime.strptime(self.date, "%Y-%m-%d")
        de = self._get_monthrange(ds)
        for wizard in self:
            #company_id = wizard.company_id
            date_start = str(ds.year)+'-'+str(ds.month)+'-'+ '01'
            date_stop =   str(ds.year)+'-'+str(ds.month)+'-'+ str(de)
            journal_id = wizard.journal_id

            move_id= wizard.env["account.asset.asset"].create_account_move(date_start,date_stop,journal_id.id)

        return {
            'name': _('Journal Entries'),
            'view_type': 'form',
            'view_mode': 'tree,form',
            'res_model': 'account.move',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'domain': [('id', '=', move_id.id)],
        }


