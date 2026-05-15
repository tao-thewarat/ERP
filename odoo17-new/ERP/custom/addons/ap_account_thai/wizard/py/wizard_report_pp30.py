# -*- encoding: utf-8 -*-

from odoo import api, fields, models, tools, _
from odoo.tools.safe_eval import safe_eval
from odoo.exceptions import UserError
from datetime import datetime, timedelta
from operator import itemgetter
from dateutil.relativedelta import relativedelta
import pytz
import logging
import time


class wizard_report_pp30(models.TransientModel):
    _name = 'wizard.report.pp30'

    @api.multi
    def _get_date_start(self):
        date_start = datetime.now() + relativedelta(day=1)
        date_end = datetime.now() + relativedelta(months=+1,day=1,days=-1)
        return date_start

    @api.multi
    def _get_date_end(self):
        date_start = datetime.now() + relativedelta(day=1)
        date_end = datetime.now() + relativedelta(months=+1,day=1,days=-1)
        return date_end

    company_id = fields.Many2one('res.company', 'Company', required=True, default=lambda self: self.env['res.company']._company_default_get())
    branch_id = fields.Many2one('res.company', string='Branch')
    #branch_id = fields.Many2one('res.company', string='Branch',domain = _domain_branch_id,default=lambda self: self.env.user.branch_id)

    date_from = fields.Date('Star Date', required=True, default=_get_date_start)
    date_to = fields.Date('End Date', required=True, default=_get_date_end)
    tax_rate = fields.Float(string='Tax Rate')
    other = fields.Float(string='Exempted Sale')
    excess = fields.Float(string='Excess Tax')

    tax_type = fields.Selection([('in', 'Input Vat'),('out', 'Output Vat')], string='Tax Name', default='in', required=True)
    print_type = fields.Selection([('att', 'Attach'),('cov', 'Cover')], string='Print Type', default='cov', required=True)

    @api.onchange('date_from')
    def _onchange_start_date(self):
        if self.date_from and self.date_to and self.date_to < self.date_from:
            self.date_to = self.date_from
        if self.date_from:
            date_tmp = time.strptime(self.date_from,'%Y-%m-%d')
            self.date_to = datetime(year=date_tmp.tm_year,month=date_tmp.tm_mon,day=date_tmp.tm_mday) + relativedelta(months=+1,day=1,days=-1)

    @api.onchange('date_to')
    def _onchange_end_date(self):
        if self.date_to and self.date_from and self.date_to < self.date_from:
            self.date_from = self.date_to

    @api.multi
    def generate_report(self):
        self.ensure_one()
        data = {}
        data['ids'] = self.env.context.get('active_ids', [])
        data['model'] = self.env.context.get('active_model', 'ir.ui.menu')
        data['form'] = self.read(['company_id', 'branch_id', 'date_from', 'date_to', 'print_type', 'tax_rate', 'other', 'excess'])[0]
        result = self._print_report(data)
        return result

    @api.multi
    def _print_report(self, data):
        result = {}
        if data['form']['print_type'] in ('att'):
            result = self.env.ref('ac_account_thai.wizard_report_pp30_attach').report_action(self, data=data)
        if data['form']['print_type'] in ('cov'):
            result = self.env.ref('ac_account_thai.wizard_report_pp30_cover').report_action(self, data=data)
        return result


class report_pp30_attach(models.AbstractModel):
    _name = 'report.ac_account_thai.report_pp30_attach'

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        result = self.get_details(data['form'])
        data.update(result)
        return data

    @api.model
    def get_details(self, data):
        company_id = branch_id = False
        if data['company_id']:
            company_id = data['company_id'][0]
        if data['branch_id']:
            branch_id = data['branch_id'][0]

        date_from = data['date_from']
        date_to = data['date_to']

        docids = []
        lines = []
        filters = []

        company = self.env['res.company']._company_default_get()

        if company_id:
            # filters.append(('company_id','=',company_id))
            filters.append(('company_id','=',1))
            company = self.env['res.company'].browse([company_id])
        if branch_id:
            #filters.append(('branch_id','=',branch_id))
            filters.append(('branch_id','=',140))
            #company = self.env['res.company'].browse([branch_id])
        if date_from:
            filters.append(('date','>=',date_from))
        if date_to:
            filters.append(('date','<=',date_to))

        filters.append(('state','=','open'))
        filters.append(('tax_group','=','vat'))
        filters.append(('move_id','!=',False))
        # filters.append(('amortized_tax_id','=',False))

        docids = self.env['account.tax.line'].search(filters, order="date, tax_id")

        group = {}
        for obj in docids:
            base_sale = amount_sale = 0
            base_purchase = amount_purchase = 0
            tax_amount = 0
            if obj.tax_id.type_tax_use == 'sale':
                base_sale = obj.base
                amount_sale = obj.amount
            if obj.tax_id.type_tax_use == 'purchase':
                base_purchase = obj.base
                amount_purchase = obj.amount
            tax_amount = (amount_sale - amount_purchase)

            key = obj.branch_id.ref
            if key in group:
                group[key]['base_sale'] += base_sale
                group[key]['amount_sale'] += amount_sale
                group[key]['base_purchase'] += base_purchase
                group[key]['amount_purchase'] += amount_purchase
                group[key]['tax_amount'] += tax_amount
                #group[key]['lines'].append(obj)
                group[key]['count'] += 1
            else:
                group[key] = {
                    'branch_id': obj.branch_id ,
                    'branch_code': obj.branch_id.ref or '' ,
                    'base_sale': base_sale ,
                    'amount_sale': amount_sale ,
                    'base_purchase': base_purchase ,
                    'amount_purchase': amount_purchase,
                    'tax_amount': tax_amount ,
                    #'lines': [obj] ,
                    'count': 1 ,
                    }

        page = {}
        num = 0
        page_count = 1
        base_sale = amount_sale = 0
        base_purchase = amount_purchase = 0
        tax_amount = 0
        for o in group:
            num += 1
            if num > 12:
                num = 1
                page_count += 1

            base_sale += group[o]['base_sale']
            amount_sale += group[o]['amount_sale']
            base_purchase += group[o]['base_purchase']
            amount_purchase += group[o]['amount_purchase']
            tax_amount += group[o]['tax_amount']

            if page_count in page:
                page[page_count]['base_sale'] = base_sale
                page[page_count]['amount_sale'] = amount_sale
                page[page_count]['base_purchase'] = base_purchase
                page[page_count]['amount_purchase'] = amount_purchase
                page[page_count]['tax_amount'] = tax_amount
                page[page_count]['lines'].append(group[o])
            else:
                page[page_count] = {
                    'base_sale': base_sale ,
                    'amount_sale': amount_sale ,
                    'base_purchase': base_purchase ,
                    'amount_purchase': amount_purchase,
                    'tax_amount': tax_amount ,
                    'lines': [group[o]] ,
                    }

        if not docids:
            page[page_count] = {
                'base_sale': 0 ,
                'amount_sale': 0 ,
                'base_purchase': 0 ,
                'amount_purchase': 0 ,
                'tax_amount': 0 ,
                'lines': [] ,
                }

        line = {}
        for o in page:
            get = itemgetter('branch_code')
            page[o]['lines'].sort(key = get)
            line = {
                'page': o ,
                'all': page_count ,
                'year': time.strftime('%Y',time.strptime(date_to,'%Y-%m-%d')) ,
                'month': self.get_month_th(time.strftime('%m',time.strptime(date_to,'%Y-%m-%d'))) ,
                'base_sale': page[o]['base_sale'] ,
                'amount_sale': page[o]['amount_sale'] ,
                'base_purchase': page[o]['base_purchase'] ,
                'amount_purchase': page[o]['amount_purchase'] ,
                'tax_amount': page[o]['tax_amount'] ,
                'lines': page[o]['lines'] ,
                }
            lines.append(line)

        result = {'data': data, 'docids': docids, 'lines': lines, 'company': company, }
        return result

    @api.model
    def get_month_th(self, data):
        result = ''
        if data == '01':
            result = 'มกราคม' #       ( January)
        if data == '02':
            result = 'กุมภาพันธ์' #    ( February)
        if data == '03':
            result = 'มีนาคม' #         ( March)
        if data == '04':
            result = 'เมษายน' #         ( April)
        if data == '05':
            result = 'พฤษภาคม' #    ( May)
        if data == '06':
            result = 'มิถุนายน' #      ( June)
        if data == '07':
            result = 'กรกฎาคม' #    ( July)
        if data == '08':
            result = 'สิงหาคม' #      ( August)
        if data == '09':
            result = 'กันยายน' #      ( September)
        if data == '10':
            result = 'ตุลาคม' #         ( October)
        if data == '11':
            result = 'พฤศจิกายน' #  ( November)
        if data == '12':
            result = 'ธันวาคม' #       ( December)
        return result


class report_pp30_cover(models.AbstractModel):
    _name = 'report.ac_account_thai.report_pp30_cover'

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        result = self.get_details(data['form'])
        data.update(result)
        return data

    @api.model
    def get_details(self, data):
        company_id = branch_id = False
        if data['company_id']:
            company_id = data['company_id'][0]
        if data['branch_id']:
            branch_id = data['branch_id'][0]

        date_from = data['date_from']
        date_to = data['date_to']

        docids = []
        lines = []
        filters = []

        company = self.env['res.company']._company_default_get()

        if company_id:
            filters.append(('company_id','=',company_id))
            company = self.env['res.company'].browse([company_id])
        if branch_id:
            filters.append(('branch_id','=',branch_id))
            company = self.env['res.company'].browse([branch_id])
        if date_from:
            filters.append(('date_report','>=',date_from))
        if date_to:
            filters.append(('date_report','<=',date_to))

        filters.append(('state','=','open'))
        filters.append(('tax_group','=','vat'))
        filters.append(('move_id','!=',False))
        filters.append(('amortized_tax_id','=',False))

        docids = self.env['account.tax.line'].search(filters, order="date, tax_id")

        base_sale = sum(o.base for o in docids if o.tax_id.type_tax_use == 'sale')
        amount_sale = sum(o.amount for o in docids if o.tax_id.type_tax_use == 'sale')
        base_purchase = sum(o.base for o in docids if o.tax_id.type_tax_use == 'purchase')
        amount_purchase = sum(o.amount for o in docids if o.tax_id.type_tax_use == 'purchase')
        tax_amount = (amount_sale - amount_purchase)

        count = len(docids)
        num = 0
        if (count % 7) > 0:
            num = 1
        page = (count - (count % 7)) / 7
        lines = [{
            'year': time.strftime('%Y',time.strptime(date_to,'%Y-%m-%d')) ,
            'month': time.strftime('%m',time.strptime(date_to,'%Y-%m-%d')) ,
            'base_sale': base_sale ,
            'amount_sale': amount_sale ,
            'base_purchase': base_purchase ,
            'amount_purchase': amount_purchase ,
            'tax_amount': tax_amount ,
            'count': count ,
            'page': int(page + num) ,
            #'':  ,
            }]

        result = {'data': data, 'docids': docids, 'lines': lines, 'company': company, }
        return result
