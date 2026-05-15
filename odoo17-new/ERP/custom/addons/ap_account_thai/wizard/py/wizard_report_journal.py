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



class wizard_report_journal(models.TransientModel):
    _name = 'wizard.report.journal'

    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env['res.company']._company_default_get())
    branch_id = fields.Many2one('res.company', string='Branch')
    journal_ids = fields.Many2many('account.journal', string='Journals')

    date_from = fields.Date('Star Date')
    date_to = fields.Date('End Date')

    target = fields.Selection([('post', 'All Posted Entries'),('all', 'All Entries')], string='Target Moves', default='post', required=True)
    sort_by = fields.Selection([('date', 'Date'),('ref', 'Reference')], string='Entries Sorted By', default='date', required=True)

    print_type = fields.Selection([('dt', 'Detail'),('sum', 'Summary')], string='Print Type', default='dt', required=True)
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
        data['form'] = self.read(['company_id', 'branch_id', 'date_from', 'date_to', 'journal_ids', 'target', 'sort_by', 'print_type', 'output_type'])[0]
        result = {}
        if data['form']:
            if data['form']['output_type'] == 'pdf':
                if data['form']['print_type'] in ('dt'):
                    result = self.env.ref('ac_account_thai.wizard_report_journal_detail').report_action(self, data=data)
                if data['form']['print_type'] in ('sum'):
                    result = self.env.ref('ac_account_thai.wizard_report_journal_summary').report_action(self, data=data)
            if data['form']['output_type'] == 'xlsx':
                if data['form']['print_type'] in ('dt'):
                    result = self.env.ref('ac_account_thai.wizard_xlsx_journal_detail').report_action(self, data=data)
                if data['form']['print_type'] in ('sum'):
                    result = self.env.ref('ac_account_thai.wizard_xlsx_journal_summary').report_action(self, data=data)
        #return self._print_report(data)
        return result



class report_journal_detail(models.AbstractModel):
    _name = 'report.ac_account_thai.report_journal_detail'

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        result = self.get_details(data['form'])
        data.update(result)
        return data

    @api.multi
    def get_details(self, data):
        company_id = branch_id = journal_ids = target = sort_by = False

        if data['company_id']:
            company_id = data['company_id'][0]
        if data['branch_id']:
            branch_id = data['branch_id'][0]
        if data['target']:
            target = data['target']
        if data['sort_by']:
            sort_by = data['sort_by']

        journal_ids = data['journal_ids']

        date_from = data['date_from']
        date_to = data['date_to']

        filters = []

        if company_id:
            filters.append(('company_id','=',company_id))
        if branch_id:
            filters.append(('branch_id','=',branch_id))

        if target == 'post':
            filters.append(('state','in',['posted']))
        if target == 'all':
            filters.append(('state','in',['draft','posted']))

        if date_from:
            filters.append(('date','>=',date_from))
        if date_to:
            filters.append(('date','<=',date_to))

        if journal_ids:
            filters.append(('journal_id','in',journal_ids))

        docids = self.env['account.move']
        #docids = self.env['account.move'].search(filters)

        if sort_by == 'date':
            docids = docids.search(filters, order="journal_id, date asc, name asc")
        if sort_by == 'ref':
            docids = docids.search(filters, order="journal_id, name asc, date asc")

        groups = {}
        for obj in docids:
            key = obj.journal_id
            if key in groups:
                groups[key].append(obj)
            else:
                groups[key] = [obj]

        lines = []
        for o in groups:
            lines.append({'journal_id': o , 'lines': groups[o] ,})

        result = {'data': data, 'docids': docids, 'lines': lines, }
        return result


class report_journal_summary(models.AbstractModel):
    _name = 'report.ac_account_thai.report_journal_summary'

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        result = self.get_details(data['form'])
        data.update(result)
        return data

    @api.multi
    def get_details(self, data):
        company_id = branch_id = journal_ids = target = sort_by = False

        if data['company_id']:
            company_id = data['company_id'][0]
        if data['branch_id']:
            branch_id = data['branch_id'][0]
        if data['target']:
            target = data['target']
        if data['sort_by']:
            sort_by = data['sort_by']

        journal_ids = data['journal_ids']

        date_from = data['date_from']
        date_to = data['date_to']

        rec = []
        filters = []

        if company_id:
            filters.append(('company_id','=',company_id))
        if branch_id:
            filters.append(('branch_id','=',branch_id))

        if target == 'post':
            filters.append(('state','in',['posted']))
        if target == 'all':
            filters.append(('state','in',['draft','posted']))

        if date_from:
            filters.append(('date','>=',date_from))
        if date_to:
            filters.append(('date','<=',date_to))

        if journal_ids:
            filters.append(('journal_id','in',journal_ids))

        docids = self.env['account.move.line'].search(filters, order="journal_id asc, account_id asc")

        head = {}
        tail = []
        groups = {}
        for obj in docids:
            key = obj.journal_id, obj.account_id
            if key in groups:
                groups[key]['debit'] += obj.debit
                groups[key]['credit'] += obj.credit
                groups[key]['balance'] += obj.balance
                continue
            line_vals = {
                'journal_id': obj.journal_id ,
                'account_id': obj.account_id ,
                'debit': obj.debit ,
                'credit': obj.credit ,
                'balance': obj.balance ,
                }
            groups[key] = line_vals
            rec.append(line_vals)

            journal = obj.journal_id
            if journal in head:
                tail.append(line_vals)
            else:
                tail = [line_vals]

            head[journal] = tail

        lines = []
        for o in head:
            head[o].sort(key = itemgetter('journal_id','account_id'))
            lines.append({'group': o , 'values': head[o] ,})

        #get = itemgetter('journal_id','account_id')
        #rec.sort(key = get)

        result = {'data': data, 'docids': docids, 'lines': lines, }

        return result



class xlsx_journal_detail(models.AbstractModel):
    _name = 'report.ac_account_thai.xlsx_journal_detail'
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
        objs = self.env['wizard.report.journal'].browse(docids)
        data['form'] = objs.read(['company_id', 'branch_id', 'date_from', 'date_to', 'journal_ids', 'target', 'sort_by', 'print_type', 'output_type'])[0]
        result = self.env['report.ac_account_thai.report_journal_detail'].get_details(data['form'])
        data.update({'docids':result['docids'],'lines':result['lines'],})
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        docids = data['docids']
        lines = data['lines']

        for obj in lines:

            sheet = workbook.add_worksheet(obj['journal_id'].name)
            workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

            sheet.set_column('A:A', 10)
            sheet.set_column('B:E', 15)
            sheet.set_column('F:F', 10)
            sheet.set_column('G:G', 15)
            sheet.set_column('H:J', 10)

            sheet.merge_range('A7:J7','รายงานสมุดรายวัน',formats['title'])
            sdate = ' วันที่เริ่มต้น ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
            edate = ' วันที่สิ้นสุด ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
            sheet.merge_range('A8:J8', sdate + edate, formats['hcenter'])

            row = 9
            if data['form']['branch_id']:
                sheet.merge_range('A'+str(row)+':E'+str(row), 'สาขา : ' + data['form']['branch_id'][1], formats['hleft'])
                row += 1

            sheet.merge_range('A'+str(row)+':C'+str(row), 'สมุดรายวัน : ' + obj['journal_id'].display_name, formats['hleft'])
            sort_by = 'Date' if data['form']['sort_by'] == 'date' else 'Reference'
            sheet.merge_range('D'+str(row)+':E'+str(row), 'เรียงลำดับจาก : ' + sort_by, formats['hright'])
            target = 'All Posted Entries' if data['form']['target'] == 'post' else 'All Entries'
            sheet.merge_range('F'+str(row)+':G'+str(row), 'แสดงผล : ' + target, formats['hright'])
            row += 1

            sheet.write('A'+str(row), 'วันที่', formats['tleft'])
            sheet.write('B'+str(row), 'เลขที่เอกสาร', formats['tleft'])
            sheet.write('C'+str(row), 'เอกสารอ้างอิง', formats['tleft'])
            sheet.write('D'+str(row), 'คำอธิบายรายการ', formats['tleft'])
            sheet.write('E'+str(row), 'คู่ค้า', formats['tleft'])

            sheet.write('F'+str(row), 'รหัสบัญชี', formats['tleft'])
            sheet.write('G'+str(row), 'ชื่อบัญชี', formats['tleft'])
            sheet.write('H'+str(row), 'บัญชีวิเคราะห์', formats['tleft'])
            sheet.write('I'+str(row), 'เดบิต', formats['tright'])
            sheet.write('J'+str(row), 'เครดิต', formats['tright'])
            row += 1

            for move in obj['lines']:
                date = time.strftime('%d/%m/%Y',time.strptime(move.date,'%Y-%m-%d'))
                sheet.write('A'+str(row), date, formats['left'])
                sheet.write('B'+str(row), move.name, formats['left'])
                sheet.write('C'+str(row), move.origin if move.origin else '', formats['left'])
                sheet.write('D'+str(row), move.ref if move.ref else '', formats['left'])
                sheet.write('E'+str(row), move.partner_id.name if move.partner_id else '', formats['left'])
                row += 1

                for line in move.line_ids:
                    sheet.write('F'+str(row), line.account_id.code, formats['left'])
                    sheet.write('G'+str(row), line.account_id.name, formats['left'])
                    sheet.write('H'+str(row), line.analytic_account_id.name if line.analytic_account_id else '', formats['left'])
                    sheet.write('I'+str(row), line.debit, formats['num'])
                    sheet.write('J'+str(row), line.credit, formats['num'])
                    row += 1

                sheet.write('H'+str(row), 'รวม', formats['bright'])
                sheet.write('I'+str(row), sum(o.debit for o in move.line_ids), formats['tnum'])
                sheet.write('J'+str(row), sum(o.credit for o in move.line_ids), formats['tnum'])
                row += 1


        return workbook


class xlsx_journal_summary(models.AbstractModel):
    _name = 'report.ac_account_thai.xlsx_journal_summary'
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
        objs = self.env['wizard.report.journal'].browse(docids)
        data['form'] = objs.read(['company_id', 'branch_id', 'date_from', 'date_to', 'journal_ids', 'target', 'sort_by', 'print_type', 'output_type'])[0]
        result = self.env['report.ac_account_thai.report_journal_summary'].get_details(data['form'])
        data.update({'docids':result['docids'],'lines':result['lines'],})
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        docids = data['docids']
        lines = data['lines']

        for obj in lines:

            sheet = workbook.add_worksheet(obj['group'].name)
            workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

            sheet.set_column('A:A', 12)
            sheet.set_column('B:B', 25)
            sheet.set_column('C:E', 12)

            sheet.merge_range('A7:E7','รายงานสรุปสมุดรายวัน',formats['title'])
            sdate = ' วันที่เริ่มต้น ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
            edate = ' วันที่สิ้นสุด ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
            sheet.merge_range('A8:E8', sdate + edate, formats['hcenter'])

            row = 9
            if data['form']['branch_id']:
                sheet.merge_range('A'+str(row)+':E'+str(row), 'สาขา : ' + data['form']['branch_id'][1], formats['hleft'])
                row += 1

            sheet.merge_range('A'+str(row)+':B'+str(row), 'สมุดรายวัน : ' + obj['group'].display_name, formats['hleft'])
            target = 'All Posted Entries' if data['form']['target'] == 'post' else 'All Entries'
            sheet.merge_range('C'+str(row)+':E'+str(row), 'แสดงผล : ' + target, formats['hright'])
            row += 1

            sheet.write('A'+str(row), 'รหัสบัญชี', formats['tleft'])
            sheet.write('B'+str(row), 'ชื่อบัญชี', formats['tleft'])
            sheet.write('C'+str(row), 'เดบิต', formats['tright'])
            sheet.write('D'+str(row), 'เครดิต', formats['tright'])
            sheet.write('E'+str(row), 'ยอดคงเหลือ', formats['tright'])
            row += 1

            for line in obj['values']:
                sheet.write('A'+str(row), line.get('account_id').code, formats['left'])
                sheet.write('B'+str(row), line.get('account_id').name, formats['left'])
                sheet.write('C'+str(row), line.get('debit'), formats['num'])
                sheet.write('D'+str(row), line.get('credit'), formats['num'])
                sheet.write('E'+str(row), line.get('balance'), formats['num'])
                row += 1

            sheet.merge_range('A'+str(row)+':B'+str(row), 'รวม', formats['bright'])
            sheet.write('C'+str(row), sum(o.get('debit') for o in obj['values']), formats['tnum'])
            sheet.write('D'+str(row), sum(o.get('credit') for o in obj['values']), formats['tnum'])
            sheet.write('E'+str(row), sum(o.get('balance') for o in obj['values']), formats['tnum'])

        return workbook

