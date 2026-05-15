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

    
    def generate_reportx(self):
        self.ensure_one()
        data = {}
        data['ids'] = self.env.context.get('active_ids', [])
        data['model'] = self.env.context.get('active_model', 'ir.ui.menu')
        # data['form'] = self.read()[0]
        data['form'] = self.read(['output_type','date_from', 'date_to', 'company_id','branch_id'])[0]
        result = {}
        if data['form']:
            if data['form']['output_type'] == 'pdf':
                result = self.env.ref('ap_account_thai.wizard_report_fixed_assets_sales').report_action(self, data=data)
            if data['form']['output_type'] == 'xlsx':
                result = self.env.ref('ap_account_thai.wizard_xlsx_fixed_assets_sales').report_action(self, data=data)
        #result = self._print_report(data)
        return result


    # def app_report_pdf(self):
    #     if self.end_date < self.start_date:
    #         raise UserError('Sorry, End Date Must be greater Than Start Date...')
    #     self.ensure_one()
    #     data = {}
    #     data['form'] = self.read(['start_date', 'end_date', 'company_ids','pos_branch_id'])[0]
    #     return self.env.ref('pos_payment_report_omax.action_pos_system_sale_report_A4').report_action(self, data=data)





class report_fixed_assets_sales(models.AbstractModel):
    _name = 'report.ap_account_thai.wizard_report_fixed_assets_sales'

    
    def _get_report_values(self, docids, data=None):
        data = dict(data or {})
        docids = self.get_details(data['form'])
        # data.update(result)
        # wizard = self.env[self._context['active_model']].browse(self._context['active_id'])
        # data.update({'wizard': wizard})
        return docids


    # @api.model
    # def _get_report_values(self, docids, data=None):
    #     if not data.get('form') or not self.env.context.get('active_model') or not self.env.context.get('active_id'):
    #         raise UserError(_("Form content is missing, this report cannot be printed."))
    #     data = data if data is not None else {}
    #     model = self.env.context.get('active_model')
    #     docs = self.env[model].browse(self.env.context.get('active_id'))
    #     if docs.company_ids:
    #         company_ids = docs.company_ids
    #     else:
    #         company_ids = self.env["res.company"].search([])
    #     if docs.pos_config_ids:
    #         pos_config_ids = docs.pos_config_ids
    #     elif docs.pos_branch_id:
    #         pos_config_ids =  self.env["pos.config"].search([('pos_branch_id','=',docs.pos_branch_id.id)]) 
    #     else:
    #         pos_config_ids = self.env["pos.config"].search([])
    #     start_date = docs.start_date
    #     end_date = docs.end_date
    #     start_date.strftime('%m-%d-%Y 00:00:00')
    #     end_date.strftime('%m-%d-%Y 23:59:59')

    #     if company_ids:
    #         company_id_lst = []
    #         company_id_lst = company_ids.ids
    #     if pos_config_ids:
    #         pos_config_ids_lst = []
    #         pos_config_ids_lst = pos_config_ids.ids

    #     return {
    #         'doc_ids': self.ids,
    #         'doc_model': 'model',
    #         'docs': docs,
    #         'data': data,
    #         'company_id_lst' : company_id_lst,
    #         'pos_config_ids_lst': pos_config_ids_lst,
    #         'start_date': start_date,
    #         'end_date': end_date,
    #         'get_cashier_user' : self._get_cashier_user,
    #         'get_payment_method':self._get_payment_method,
    #         'get_pos_orders':self._get_pos_orders,
    #         'get_gross_sales':self._get_gross_sales,
    #         'get_session_amount_data':self._get_session_amount_data,
    #         'get_session_amount_data_extra':self._get_session_amount_data_extra,
    #         'get_pos_orders_found' : self._get_pos_orders_found,

    #         'get_cash_register_data' : self._get_cash_register_data,
    #         'get_payment_data' : self._get_payment_data,
    #         'get_payment_data_credit' : self._get_payment_data_credit,
    #         'get_payment_data_delivery' : self._get_payment_data_delivery,
    #         'get_table_type_data' : self._get_table_type_data,
    #         'get_table_type_data_delivery' : self._get_table_type_data_delivery,

    #         'get_payment_discount' : self._get_payment_discount,
    #         'get_payment_category' : self._get_payment_category,


    #     }











    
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
    _name = 'report.ap_account_thai.xlsx_fixed_assets_sales'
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
        objs = self.env['wizard.report.fixed_assets_sales'].browse(docids)
        data['form'] = objs.read()[0]
        result = self.env['report.ap_account_thai.report_fixed_assets_sales'].get_details(data['form'])
        data.update({'docids':result['docids'],'lines':result['lines'],})
        data.update({'wizard': objs})
        return data

    
    def generate_xlsx_report(self, workbook, data):
        docids = data['docids']
        lines = data['lines']

        sheet = workbook.add_worksheet() # self.get_report_name()
        workbook, sheet, formats = self.env['report.ap_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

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
