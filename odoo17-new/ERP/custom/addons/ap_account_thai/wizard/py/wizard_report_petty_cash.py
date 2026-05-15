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


class wizard_report_petty_cash(models.TransientModel):
    _name = 'wizard.report.petty_cash'

    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env['res.company']._company_default_get())
    branch_id = fields.Many2one('res.company', string='Branch')
    fund_id = fields.Many2one("account.petty.fund","Petty Cash Fund", required=True)

    date_from = fields.Date('Star Date', required=True)
    date_to = fields.Date('End Date', required=True)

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
        data['form'] = self.read(['company_id', 'branch_id', 'fund_id', 'date_from', 'date_to', 'output_type'])[0]
        result = {}
        if data['form']:
            if data['form']['output_type'] == 'pdf':
                result = self.env.ref('ac_account_thai.wizard_report_petty_cash').report_action(self, data=data)
            if data['form']['output_type'] == 'xlsx':
                result = self.env.ref('ac_account_thai.wizard_xlsx_petty_cash').report_action(self, data=data)
        #return self._print_report(data)
        return result


class report_petty_cash(models.AbstractModel):
    _name = 'report.ac_account_thai.report_petty_cash'

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        #data.update(self.get_details(data['form']))
        result = self.get_details(data['form'])
        data.update(result)
        return data

    @api.multi
    def get_details(self, data):
        company_id = branch_id = fund_id = False
        if data['company_id']:
            company_id = data['company_id'][0]
        if data['branch_id']:
            branch_id = data['branch_id'][0]
        if data['fund_id']:
            fund_id = data['fund_id'][0]

        date_from = data['date_from']
        date_to = data['date_to']

        docids = []
        lines = []
        filters = []

        filters.append(('state','=','posted'))
        filters.append(('move_id','!=',False))

        if company_id:
            filters.append(('company_id','=',company_id))
        if branch_id:
            filters.append(('branch_id','=',branch_id))
        if fund_id:
            filters.append(('fund_id','=',fund_id))

        filters_bf = [o for o in filters]

        if date_from:
            filters.append(('date','>=',date_from))
        if date_to:
            filters.append(('date','<=',date_to))


        received = self.env['account.petty.received'].search(filters)
        payment = self.env['account.petty.payment'].search(filters)
        cash = self.env['account.cash.move'].search(filters)

        before_pcr = self.env['account.petty.received']
        before_pcp = self.env['account.petty.payment']
        before_cash = self.env['account.cash.move']
        if date_from:
            date_st = str(time.strptime(date_from,"%Y-%m-%d").tm_year) + '-01-01'
            #filters_bf.append(('date','>=',date_st))
            filters_bf.append(('date','<',date_from))

            before_pcr = self.env['account.petty.received'].search(filters_bf)
            before_pcp = self.env['account.petty.payment'].search(filters_bf)
            before_cash = self.env['account.cash.move'].search(filters_bf)

            amount_in = amount_out = blance = 0
            amount_in = sum(o.amount_total_company_signed for o in before_pcr)
            amount_out += sum(o.amount_total_company_signed for o in before_pcp)
            amount_out += sum(o.amount for o in before_cash)
            blance = amount_in - amount_out

            if blance != 0:
                line = {
                    'company_id': '' ,
                    'fund_id': '' ,
                    'name': ' Beginning Balance' ,
                    'date': '' ,
                    'date_time': '' ,
                    'desc': '' ,
                    'employee_id': '' ,
                    'invoice_id': '' ,
                    'payment_id': '' ,
                    'move_id': '' ,
                    'begin': blance ,
                    'amount_in': 0 ,
                    'amount_out': 0 ,
                    'blance': blance ,
                    'type': 'begin' ,
                    'sort': 0 ,
                    }
                lines.append(line)


        for obj in received:
            line = {
                'company_id': obj.company_id ,
                'fund_id': obj.fund_id ,
                'name': obj.name ,
                'date': obj.date ,
                'date_time': obj.create_date ,
                'desc': obj.desc ,
                'employee_id': '' ,
                'invoice_id': '' ,
                'payment_id': obj.payment_id.name ,
                'move_id': obj.move_id ,
                'begin': 0.0 ,
                'amount_in': obj.amount_total_company_signed ,
                'amount_out': 0.0 ,
                'blance': 0.0 ,
                'type': 'pcr' ,
                'sort': 1 ,
                }
            lines.append(line)

        for obj in payment:
            line = {
                'company_id': obj.company_id ,
                'fund_id': obj.fund_id ,
                'name': obj.name ,
                'date': obj.date ,
                'date_time': obj.create_date ,
                'desc': obj.desc ,
                'employee_id': obj.employee_id.name ,
                'invoice_id': '' ,
                'payment_id': '' ,
                'move_id': obj.move_id ,
                'begin': 0.0 ,
                'amount_in': 0.0 ,
                'amount_out': obj.amount_total_company_signed ,
                'blance': 0.0 ,
                'type': 'pcp' ,
                'sort': 2 ,
                }
            lines.append(line)

        for obj in cash:
            line = {
                'company_idid': obj.company_id ,
                'fund_id': obj.fund_id ,
                'name': obj.name ,
                'date': obj.date ,
                'date_time': obj.create_date ,
                'desc': '' ,
                'employee_id': '' ,
                'invoice_id': obj.invoice_id.number ,
                'payment_id': obj.payment_id.name ,
                'move_id': obj.move_id ,
                'begin': 0.0 ,
                'amount_in': 0.0 ,
                'amount_out': obj.amount ,
                'blance': 0.0 ,
                'type': 'cash' ,
                'sort': 3 ,
                }
            lines.append(line)

        get = itemgetter('date','date_time','sort')
        lines.sort(key = get)

        blance = 0.0
        for obj in lines:
            if obj['type'] in ('begin'):
                blance += obj['blance']
            if obj['type'] in ('pcr'):
                blance += obj['amount_in']
            if obj['type'] in ('pcp','cash'):
                blance -= obj['amount_out']
            obj.update({'blance': blance,})

        result = {'data': data, 'docids': docids, 'lines': lines, }
        return result


class xlsx_petty_cash(models.AbstractModel):
    _name = 'report.ac_account_thai.xlsx_petty_cash'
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
        objs = self.env['wizard.report.petty_cash'].browse(docids)
        data['form'] = objs.read(['company_id', 'branch_id', 'fund_id', 'date_from', 'date_to', 'output_type'])[0]
        result = self.env['report.ac_account_thai.report_petty_cash'].get_details(data['form'])
        data.update({'docids':result['docids'],'lines':result['lines'],})
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        docids = data['docids']
        lines = data['lines']

        sheet = workbook.add_worksheet()
        workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

        sheet.set_column('A:A', 12)
        sheet.set_column('B:B', 10)
        sheet.set_column('C:C', 15)
        sheet.set_column('D:D', 20)
        sheet.set_column('E:E', 20)
        sheet.set_column('F:F', 10)
        sheet.set_column('G:G', 10)
        sheet.set_column('H:H', 10)

        sheet.merge_range('A7:H7','ใบแสดงรายละเอียดเงินสดย่อย', formats['title'])
        sheet.merge_range('A8:H8','วงเงินสดย่อย : ' + data['form']['fund_id'][1], formats['hcenter'])
        sdate = ' วันที่เริ่มต้น ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
        edate = ' วันที่สิ้นสุด ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
        sheet.merge_range('A9:H9', sdate + edate, formats['hcenter'])

        row = 10
        if data['form']['branch_id']:
            sheet.merge_range('A'+str(row)+':E'+str(row), 'สาขา : ' + data['form']['branch_id'][1], formats['hleft'])
            row += 1

        sheet.write('A'+str(row), 'เลขที่เอกสาร', formats['tcenter'])
        sheet.write('B'+str(row), 'วันที่', formats['tcenter'])
        sheet.write('C'+str(row), 'เวลา', formats['tcenter'])
        sheet.write('D'+str(row), 'รายชื่อพนักงาน', formats['tcenter'])
        sheet.write('E'+str(row), 'รายละเอียด', formats['tcenter'])
        sheet.write('F'+str(row), 'รับ', formats['tcenter'])
        sheet.write('G'+str(row), 'จ่าย', formats['tcenter'])
        sheet.write('H'+str(row), 'คงเหลือ', formats['tcenter'])
        row += 1

        for line in lines:
            sheet.write('A'+str(row), line.get('name'), formats['left'])
            date = time.strftime('%d/%m/%Y',time.strptime(line.get('date'),'%Y-%m-%d')) if line.get('date') else ''
            sheet.write('B'+str(row), date, formats['center'])
            date_time = time.strftime('%d/%m/%Y %H:%M:%S',time.strptime(line.get('date_time'),'%Y-%m-%d %H:%M:%S')) if line.get('date_time') else ''
            sheet.write('C'+str(row), date_time, formats['center'])
            sheet.write('D'+str(row), line.get('employee_id') if line.get('employee_id') else '', formats['left'])
            sheet.write('E'+str(row), line.get('desc') if line.get('desc') else '', formats['left'])
            sheet.write('F'+str(row), line.get('amount_in'), formats['num'])
            sheet.write('G'+str(row), line.get('amount_out'), formats['num'])
            sheet.write('H'+str(row), line.get('blance'), formats['num'])
            row += 1

        sheet.merge_range('A'+str(row)+':E'+str(row), 'รวม', formats['bright'])
        begin = sum(line.get('begin') for line in lines)
        amount_in = sum(o.get('amount_in') for o in lines)
        amount_out = sum(o.get('amount_out') for o in lines)
        sheet.write('F'+str(row), amount_in, formats['tnum'])
        sheet.write('G'+str(row), amount_out, formats['tnum'])
        sheet.write('H'+str(row), begin + (amount_in - amount_out), formats['tnum'])


        return workbook

