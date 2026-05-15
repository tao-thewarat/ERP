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



class wizard_report_move(models.TransientModel):
    _name = 'wizard.report.move'

    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env['res.company']._company_default_get())
    branch_id = fields.Many2one('res.company', string='Branch')

    account_id = fields.Many2one('account.account', string='Account', required=True)
    partner_id = fields.Many2one('res.partner', string='Partner', ondelete='restrict')
    analytic_account_id = fields.Many2one('account.analytic.account', string='Analytic Account')
    analytic_tag_ids = fields.Many2many('account.analytic.tag', string='Analytic tags')

    date_from = fields.Date('Start Date')
    date_to = fields.Date('End Date')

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
        data['form'] = self.read(['company_id', 'branch_id', 'account_id', 'partner_id', 'date_from', 'date_to', 'analytic_account_id', 'analytic_tag_ids', 'print_type', 'output_type'])[0]
        result = {}
        if data['form']:
            if data['form']['output_type'] == 'pdf':
                if data['form']['print_type'] in ('dt'):
                    result = self.env.ref('ac_account_thai.wizard_report_move_detail').report_action(self, data=data)
                if data['form']['print_type'] in ('sum'):
                    result = self.env.ref('ac_account_thai.wizard_report_move_summary').report_action(self, data=data)
            if data['form']['output_type'] == 'xlsx':
                if data['form']['print_type'] in ('dt'):
                    result = self.env.ref('ac_account_thai.wizard_xlsx_move_detail').report_action(self, data=data)
                if data['form']['print_type'] in ('sum'):
                    result = self.env.ref('ac_account_thai.wizard_xlsx_move_summary').report_action(self, data=data)
        #return self._print_report(data)
        return result



class report_move_detail(models.AbstractModel):
    _name = 'report.ac_account_thai.report_move_detail'

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        result = self.get_details(data['form'])
        #result = self.env[data['context']['active_model']].get_details(data['form'])
        data.update(result)
        return data

    @api.multi
    def get_details(self, data):
        company_id = branch_id = account_id = partner_id = analytic_account_id = analytic_tag_ids = False

        if data['company_id']:
            company_id = data['company_id'][0]
        if data['branch_id']:
            branch_id = data['branch_id'][0]
        if data['account_id']:
            account_id = data['account_id'][0]
        if data['partner_id']:
            partner_id = data['partner_id'][0]
        if data['analytic_account_id']:
            analytic_account_id = data['analytic_account_id'][0]

        analytic_tag_ids = data['analytic_tag_ids']

        date_from = data['date_from']
        date_to = data['date_to']

        filters = []

        if company_id:
            filters.append(('company_id','=',company_id))
        if branch_id:
            filters.append(('branch_id','=',branch_id))
        if account_id:
            filters.append(('account_id','=',account_id))
        if partner_id:
            filters.append(('partner_id','=',partner_id))

        if date_from:
            filters.append(('date','>=',date_from))
        if date_to:
            filters.append(('date','<=',date_to))

        if analytic_account_id:
            filters.append(('analytic_account_id','=',analytic_account_id))
        if analytic_tag_ids:
            filters.append(('analytic_tag_ids','in',analytic_tag_ids))

        docids = self.env['account.move.line'].search(filters, order="date, move_id, journal_id")
        lines = []

        #if docids:
            #for obj in docids:
                #lines.append({
                    #'account_id': obj.account_id.code +' '+ obj.account_id.name ,
                    #'date': obj.date ,
                    #'move_id': obj.move_id.ref ,
                    #'journal_id': obj.journal_id.name ,
                    #'name': obj.name ,
                    #'ref': obj.ref ,
                    #'partner_id': obj.partner_id.name ,
                    #'analytic_account_id': obj.analytic_account_id.name ,
                    #'analytic_tag_ids': obj.analytic_tag_ids ,
                    #'debit': obj.debit ,
                    #'credit': obj.credit ,
                    #'balance': obj.balance ,
                    #'amount_currency': obj.amount_currency ,
                    #'date_maturity-': obj.date_maturity ,
                    #})

        #get = itemgetter('date','move_id','journal_id')
        #lines.sort(key = get)
        #data.update({'debit': debit,'credit': credit,})

        result = {'data': data, 'docids': docids, 'lines': lines, }
        return result


class report_move_summary(models.AbstractModel):
    _name = 'report.ac_account_thai.report_move_summary'

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        result = self.get_details(data['form'])
        #result = self.env[data['context']['active_model']].get_summary(data['form'])
        data.update(result)
        return data

    @api.multi
    def get_details(self, data):
        company_id = branch_id = account_id = partner_id = analytic_account_id = analytic_tag_ids = False

        if data['company_id']:
            company_id = data['company_id'][0]
        if data['branch_id']:
            branch_id = data['branch_id'][0]
        if data['account_id']:
            account_id = data['account_id'][0]
        if data['partner_id']:
            partner_id = data['partner_id'][0]
        if data['analytic_account_id']:
            analytic_account_id = data['analytic_account_id'][0]

        analytic_tag_ids = data['analytic_tag_ids']

        date_from = data['date_from']
        date_to = data['date_to']

        filters = []

        if company_id:
            filters.append(('company_id','=',company_id))
        if branch_id:
            filters.append(('branch_id','=',branch_id))
        if account_id:
            filters.append(('account_id','=',account_id))
        if partner_id:
            filters.append(('partner_id','=',partner_id))

        if date_from:
            filters.append(('date','>=',date_from))
        if date_to:
            filters.append(('date','<=',date_to))

        if analytic_account_id:
            filters.append(('analytic_account_id','=',analytic_account_id))
        if analytic_tag_ids:
            filters.append(('analytic_tag_ids','in',analytic_tag_ids))

        docids = self.env['account.move.line'].search(filters, order="date, move_id, journal_id")
        lines = []

        groups = {}
        for obj in docids:
            date = time.strftime('%Y-%m',time.strptime(obj.date,'%Y-%m-%d'))
            display = time.strftime('%B %Y',time.strptime(obj.date,'%Y-%m-%d'))

            key = date # obj.date
            if key in groups:
                groups[key]['debit'] += obj.debit
                groups[key]['credit'] += obj.credit
                groups[key]['balance'] += obj.balance
                groups[key]['amount_currency'] += obj.amount_currency
                continue
            line_vals = {
                'account_id': obj.account_id ,
                'date': date ,
                'display': display ,
                'debit': obj.debit ,
                'credit': obj.credit ,
                'balance': obj.balance ,
                'amount_currency': obj.amount_currency ,
                }
            groups[key] = line_vals
            lines.append(line_vals)

        #get = itemgetter('date')
        #lines.sort(key = get)
        #data.update({'debit': debit,'credit': credit,})

        result = {'data': data, 'docids': docids, 'lines': lines, }
        return result



class xlsx_move_detail(models.AbstractModel):
    _name = 'report.ac_account_thai.xlsx_move_detail'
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
        data['ids'] = self.env.context.get('active_ids', [])
        data['model'] = self.env.context.get('active_model', 'ir.ui.menu')
        objs = self.env['wizard.report.move'].browse(docids)
        data['form'] = objs.read(['company_id', 'branch_id', 'account_id', 'partner_id', 'date_from', 'date_to', 'analytic_account_id', 'analytic_tag_ids', 'print_type', 'output_type'])[0]
        result = self.env['report.ac_account_thai.report_move_detail'].get_details(data['form'])
        #result = objs.get_details(data['form'])
        data.update({'docids':result['docids'],'lines':result['lines'],})
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        docids = data['docids']
        lines = data['lines']

        sheet = workbook.add_worksheet() # self.get_report_name()
        workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

        #sheet.set_default_row(0)
        sheet.set_column('A:A', 10)
        sheet.set_column('B:B', 12)
        sheet.set_column('C:C', 22)
        sheet.set_column('D:D', 12)
        sheet.set_column('E:E', 18)
        sheet.set_column('F:F', 10)
        sheet.set_column('G:G', 10)
        sheet.set_column('H:H', 10)
        sheet.set_column('I:I', 10)
        sheet.set_column('J:J', 10)

        sheet.merge_range('A7:J7','Account Transactions', formats['title'])
        sheet.merge_range('A8:J8',data['form']['account_id'][1], formats['hcenter'])
        sdate = ' วันที่เริ่มต้น ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
        edate = ' วันที่สิ้นสุด ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
        sheet.merge_range('A9:J9', sdate + edate, formats['hcenter'])

        row = 10
        if data['form']['branch_id']:
            sheet.merge_range('A'+str(row)+':E'+str(row), 'สาขา : ' + data['form']['branch_id'][1], formats['hleft'])
            row += 1

        sheet.write('A'+str(row), 'Date', formats['tcenter'])
        sheet.write('B'+str(row), 'Number', formats['tleft'])
        sheet.write('C'+str(row), 'Reference', formats['tleft'])
        sheet.write('D'+str(row), 'Description', formats['tleft'])
        sheet.write('E'+str(row), 'Contact', formats['tleft'])
        sheet.write('F'+str(row), 'Analytic Account', formats['tleft'])
        sheet.write('G'+str(row), 'Analytic tags', formats['tleft'])
        sheet.write('H'+str(row), 'Debit', formats['tright'])
        sheet.write('I'+str(row), 'Credit', formats['tright'])
        sheet.write('J'+str(row), 'Currency Amount', formats['tright'])
        row += 1

        #tcol = self.get_char(col)
        for obj in docids:
            tdate = time.strftime('%d/%m/%Y',time.strptime(obj.date,'%Y-%m-%d')) if obj.date else ''
            sheet.write('A'+str(row), tdate, formats['date'])
            sheet.write('B'+str(row), obj.move_id.name, formats['left'])
            sheet.write('C'+str(row), obj.name if obj.name else '', formats['left'])
            sheet.write('D'+str(row), obj.ref if obj.ref else '', formats['left'])
            sheet.write('E'+str(row), obj.partner_id.name if obj.partner_id else '', formats['left'])
            sheet.write('F'+str(row), obj.analytic_account_id.name if obj.analytic_account_id else '', formats['left'])
            sheet.write('G'+str(row), '' if obj.analytic_tag_ids else '', formats['left'])
            sheet.write('H'+str(row), obj.debit, formats['num'])
            sheet.write('I'+str(row), obj.credit, formats['num'])
            sheet.write('J'+str(row), obj.amount_currency, formats['num'])
            row +=1

        sheet.merge_range('A'+str(row)+':G'+str(row),'Total', formats['bright'])
        sumdebit = sum(obj.debit for obj in docids)
        sumcredit = sum(obj.credit for obj in docids)
        sumamount = sum(obj.amount_currency for obj in docids)
        sheet.write('H'+str(row), sumdebit, formats['tnum'])
        sheet.write('I'+str(row), sumcredit, formats['tnum'])
        sheet.write('J'+str(row), sumamount, formats['tnum'])
        row += 1

        debit = sumdebit - sumcredit if sumdebit > sumcredit else 0
        credit = sumcredit - sumdebit if sumcredit > sumdebit else 0

        sheet.merge_range('A'+str(row)+':G'+str(row),'Balance', formats['bright'])
        sheet.write('H'+str(row), debit, formats['tnum'])
        sheet.write('I'+str(row), credit, formats['tnum'])
        sheet.write('J'+str(row), 0, formats['tnum'])
        row += 1

        #raise NotImplementedError()
        return workbook


class xlsx_move_summary(models.AbstractModel):
    _name = 'report.ac_account_thai.xlsx_move_summary'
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
        data['ids'] = self.env.context.get('active_ids', [])
        data['model'] = self.env.context.get('active_model', 'ir.ui.menu')
        objs = self.env['wizard.report.move'].browse(docids)
        data['form'] = objs.read(['company_id', 'branch_id', 'account_id', 'partner_id', 'date_from', 'date_to', 'analytic_account_id', 'analytic_tag_ids', 'print_type', 'output_type'])[0]
        result = self.env['report.ac_account_thai.report_move_summary'].get_details(data['form'])
        #result = objs.get_summary(data['form'])
        data.update({'docids':result['docids'],'lines':result['lines'],})
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        docids = data['docids']
        lines = data['lines']

        sheet = workbook.add_worksheet() # self.get_report_name()
        workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

        sheet.set_column('A:A', 12)
        sheet.set_column('B:B', 25)
        sheet.set_column('C:C', 25)

        sheet.merge_range('A7:C7','Account Summary', formats['title'])
        sheet.merge_range('A8:C8',data['form']['account_id'][1], formats['hcenter'])
        sdate = ' วันที่เริ่มต้น ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
        edate = ' วันที่สิ้นสุด ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
        sheet.merge_range('A9:C9', sdate + edate, formats['hcenter'])

        row = 10
        if data['form']['branch_id']:
            sheet.merge_range('A'+str(row)+':E'+str(row), 'สาขา : ' + data['form']['branch_id'][1], formats['hleft'])
            row += 1

        sheet.write('A'+str(row), 'Month', formats['tcenter'])
        sheet.write('B'+str(row), 'Balance THB (Company Cur.)', formats['tright'])
        sheet.write('C'+str(row), 'Balance THB (Account Cur.)', formats['tright'])
        row += 1

        #tcol = self.get_char(col)
        for obj in lines:
            sheet.write('A'+str(row), obj['display'], formats['left'])
            sheet.write('B'+str(row), obj['balance'], formats['num'])
            sheet.write('C'+str(row), obj['balance'], formats['num'])
            row +=1

        sheet.write('A'+str(row),'Total', formats['bright'])
        sheet.write('B'+str(row), sum(o['balance'] for o in lines), formats['tnum'])
        sheet.write('C'+str(row), sum(o['balance'] for o in lines), formats['tnum'])
        row += 1


        #raise NotImplementedError()
        return workbook

