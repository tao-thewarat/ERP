# -*- encoding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.tools.safe_eval import safe_eval
from odoo.exceptions import ValidationError 
import time
import calendar

class wizard_vat_line(models.TransientModel):
    _name = 'wizard.vat.line'

    def _default_company_id(self):
        return self.env.user.company_id.id


    move_date = fields.Date('Journal Date',required=False,default=time.strftime("%Y-%m-01"))
    date_from = fields.Date('From Date',required=1,default=time.strftime("%Y-%m-01"))
    date_to = fields.Date('To Date',required=1)
    company_id = fields.Many2one('res.company', 'Company',default=_default_company_id,required=1,readonly=1)
    ###tax_id = fields.Many2one('account.tax', 'TAX')
    tax_ids = fields.Many2many('account.tax', 'wizard_vat_line_tax_rel','wz_id', 'tax_id', string='Taxes')

    tax_state = fields.Selection(
        [('draft', 'Unposted'),
         ('hold', 'Hold'),
         ('open', 'Posted'),
         ('obsolete', 'Obsolete'),
         ('done', 'Done'),], string="Vat State",required=1,default="open")

    tax_type = fields.Selection(
        [('purchase', 'ภาษีซื้อ'),
         ('sale', 'ภาษีขาย')], string='Tax Name',required=1,default='sale')
    suspend_type = fields.Selection(
        [('all','All'),
         ('suspend', 'Suspend'),
         ('no_suspend', 'No Suspend')], string='Type',required=1,default='all')
    target_move = fields.Selection(
        [('draft', 'Draft'),
         ('posted', 'Posted'),
         ('hold', 'hold'),
         ('canceled', 'canceled'),
         ('obsolete', 'obsolete'),
         ('done', 'done'),
         ('all', 'All'),], string='Status',required=1,default='all')

    branch_id = fields.Many2one('res.branch', 'Branch')


    posted_tax = fields.Boolean(string="Update tax state",default=False)
    posted_date = fields.Date(string="Post Date",required=False)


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

    # # # @api.onchange('date_from')
    # # # def _onchange_start_date(self):
    # # #     month = time.strptime(self.date_from, '%Y-%m-%d').tm_mon
    # # #     year = time.strptime(self.date_from, '%Y-%m-%d').tm_year
    # # #     res = calendar.monthrange(year,month)
    # # #     date_to = str(year)+'-'+str(month)+'-'+str(res[1])
    # # #     self.date_to = date_to



    def _print_report(self, data):
        return self.env.ref('ap_jasperserver.wizard_vat_line').report_action(self, data=data)

    def generate_report(self):
        self.ensure_one()
        data = {}
        data['ids'] = self.env.context.get('active_ids', [])
        data['model'] = self.env.context.get('active_model', 'ir.ui.menu')
        data['form'] = self.read(['date_from', 'date_to', 'tax_id', 'tax_type','target_move','suspend_type','company_id','branch_id','move_date','tax_state','posted_tax'])[0]
        return self._print_report(data)


    def generate_report_sql(self):

        company = self.env.company
        alias_domain = company.jasperserv

        default_report = self._context.get('default_report')

        # files = self.file_type
        url = alias_domain + '/account/vat_report&IDS=%7B' + str(self.id) + '%7D&output=pdf'

        if not alias_domain:
            raise ValidationError(_('alias_domain company.jasperserv'))
        client_action = {'type': 'ir.actions.act_url',
                         'name': default_report,
                         'target': 'current',
                         'url': url,
                         }
        return client_action



    def post_tax(self):
        self.ensure_one()
        data = {}
        data['ids'] = self.env.context.get('active_ids', [])
        data['model'] = self.env.context.get('active_model', 'ir.ui.menu')
        data['form'] = self.read(['date_from', 'date_to', 'tax_id', 'tax_type','target_move','suspend_type','company_id','branch_id','move_date','tax_state','posted_tax'])[0]

        query = """ 
            UPDATE account_tax_line l set date_report = '%s' where date_report is null and date <= '%s' and state in ('canceled','open') 
         """ %(self.posted_date,self.posted_date)

        if self.tax_type:
            query += " and type_tax_use = '%s'  "%(self.tax_type)
        
        # raise UserError(_(" %s "%query)  )
        if data['form']['posted_tax'] :
            self.env.cr.execute(query)

        return self._print_report(data)