# -*- encoding: utf-8 -*-

from odoo import api, fields, models, tools, _
from odoo.tools.safe_eval import safe_eval
from odoo.exceptions import UserError
from datetime import timedelta
from operator import itemgetter
from datetime import *
import pytz
import logging
import time
from io import BytesIO
import xlsxwriter
# import pandas as pd
from odoo.exceptions import UserError, ValidationError

class wizard_report_fixed_assets_estimate(models.TransientModel):
    _name = 'wizard.report.fixed_assets_estimate'

    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env['res.company']._company_default_get())
    branch_id = fields.Many2one('res.company', string='Branch')

    asset_id_start = fields.Char(string='Start Asset Code')
    asset_id_end = fields.Char(string='End Asset Code')
    #asset_id_start = fields.Many2one('account.asset.asset', string='Start Asset Code')
    #asset_id_end = fields.Many2one('account.asset.asset', string='End Asset Code')

    category_id = fields.Many2one('account.asset.category', string='Category')
    location_id = fields.Many2one('account.fixed.asset.location', string='Location')

    date_from = fields.Date('Star Date')
    date_to = fields.Date('End Date', required=True, default=datetime.now().strftime('%Y-%m-%d'))

    account_analytic_id = fields.Many2one('account.analytic.account', string='Analytic Account')
    account_analytic_tag = fields.Many2one('account.analytic.tag', string='Analytic Tag')
    sort_by = fields.Selection([('code', 'Code'),('date', 'Date')], string='Sorted By', default='code', required=True)
    #asset_type = fields.Selection([('pc', 'Asset Purchase'),('sl', 'Asset Sales')], string='Asset Type', default='pc')
    state = fields.Selection(
        [('all', 'All'), ('draft', 'Pending'), ('open', 'Registered'), ('close', 'Sold'),('dispose', 'Dispose'),('cancel', 'Cancel')]
        , 'Status', default='open', required=True)

    #print_type = fields.Selection([('dt', 'Detail'),('sum', 'Summary')], string='Print Type', default='dt')
    output_type = fields.Selection([('pdf', 'PDF'),('xlsx', 'Excel')], string='Output Type', default='pdf', required=True)

    @api.onchange('date_from')
    def _onchange_start_date(self):
        if self.date_from and self.date_to and self.date_to < self.date_from:
            self.date_to = self.date_from

    @api.onchange('date_to')
    def _onchange_end_date(self):
        if self.date_to and self.date_from and self.date_to < self.date_from:
            self.date_from = self.date_to

    
    def generate_report(self):
        self.ensure_one()
        data = {}
        data['ids'] = self.env.context.get('active_ids', [])
        data['model'] = self.env.context.get('active_model', 'ir.ui.menu')
        data['form'] = self.read()[0]
        result = {}
        if data['form']:
            if data['form']['output_type'] == 'pdf':
                result = self.env.ref('ap_account_thai.wizard_report_fixed_assets_estimate').report_action(self, data=data)
            if data['form']['output_type'] == 'xlsx':
                result = self.env.ref('ap_account_thai.wizard_xlsx_fixed_assets_estimate').report_action(self, data=data)
        #result = self._print_report(data)
        return result




    def generate_report(self):

        company = self.env.user.company_id
        alias_domain = company.jasperserv
        context = dict(self._context or {})
        active_ids = context.get('active_ids', []) or []

        active_model = context.get('active_model', []) or []
        parm = ','.join(map(str, active_ids)) 
        if active_ids == []:
            parm= str(self.id)

        if not alias_domain:
            raise UserError(_('alias_domain'))
        
        url = alias_domain + '/prod/account/report_asset_est&IDS=%7B' + parm + '%7D&output=pdf'
        client_action = {'type': 'ir.actions.act_url',
                         'name': 'รายงานสินทรัพย์',
                         'target': 'current',
                         'url': url,
                         }
        return client_action


    def generate_report_excel(self):
    
        company = self.env.user.company_id
        alias_domain = company.jasperserv
        context = dict(self._context or {})
        active_ids = context.get('active_ids', []) or []

        active_model = context.get('active_model', []) or []
        parm = ','.join(map(str, active_ids)) 
        if active_ids == []:
            parm= str(self.id)

        if not alias_domain:
            raise UserError(_('alias_domain'))
        
        url = alias_domain + '/prod/account/report_asset_est&IDS=%7B' + parm + '%7D&output=xls'
        client_action = {'type': 'ir.actions.act_url',
                         'name': 'รายงานสินทรัพย์',
                         'target': 'current',
                         'url': url,
                         }
        return client_action








class report_fixed_assets_estimate(models.AbstractModel):
    _name = 'report.ap_account_thai.report_fixed_assets_estimate'

    
    def _get_report_values(self, docids, data=None):
        data = dict(data or {})
        result = self.get_details(data['form'])
        data.update(result)
        wizard = self.env[self._context['active_model']].browse(self._context['active_id'])
        data.update({'wizard': wizard})
        return data

    
    def get_details(self, data):
        company_id = branch_id = asset_id_start = asset_id_end = category_id = location_id = account_analytic_id = account_analytic_tag = False

        if data['company_id']:
            company_id = data['company_id'][0]
        # if data['branch_id']:
        #     branch_id = data['branch_id'][0]
        if data['category_id']:
            category_id = data['category_id'][0]
        if data['location_id']:
            location_id = data['location_id'][0]
        if data['account_analytic_id']:
            account_analytic_id = data['account_analytic_id'][0]
        if data['account_analytic_tag']:
            account_analytic_tag = data['account_analytic_tag'][0]

        state = data['state']
        sort_by = data['sort_by']
        date_from = data['date_from']
        date_to = data['date_to']

        filters = []
        if company_id:
            filters.append(('company_id','=',company_id))
        # if branch_id:
        #     filters.append(('branch_id','=',branch_id))
        if category_id:
            filters.append(('category_id','=',category_id))
        if location_id:
            filters.append(('location_id','=',location_id))
        if account_analytic_id:
            filters.append(('account_analytic_id','=',account_analytic_id))
        if account_analytic_tag:
            filters.append(('account_analytic_tag','=',account_analytic_tag))

        #if date_from:
            #filters.append(('date_purchase','>=',date_from))
        #if date_to:
            #filters.append(('date_purchase','<=',date_to))

        if data['asset_id_start']:
            asset_id_start = data['asset_id_start']
        if data['asset_id_end']:
            asset_id_end = data['asset_id_end']

        conditions = []
        if asset_id_start:
            conditions.append(('number','>=',asset_id_start))
            #conditions.append(('id','<=',asset_id_start))
        if asset_id_end:
            conditions.append(('number','<=',asset_id_end))
            #conditions.append(('id','>=',asset_id_end))


        data_asset = self.env['account.asset.asset'].search(conditions, order="name asc")
        asset_ids = [o.id for o in data_asset]
        if asset_ids:
            filters.append(('id','in',asset_ids))

        if state and state != 'all':
            filters.append(('state','in',[state]))

        filters.append(('asset_type','in',['normal']))

        docids = self.env['account.asset.asset']

        if sort_by == 'code':
            docids = self.env['account.asset.asset'].search(filters, order="category_id, number, date_purchase")
        if sort_by == 'date':
            docids = self.env['account.asset.asset'].search(filters, order="category_id, date_purchase, number")

        lines = []
        groups = {}
        date_filter = time.strftime('%Y') + '-08-01'
        # date_filter = date_to.strftime("%d/%m/%Y")


        for obj in docids:
            check = False
            amount = accum = net_value = 0

            if obj.state in ['draft']:
                check = True
            if obj.state in ['open']:
                check = True
            if obj.state in ['close']:
                if obj.date_sale.strftime("%d/%m/%Y") >= date_filter:
                    check = True
            if obj.state in ['dispose']:
                if obj.date_dispose.strftime("%d/%m/%Y") >= date_filter:
                    check = True
            if obj.state in ['cancel']:
                if obj.date_stop.strftime("%d/%m/%Y") >= date_filter:
                    check = True
            if check:
                periods = [o for o in obj.acc_periods if time.strftime('%Y-%m',time.strptime(o.date_to,"%Y-%m-%d")) <= date_filter]
                periodx = [o for o in obj.acc_periods if time.strftime('%Y-%m',time.strptime(o.date_to,"%Y-%m-%d")) == date_filter]
                #periods = [o for o in obj.acc_periods if o.date_from >= date_from and o.date_to <= date_to]
                amount = sum(o.amount_ for o in periodx)
                # accum = 0
                accum = round(obj.balance_begin,2)
                # line_ids = asset_lines.filtered(lambda x: x.move_id).mapped('move_id.line_ids')
                # ids = line_ids.filtered(lambda x: x.debit > 0)
                # accum  = sum(ids.debit)

                # for x in periods :
                #     get_rounding_accum = self.env['account.move.line'].search([('move_id','=',x.move_id.id),('debit','>',0)])
                #     accum += round(get_rounding_accum.debit,2)
                # accum = periods.balance_begin
                accum += sum(o.amount_ for o in periods)
                #accum = sum(o.depreciated_value for o in periods)
                net_value = sum(round(o.remaining_value,2) for o in periodx)
                #accum = sum(o.amount_accum for o in periods)
                #net_value = sum(o.amount_net_value for o in periods)
                # [(o.date_from,o.date_to,o.amount,o.amount_accum,o.amount_net_value) for o in periods]

            key = obj.category_id
            if key in groups:
                groups[key]['amount'] += amount
                groups[key]['accum'] += accum
                groups[key]['net_value'] += net_value
                #groups[key]['lines'].append(obj)
                values = {
                    'number': obj.number ,
                    'name': obj.name ,
                    'qty': int(obj.qty) ,
                    'invoice_id': obj.invoice_id ,
                    'date_purchase': obj.date_purchase ,
                    'price_purchase': obj.value ,
                    'dep_rate': obj.dep_rate ,
                    'salvage_value': obj.salvage_value ,
                    'amount_depr_accum': obj.amount_depr_accum ,
                    'amount_depr': obj.amount_depr ,
                    'total_day': obj.total_day ,
                    'state': obj.state ,
                    'amount': amount ,
                    'accum': accum ,
                    'net_value': net_value ,
                    #'branch_id': obj.branch_id ,
                    'account_analytic_id': obj.account_analytic_id ,
                    'account_analytic_tag': obj.account_analytic_tag ,
                    }
                groups[key]['values'].append(values)
            else:
                values = {
                    'number': obj.number ,
                    'name': obj.name ,
                    'qty': int(obj.qty) ,
                    'invoice_id': obj.invoice_id ,
                    'date_purchase': obj.date_purchase ,
                    'price_purchase': obj.value ,
                    'dep_rate': obj.dep_rate ,
                    'salvage_value': obj.salvage_value ,
                    'amount_depr_accum': obj.amount_depr_accum ,
                    'amount_depr': obj.amount_depr ,
                    'total_day': obj.total_day ,
                    'state': obj.state ,
                    'amount': amount ,
                    'accum': accum ,
                    'net_value': net_value ,
                    #'branch_id': obj.branch_id ,
                    'account_analytic_id': obj.account_analytic_id ,
                    'account_analytic_tag': obj.account_analytic_tag ,
                    }
                groups[key] = {
                    'amount': amount ,
                    'accum': accum ,
                    'net_value': net_value ,
                    #'lines': [obj] ,
                    'values': [values] ,
                    }
            #if key not in lines:
                #lines.append(obj.category_id)

        for o in groups:
            lines.append({
                'category_id': o ,
                'amount': groups[o]['amount'] ,
                'accum': groups[o]['accum'] ,
                'net_value': groups[o]['net_value'] ,
                #'lines': groups[o]['lines'] ,
                'values': groups[o]['values'] ,
                })

        #get = itemgetter('date','number','sort')
        #lines.sort(key = get)

        result = {'data': data, 'docids': docids, 'lines': lines, }
        return result

class xlsx_fixed_assets_estimate(models.AbstractModel):
    _name = 'report.ap_account_thai.xlsx_fixed_assets_estimate'
    #_inherit = 'report.ap_account_thai.report_xlsx'

    
    def create_xlsx_report(self, docids, data):
        
        data = self.get_report_values(docids, data)
        
        file_data, workbook = self.get_workbook()
        workbook = self.generate_xlsx_report(workbook, data)
        return self.get_workbook_read(file_data, workbook)

    
    def get_workbook(self):
        file_data = BytesIO()
        workbook = xlsxwriter.Workbook(file_data, self.get_workbook_options())
        return file_data, workbook

    
    def get_workbook_options(self):
        result = {'in_memory': True, 'encoding':'UTF-8'}
        return result

    
    def get_workbook_read(self, file_data, workbook):
        workbook.close()
        file_data.seek(0)
        return file_data.read(), 'xlsx'

    
    def _get_report_values(self, docids, data=None):
        data['model'] = self.env.context.get('active_model', 'ir.ui.menu')
        # raise ValidationError(_('docids %s') % (docids))
        objs = self.env['wizard.report.fixed_assets_estimate'].browse()
        # raise ValidationError(_('ชื่อ ############3 %s') % (objs))
        data['form'] = objs.read()[0]
        result = self.env['report.ap_account_thai.report_fixed_assets_estimate'].get_details(data['form'])
        data.update({'docids':result['docids'],'lines':result['lines'],})
        data.update({'wizard': objs})
        return data

    
    def generate_xlsx_report(self, workbook, data):
        docids = data['docids']
        lines = data['lines']

        sheet = workbook.add_worksheet() # self.get_report_name()
        workbook, sheet, formats, row = self.env['report.ap_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

        # # # sheet.set_column('A:A', 12)
        # # # sheet.set_column('B:B', 20)
        # # # sheet.set_column('C:C', 8)
        # # # sheet.set_column('D:D', 12)
        # # # sheet.set_column('E:E', 10)
        # # # sheet.set_column('F:F', 10)
        # # # sheet.set_column('G:G', 10)
        # # # sheet.set_column('H:H', 10)
        # # # sheet.set_column('I:I', 10)
        # # # sheet.set_column('J:J', 10)
        # # # sheet.set_column('K:K', 10)
        # # # sheet.set_column('L:L', 10)

        # # # sheet.merge_range('A'+str(row)+':L'+str(row),'Fixed Assets Report', formats['title'])
        # # # sdate = ' วันที่เริ่มต้น ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
        # # # row += 1
        # # # edate = ' วันที่สิ้นสุด ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
        # # # sheet.merge_range('A'+str(row)+':L'+str(row), sdate + edate, formats['hcenter'])
        # # # row += 1

        # # # if data['form']['asset_id_start'] or data['form']['asset_id_end']:
        # # #     scode = ' จากชื่อทรัพยสิน ' + data['form']['asset_id_start'] if data['form']['asset_id_start'] else ''
        # # #     ecode = ' ถึงชื่อทรัพยสิน ' + data['form']['asset_id_end'] if data['form']['asset_id_end'] else ''
        # # #     sheet.merge_range('A'+str(row)+':L'+str(row), scode + ecode, formats['hcenter'])
        # # #     row += 1

        # # # if data['form']['branch_id']:
        # # #     sheet.merge_range('A'+str(row)+':E'+str(row), 'สาขา : ' + data['form']['branch_id'][1], formats['hleft'])
        # # #     row += 1

        # # # sheet.merge_range('A'+str(row)+':B'+str(row), 'Category : ' + data['form']['category_id'][1] if data['form']['category_id'] else '', formats['hleft'])
        # # # sheet.merge_range('C'+str(row)+':E'+str(row), 'Location : ' + data['form']['location_id'][1] if data['form']['location_id'] else '', formats['hleft'])
        # # # sheet.merge_range('F'+str(row)+':J'+str(row), 'Analytic Account : ' + data['form']['account_analytic_id'][1] if data['form']['account_analytic_id'] else '', formats['hleft'])

        # # # sort_by = ''
        # # # sort_by = 'Code' if data['form']['sort_by'] == 'code' else sort_by
        # # # sort_by = 'Date' if data['form']['sort_by'] == 'date' else sort_by
        # # # sheet.merge_range('K'+str(row)+':L'+str(row), 'Sort By : ' + sort_by, formats['hright'])
        # # # row += 1

        # # # sheet.write('A'+str(row), 'รหัส', formats['tcenter'])
        # # # sheet.write('B'+str(row), 'ชื่อทรัพย์สิน', formats['tcenter'])
        # # # sheet.write('C'+str(row), 'จำนวน', formats['tcenter'])
        # # # sheet.write('D'+str(row), 'เลขที่เอกสาร', formats['tcenter'])
        # # # sheet.write('E'+str(row), 'วันที่ซื้อ', formats['tcenter'])
        # # # sheet.write('F'+str(row), 'ราคาซื้อ', formats['tcenter'])
        # # # sheet.write('G'+str(row), 'อัตราค่าเสื่อม', formats['tcenter'])
        # # # sheet.write('H'+str(row), 'ค่าซาก', formats['tcenter'])
        # # # sheet.write('I'+str(row), 'ค่าเสื่อมต่องวด', formats['tcenter'])
        # # # sheet.write('J'+str(row), 'ค่าเสื่อมสะสม ณ งวด', formats['tcenter'])
        # # # sheet.write('K'+str(row), 'มูลค่าสุทธิ', formats['tcenter'])
        # # # sheet.write('L'+str(row), 'สถานะ', formats['tcenter'])
        # # # row += 1

        # for sub in lines:
        #     sheet.merge_range('A'+str(row)+':D'+str(row), ' หมวดหมู่ : ' + sub.get('category_id').name, formats['bleft'])
        #     row += 1

        #     for line in sub.get('values'):
        #         sheet.write('A'+str(row), line.get('number'), formats['left'])
        #         sheet.write('B'+str(row), line.get('name'), formats['left'])
        #         sheet.write('C'+str(row), line.get('qty'), formats['center'])
        #         sheet.write('D'+str(row), line.get('invoice_id').number if line.get('invoice_id') else '', formats['left'])
        #         date = time.strftime('%d/%m/%Y',time.strptime(line.get('date_purchase'),'%Y-%m-%d')) if line.get('date_purchase') else ''
        #         sheet.write('E'+str(row), date, formats['center'])
        #         sheet.write('F'+str(row), line.get('price_purchase'), formats['num'])
        #         sheet.write('G'+str(row), line.get('dep_rate'), formats['num'])
        #         sheet.write('H'+str(row), line.get('salvage_value'), formats['num'])
        #         sheet.write('I'+str(row), line.get('amount'), formats['num'])
        #         sheet.write('J'+str(row), line.get('accum'), formats['num'])
        #         sheet.write('K'+str(row), line.get('net_value'), formats['num'])
        #         state = ''
        #         state = 'Pending' if line.get('state') == 'draft' else state
        #         state = 'Registered' if line.get('state') == 'open' else state
        #         state = 'Sold' if line.get('state') == 'close' else state
        #         state = 'Dispose' if line.get('state') == 'dispose' else state
        #         state = 'Cancel' if line.get('state') == 'cancel' else state
        #         sheet.write('L'+str(row), state, formats['center'])
        #         row += 1

        #     sheet.merge_range('A'+str(row)+':E'+str(row), 'รวมหมวดหมู่', formats['bright'])
        #     sheet.write('F'+str(row), sum(line.get('price_purchase') for line in sub.get('values')), formats['tnum'])
        #     sheet.write('I'+str(row), sub.get('amount'), formats['tnum'])
        #     sheet.write('J'+str(row), sub.get('accum'), formats['tnum'])
        #     sheet.write('K'+str(row), sub.get('net_value'), formats['tnum'])
        #     row += 1

        # row += 1
        # sheet.merge_range('A'+str(row)+':E'+str(row), 'รวมทุกหมวดหมู่', formats['bright'])
        # sheet.write('F'+str(row), sum(line.price_purchase for line in docids), formats['tnum'])
        # sheet.write('I'+str(row), sum(line.get('amount') for line in lines), formats['tnum'])
        # sheet.write('J'+str(row), sum(line.get('accum') for line in lines), formats['tnum'])
        # sheet.write('K'+str(row), sum(line.get('net_value') for line in lines), formats['tnum'])

        #raise NotImplementedError()
        return workbook

