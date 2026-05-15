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


class wizard_report_pnd2(models.TransientModel):
    _name = 'wizard.report.pnd2'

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

    date_from = fields.Date('Star Date', required=True, default=_get_date_start)
    date_to = fields.Date('End Date', required=True, default=_get_date_end)

    account_id = fields.Many2one('account.account', string='Account')

    income_type = fields.Selection([
        ('40_3', '40(3) ค่าแห่งลิขสิทธิ์ ค่าแห่งกู๊ดวิลล์'),
        ('40_4_a', '40(4)(ก) ดอกเบี้ยเงินฝาก ดอกเบี้ยพันธบัตร ดอกเบี้ยตั๊วเงิน'),
        ('40_4_b', '40(4)() เงินปันผล'),
        ('40_4_c', '40(4)() ผลประโยชน์ที่ได้จากการโอนหุ้น'),
        ('40_4', '40(4) อื่นๆ')
        ], string='Income Type', default='40_3', required=True)
    print_type = fields.Selection([('att', 'Attach'),('cov', 'Cover'),('text', 'Text')], string='Print Type', default='cov', required=True)
    data = fields.Binary('File')
    filename = fields.Char('File Name', default='pnd2.txt')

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
        data['form'] = self.read(['company_id', 'branch_id', 'date_from', 'date_to', 'print_type', 'account_id', 'income_type'])[0]
        result = self._print_report(data)
        return result

    @api.multi
    def _print_report(self, data):
        result = {}
        if data['form']['print_type'] in ('att'):
            result = self.env.ref('ac_account_thai.wizard_report_pnd2_attach').report_action(self, data=data)
        if data['form']['print_type'] in ('cov'):
            result = self.env.ref('ac_account_thai.wizard_report_pnd2_cover').report_action(self, data=data)
        if data['form']['print_type'] in ('text'):
            result = self.env['report.ac_account_thai.report_pnd2_text'].get_report_values(data)
        return result


class report_pnd2_attach(models.AbstractModel):
    _name = 'report.ac_account_thai.report_pnd2_attach'

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        result = self.get_details(data['form'])
        data.update(result)
        return data

    @api.model
    def get_details(self, data):
        company_id = account_id = branch_id = False
        if data['company_id']:
            company_id = data['company_id'][0]
        if data['branch_id']:
            branch_id = data['branch_id'][0]
        if data['account_id']:
            account_id = data['account_id'][0]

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
        if account_id:
            filters.append(('account_id','=',account_id))
        if date_from:
            filters.append(('date_report','>=',date_from))
        if date_to:
            filters.append(('date_report','<=',date_to))

        filters.append(('state','=','open'))
        filters.append(('tax_group','=','wht'))
        filters.append(('wht_type','=','pnd2'))
        filters.append(('move_id','!=',False))

        docids = self.env['account.tax.line'].search(filters, order="date, tax_id")

        group = {}
        num = base = amount = 0
        page_count = 1
        for obj in docids:
            num += 1
            if num > 7:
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
                'base': 0,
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


class report_pnd2_cover(models.AbstractModel):
    _name = 'report.ac_account_thai.report_pnd2_cover'

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        result = self.get_details(data['form'])
        data.update(result)
        return data

    @api.model
    def get_details(self, data):
        company_id = account_id = branch_id = False
        if data['company_id']:
            company_id = data['company_id'][0]
        if data['branch_id']:
            branch_id = data['branch_id'][0]
        if data['account_id']:
            account_id = data['account_id'][0]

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
        if account_id:
            filters.append(('account_id','=',account_id))
        if date_from:
            filters.append(('date_report','>=',date_from))
        if date_to:
            filters.append(('date_report','<=',date_to))

        filters.append(('state','=','open'))
        filters.append(('tax_group','=','wht'))
        filters.append(('wht_type','=','pnd2'))
        filters.append(('move_id','!=',False))

        docids = self.env['account.tax.line'].search(filters, order="date, tax_id")

        count = len(docids)
        num = 0
        if (count % 7) > 0:
            num = 1
        page = (count - (count % 7)) / 7
        lines = [{
            'year': time.strftime('%Y',time.strptime(date_to,'%Y-%m-%d')) ,
            'month': time.strftime('%m',time.strptime(date_to,'%Y-%m-%d')) ,
            'base': sum(o.base for o in docids) ,
            'amount': sum(o.amount for o in docids) ,
            'count': count ,
            'page': page + num ,
            #'':  ,
            }]

        result = {'data': data, 'docids': docids, 'lines': lines, 'company': company, }
        return result


class report_pnd2_text(models.AbstractModel):
    _name = 'report.ac_account_thai.report_pnd2_text'

    @api.multi
    def get_report_values(self, data={}):
        data = dict(data or {})
        result = self.get_details(data['form'])
        data.update(result)
        output = self.write_to_file(data['lines'])
        res = self.env['wizard.report.pnd2'].browse(data['form']['id'])
        res.write({'data': output})
        #return {'type': 'ir.actions.do_nothing', 'data': data, }
        return {'name': 'Report',
            'type': 'ir.actions.act_url', 'target': 'self',
            'url': 'web/content/?model=%s&id=%s&field=%s&filename=%s&download=true'
                %(res._name,res.id,'data',res.filename),
            }

    @api.model
    def write_to_file(self, data):
        filename = '/opt/pnd2.txt'
        otext = open(filename, 'w+')
        otext.write(data)
        otext.close()

        ofile = open(filename, 'rb')
        obyte = base64.b64encode(ofile.read())
        ofile.close()
        return obyte

    @api.model
    def get_details(self, data):
        company_id = account_id = branch_id = False
        if data['company_id']:
            company_id = data['company_id'][0]
        if data['branch_id']:
            branch_id = data['branch_id'][0]
        if data['account_id']:
            account_id = data['account_id'][0]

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
        if account_id:
            filters.append(('account_id','=',account_id))
        if date_from:
            filters.append(('date_report','>=',date_from))
        if date_to:
            filters.append(('date_report','<=',date_to))

        filters.append(('state','=','open'))
        filters.append(('tax_group','=','wht'))
        filters.append(('wht_type','=','pnd2'))
        filters.append(('move_id','!=',False))

        docids = self.env['account.tax.line'].search(filters, order="date, tax_id")

        lines = []
        tstring = ''
        seq = 1
        for obj in docids:
            tline = '00' # header
            tline += '|' + (company.partner_id.vat or '')[:13] # nid
            tline += '|' + (company.partner_id.tin or '')[:10] # tin
            tline += '|' + (company.partner_id.branch_ref or '')[:4] # branchid
            tline += '|' + (obj.partner_id.vat or '')[:13] # Rev_pin
            tline += '|' + (obj.partner_id.tin or '')[:10] # rcv_tin
            tline += '|' + ''[:15] # account number
            tline += '|' + '-'[:40] # v_description Mr. Ms. Mrs.
            tline += '|' + (obj.partner_id.name or '')[:80] # fName
            tline += '|' + ''[:80] # lName
            tline += '|' + (obj.partner_id.full_address or '')[:80] # address1
            tline += '|' + ''[:80] # address2
            tline += '|' + (obj.partner_id.zip or '')[:5] # postcode
            tline += '|' + time.strftime('%m',time.strptime(date_to,'%Y-%m-%d')) # totincmonth
            tline += '|' + time.strftime('%Y',time.strptime(date_to,'%Y-%m-%d')) # totincyear
            income_type = ''
            income_type = '1' if data['income_type'] == '40_3' else income_type
            income_type = '2' if data['income_type'] == '40_4_a' else income_type
            income_type = '3' if data['income_type'] == '40_4_b' else income_type
            income_type = '4' if data['income_type'] == '40_4_c' else income_type
            income_type = '5' if data['income_type'] == '40_4' else income_type
            tline += '|' + income_type
            tline += '|' + (time.strftime('%d%m%Y',time.strptime(obj.date,'%Y-%m-%d')) or '')[:8] # paydate
            tline += '|' + '{0:.2f}'.format(obj.tax_id.amount or 0)[:5] # taxrate
            tline += '|' + '{0:.2f}'.format(obj.base)[:16] # payamt
            tline += '|' + '{0:.2f}'.format(obj.tax_total)[:16] # taxamt
            tline += '|' + '1'[:1] # proviso 1, 2, 3
            tstring += (tline + '\n')
            #lines.append(tline + '\n')
            seq += 1

        lines = tstring
        result = {'form': data, 'docids': docids, 'lines': lines, 'company': company, }
        return result


