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


class wizard_report_cheque(models.TransientModel):
    _name = 'wizard.report.cheque'

    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env['res.company']._company_default_get())
    branch_id = fields.Many2one('res.company', string='Branch')

    cheque_type = fields.Selection([('rec', 'Received Cheque'),('pay', 'Paid Cheque')], string='Cheque Type', required=True, default='rec')
    filter_by = fields.Selection([('doc', 'Doc Date'),('cheque', 'Cheque Date')], string='Filter By', required=True, default='doc')

    date_from = fields.Date('Star Date')
    date_to = fields.Date('End Date')

    partner_id = fields.Many2one('res.partner', string="Partner")
    bank_account_id = fields.Many2one('account.journal', string='Bank Account', domain=[('type','=','bank')])
    bank_book_id = fields.Many2one('account.bank.book', string="Bank Book")
    state = fields.Selection([('A','All'),('H','On-Hand'),('P','Posted'),('S','Sold'),('C','Cancelled')], required=True, default='A')
    order_by = fields.Selection([('doc', 'Doc Date'),('cheque', 'Cheque Date'),('num', 'Cheque Number')], string='Order By', required=True, default='doc')

    print_type = fields.Selection([('dt', 'Detail'),('sum', 'Summary')], string='Print Type', default='dt')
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
                if data['form']['cheque_type'] in ('rec'):
                    result = self.env.ref('ac_account_thai.wizard_report_cheque_received').report_action(self, data=data)
                if data['form']['cheque_type'] in ('pay'):
                    result = self.env.ref('ac_account_thai.wizard_report_cheque_paid').report_action(self, data=data)
            if data['form']['output_type'] == 'xlsx':
                if data['form']['cheque_type'] in ('rec'):
                    result = self.env.ref('ac_account_thai.wizard_xlsx_cheque_received').report_action(self, data=data)
                if data['form']['cheque_type'] in ('pay'):
                    result = self.env.ref('ac_account_thai.wizard_xlsx_cheque_paid').report_action(self, data=data)
        #result = self._print_report(data)
        return result



class report_cheque_received(models.AbstractModel):
    _name = 'report.ac_account_thai.report_cheque_received'

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        result = self.get_details(data['form'])
        data.update(result)
        return data

    @api.multi
    def get_details(self, data):
        company_id = branch_id = partner_id = bank_account_id = False

        if data['company_id']:
            company_id = data['company_id'][0]
        if data['branch_id']:
            branch_id = data['branch_id'][0]
        if data['partner_id']:
            partner_id = data['partner_id'][0]
        if data['bank_account_id']:
            bank_account_id = data['bank_account_id'][0]

        date_from = data['date_from']
        date_to = data['date_to']

        cheque_type = data['cheque_type']
        filter_by = data['filter_by']
        order_by = data['order_by']
        state = data['state']

        filters = []

        if company_id:
            filters.append(('company_id','=',company_id))
        if branch_id:
            filters.append(('branch_id','=',branch_id))
        if partner_id:
            filters.append(('partner_id','=',partner_id))

        if cheque_type == 'rec':
            filters.append(('type','=','in'))
        if cheque_type == 'pay':
            filters.append(('type','=','out'))

        if filter_by == 'doc':
            if date_from:
                filters.append(('date','>=',date_from))
            if date_to:
                filters.append(('date','<=',date_to))
        if filter_by == 'cheque':
            if date_from:
                filters.append(('date_cheque','>=',date_from))
            if date_to:
                filters.append(('date_cheque','<=',date_to))

        if cheque_type == 'pay':
            if bank_account_id:
                filters.append(('bank_account_id','=',bank_account_id))
        if state != 'A':
            filters.append(('state','=',state))

        docids = self.env['account.cheque']
        lines = []

        if order_by == 'doc':
            docids = self.env['account.cheque'].search(filters, order='date, number')
        if order_by == 'cheque':
            docids = self.env['account.cheque'].search(filters, order='date_cheque, number')
        if order_by == 'num':
            docids = self.env['account.cheque'].search(filters, order='number, date')

        #docids = self.env['account.cheque'].search(filters)

        result = {'data': data, 'docids': docids, 'lines': lines, }
        return result


class report_cheque_paid(models.AbstractModel):
    _name = 'report.ac_account_thai.report_cheque_paid'

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        result = self.get_details(data['form'])
        data.update(result)
        return data

    @api.multi
    def get_details(self, data):
        company_id = branch_id = partner_id = bank_account_id = False

        if data['company_id']:
            company_id = data['company_id'][0]
        if data['branch_id']:
            branch_id = data['branch_id'][0]
        if data['partner_id']:
            partner_id = data['partner_id'][0]
        if data['bank_account_id']:
            bank_account_id = data['bank_account_id'][0]

        date_from = data['date_from']
        date_to = data['date_to']

        cheque_type = data['cheque_type']
        filter_by = data['filter_by']
        order_by = data['order_by']
        state = data['state']

        filters = []

        if company_id:
            filters.append(('company_id','=',company_id))
        if branch_id:
            filters.append(('branch_id','=',branch_id))
        if partner_id:
            filters.append(('partner_id','=',partner_id))

        if cheque_type == 'rec':
            filters.append(('type','=','in'))
        if cheque_type == 'pay':
            filters.append(('type','=','out'))

        if filter_by == 'doc':
            if date_from:
                filters.append(('date','>=',date_from))
            if date_to:
                filters.append(('date','<=',date_to))
        if filter_by == 'cheque':
            if date_from:
                filters.append(('date_cheque','>=',date_from))
            if date_to:
                filters.append(('date_cheque','<=',date_to))

        if cheque_type == 'pay':
            if bank_account_id:
                filters.append(('bank_account_id','=',bank_account_id))
        if state != 'A':
            filters.append(('state','=',state))

        docids = self.env['account.cheque']
        lines = []

        if order_by == 'doc':
            docids = self.env['account.cheque'].search(filters, order='bank_account_id, date')
        if order_by == 'cheque':
            docids = self.env['account.cheque'].search(filters, order='bank_account_id, date_cheque')
        if order_by == 'num':
            docids = self.env['account.cheque'].search(filters, order='bank_account_id, number')

        #docids = self.env['account.cheque'].search(filters)

        groups = {}
        for obj in docids:
            key = obj.bank_account_id
            if key in groups:
                groups[key].append(obj)
                continue
            groups[key] = [obj]

        for o in groups:
            lines.append({'groups': o , 'values': groups[o] ,})

        result = {'data': data, 'docids': docids, 'lines': lines, }
        return result



class xlsx_cheque_received(models.AbstractModel):
    _name = 'report.ac_account_thai.xlsx_cheque_received'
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
        objs = self.env['wizard.report.cheque'].browse(docids)
        data['form'] = objs.read()[0]
        result = self.env['report.ac_account_thai.report_cheque_received'].get_details(data['form'])
        data.update({'docids':result['docids'],'lines':result['lines'],})
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        docids = data['docids']
        lines = data['lines']

        sheet = workbook.add_worksheet()
        workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

        sheet.set_column('A:A', 10)
        sheet.set_column('B:B', 12)
        sheet.set_column('C:C', 10)
        sheet.set_column('D:D', 15)
        sheet.set_column('E:E', 10)
        sheet.set_column('F:F', 20)
        sheet.set_column('G:G', 10)
        sheet.set_column('H:H', 10)

        sheet.merge_range('A7:H7','Received Cheque',formats['title'])
        sdate = ' วันที่เริ่มต้น ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
        edate = ' วันที่สิ้นสุด ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
        sheet.merge_range('A8:H8', sdate + edate, formats['hcenter'])

        row = 9
        if data['form']['branch_id']:
            sheet.merge_range('A'+str(row)+':D'+str(row), 'สาขา : ' + data['form']['branch_id'][1], formats['hleft'])

        order_by = ''
        order_by = 'Doc Date' if data['form']['order_by'] == 'doc' else order_by
        order_by = 'Cheque Date' if data['form']['order_by'] == 'cheque' else order_by
        order_by = 'Cheque Number' if data['form']['order_by'] == 'num' else order_by
        sheet.merge_range('E'+str(row)+':F'+str(row), 'เรียงลำดับจาก : ' + order_by, formats['hright'])
        state = ''
        state = 'All' if data['form']['state'] == 'A' else state
        state = 'On-Hand' if data['form']['state'] == 'H' else state
        state = 'Posted' if data['form']['state'] == 'P' else state
        state = 'Sold' if data['form']['state'] == 'S' else state
        state = 'Cancelled' if data['form']['state'] == 'C' else state
        sheet.merge_range('G'+str(row)+':H'+str(row), 'สถานะ : ' + state, formats['hright'])
        row += 1

        sheet.write('A'+str(row), 'วันที่เช็ค', formats['tcenter'])
        sheet.write('B'+str(row), 'เช็คเลขที่', formats['tcenter'])
        sheet.write('C'+str(row), 'วันที่ตัดเช็ค', formats['tcenter'])
        sheet.write('D'+str(row), 'ใบสำคัญรับ/จ่าย', formats['tcenter'])
        sheet.write('E'+str(row), 'วันที่ใบสำคัญ', formats['tcenter'])
        sheet.write('F'+str(row), 'รายละเอียด', formats['tcenter'])
        sheet.write('G'+str(row), 'สถานะ', formats['tcenter'])
        sheet.write('H'+str(row), 'จำนวนเงิน', formats['tcenter'])
        row += 1

        for obj in docids:
            sheet.write('A'+str(row), time.strftime('%d/%m/%Y',time.strptime(obj.date_cheque,'%Y-%m-%d')), formats['center'])
            sheet.write('B'+str(row), obj.number, formats['left'])
            sheet.write('C'+str(row), time.strftime('%d/%m/%Y',time.strptime(obj.date,'%Y-%m-%d')), formats['center'])

            sheet.write('D'+str(row), obj.payment_id.name if obj.payment_id else '', formats['left'])
            date = time.strftime('%d/%m/%Y',time.strptime(obj.payment_id.payment_date,'%Y-%m-%d')) if obj.payment_id else ''
            sheet.write('E'+str(row), date, formats['center'])

            sheet.write('F'+str(row), obj.partner_name, formats['left'])
            state = ''
            state = 'On-Hand' if obj.state == 'H' else state
            state = 'Posted' if obj.state == 'P' else state
            state = 'Sold' if obj.state == 'S' else state
            state = 'Cancelled' if obj.state == 'C' else state
            sheet.write('G'+str(row), state, formats['center'])

            sheet.write('H'+str(row), obj.amount, formats['num'])
            row += 1

        sheet.merge_range('A'+str(row)+':G'+str(row), 'รวม', formats['bright'])
        sheet.write('H'+str(row), sum(o.amount for o in docids), formats['tnum'])


        return workbook


class xlsx_cheque_paid(models.AbstractModel):
    _name = 'report.ac_account_thai.xlsx_cheque_paid'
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
        objs = self.env['wizard.report.cheque'].browse(docids)
        data['form'] = objs.read()[0]
        result = self.env['report.ac_account_thai.report_cheque_paid'].get_details(data['form'])
        data.update({'docids':result['docids'],'lines':result['lines'],})
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        docids = data['docids']
        lines = data['lines']

        sheet = workbook.add_worksheet()
        workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

        sheet.set_column('A:A', 10)
        sheet.set_column('B:B', 12)
        sheet.set_column('C:C', 10)
        sheet.set_column('D:D', 15)
        sheet.set_column('E:E', 10)
        sheet.set_column('F:F', 20)
        sheet.set_column('G:G', 10)
        sheet.set_column('H:H', 10)

        sheet.merge_range('A7:H7','Paid Cheque',formats['title'])
        sdate = ' วันที่เริ่มต้น ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
        edate = ' วันที่สิ้นสุด ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
        sheet.merge_range('A8:H8', sdate + edate, formats['hcenter'])

        row = 9
        if data['form']['branch_id']:
            sheet.merge_range('A'+str(row)+':D'+str(row), 'สาขา : ' + data['form']['branch_id'][1], formats['hleft'])

        order_by = ''
        order_by = 'Doc Date' if data['form']['order_by'] == 'doc' else order_by
        order_by = 'Cheque Date' if data['form']['order_by'] == 'cheque' else order_by
        order_by = 'Cheque Number' if data['form']['order_by'] == 'num' else order_by
        sheet.merge_range('E'+str(row)+':F'+str(row), 'เรียงลำดับจาก : ' + order_by, formats['hright'])
        state = ''
        state = 'All' if data['form']['state'] == 'A' else state
        state = 'On-Hand' if data['form']['state'] == 'H' else state
        state = 'Posted' if data['form']['state'] == 'P' else state
        state = 'Sold' if data['form']['state'] == 'S' else state
        state = 'Cancelled' if data['form']['state'] == 'C' else state
        sheet.merge_range('G'+str(row)+':H'+str(row), 'สถานะ : ' + state, formats['hright'])
        row += 1

        sheet.write('A'+str(row), 'วันที่เช็ค', formats['tcenter'])
        sheet.write('B'+str(row), 'เช็คเลขที่', formats['tcenter'])
        sheet.write('C'+str(row), 'วันที่ตัดเช็ค', formats['tcenter'])
        sheet.write('D'+str(row), 'ใบสำคัญรับ/จ่าย', formats['tcenter'])
        sheet.write('E'+str(row), 'วันที่ใบสำคัญ', formats['tcenter'])
        sheet.write('F'+str(row), 'รายละเอียด', formats['tcenter'])
        sheet.write('G'+str(row), 'สถานะ', formats['tcenter'])
        sheet.write('H'+str(row), 'จำนวนเงิน', formats['tcenter'])
        row += 1

        for sub in lines:
            sheet.merge_range('A'+str(row)+':G'+str(row), 'ธนาคาร : ' + sub.get('groups').name, formats['hleft'])
            row += 1

            for obj in sub.get('values'):
                sheet.write('A'+str(row), time.strftime('%d/%m/%Y',time.strptime(obj.date_cheque,'%Y-%m-%d')), formats['center'])
                sheet.write('B'+str(row), obj.number, formats['left'])
                sheet.write('C'+str(row), time.strftime('%d/%m/%Y',time.strptime(obj.date,'%Y-%m-%d')), formats['center'])

                sheet.write('D'+str(row), obj.payment_id.name if obj.payment_id else '', formats['left'])
                date = time.strftime('%d/%m/%Y',time.strptime(obj.payment_id.payment_date,'%Y-%m-%d')) if obj.payment_id else ''
                sheet.write('E'+str(row), date, formats['left'])

                sheet.write('F'+str(row), obj.partner_name, formats['left'])
                state = ''
                state = 'On-Hand' if obj.state == 'H' else state
                state = 'Posted' if obj.state == 'P' else state
                state = 'Sold' if obj.state == 'S' else state
                state = 'Cancelled' if obj.state == 'C' else state
                sheet.write('G'+str(row), state, formats['center'])

                sheet.write('H'+str(row), obj.amount, formats['num'])
                row += 1

            sheet.merge_range('A'+str(row)+':G'+str(row), 'รวม', formats['bright'])
            sheet.write('H'+str(row), sum(o.amount for o in sub.get('values')), formats['tnum'])
            row += 1


        return workbook
