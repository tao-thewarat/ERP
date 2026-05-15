# -*- encoding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.tools.safe_eval import safe_eval
from odoo.exceptions import UserError
import time
import calendar

class wizard_wht_statement(models.TransientModel):
    _name = 'wizard.wht.statement'

    def _default_company_id(self):
        return self.env.user.company_id.id

    date_from = fields.Date('From Date',required=1,default=time.strftime("%Y-%m-01"))
    date_to = fields.Date('To Date',required=1)
    company_id = fields.Many2one('res.company', 'Company',default=_default_company_id,required=1,readonly=1)
    wht_type = fields.Selection(
        [('pnd53', 'Company'),
         ('pnd3', 'Personal'),
         ('pnd2', 'PND2')], string='WHT Type')
    tax_type = fields.Selection(
        [('sale', 'Sale'),
         ('purchase', 'Purchase'),], string='Tax Type',required=1,default='sale')
    target_move = fields.Selection(
        [('draft', 'Draft'),
         ('posted', 'Posted'),
         ('all', 'All'),], string='Target Move',required=1,default='all')
    branch_id = fields.Many2one('res.company', 'Branch')
    output = fields.Selection(
            [('pdf', 'PDF'),
             ('xls', 'XLS')], string='Output',required=1,default='pdf')


    @api.onchange('date_from')
    def _onchange_start_date(self):
        month = time.strptime(self.date_from, '%Y-%m-%d').tm_mon
        year = time.strptime(self.date_from, '%Y-%m-%d').tm_year
        res = calendar.monthrange(year,month)
        date_to = str(year)+'-'+str(month)+'-'+str(res[1])
        self.date_to = date_to


    def _print_report(self, data):

        if data['form']['output'] == 'pdf':
           return self.env.ref('ac_account_thai.wizard_wht_statement').report_action(self, data=data)
        else:
           return self.env.ref('ac_account_thai.wizard_wht_statement_xls').report_action(self, data=data)

    @api.multi
    def generate_report(self):
        self.ensure_one()
        data = {}
        data['ids'] = self.env.context.get('active_ids', [])
        data['model'] = self.env.context.get('active_model', 'ir.ui.menu')
        data['form'] = self.read(['date_from', 'date_to', 'wht_type', 'tax_type','target_move','company_id','branch_id','output'])[0]
        return self._print_report(data)

