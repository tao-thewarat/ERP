# -*- coding: utf-8 -*-
from odoo import fields, models, api, _
from odoo.exceptions import UserError
from datetime import datetime
from operator import itemgetter
import time
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT
from io import BytesIO
import xlsxwriter


class AccountPartnerLedger(models.TransientModel):
    _inherit = 'account.report.partner.ledger'
    #_inherit = 'account.common.partner.report'

    branch_id = fields.Many2one('res.company', string='Branch')
    partner_ids = fields.Many2many('res.partner', string='Partner')
    sort_by = fields.Selection([('date', 'Date'),('jrnl', 'Journal'),], string='Sort By', default='date', required=True)
    output_type = fields.Selection([('pdf', 'PDF'),('xlsx', 'Excel')], string='Output Type', default='pdf', required=True)


    def _print_report(self, data):
        data = self.pre_print_report(data)
        #data['form'].update({'reconciled': self.reconciled, 'amount_currency': self.amount_currency})
        data['form'].update(self.read(['reconciled', 'amount_currency', 'partner_ids', 'sort_by','branch_id', 'output_type'])[0])
        #return self.env.ref('account.action_report_partnerledger').report_action(self, data=data)
        result = {}
        if data['form']:
            if data['form']['output_type'] == 'pdf':
                result = self.env.ref('ac_account_thai.action_report_partnerledger').report_action(self, data=data)
            if data['form']['output_type'] == 'xlsx':
                result = self.env.ref('ac_account_thai.action_xlsx_partnerledger').report_action(self, data=data)
        return result


class report_partnerledger(models.AbstractModel):
    #_inherit = 'report.account.report_partnerledger'
    _name = 'report.ac_account_thai.report_partnerledger'

    def get_report_values(self, docids, data=None):
        if not data.get('form'):
            raise UserError(_("Form content is missing, this report cannot be printed."))

        result = self.get_data(data)
        data.update(result)
        return data

    @api.multi
    def get_data(self, data):
        data['computed'] = {}

        query_get_data = self.env['account.move.line'].with_context(data['form'].get('used_context', {}))._query_get()
        data['computed']['move_state'] = ['draft', 'posted']
        if data['form'].get('target_move', 'all') == 'posted':
            data['computed']['move_state'] = ['posted']

        result_selection = data['form'].get('result_selection', 'customer')
        if result_selection == 'supplier':
            data['computed']['ACCOUNT_TYPE'] = ['payable']
        elif result_selection == 'customer':
            data['computed']['ACCOUNT_TYPE'] = ['receivable']
        else:
            data['computed']['ACCOUNT_TYPE'] = ['payable', 'receivable']

        partners = self.env['res.partner']
        partner_ids = data['form']['partner_ids']
        if partner_ids:
            partners = self.env['res.partner'].browse(partner_ids)
        else:
            partners = self.env['res.partner'].search([])

        partners = [o for o in partners if o.customer or o.supplier]
        partners = sorted(partners, key=lambda x: (x.ref or '', x.name or ''))

        #[(o.id, o.internal_type, o.deprecated) for o in accounts]
        accounts = self.env['account.account'].search([('internal_type','in',data['computed']['ACCOUNT_TYPE']),('deprecated','=',False)])
        data['computed']['account_ids'] = [o.id for o in accounts]

        lines = []
        for obj in partners:
            result = self.get_move_line(data, obj)
            if result['lines']:
                lines.append(result)

        return {
            'doc_ids': partner_ids,
            'doc_model': self.env['res.partner'],
            'time': time,
            'data': data,
            'docs': partners,
            'lines': lines,
        }

    @api.multi
    def get_move_line(self, data, partner):
        branch_id = data['form']['branch_id'][0] if data['form']['branch_id'] else False
        date_from = data['form']['date_from'] or False
        date_to = data['form']['date_to'] or False
        journal_ids = data['form']['journal_ids']
        account_ids = data['computed']['account_ids']
        state = data['computed']['move_state']
        reconcile = data['form']['reconciled']
        sort_by = data['form']['sort_by']

        filters = []
        if partner:
            filters.append(('partner_id','=',partner.id))
        if branch_id:
            filters.append(('branch_id','=',branch_id))
        if journal_ids:
            filters.append(('journal_id','in',journal_ids))
        if account_ids:
            filters.append(('account_id','in',account_ids))
        if state:
            filters.append(('state','in',state))
        if reconcile:
            filters.append(('full_reconcile_id','!=',False))
        if not reconcile:
            filters.append(('full_reconcile_id','=',False))

        before = self.env['account.move.line']
        if date_from:
            date_st = str(time.strptime(date_from,"%Y-%m-%d").tm_year) + '-01-01'
            # tm_year, tm_mon, tm_mday, tm_hour, tm_min, tm_sec, tm_wday, tm_yday, tm_isdst
            filter_bf = [o for o in filters]
            #filter_bf.append(('date','>=',date_st))
            filter_bf.append(('date','<',date_from))
            before = before.search(filter_bf)

        if date_from:
            filters.append(('date','>=',date_from))
        if date_to:
            filters.append(('date','<=',date_to))


        docids = self.env['account.move.line']
        if sort_by == 'date':
            docids = docids.search(filters, order="date, journal_id")
        if sort_by == 'jrnl':
            docids = docids.search(filters, order="journal_id, date")

        result = dict([(fn, 0.0) for fn in ['begin', 'debit', 'credit', 'balance', 'currency', 'count']] + [('partner_id',partner),('lines',[])])

        if before:
            result['debit'] = 0 # sum(o.debit for o in before)
            result['credit'] = 0 # sum(o.credit for o in before)
            result['balance'] = sum(o.balance for o in before)
            result['begin'] = result['balance']
            if result['balance'] != 0:
                line = {
                    'name': '' ,
                    'date': False ,
                    'ref': '' ,
                    'move_id': False ,
                    'move_name': '' ,
                    'origin': 'Initial Balance' ,
                    'account_id': False ,
                    'a_code': '' ,
                    'a_name': '' ,
                    'invoice_id': False ,
                    'journal_id': False ,
                    'code': '' ,
                    'debit': result['debit'] ,
                    'credit': result['credit'] ,
                    'balance': result['balance'] ,
                    'amount_currency': 0 ,
                    'currency_id': False ,
                    'displayed_name': '' ,
                }
                result['lines'].append(line)

        balance = result['balance']
        for obj in docids:
            balance += (obj.debit - obj.credit)
            displayed_name = ''
            displayed_name += obj.move_id.name + ' ' if obj.move_id.name else ''
            displayed_name += obj.ref + ' ' if obj.ref else ''
            displayed_name += obj.name + ' ' if obj.name else ''
            line = {
                'name': obj.name ,
                'date': obj.date ,
                'ref': obj.ref ,
                'move_id': obj.move_id ,
                'move_name': obj.move_id.name ,
                'origin': obj.move_id.origin ,
                'account_id': obj.account_id ,
                'a_code': obj.account_id.code ,
                'a_name': obj.account_id.name ,
                'invoice_id': obj.invoice_id ,
                'journal_id': obj.journal_id ,
                'code': obj.journal_id.code ,
                'debit': obj.debit ,
                'credit': obj.credit ,
                'balance': balance ,
                'amount_currency': obj.amount_currency ,
                'currency_id': obj.currency_id ,
                'displayed_name': displayed_name ,
            }

            result['lines'].append(line)
            result['debit'] += obj.debit
            result['credit'] += obj.credit
            result['balance'] = balance
            result['currency'] += obj.amount_currency
            result['count'] += 1

        return result


class xlsx_partnerledger(models.AbstractModel):
    _name = 'report.ac_account_thai.xlsx_partnerledger'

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
        objs = self.env['account.report.partner.ledger'].browse(docids)
        data['form'] = objs.read(['date_from', 'date_to', 'journal_ids', 'target_move'])[0]
        data['form'].update(objs.read(['result_selection', 'reconciled', 'amount_currency', 'partner_ids', 'sort_by','branch_id', 'output_type'])[0])
        used_context = objs._build_contexts(data)
        data['form']['used_context'] = dict(used_context, lang=objs.env.context.get('lang') or 'en_US')
        result = self.env['report.ac_account_thai.report_partnerledger'].get_data(data)
        data.update(result)
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        docs = data['data']
        lines = data['lines']

        for o in lines:
            sheet = workbook.add_worksheet(o['partner_id'].ref if o['partner_id'] else '')
            workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

            sheet.set_column('A:B', 10)
            sheet.set_column('C:C', 15)
            sheet.set_column('D:E', 30)
            sheet.set_column('F:I', 10)

            sheet.merge_range('A7:H7','Partner Ledger',formats['title'])
            sdate = ' Start Date ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
            edate = ' End Date ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
            sheet.merge_range('A8:H8', sdate + edate, formats['hcenter'])

            row = 9
            if data['form']['branch_id']:
                sheet.merge_range('A'+str(row)+':E'+str(row), 'Branch : ' + data['form']['branch_id'][1], formats['hleft'])
                row += 1

            selection = ''
            selection = 'Receivable Accounts' if data['form']['result_selection'] == 'customer' else selection
            selection = 'Payable Accounts' if data['form']['result_selection'] == 'supplier' else selection
            selection = 'Receivable and Payable Accounts' if data['form']['result_selection'] == 'customer_supplier' else selection
            sheet.merge_range('A'+str(row)+':C'+str(row), 'Partner Type : ' + selection, formats['hleft'])
            reconciled = ''
            reconciled = 'Reconciled' if data['form']['reconciled'] == True else reconciled
            reconciled = 'Unreconciled' if data['form']['reconciled'] == False else reconciled
            sheet.write('D'+str(row), 'Entries : ' + reconciled, formats['hright'])
            sort_by = ''
            sort_by = 'All Entries' if data['form']['target_move'] == 'all' else sort_by
            sort_by = 'All Posted Entries' if data['form']['target_move'] == 'posted' else sort_by
            sheet.write('E'+str(row), 'Sort By : ' + sort_by, formats['hright'])
            target_move = ''
            target_move = 'All Entries' if data['form']['target_move'] == 'all' else target_move
            target_move = 'All Posted Entries' if data['form']['target_move'] == 'posted' else target_move
            sheet.merge_range('F'+str(row)+':H'+str(row), 'Target Moves : ' + target_move, formats['hright'])
            row += 1

            sheet.write('A'+str(row), 'Date', formats['tcenter'])
            sheet.write('B'+str(row), 'JRNL', formats['tcenter'])
            sheet.write('C'+str(row), 'Source Document', formats['tleft'])
            sheet.write('D'+str(row), 'Account', formats['tleft'])
            sheet.write('E'+str(row), 'Reference', formats['tleft'])
            sheet.write('F'+str(row), 'Debit', formats['tright'])
            sheet.write('G'+str(row), 'Credit', formats['tright'])
            sheet.write('H'+str(row), 'Balance', formats['tright'])
            if data['form']['amount_currency']:
                sheet.write('I'+str(row), 'currency', formats['tright'])
            row += 1

            partner = (o['partner_id'].ref + ' - ' if o['partner_id'].ref else '') + o['partner_id'].name
            sheet.merge_range('A'+str(row)+':E'+str(row), partner, formats['bleft'])
            row += 1

            for line in o['lines']:
                date = time.strftime('%d/%m/%Y',time.strptime(line['date'],'%Y-%m-%d')) if line['date'] else ''
                sheet.write('A'+str(row), date, formats['center'])
                sheet.write('B'+str(row), line['code'], formats['center'])
                sheet.write('C'+str(row), line['origin'] or '', formats['left'])
                sheet.write('D'+str(row), line['a_code'] + ' ' + line['a_name'], formats['left'])
                sheet.write('E'+str(row), line['displayed_name'], formats['left'])
                sheet.write('F'+str(row), line.get('debit'), formats['num'])
                sheet.write('G'+str(row), line.get('credit'), formats['num'])
                sheet.write('H'+str(row), line.get('balance'), formats['num'])
                if data['form']['amount_currency']:
                    sheet.write('I'+str(row), line.get('amount_currency'), formats['num'])
                row += 1

            sheet.write('E'+str(row), 'Total', formats['bright'])
            sheet.write('F'+str(row), o['debit'], formats['tnum'])
            sheet.write('G'+str(row), o['credit'], formats['tnum'])
            sheet.write('H'+str(row), o['balance'], formats['tnum'])
            if data['form']['amount_currency']:
                sheet.write('I'+str(row), o['currency'], formats['tnum'])

            row += 1



        return workbook

