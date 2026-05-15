# -*- encoding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.tools.safe_eval import safe_eval
from odoo.exceptions import UserError
import time
import calendar

class wizard_vat(models.TransientModel):
    _name = 'wizard.vat'

    def _default_company_id(self):
        return self.env.user.company_id.id

    date_from = fields.Date('From Date',required=1,default=time.strftime("%Y-%m-01"))
    date_to = fields.Date('To Date',required=1)
    company_id = fields.Many2one('res.company', 'Company',default=_default_company_id,required=1,readonly=1)
    tax_id = fields.Many2one('account.tax', 'TAX')
    tax_type = fields.Selection(
        [('purchase', 'input vat'),
         ('sale', 'output vat')], string='Tax Name',required=1,default='sale')
    suspend_type = fields.Selection(
        [('all','All'),
         ('suspend', 'Suspend'),
         ('no_suspend', 'No Suspend')], string='Type',required=1,default='no_suspend')
    target_move = fields.Selection(
        [('draft', 'Draft'),
         ('posted', 'Posted'),
         ('all', 'All'),], string='Target Move',required=1,default='all')
    branch_id = fields.Many2one('res.branch', 'Branch' , default=lambda self: self.env.user.branch_id )

    @api.onchange('suspend_type','tax_type')
    def _onchange_suspend_type(self):
        domain={}
        tax_group_id = self.env['account.tax.group'].search([('tax_type', '=', 'vat')])
        if self.suspend_type == 'no_suspend':
            domain['tax_id'] = [('type_tax_use', '=', self.tax_type),('amortized_tax_id','=',False),('tax_group_id','in',tax_group_id.ids)]
        elif self.suspend_type == 'suspend':
            domain['tax_id'] = [('type_tax_use', '=', self.tax_type),('amortized_tax_id','!=',False),('tax_group_id','in',tax_group_id.ids)]
        else:
            domain['tax_id'] = [('type_tax_use', '=', self.tax_type),('tax_group_id','in',tax_group_id.ids)]

        return {'domain': domain}

    @api.onchange('date_from')
    def _onchange_start_date(self):
        month = time.strptime(self.date_from, '%Y-%m-%d').tm_mon
        year = time.strptime(self.date_from, '%Y-%m-%d').tm_year
        res = calendar.monthrange(year,month)
        date_to = str(year)+'-'+str(month)+'-'+str(res[1])
        self.date_to = date_to


    def _print_report(self, data):
        return self.env.ref('ac_account_thai.wizard_vat').report_action(self, data=data)

    @api.multi
    def generate_report(self):
        self.ensure_one()
        data = {}
        data['ids'] = self.env.context.get('active_ids', [])
        data['model'] = self.env.context.get('active_model', 'ir.ui.menu')
        data['form'] = self.read(['date_from', 'date_to', 'tax_id', 'tax_type','target_move','suspend_type','company_id','branch_id'])[0]
        return self._print_report(data)

