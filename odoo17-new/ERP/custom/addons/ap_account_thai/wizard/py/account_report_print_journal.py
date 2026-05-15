# -*- coding: utf-8 -*-

import time
from odoo import api, fields, models
from odoo.exceptions import UserError
from io import BytesIO
import xlsxwriter


class AccountPrintJournal(models.TransientModel):
    _inherit = 'account.print.journal'
    #_inherit = 'account.common.journal.report'
    #_name = 'account.print.journal'

    branch_id = fields.Many2one('res.company', string='Branch')
    output_type = fields.Selection([('pdf', 'PDF'),('xlsx', 'Excel')], string='Output Type', default='pdf', required=True)

    def _print_report(self, data):
        data = self.pre_print_report(data)
        #data['form'].update({'sort_selection': self.sort_selection})
        data['form'].update(self.read(['sort_selection', 'branch_id', 'output_type'])[0])
        #return self.env.ref('account.action_report_journal').with_context(landscape=True).report_action(self, data=data)
        result = {}
        if data['form']:
            if data['form']['output_type'] == 'pdf':
                result = self.env.ref('ac_account_thai.action_report_journal').with_context(landscape=True).report_action(self, data=data)
            if data['form']['output_type'] == 'xlsx':
                result = self.env.ref('ac_account_thai.action_xlsx_journal').with_context(landscape=True).report_action(self, data=data)
        return result


class report_journal(models.AbstractModel):
    _inherit = 'report.account.report_journal'
    _name = 'report.ac_account_thai.report_journal'

    @api.multi
    def get_report_values(self, docids, data=None):
        if not data.get('form'):
            raise UserError(_("Form content is missing, this report cannot be printed."))

        lines = {}
        taxes = {}
        for journal in data['form']['journal_ids']:
            journal_id = self.env['account.journal'].browse(journal)
            lines[journal] = self.with_context(data['form'].get('used_context', {})).get_lines(journal, data)
            taxes[journal] = self.get_taxes(data, journal_id)
            #lines.append({'journal_id':journal_id, 'lines':res[journal], 'taxes':taxes, })

        docs = self.env['account.journal'].browse(data['form']['journal_ids'])

        return {
            'doc_ids': data['form']['journal_ids'],
            'doc_model': self.env['account.journal'],
            'data': data,
            'docs': docs ,
            'time': time,
            'lines': lines,
            'taxes': taxes,
            'sum_credit': self._sum_credit,
            'sum_debit': self._sum_debit,
            'get_taxes': self._get_taxes,
            }

    @api.multi
    def get_lines(self, journal_ids, data):
        if isinstance(journal_ids, int):
            journal_ids = [journal_ids]

        target_move = data['form'].get('target_move', 'all')
        sort_selection = data['form'].get('sort_selection', 'date')

        move_state = ['draft', 'posted']
        if target_move == 'posted':
            move_state = ['posted']

        query_get_clause = self._get_query_get_clause(data)
        params = [tuple(move_state), tuple(journal_ids)] + query_get_clause[2]

        str_branch = ''
        if data['form']['branch_id']:
            branch_id = data['form']['branch_id'][0]
            str_branch = ' AND (am.branch_id = ' + str(branch_id) + ')'

        query = """SELECT "account_move_line".id 
            FROM """ + query_get_clause[0] + """, account_move am, account_account acc 
            WHERE "account_move_line".account_id = acc.id 
                AND "account_move_line".move_id=am.id"""  + str_branch + """
                AND am.state IN %s AND "account_move_line".journal_id IN %s 
                AND """ + query_get_clause[1] + """ ORDER BY """
        if sort_selection == 'date':
            query += '"account_move_line".date'
        else:
            query += 'am.name'
        query += ', "account_move_line".move_id, acc.code'

        self.env.cr.execute(query, tuple(params))
        ids = (x[0] for x in self.env.cr.fetchall())
        move_lines = self.env['account.move.line'].browse(ids)
        return move_lines

    @api.multi
    def get_taxes(self, data, journal_id):
        date_from = data['form']['date_from']
        date_to = data['form']['date_to']

        branch_id = data['form']['branch_id'][0] if data['form']['branch_id'] else False
        target_move = data['form'].get('target_move', 'all')

        filters = []
        if branch_id:
            filters.append(('branch_id','=',branch_id))
        if journal_id:
            filters.append(('journal_id','=',journal_id.id))
            #filters.append(('journal_id','in',journal_ids))
        if date_from:
            filters.append(('date','>=',date_from))
        if date_to:
            filters.append(('date','<=',date_to))

        move_state = ['posted'] if target_move == 'posted' else ['draft','posted']
        filters.append(('state','in',move_state))

        docids = self.env['account.move'].search(filters)
        move_ids = [o.id for o in docids]

        filters = []
        filters.append(('tax_group','=','vat'))
        filters.append(('state','=','open'))
        filters.append(('move_id','in',move_ids))
        #filters.append(('move_id','!=',False))

        #if branch_id:
            #filters.append(('branch_id','=',branch_id))

        if date_from:
            filters.append(('date','>=',date_from))
        if date_to:
            filters.append(('date','<=',date_to))

        vat_lines = self.env['account.tax.line'].search(filters)

        groups = {}
        for obj in vat_lines:
            base = obj.base
            amount = obj.amount
            if obj.type_tax_use == 'sale':
                base = obj.base * -1
                amount = obj.amount * -1

            key = obj.tax_id
            if key in groups:
                groups[key]['base'] += base
                groups[key]['amount'] += amount
            else:
                groups[key] = {
                    'tax_id': obj.tax_id ,
                    'base': base ,
                    'amount': amount ,
                    }

        result = []
        for o in groups:
            result.append(groups[o])

        return result


class xlsx_journal(models.AbstractModel):
    _name = 'report.ac_account_thai.xlsx_journal'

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
        objs = self.env['account.print.journal'].browse(docids)
        data['form'] = objs.read(['date_from', 'date_to', 'journal_ids', 'target_move'])[0]
        data['form'].update(objs.read(['sort_selection', 'amount_currency', 'branch_id', 'output_type'])[0])
        used_context = objs._build_contexts(data)
        data['form']['used_context'] = dict(used_context, lang=objs.env.context.get('lang') or 'en_US')
        result = self.env['report.ac_account_thai.report_journal'].get_report_values(docids, data)
        data.update(result)
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        docs = data['docs']
        lines = data['lines']
        taxes = data['taxes']

        for o in docs:

            sheet = workbook.add_worksheet(o.name)
            workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

            sheet.set_column('A:A', 12)
            sheet.set_column('B:E', 10)
            sheet.set_column('D:D', 20)
            sheet.set_column('F:F', 40)
            sheet.set_column('G:I', 10)

            sheet.merge_range('A7:H7','Journals Audit',formats['title'])
            sdate = ' Start Date ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
            edate = ' End Date ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
            sheet.merge_range('A8:H8', sdate + edate, formats['hcenter'])

            row = 9
            if data['form']['branch_id']:
                sheet.merge_range('A'+str(row)+':E'+str(row), 'Branch : ' + data['form']['branch_id'][1], formats['hleft'])
                row += 1

            sheet.merge_range('A'+str(row)+':E'+str(row), 'Journal : ' + o.display_name, formats['hleft'])
            sort_selection = ''
            sort_selection = 'Journal Entry Number' if data['form'].get('sort_selection') != 'l.date' else sort_selection
            sort_selection = 'Date' if data['form'].get('sort_selection') == 'l.date' else sort_selection
            sheet.write('F'+str(row), 'Entries Sorted By : ' + sort_selection, formats['hleft'])
            target_move = ''
            target_move = 'All Entries' if data['form']['target_move'] == 'all' else target_move
            target_move = 'All Posted Entries' if data['form']['target_move'] == 'posted' else target_move
            sheet.merge_range('G'+str(row)+':I'+str(row), 'Target Moves : ' + target_move, formats['hleft'])
            row += 1

            sheet.write('A'+str(row), 'Move', formats['tleft'])
            sheet.write('B'+str(row), 'Date', formats['tleft'])
            sheet.write('C'+str(row), 'Account', formats['tleft'])
            sheet.merge_range('D'+str(row)+':E'+str(row), 'Partner', formats['tleft'])
            #sheet.write('D'+str(row), 'Partner', formats['tleft'])
            sheet.write('F'+str(row), 'Label', formats['tleft'])
            sheet.write('G'+str(row), 'Debit', formats['tright'])
            sheet.write('H'+str(row), 'Credit', formats['tright'])
            if data['form']['amount_currency']:
                sheet.write('I'+str(row), 'Currency', formats['tright'])
            row += 1

            for aml in lines[o.id]:
                sheet.write('A'+str(row), aml.move_id.name, formats['left'])
                date = time.strftime('%d/%m/%Y',time.strptime(aml.date,'%Y-%m-%d')) if aml.date else ''
                sheet.write('B'+str(row), date, formats['left'])
                sheet.write('C'+str(row), aml.account_id.code if aml.account_id else '', formats['left'])
                sheet.merge_range('D'+str(row)+':E'+str(row), aml.partner_id.name if aml.partner_id else '', formats['left'])
                #sheet.write('D'+str(row), aml.partner_id.name if aml.partner_id else '', formats['left'])
                sheet.write('F'+str(row), aml.name, formats['left'])
                sheet.write('G'+str(row), aml.debit, formats['num'])
                sheet.write('H'+str(row), aml.credit, formats['num'])
                if data['form']['amount_currency']:
                    sheet.write('I'+str(row), aml.amount_currency, formats['num'])
                row += 1

            sheet.write('F'+str(row), 'Total', formats['bright'])
            sheet.write('G'+str(row), sum(line.debit for line in lines[o.id]), formats['tnum'])
            sheet.write('H'+str(row), sum(line.credit for line in lines[o.id]), formats['tnum'])
            if data['form']['amount_currency']:
                sheet.write('I'+str(row), sum(line.amount_currency for line in lines[o.id]), formats['tnum'])
            row += 1

            sheet.merge_range('A'+str(row)+':C'+str(row), 'Tax Declaration', formats['hleft'])
            row += 1

            sheet.merge_range('A'+str(row)+':C'+str(row), 'Name', formats['tleft'])
            sheet.write('D'+str(row), 'Base Amount', formats['tright'])
            sheet.write('E'+str(row), 'Tax Amount', formats['tright'])
            row += 1

            for tax in taxes[o.id]:
                sheet.merge_range('A'+str(row)+':C'+str(row), tax['tax_id'].name, formats['left'])
                sheet.write('D'+str(row), tax['base'], formats['num'])
                sheet.write('E'+str(row), tax['amount'], formats['num'])
                row += 1




        return workbook

