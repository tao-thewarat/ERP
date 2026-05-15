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
import base64
import os
import webbrowser
from io import StringIO


class wizard_report_pnd53(models.TransientModel):
    _name = 'wizard.report.pnd53'

    
    def _get_date_start(self):
        date_start = datetime.now() + relativedelta(day=1)
        date_end = datetime.now() + relativedelta(months=+1,day=1,days=-1)
        return date_start

    
    def _get_date_end(self):
        date_start = datetime.now() + relativedelta(day=1)
        date_end = datetime.now() + relativedelta(months=+1,day=1,days=-1)
        return date_end

    company_id = fields.Many2one('res.company', 'Company', required=True, default=lambda self: self.env['res.company']._company_default_get())
    branch_id = fields.Many2one('res.branch', string='Branch')

    date_from = fields.Date('Star Date', required=True, default=_get_date_start)
    date_to = fields.Date('End Date', required=True, default=_get_date_end)

    print_type = fields.Selection([('att', 'Attach'),('cov', 'Cover'),('text', 'Text')], string='Print Type', default='cov', required=True)
    data = fields.Binary('File')
    filename = fields.Char('File Name', default='pnd53.txt')

    @api.onchange('date_from')
    def _onchange_start_date(self):
        if self.date_from and self.date_to and self.date_to < self.date_from:
            self.date_to = self.date_from
        if self.date_from:
            date_tmp = time.strptime(str(self.date_from),'%Y-%m-%d')
            # self.date_to = datetime(year=date_tmp.tm_year,month=date_tmp.tm_mon,day=date_tmp.tm_mday) + relativedelta(months=+1,day=1,days=-1)

    @api.onchange('date_to')
    def _onchange_end_date(self):
        if self.date_to and self.date_from and self.date_to < self.date_from:
            self.date_from = self.date_to

    
    def Xgenerate_report(self):
        self.ensure_one()
        data = {}
        data['ids'] = self.env.context.get('active_ids', [])
        data['model'] = self.env.context.get('active_model', 'ir.ui.menu')
        data['form'] = self.read(['company_id', 'branch_id', 'date_from', 'date_to', 'print_type'])[0]
        result = self._print_report(data)
        return result


    def generate_report(self):
        # alias_domain = self.env['ir.config_parameter'].sudo().get_param('web.report.url')
        company = self.env.company
        alias_domain = company.jasperserv

        default_report = self._context.get('default_report')

        if self.print_type =='att':
            url = alias_domain + '/account/pnd53A&IDS=%7B' + str(self.id) + '%7D&output=pdf'
        elif self.print_type =='cov':
            url = alias_domain + '/account/pnd53&IDS=%7B' + str(self.id) + '%7D&output=pdf'
        else:
            url = alias_domain + '/account/pnd53&IDS=%7B' + str(self.id) + '%7D&output=pdf'

        if not alias_domain:
            raise UserError(_('alias_domain company.jasperserv'))
        client_action = {'type': 'ir.actions.act_url',
                         'name': default_report,
                         'target': 'current',
                         'url': url,
                         }
        return client_action

    
    def _print_report(self, data):
        result = {}
        if data['form']['print_type'] in ('att'):
            result = self.env.ref('ap_account_thai.wizard_report_pnd53_attach').report_action(self, data=data)
        if data['form']['print_type'] in ('cov'):
            result = self.env.ref('ap_account_thai.wizard_report_pnd53_cover').report_action(self, data=data)
        if data['form']['print_type'] in ('text'):
            result = self.env['report.ap_account_thai.report_pnd53_text']._get_report_values(data)
        return result


class report_pnd53_attach(models.AbstractModel):
    _name = 'report.ap_account_thai.report_pnd53_attach'

    
    def _get_report_values(self, docids, data=None):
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
            # branch = self.env['res.branch'].browse([branch_id])
        if date_from:
            filters.append(('date','>=',date_from))
        if date_to:
            filters.append(('date','<=',date_to))

        filters.append(('state','=','open'))
        filters.append(('tax_group','=','wht'))
        filters.append(('type_tax_use','=','purchase'))
        filters.append(('wht_type','=','pnd53'))
        filters.append(('move_id','!=',False))

        docids = self.env['account.tax.line'].search(filters, order="date, tax_id")

        group = {}
        num = base = amount = 0
        page_count = 1
        for obj in docids:
            num += 1
            if num > 6:
                num = 1
                page_count += 1

            base += obj.base
            amount += obj.amount
            if page_count in group:
                group[page_count]['base'] = base
                group[page_count]['amount'] = amount
                group[page_count]['lines'].append(obj)
            else:
                group[page_count] = {
                    'base': base ,
                    'amount': amount ,
                    'lines': [obj] ,
                    }

        if not docids:
            group[page_count] = {
                'base': 0 ,
                'amount': 0 ,
                'lines': [] ,
                }

        line = {}
        for o in group:
            line = {
                'page': o ,
                'all': page_count ,
                'base': group[o]['base'] ,
                'amount': group[o]['amount'] ,
                'lines': group[o]['lines'] ,
                }
            lines.append(line)

        result = {'data': data, 'docids': docids, 'lines': lines, 'company': company, }
        return result


class report_pnd53_cover(models.AbstractModel):
    _name = 'report.ap_account_thai.report_pnd53_cover'

    
    def _get_report_values(self, docids, data=None):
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
            # branch = self.env['res.branch'].browse([branch_id])
        if date_from:
            filters.append(('date','>=',date_from))
        if date_to:
            filters.append(('date','<=',date_to))

        filters.append(('state','=','open'))
        filters.append(('tax_group','=','wht'))
        filters.append(('type_tax_use','=','purchase'))
        filters.append(('wht_type','=','pnd53'))
        filters.append(('move_id','!=',False))

        docids = self.env['account.tax.line'].search(filters, order="date, tax_id")

        count = len(docids)
        num = 0
        if (count % 6) > 0:
            num = 1
        page = (count - (count % 6)) / 6
        lines = [{
            'year': time.strftime('%Y',time.strptime(date_to,'%Y-%m-%d')) ,
            'month': time.strftime('%m',time.strptime(date_to,'%Y-%m-%d')) ,
            'base': sum(o.base for o in docids) ,
            'amount': sum(o.amount for o in docids) ,
            'count': count ,
            'page': int(page + num) ,
            #'':  ,
            }]

        result = {'data': data, 'docids': docids, 'lines': lines, 'company': company, }
        return result


class report_pnd53_text(models.AbstractModel):
    _name = 'report.ap_account_thai.report_pnd53_text'

    
    def _get_report_values(self, data={}):
        data = dict(data or {})
        result = self.get_details(data['form'])
        data.update(result)
        output = self.write_to_file(data['lines'])
        res = self.env['wizard.report.pnd53'].browse(data['form']['id'])
        res.write({'data': output})
        #return {'type': 'ir.actions.do_nothing', 'data': data, }
        return {'name': 'Report',
            'type': 'ir.actions.act_url', 'target': 'self',
            'url': 'web/content/?model=%s&id=%s&field=%s&filename=%s&download=true'
                %(res._name,res.id,'data',res.filename),
            }

    @api.model
    def write_to_file(self, data):
        filename = '/opt/pnd53.txt'
        otext = open(filename, 'w+')
        otext.write(data)
        otext.close()

        ofile = open(filename, 'rb')
        obyte = base64.b64encode(ofile.read())
        ofile.close()
        return obyte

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
        filters = []

        company = self.env['res.company']._company_default_get()

        if company_id:
            filters.append(('company_id','=',company_id))
            company = self.env['res.company'].browse([company_id])
        if branch_id:
            filters.append(('branch_id','=',branch_id))
            company = self.env['res.company'].browse([branch_id])
        if date_from:
            filters.append(('date','>=',date_from))
        if date_to:
            filters.append(('date','<=',date_to))

        filters.append(('state','=','open'))
        filters.append(('tax_group','=','wht'))
        filters.append(('type_tax_use','=','purchase'))
        filters.append(('wht_type','=','pnd53'))
        filters.append(('move_id','!=',False))
        docids = self.env['account.tax.line'].search(filters, order="date, tax_id")
        # docids = self.env['stock.picking'].search([('state','=','cancel')])

        lines = []
        tstring = ''
        seq = 1
        for obj in docids:
            tline = ''
            tline += str(seq)
            tline += (obj.partner_id.tin or '')[:13] #-pin
            tline += '|' + '' # ms mr
            tline += '|' + (obj.partner_id.name or '')[:10] # name
            tline += '|' + '' # surname
            tline += '|' + (obj.partner_id.street_number or '') + (obj.partner_id.street_number or '') + (obj.partner_id.street2 or '') + (obj.partner_id.city or '') + (obj.partner_id.state_id.name or '') + (obj.partner_id.zip or '') # addr
            tline += '|' + time.strftime('%d/%m/%Y',time.strptime(obj.date,'%Y-%m-%d')) # Y-m-d
            tline += '|' + (obj.name or '') # Type
            tline += '|' + '{0:.2f}'.format(obj.tax_id.amount or 0) # taxrate
            tline += '|' + '{0:.2f}'.format(obj.base) # payamt
            tline += '|' + '{0:.2f}'.format(obj.amount) # taxamt
            tline += '|' + '1' # # proviso 1, 2, 3




            # tline += '|' + (obj.date or '')[:10] # paydate
            # tline += '|' + (obj.name or '')[:200] # inctype

            tstring += (tline + '\n')
            #lines.append(tline)
            seq += 1

        lines = tstring
        # raise ValueError('Invalid opssssssssssserator: %s' % (tstring,))
        result = {'form': data, 'docids': docids, 'lines': lines, 'company': company, }
        return result


