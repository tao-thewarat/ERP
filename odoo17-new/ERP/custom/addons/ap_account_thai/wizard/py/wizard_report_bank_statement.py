# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
import logging
from datetime import timedelta
from odoo import api, fields, models, tools, _
from operator import itemgetter
import pytz
import time
from io import BytesIO
import xlsxwriter
from pprint import pprint as pp

def fmt_addr(addr):
    string = ""

    if addr.street:
        string += addr.street

    if addr.street2:
        string += addr.street2

    if addr.city:
        string += addr.city and " "+addr.city or ''

    if addr.state_id:
        if string:
            string += " "
        string += " "+addr.state_id.name

    if addr.zip:
        if string:
            string += " "
        string += addr.zip

    if addr.phone:
        if string:
            string += "\n" + u'โทร.'
        string += addr.phone

    if addr.fax:
        if string:
            string += u'   โทรสาร '
        string += addr.fax

    return string


class bank_statement_report(models.TransientModel):
    _name = 'bank.statement.report'

    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env['res.company']._company_default_get())
    branch_id = fields.Many2one('res.company', string='Branch')
    bank_account_id = fields.Many2one('account.journal', string='Bank Account', required=True, domain=[('type','=','bank')])
    book_id = fields.Many2one('account.bank.book', 'Bank Book', required=False)
    start_date = fields.Date('Start Date', required=True)
    end_date = fields.Date('End Date', required=True)
    output_type = fields.Selection([('pdf', 'PDF'),('xlsx', 'Excel')], string='Output Type', default='pdf', required=True)

    @api.onchange('start_date')
    def _onchange_start_date(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            self.end_date = self.start_date

    @api.onchange('end_date')
    def _onchange_end_date(self):
        if self.end_date and self.start_date and self.end_date < self.start_date:
            self.start_date = self.end_date

    def _build_contexts(self, data):
        result = {}
        result['start_date'] = data['form']['start_date'] or False
        result['end_date'] = data['form']['end_date'] or False 
        result['bank_account_id'] = data['form']['bank_account_id'] or False
        result['company_id'] = data['form']['company_id'] or False
        return result

    def _print_report(self, data):
        return self.env.ref('ac_account_thai.bank_statement_report').report_action(self, data=data)

    @api.multi
    def generate_report(self):
        self.ensure_one()
        data = {}
        data['ids'] = self.env.context.get('active_ids', [])
        data['model'] = self.env.context.get('active_model', 'ir.ui.menu')
        data['form'] = self.read()[0]
        used_context = self._build_contexts(data)
        data['form']['used_context'] = dict(used_context, lang=self.env.context.get('lang') or 'en_US')
        result = {}
        if data['form']:
            if data['form']['output_type'] == 'pdf':
                result = self.env.ref('ac_account_thai.bank_statement_report').report_action(self, data=data)
            if data['form']['output_type'] == 'xlsx':
                result = self.env.ref('ac_account_thai.bank_statement_xlsx').report_action(self, data=data)
        return result


class report_bank_statement(models.AbstractModel):
    _name = 'report.ac_account_thai.report_bank_statement'

    @api.multi
    def get_details(self, data):
        branch_id = data['form']['branch_id'][0] if data['form']['branch_id'] else False
        bank_account_id = data['form']['bank_account_id'][0] if data['form']['bank_account_id'] else False

        date_start = data['form']['start_date']
        date_stop = data['form']['end_date']

        lines = []
        balance = debit = credit = 0
        if date_start:
            filter_bf = []
            if branch_id:
                filter_bf.append(('branch_id','=',branch_id))
            filter_bf.append(('bank_moves', '!=', False))

            date_st = str(time.strptime(date_start,"%Y-%m-%d").tm_year) + '-01-01'
            # tm_year, tm_mon, tm_mday, tm_hour, tm_min, tm_sec, tm_wday, tm_yday, tm_isdst
            #filter_bf.append(('date','>=',date_st))
            filter_bf.append(('date','<',date_start))
            before = self.env['account.move'].search(filter_bf)
            #before = self.env['account.move.line'].search(filter_bf)
            amount_in = amount_out = 0
            for doc in before:
                amount_in += sum([o.amount for o in doc.bank_moves if o.type == 'in' and o.bank_account_id.id == bank_account_id])
                amount_out += sum([o.amount for o in doc.bank_moves if o.type == 'out' and o.bank_account_id.id == bank_account_id])
            balance = (amount_in - amount_out)
            #balance = sum([o.balance for o in before if o.move_id.bank_moves])
            if balance != 0:
                lines.append({
                    'doc_no': 'Initial Balance',
                    'date': False,
                    'ref': '',
                    'description': '',
                    'debit': 0,
                    'credit': 0,
                    'balance': balance,
                    })

        filters = []
        if branch_id:
            filters.append(('branch_id','=',branch_id))
        if date_start:
            filters.append(('date', '>=', date_start))
        if date_stop:
            filters.append(('date', '<=', date_stop))

        filters.append(('bank_moves', '!=', False))

        #docids = self.env['account.move.line'].search(filters,order='date asc,id asc')
        docids = self.env['account.move'].search(filters,order='date asc,id asc')

        for obj in docids:
            bank_moves = [o for o in obj.bank_moves if o.bank_account_id.id == bank_account_id]
            if bank_moves:
                doc_no = obj.name
                doc_ref = obj.ref
                doc_date = obj.date

                for o in bank_moves:
                    amount_in = o.amount if o.type == 'in' else 0
                    amount_out = o.amount if o.type == 'out' else 0
                    balance += (amount_in - amount_out)
                    debit += amount_in
                    credit += amount_out
                    #[l.bank_move_id for l in [doc for doc in relate.lines]]
                    ref = ''
                    if obj.aref:
                        relate = obj.aref
                        doc_no = relate.name
                        if type(relate) == type(self.env['account.cheque.move']):
                            ref += ', '.join([l.cheque_id.number for l in [doc for doc in relate.lines] if l.bank_move_id == o])
                        if type(relate) == type(self.env['account.credit.card.move']):
                            ref += ', '.join([l.credit_card_id.number for l in [doc for doc in relate.lines] if l.bank_move_id == o])

                    lines.append({
                         #'move_id': obj.move_id,
                         #'relate': obj.move_id.aref,
                         'doc_no': doc_no or '',
                         #'doc_ref': doc_ref or '',
                         'date': doc_date or '',
                         'ref': ref or '',
                         'description': o.bank_account_id.name or '',
                         'debit': amount_in,
                         'credit': amount_out,
                         'balance': balance,
                         })

        data['form'].update({'debit': debit,'credit': credit,'balance': balance,})
        pp(lines)
        pp(len(lines))
        return {
            'data' : data,
            'docids': docids,
            'lines': lines,
        }

    @api.multi
    def fn_update_ref(self):
        date_start = '2018-07-01'
        date_stop = '2018-07-31'
        docids = self.env['account.move'].search([('date', '>=', date_start),('date', '<=', date_stop),('aref','!=',False)])

        cheque_move = self.env['account.cheque.move'].search([('date', '>=', date_start),('date', '<=', date_stop),('move_id', '!=', False)])
        for obj in cheque_move:
            if not obj.move_id.aref:
                obj.move_id.update({'aref':'account.cheque.move,'+str(obj.id)})
        credit_card_move = self.env['account.credit.card.move'].search([('date', '>=', date_start),('date', '<=', date_stop),('move_id', '!=', False)])
        for obj in credit_card_move:
            if not obj.move_id.aref:
                obj.move_id.update({'aref':'account.credit.card.move,'+str(obj.id)})
        invoice = self.env['account.invoice'].search([('date', '>=', date_start),('date', '<=', date_stop),('move_id', '!=', False)])
        for obj in invoice:
            if not obj.move_id.aref:
                obj.move_id.update({'aref':'account.invoice,'+str(obj.id)})
        payment = self.env['account.payment'].search([('payment_date', '>=', date_start),('payment_date', '<=', date_stop),('move_id', '!=', False)])
        for obj in payment:
            if not obj.move_id.aref:
                obj.move_id.update({'aref':'account.payment,'+str(obj.id)})



        #self.env[''].search([('date', '>=', date_start),('date', '<=', date_stop),('move_id', '!=', False)])
        #for obj in :
            #if not obj.move_id.aref:
                #obj.move_id.update({'aref':('',obj.id)})

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        data.update(self.get_details(data))
        return data


class xlsx_bank_statement(models.AbstractModel):
    _name = 'report.ac_account_thai.xlsx_bank_statement'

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
        data['ids'] = self.env.context.get('active_ids', [])
        data['model'] = self.env.context.get('active_model', 'ir.ui.menu')
        objs = self.env['bank.statement.report'].browse(docids)
        data['form'] = objs.read()[0]
        result = self.env['report.ac_account_thai.report_bank_statement'].get_details(data)
        data.update({'data':result['data'],'docids':result['docids'],'lines':result['lines'],})
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        docids = data['docids']
        lines = data['lines']

        sheet = workbook.add_worksheet() # self.get_report_name()
        workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

        sheet.set_column('A:A', 15)
        sheet.set_column('B:B', 10)
        sheet.set_column('C:C', 15)
        sheet.set_column('D:D', 20)
        sheet.set_column('E:E', 10)
        sheet.set_column('F:F', 10)
        sheet.set_column('G:G', 10)

        sheet.merge_range('A7:G7','Bank Statement', formats['title'])
        sdate = ' วันที่เริ่มต้น ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['start_date'],'%Y-%m-%d')) if data['form']['start_date'] else ''
        edate = ' วันที่สิ้นสุด ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['end_date'],'%Y-%m-%d')) if data['form']['end_date'] else ''
        sheet.merge_range('A8:G8', sdate + edate, formats['hcenter'])

        row = 9
        if data['form']['branch_id']:
            sheet.merge_range('A'+str(row)+':D'+str(row), 'สาขา : ' + data['form']['branch_id'][1], formats['hleft'])
            row += 1

        if data['form']['bank_account_id']:
            sheet.merge_range('A'+str(row)+':D'+str(row), 'Bank Account : ' + data['form']['bank_account_id'][1], formats['hleft'])
            row += 1

        sheet.write('A'+str(row), 'Doc No.', formats['tleft'])
        sheet.write('B'+str(row), 'Date', formats['tcenter'])
        sheet.write('C'+str(row), 'Ref.', formats['tleft'])
        sheet.write('D'+str(row), 'Description', formats['tleft'])
        sheet.write('E'+str(row), 'Debit', formats['tright'])
        sheet.write('F'+str(row), 'Credit', formats['tright'])
        sheet.write('G'+str(row), 'Balance', formats['tright'])
        row += 1

        for line in lines:
            sheet.write('A'+str(row), line.get('doc_no'), formats['left'])
            date = time.strftime('%d/%m/%Y',time.strptime(line.get('date'),'%Y-%m-%d')) if line.get('date') else ''
            sheet.write('B'+str(row), date, formats['date'])
            sheet.write('C'+str(row), line.get('ref'), formats['left'])
            sheet.write('D'+str(row), line.get('description'), formats['left'])
            sheet.write('E'+str(row), line.get('debit'), formats['num'])
            sheet.write('F'+str(row), line.get('credit'), formats['num'])
            sheet.write('G'+str(row), line.get('balance'), formats['num'])
            row += 1

        sheet.merge_range('A'+str(row)+':D'+str(row), 'Total', formats['bright'])
        sheet.write('E'+str(row), data['form']['debit'], formats['tnum'])
        sheet.write('F'+str(row), data['form']['credit'], formats['tnum'])
        sheet.write('G'+str(row), data['form']['balance'], formats['tnum'])




        return workbook

