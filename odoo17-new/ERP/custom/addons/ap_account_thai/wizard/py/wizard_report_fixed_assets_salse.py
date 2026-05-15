# -*- encoding: utf-8 -*-

from odoo import api, fields, models, tools, _
from odoo.tools.safe_eval import safe_eval
from odoo.exceptions import UserError
from datetime import timedelta
from operator import itemgetter
import pytz
import logging
import time
from io import BytesIO
import xlsxwriter


class wizard_report_fixed_assets_sales(models.TransientModel):
    _name = 'wizard.report.fixed_assets_sales'

    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env['res.company']._company_default_get())
    branch_id = fields.Many2one('res.company', string='Branch')

    category_id = fields.Many2one('account.asset.category', string='Category')
    location_id = fields.Many2one('account.fixed.asset.location', string='Location')

    date_from = fields.Date('Star Date', required=True)
    date_to = fields.Date('End Date', required=True)

    account_analytic_id = fields.Many2one('account.analytic.account', string='Analytic Account')
    account_analytic_tag = fields.Many2one('account.analytic.tag', string='Analytic Tag')
    sort_by = fields.Selection([('code', 'Code'),('date', 'Date')], string='Sorted By', default='code', required=True)
    asset_type = fields.Selection([('pc', 'Asset Purchase'),('sl', 'Asset Sales')], string='Asset Type', default='sl')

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

    @api.multi
    def generate_report(self):
        self.ensure_one()
        data = {}
        data['ids'] = self.env.context.get('active_ids', [])
        data['model'] = self.env.context.get('active_model', 'ir.ui.menu')
        data['form'] = self.read()[0]
        result = {}
        if data['form']:
            if data['form']['output_type'] == 'pdf':
                result = self.env.ref('ac_account_thai.wizard_report_fixed_assets_sales').report_action(self, data=data)
            if data['form']['output_type'] == 'xlsx':
                result = self.env.ref('ac_account_thai.wizard_xlsx_fixed_assets_sales').report_action(self, data=data)
        #result = self._print_report(data)
        return result


class report_fixed_assets_sales(models.AbstractModel):
    _name = 'report.ac_account_thai.report_fixed_assets_sales'

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        result = self.get_details(data['form'])
        data.update(result)
        wizard = self.env[self._context['active_model']].browse(self._context['active_id'])
        data.update({'wizard': wizard})
        return data

    @api.multi
    def get_details(self, data):
        company_id = branch_id = category_id = location_id = account_analytic_id = account_analytic_tag = False
        if data['company_id']:
            company_id = data['company_id'][0]
        if data['branch_id']:
            branch_id = data['branch_id'][0]
        if data['category_id']:
            category_id = data['category_id'][0]
        if data['location_id']:
            location_id = data['location_id'][0]
        if data['account_analytic_id']:
            account_analytic_id = data['account_analytic_id'][0]
        if data['account_analytic_tag']:
            account_analytic_tag = data['account_analytic_tag'][0]

        sort_by = data['sort_by']
        date_from = data['date_from']
        date_to = data['date_to']

        filters = []
        if company_id:
            filters.append(('company_id','=',company_id))
        if branch_id:
            filters.append(('branch_id','=',branch_id))
        if category_id:
            filters.append(('category_id','=',category_id))
        if location_id:
            filters.append(('location_id','=',location_id))
        if account_analytic_id:
            filters.append(('account_analytic_id','=',account_analytic_id))
        if account_analytic_tag:
            filters.append(('account_analytic_tag','=',account_analytic_tag))

        if date_from:
            filters.append(('date_sale','>=',date_from))
        if date_to:
            filters.append(('date_sale','<=',date_to))

        filters.append(('state','=','close'))
        filters.append(('asset_type','in',['normal']))

        docids = self.env['account.asset.asset'].search(filters)

        if sort_by == 'code':
            docids = sorted(docids, key=lambda x: (x.number or '', x.date_sale or '')) #, reverse=True
            #docids = self.env['account.asset.asset'].search(filters, order="number, date_sale")
        if sort_by == 'date':
            docids = sorted(docids, key=lambda x: (x.date_sale or '', x.number or '')) #, reverse=True
            #docids = self.env['account.asset.asset'].search(filters, order="date_sale, number")

        lines = []
        #get = itemgetter('date','number','sort')
        #lines.sort(key = get

        result = {'data': data, 'docids': docids, 'lines': lines, }
        return result


class xlsx_fixed_assets_sales(models.AbstractModel):
    _name = 'report.ac_account_thai.xlsx_fixed_assets_sales'
    #_inherit = 'report.ac_account_thai.report_xlsx'

    @api.multi
    def create_xlsx_report(self, docids, data):
        data = self.get_report_values(docids, data)
        file_data, workbook = self.get_workbook()
        workbook = self.generate_xlsx_report(workbook, data)
        return self.get_workbook_read(file_data, workbook)

    @api.multi
    def get_workbook(self):
        file_data = BytesIO()
        workbook = xlsxwriter.Workbook(file_data, self.get_workbook_options())
        return file_data, workbook

    @api.multi
    def get_workbook_options(self):
        result = {'in_memory': True, 'encoding':'UTF-8'}
        return result

    @api.multi
    def get_workbook_read(self, file_data, workbook):
        workbook.close()
        file_data.seek(0)
        return file_data.read(), 'xlsx'

    @api.multi
    def get_report_values(self, docids, data=None):
        data['model'] = self.env.context.get('active_model', 'ir.ui.menu')
        objs = self.env['wizard.report.fixed_assets_sales'].browse(docids)
        data['form'] = objs.read()[0]
        result = self.env['report.ac_account_thai.report_fixed_assets_sales'].get_details(data['form'])
        data.update({'docids':result['docids'],'lines':result['lines'],})
        data.update({'wizard': objs})
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        docids = data['docids']
        lines = data['lines']

        sheet = workbook.add_worksheet() # self.get_report_name()
        workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

        sheet.set_column('A:A', 12)
        sheet.set_column('B:B', 20)
        sheet.set_column('C:C', 15)
        sheet.set_column('D:D', 15)
        sheet.set_column('E:E', 12)
        sheet.set_column('F:F', 12)
        sheet.set_column('G:G', 10)
        sheet.set_column('H:H', 10)
        sheet.set_column('I:I', 10)
        sheet.set_column('J:J', 10)
        sheet.set_column('K:K', 10)

        sheet.merge_range('A7:K7','Fixed Assets Sales Report', formats['title'])
        sdate = ' วันที่เริ่มต้น ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
        edate = ' วันที่สิ้นสุด ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
        sheet.merge_range('A8:K8', sdate + edate, formats['hcenter'])

        row = 9
        if data['form']['branch_id']:
            sheet.merge_range('A'+str(row)+':E'+str(row), 'สาขา : ' + data['form']['branch_id'][1], formats['hleft'])
            row += 1

        sheet.merge_range('A'+str(row)+':B'+str(row), 'Category : ' + data['form']['category_id'][1] if data['form']['category_id'] else '', formats['hleft'])
        sheet.merge_range('C'+str(row)+':E'+str(row), 'Location : ' + data['form']['location_id'][1] if data['form']['location_id'] else '', formats['hleft'])
        sheet.merge_range('F'+str(row)+':I'+str(row), 'Analytic Account : ' + data['form']['account_analytic_id'][1] if data['form']['account_analytic_id'] else '', formats['hleft'])

        sort_by = ''
        sort_by = 'Code' if data['form']['sort_by'] == 'code' else sort_by
        sort_by = 'Date' if data['form']['sort_by'] == 'date' else sort_by
        sheet.merge_range('J'+str(row)+':K'+str(row), 'Sort By : ' + sort_by, formats['hright'])
        row += 1

        sheet.write('A'+str(row), 'รหัส', formats['tcenter'])
        sheet.write('B'+str(row), 'ชื่อทรัพย์สิน', formats['tcenter'])
        sheet.write('C'+str(row), 'หมวดหมู่', formats['tcenter'])
        sheet.write('D'+str(row), 'คู่ค้า', formats['tcenter'])
        sheet.write('E'+str(row), 'คลังสินค้า', formats['tcenter'])
        sheet.write('F'+str(row), 'เลขที่เอกสาร', formats['tcenter'])
        sheet.write('G'+str(row), 'วันที่ขาย', formats['tcenter'])
        sheet.write('H'+str(row), 'มูลค่าซื้อรวม', formats['tcenter'])
        sheet.write('I'+str(row), 'ค่าเสื่อมสะสม', formats['tcenter'])
        sheet.write('J'+str(row), 'ราคาขายรวม', formats['tcenter'])
        sheet.write('K'+str(row), 'กำไร(ขาดทุน)', formats['tcenter'])
        row += 1

        for line in docids:
            sheet.write('A'+str(row), line.number, formats['left'])
            sheet.write('B'+str(row), line.name, formats['left'])
            sheet.write('C'+str(row), line.category_id.name if line.category_id else '', formats['left'])
            sheet.write('D'+str(row), line.partner_id.name if line.partner_id else '', formats['left'])
            sheet.write('E'+str(row), line.location_id.name if line.location_id else '', formats['left'])
            sheet.write('F'+str(row), line.out_invoice_id.number if line.out_invoice_id else '', formats['left'])
            date = time.strftime('%d/%m/%Y',time.strptime(line.date_sale,'%Y-%m-%d')) if line.date_sale else ''
            sheet.write('G'+str(row), date, formats['center'])
            sheet.write('H'+str(row), line.price_purchase, formats['num'])
            sheet.write('I'+str(row), line.depreciated_value, formats['num'])
            sheet.write('J'+str(row), line.amount_sale, formats['num'])
            sheet.write('K'+str(row), line.amount_gain_loss, formats['num'])
            row += 1

        sheet.merge_range('B'+str(row)+':C'+str(row), ' จำนวน ' + str(len(docids)) + ' รายการ ', formats['bleft'])
        sheet.merge_range('D'+str(row)+':G'+str(row), 'Total', formats['bright'])
        sheet.write('H'+str(row), sum(line.price_purchase for line in docids), formats['tnum'])
        sheet.write('I'+str(row), sum(line.depreciated_value for line in docids), formats['tnum'])
        sheet.write('J'+str(row), sum(line.amount_sale for line in docids), formats['tnum'])
        sheet.write('K'+str(row), sum(line.amount_gain_loss for line in docids), formats['tnum'])

        #raise NotImplementedError()
        return workbook
