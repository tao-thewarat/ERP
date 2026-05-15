# -*- coding: utf-8 -*-

from odoo import fields, models, _
from odoo.exceptions import UserError
from odoo import api, fields, models, _
import time
from io import BytesIO
import xlsxwriter


class AccountReportGeneralLedger(models.TransientModel):
    _inherit = "account.report.general.ledger"
    #_inherit = "account.common.account.report"

    branch_id = fields.Many2one('res.company', string='Branch')
    display_account = fields.Selection([
        ('all','All'), ('movement','With movements'),('not_zero','With balance is not equal to 0'),
        ], string='Display Accounts', required=True, default='all')
    initial_balance = fields.Boolean(string='Include Initial Balances',
        help='If you selected date, this field allow you to add a row to display the amount of debit/credit/balance that precedes the filter you\'ve set.', default=True)

    date_from = fields.Date(string='Start Date', required=True)
    date_to = fields.Date(string='End Date', required=True)

    filter_account = fields.Selection([
        ('all', 'All'),
        ('range', 'Account Range'),
        ('list', 'Account List'),
        ], string='Filter Account By', default='all', required=True)
    account_id_start = fields.Many2one('account.account', string='Satrt Account')
    account_id_end = fields.Many2one('account.account', string='End Account')

    account_ids = fields.Many2many('account.account', string='Accounts')

    analytic_account_id_start = fields.Many2one('account.analytic.account', string='Satrt Analytic Account')
    analytic_account_id_end = fields.Many2one('account.analytic.account', string='End Analytic Account')

    analytic_tag_ids = fields.Many2many('account.analytic.tag', string='Analytic tags')

    print_type = fields.Selection([('dt', 'Detail'),('sum', 'Summary'),('anl', 'Analytic')], string='Print Type', default='dt', required=True)
    output_type = fields.Selection([('pdf', 'PDF'),('xlsx', 'Excel')], string='Output Type', default='pdf', required=True)


    def _print_report(self, data):
        data = self.pre_print_report(data)
        data['form'].update(self.read(['branch_id', 'initial_balance', 'sortby', 'filter_account', 'account_id_start', 'account_id_end', 'account_ids', 'print_type', 'analytic_account_id_start', 'analytic_account_id_end', 'analytic_tag_ids', 'output_type'])[0])
        if data['form'].get('initial_balance') and not data['form'].get('date_from'):
            raise UserError(_("You must define a Start Date"))
        data['form'].update(self._set_contexts(data))
        #data['form']['used_context'].update(self._set_contexts(data))
        records = self.env[data['model']].browse(data.get('ids', []))
        #return self.env.ref('account.action_report_general_ledger').with_context(landscape=True).report_action(records, data=data)

        result = {}
        if data['form']:
            if data['form']['output_type'] == 'pdf':
                if data['form']['print_type'] in ('dt'):
                    result = self.env.ref('ac_account_thai.action_report_general_ledger_detail').with_context(landscape=True).report_action(records, data=data)
                if data['form']['print_type'] in ('sum'):
                    result = self.env.ref('ac_account_thai.action_report_general_ledger_summary').with_context(landscape=True).report_action(records, data=data)
                if data['form']['print_type'] in ('anl'):
                    result = self.env.ref('ac_account_thai.action_report_general_ledger_analytic').with_context(landscape=True).report_action(records, data=data)
            if data['form']['output_type'] == 'xlsx':
                if data['form']['print_type'] in ('dt'):
                    result = self.env.ref('ac_account_thai.action_xlsx_general_ledger_detail').with_context(landscape=True).report_action(records, data=data)
                if data['form']['print_type'] in ('sum'):
                    result = self.env.ref('ac_account_thai.action_xlsx_general_ledger_summary').with_context(landscape=True).report_action(records, data=data)
                if data['form']['print_type'] in ('anl'):
                    result = self.env.ref('ac_account_thai.action_xlsx_general_ledger_analytic').with_context(landscape=True).report_action(records, data=data)
        return result

    def _set_contexts(self, data):
        result = {}
        result['analytic_account_ids'] = False
        result['analytic_tag_ids'] = False
        result['check_analytic'] = False

        if data['form']['print_type'] in ('anl'):
            check_analytic = False
            filters = []
            if data['form'].get('analytic_account_id_start', False):
                analytic_account_id_start = data['form'].get('analytic_account_id_start', False)[0]
                code_st = self.env['account.analytic.account'].search([('id','=',analytic_account_id_start)]).code
                filters.append(('code','>=',code_st))
                #filters.append(('id','>=',analytic_account_id_start))
                check_analytic = True
            if data['form'].get('analytic_account_id_end', False):
                analytic_account_id_end = data['form'].get('analytic_account_id_end', False)[0]
                code_en = self.env['account.analytic.account'].search([('id','=',analytic_account_id_end)]).code
                filters.append(('code','<=',code_en))
                #filters.append(('id','<=',analytic_account_id_end))
                check_analytic = True

            if filters:
                analytic = self.env['account.analytic.account'].search(filters)
                if analytic:
                    analytic_account_ids = [o.id for o in analytic]
                    result['analytic_account_ids'] = analytic_account_ids
                    #result['analytic_account_ids'] = analytic

            if data['form'].get('analytic_tag_ids', False):
                analytic_tag_ids = data['form'].get('analytic_tag_ids', False)
                if analytic_tag_ids:
                    check_analytic = True
                    result['analytic_tag_ids'] = analytic_tag_ids
                    #tag_ids = self.env['account.analytic.tag'].search([('id','in',analytic_tag_ids)])
                    #result['analytic_tag_ids'] = tag_ids

            result['check_analytic'] = check_analytic

        return result


class report_general_ledger(models.AbstractModel):
    _inherit = "report.account.report_generalledger"
    _name = "report.ac_account_thai.report_general_ledger"

    @api.multi
    def _get_account_move_entry(self, accounts, data):
        """
        :param:
                accounts: the recordset of accounts
                init_balance: boolean value of initial_balance
                sortby: sorting by date or partner and journal
                display_account: type of account(receivable, payable and both)

        Returns a dictionary of accounts with following key and value {
                'code': account code,
                'name': account name,
                'debit': sum of total debit amount,
                'credit': sum of total credit amount,
                'balance': total balance,
                'amount_currency': sum of amount_currency,
                'move_lines': list of move line
        }
        """
        init_balance = data.get('initial_balance', True)
        sortby = data.get('sortby', 'sort_date')
        display_account = data['display_account']
        branch_id = data['branch_id'][0] if data['branch_id'] else False

        is_analytic = False
        check_analytic = False
        if data['print_type']:
            if data['print_type'] in ('anl'):
                is_analytic = True
                check_analytic = data['check_analytic']

        analytic_account_ids = []
        analytic_tag_ids = []
        if is_analytic and check_analytic:
            analytic_account_ids = data['analytic_account_ids']
            analytic_tag_ids = data['analytic_tag_ids']

        cr = self.env.cr
        MoveLine = self.env['account.move.line']
        move_lines = {x: [] for x in accounts.ids}

        # Prepare initial sql query and Get the initial move lines
        if init_balance:
            init_tables, init_where_clause, init_where_params = MoveLine.with_context(date_from=self.env.context.get('date_from'), date_to=False, initial_bal=True)._query_get()
            init_wheres = [""]
            if init_where_clause.strip():
                init_wheres.append(init_where_clause.strip())
            init_filters = " AND ".join(init_wheres)
            filters = init_filters.replace('account_move_line__move_id', 'm').replace('account_move_line', 'l')
            sql = ("""SELECT 0 AS lid, l.account_id AS account_id, '' AS ldate, '' AS lcode, NULL AS amount_currency, '' AS lref
                , 'Initial Balance' AS lname
                , COALESCE(SUM(l.debit),0.0) AS debit, COALESCE(SUM(l.credit),0.0) AS credit
                , COALESCE(SUM(l.debit),0) - COALESCE(SUM(l.credit), 0) as balance
                , '' AS lpartner_id, '' AS move_name, '' AS origin, '' AS mmove_id, '' AS currency_code, NULL AS currency_id
                , '' AS invoice_id, '' AS invoice_type, '' AS invoice_number, '' AS partner_name\
                FROM account_move_line l\
                LEFT JOIN account_move m ON (l.move_id=m.id)\
                LEFT JOIN res_currency c ON (l.currency_id=c.id)\
                LEFT JOIN res_partner p ON (l.partner_id=p.id)\
                LEFT JOIN account_invoice i ON (m.id =i.move_id)\
                JOIN account_journal j ON (l.journal_id=j.id)\
                WHERE l.account_id IN %s""" + filters)
            params = (tuple(accounts.ids),) + tuple(init_where_params)
            if branch_id:
                sql += """    AND (m.branch_id = %s) """
                params += tuple([branch_id])
            sql += ' GROUP BY l.account_id'
            cr.execute(sql, params)
            for row in cr.dictfetchall():
                move_lines[row.pop('account_id')].append(row)

        sql_sort = 'l.date, l.move_id'
        if sortby == 'sort_journal_partner':
            sql_sort = 'j.code, p.name, l.move_id'

        # Prepare sql query base on selected parameters from wizard
        tables, where_clause, where_params = MoveLine._query_get()
        wheres = [""]
        if where_clause.strip():
            wheres.append(where_clause.strip())
        filters = " AND ".join(wheres)
        filters = filters.replace('account_move_line__move_id', 'm').replace('account_move_line', 'l')

        # Get move lines base on sql query and Calculate the total balance of move lines
        sql = ('''SELECT l.id AS lid, l.account_id AS account_id, l.date AS ldate, j.code AS lcode, l.currency_id
            , l.amount_currency, l.ref AS lref, l.name AS lname
            , COALESCE(l.debit,0) AS debit, COALESCE(l.credit,0) AS credit, COALESCE(SUM(l.debit),0) - COALESCE(SUM(l.credit), 0) AS balance
            , m.name AS move_name, m.origin, c.symbol AS currency_code, p.name AS partner_name\
            FROM account_move_line l\
            JOIN account_move m ON (l.move_id=m.id)\
            LEFT JOIN res_currency c ON (l.currency_id=c.id)\
            LEFT JOIN res_partner p ON (l.partner_id=p.id)\
            JOIN account_journal j ON (l.journal_id=j.id)\
            JOIN account_account acc ON (l.account_id = acc.id) \
            WHERE l.account_id IN %s ''' + filters)
        params = (tuple(accounts.ids),) + tuple(where_params)
        if branch_id:
            sql += """    AND (m.branch_id = %s) """
            params += tuple([branch_id])
        sql += ''' GROUP BY l.id, l.account_id, l.date, j.code, l.currency_id, l.amount_currency, l.ref, l.name, m.name, m.origin, c.symbol, p.name ORDER BY ''' + sql_sort
        cr.execute(sql, params)
        for row in cr.dictfetchall():
            balance = 0
            for line in move_lines.get(row['account_id']):
                balance += line['debit'] - line['credit']
            row['balance'] += balance
            move_lines[row.pop('account_id')].append(row)


        # Calculate the debit, credit and balance for Accounts
        account_res = []
        for account in accounts:
            currency = account.currency_id and account.currency_id or account.company_id.currency_id
            res = dict((fn, 0.0) for fn in ['credit', 'debit', 'balance'])
            res['account_id'] = account
            res['code'] = account.code
            res['name'] = account.name
            res['move_lines'] = move_lines[account.id]
            del_list = []
            for line in res.get('move_lines'):
                if is_analytic:
                    move = self.env['account.move.line'].browse(line['lid'])

                    if check_analytic:
                        check = False
                        if line['lname'] == 'Initial Balance':
                            check = True
                        if not check:
                            if analytic_account_ids and analytic_tag_ids:
                                tag = [o.id for o in move.analytic_tag_ids if o.id in analytic_tag_ids]
                                if move.analytic_account_id.id in analytic_account_ids and tag:
                                    check = True
                            if analytic_account_ids and not analytic_tag_ids:
                                if move.analytic_account_id.id in analytic_account_ids:
                                    check = True
                            if not analytic_account_ids and analytic_tag_ids:
                                tag = [o.id for o in move.analytic_tag_ids if o.id in analytic_tag_ids]
                                if tag:
                                    check = True
                        if check:
                            res['debit'] += line['debit']
                            res['credit'] += line['credit']
                            res['balance'] = line['balance']
                        else:
                            del_list.append(line)

                    else:
                        res['debit'] += line['debit']
                        res['credit'] += line['credit']
                        res['balance'] = line['balance']

                    line['invoice'] = move.invoice_id.number
                    line['analytic'] = move.analytic_account_id.name
                    line['tags'] = [(o.name) for o in move.analytic_tag_ids] or False

                else:
                    res['debit'] += line['debit']
                    res['credit'] += line['credit']
                    res['balance'] = line['balance']


            for o in del_list: # len(res['move_lines'])
                res['move_lines'].remove(o)

            if display_account == 'all':
                account_res.append(res)
            if display_account == 'movement' and res.get('move_lines'):
                account_res.append(res)
            if display_account == 'not_zero' and not currency.is_zero(res['balance']):
                account_res.append(res)

        return account_res

    @api.multi
    def get_report_values(self, docids, data=None):
        if not data.get('form') or not self.env.context.get('active_model'):
            raise UserError(_("Form content is missing, this report cannot be printed."))

        self.model = self.env.context.get('active_model')
        docs = self.env[self.model].browse(self.env.context.get('active_ids', []))

        #init_balance = data['form'].get('initial_balance', True)
        #sortby = data['form'].get('sortby', 'sort_date')
        #display_account = data['form']['display_account']
        codes = []
        if data['form'].get('journal_ids', False):
            codes = [journal.code for journal in self.env['account.journal'].search([('id', 'in', data['form']['journal_ids'])])]

        filters = []
        #filters.append(('type','=','other'))

        filter_account = data['form'].get('filter_account', False)
        if filter_account != 'all':
            if filter_account == 'range':
                account_id_start = account_id_end = False
                if data['form'].get('account_id_start', False):
                    account_id_start = data['form'].get('account_id_start', False)[0]
                    if account_id_start:
                        code_st = self.env['account.account'].search([('id','=',account_id_start)]).code
                        filters.append(('code','>=',code_st))
                        #filters.append(('id','>=',account_id_start))
                if data['form'].get('account_id_end', False):
                    account_id_end = data['form'].get('account_id_end', False)[0]
                    if account_id_end:
                        code_en = self.env['account.account'].search([('id','=',account_id_end)]).code
                        filters.append(('code','<=',code_en))
                        #filters.append(('id','<=',account_id_end))
            if filter_account == 'list':
                account_ids = data['form'].get('account_ids', False)
                if account_ids:
                    filters.append(('id','in',account_ids))

        accounts = docs if self.model == 'account.account' else self.env['account.account'].search(filters)
        accounts_res = self.with_context(data['form'].get('used_context',{}))._get_account_move_entry(accounts, data['form'])
        #accounts_res = self.with_context(data['form'].get('used_context',{}))._get_account_move_entry(accounts, init_balance, sortby, display_account)

        return {
            'doc_ids': docids,
            'doc_model': self.model,
            'data': data['form'],
            'docs': docs,
            'time': time,
            'accounts': accounts_res,
            'print_journal': codes,
        }


class report_general_ledger_detail(models.AbstractModel):
    _inherit = "report.ac_account_thai.report_general_ledger"
    _name = "report.ac_account_thai.report_general_ledger_detail"

class report_general_ledger_summary(models.AbstractModel):
    _inherit = "report.ac_account_thai.report_general_ledger"
    _name = "report.ac_account_thai.report_general_ledger_summary"

class report_general_ledger_analytic(models.AbstractModel):
    _inherit = "report.ac_account_thai.report_general_ledger"
    _name = "report.ac_account_thai.report_general_ledger_analytic"


class xlsx_general_ledger(models.AbstractModel):
    _name = "report.ac_account_thai.xlsx_general_ledger"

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
        objs = self.env['account.report.general.ledger'].browse(docids)
        data['form'] = objs.read(['date_from', 'date_to', 'journal_ids', 'target_move'])[0]
        data['form'].update(objs.read(['initial_balance', 'sortby', 'display_account'])[0])
        data['form'].update(objs.read(['branch_id', 'filter_account', 'account_id_start', 'account_id_end', 'account_ids', 'analytic_account_id_start', 'analytic_account_id_end', 'analytic_tag_ids', 'print_type', 'output_type'])[0])
        data['form'].update(objs._set_contexts(data))
        if data['form'].get('initial_balance') and not data['form'].get('date_from'):
            raise UserError(_("You must define a Start Date"))
        used_context = objs._build_contexts(data)
        data['form']['used_context'] = dict(used_context, lang=objs.env.context.get('lang') or 'en_US')
        result = self.env['report.ac_account_thai.report_general_ledger'].get_report_values(docids, data)
        data.update(result)
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):

        sheet = workbook.add_worksheet() # self.get_report_name()
        workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)


        return workbook


class xlsx_general_ledger_detail(models.AbstractModel):
    _inherit = "report.ac_account_thai.xlsx_general_ledger"
    _name = "report.ac_account_thai.xlsx_general_ledger_detail"

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        sheet = workbook.add_worksheet() # self.get_report_name()
        workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

        sheet.set_column('A:A', 10)
        sheet.set_column('B:B', 5)
        sheet.set_column('C:D', 12)
        sheet.set_column('E:E', 15)
        sheet.set_column('F:F', 25)
        sheet.set_column('G:G', 20)
        sheet.set_column('H:J', 10)

        sheet.merge_range('A7:J7','General Ledger Detail', formats['title'])
        sdate = ' Start Date ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
        edate = ' End Date ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
        sheet.merge_range('A8:J8', sdate + edate, formats['hcenter'])

        row = 9
        if data['form']['branch_id']:
            sheet.merge_range('A'+str(row)+':E'+str(row), 'Branch : ' + data['form']['branch_id'][1], formats['hleft'])
            row += 1

        display_account = ''
        display_account = 'All accounts' if data['form']['display_account'] == 'all' else display_account
        display_account = 'With movements' if data['form']['display_account'] == 'movement' else display_account
        display_account = 'With balance not equal to zero' if data['form']['display_account'] == 'not_zero' else display_account
        sheet.merge_range('D'+str(row)+':E'+str(row), 'Display Account : ' + display_account, formats['hleft'])
        target_move = ''
        target_move = 'All Entries' if data['form']['target_move'] == 'all' else target_move
        target_move = 'All Posted Entries' if data['form']['target_move'] == 'posted' else target_move
        sheet.merge_range('F'+str(row)+':G'+str(row),'Target Moves : ' + target_move, formats['hleft'])
        sortby = ''
        sortby = 'Date' if data['form']['sortby'] == 'sort_date' else sortby
        sortby = 'Journal and Partner' if data['form']['sortby'] == 'sort_journal_partner' else sortby
        sheet.merge_range('H'+str(row)+':J'+str(row),'Sorted By : ' + sortby, formats['hright'])
        row += 1

        for account in data['accounts']:
            sheet.merge_range('A'+str(row)+':C'+str(row),'Journals : ' + account['code'] +' '+ account['name'], formats['hleft'])
            row += 1

            sheet.write('A'+str(row), 'Date', formats['tcenter'])
            sheet.write('B'+str(row), 'JRNL', formats['tcenter'])
            sheet.write('C'+str(row), 'Number', formats['tleft'])
            sheet.write('D'+str(row), 'Source Document', formats['tleft'])
            sheet.write('E'+str(row), 'Reference', formats['tleft'])
            sheet.write('F'+str(row), 'Description', formats['tleft'])
            sheet.write('G'+str(row), 'Contact', formats['tleft'])
            sheet.write('H'+str(row), 'Debit', formats['tright'])
            sheet.write('I'+str(row), 'Credit', formats['tright'])
            sheet.write('J'+str(row), 'Balance', formats['tright'])
            row += 1

            for line in account['move_lines']:
                date = time.strftime('%d/%m/%Y',time.strptime(line['ldate'],'%Y-%m-%d')) if line['ldate'] else ''
                sheet.write('A'+str(row), date, formats['center'])
                sheet.write('B'+str(row), line['lcode'], formats['center'])
                sheet.write('C'+str(row), line['move_name'], formats['left'])
                sheet.write('D'+str(row), line['origin'], formats['left'])
                sheet.write('E'+str(row), line['lref'], formats['left'])
                sheet.write('F'+str(row), line['lname'], formats['left'])
                sheet.write('G'+str(row), line['partner_name'], formats['left'])
                sheet.write('H'+str(row), line.get('debit'), formats['num'])
                sheet.write('I'+str(row), line.get('credit'), formats['num'])
                sheet.write('J'+str(row), line.get('balance'), formats['num'])
                row += 1

            sheet.write('H'+str(row), sum(line.get('debit') for line in account['move_lines'] if line['ldate']), formats['tnum'])
            sheet.write('I'+str(row), sum(line.get('credit') for line in account['move_lines'] if line['ldate']), formats['tnum'])
            sheet.write('J'+str(row), account['balance'], formats['tnum'])
            row += 1

        return workbook

class xlsx_general_ledger_summary(models.AbstractModel):
    _inherit = "report.ac_account_thai.xlsx_general_ledger"
    _name = "report.ac_account_thai.xlsx_general_ledger_summary"

    @api.multi
    def generate_xlsx_report(self, workbook, data):

        sheet = workbook.add_worksheet() # self.get_report_name()
        workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

        sheet.set_column('A:D', 10)
        sheet.set_column('E:G', 10)

        sheet.merge_range('A7:G7','General Ledger Summary', formats['title'])
        sdate = ' Start Date ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
        edate = ' End Date ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
        sheet.merge_range('A8:G8', sdate + edate, formats['hcenter'])

        row = 9
        if data['form']['branch_id']:
            sheet.merge_range('A'+str(row)+':G'+str(row), 'Branch : ' + data['form']['branch_id'][1], formats['hleft'])
            row += 1

        sheet.merge_range('A'+str(row)+':B'+str(row), 'Account Code', formats['tleft'])
        sheet.merge_range('C'+str(row)+':D'+str(row), 'Account Name', formats['tleft'])
        sheet.write('E'+str(row), 'Debit', formats['tright'])
        sheet.write('F'+str(row), 'Credit', formats['tright'])
        sheet.write('G'+str(row), 'Balance', formats['tright'])
        row += 1

        for account in data['accounts']:
            sheet.merge_range('A'+str(row)+':B'+str(row), account['code'], formats['left'])
            sheet.merge_range('C'+str(row)+':D'+str(row), account['name'], formats['left'])
            sheet.write('E'+str(row), account['debit'], formats['num'])
            sheet.write('F'+str(row), account['credit'], formats['num'])
            sheet.write('G'+str(row), account['balance'], formats['num'])
            row += 1

        sheet.merge_range('A'+str(row)+':D'+str(row), 'Total', formats['bright'])
        sheet.write('E'+str(row), sum(line.get('debit') for line in data['accounts']), formats['tnum'])
        sheet.write('F'+str(row), sum(line.get('credit') for line in data['accounts']), formats['tnum'])
        sheet.write('G'+str(row), sum(line.get('balance') for line in data['accounts']), formats['tnum'])

        return workbook

class xlsx_general_ledger_analytic(models.AbstractModel):
    _inherit = "report.ac_account_thai.xlsx_general_ledger"
    _name = "report.ac_account_thai.xlsx_general_ledger_analytic"

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        sheet = workbook.add_worksheet() # self.get_report_name()
        workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

        sheet.set_column('A:A', 10)
        sheet.set_column('B:B', 5)
        sheet.set_column('C:D', 12)
        sheet.set_column('E:E', 15)
        sheet.set_column('F:F', 25)
        sheet.set_column('G:G', 20)
        sheet.set_column('H:I', 12)
        sheet.set_column('J:L', 10)

        sheet.merge_range('A7:L7','General Ledger Analytic', formats['title'])
        sdate = ' Start Date ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
        edate = ' End Date ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
        sheet.merge_range('A8:L8', sdate + edate, formats['hcenter'])

        row = 9
        if data['form']['branch_id']:
            sheet.merge_range('A'+str(row)+':E'+str(row), 'Branch : ' + data['form']['branch_id'][1], formats['hleft'])
            row += 1

        display_account = ''
        display_account = 'All accounts' if data['form']['display_account'] == 'all' else display_account
        display_account = 'With movements' if data['form']['display_account'] == 'movement' else display_account
        display_account = 'With balance not equal to zero' if data['form']['display_account'] == 'not_zero' else display_account
        sheet.merge_range('D'+str(row)+':E'+str(row), 'Display Account : ' + display_account, formats['hleft'])
        target_move = ''
        target_move = 'All Entries' if data['form']['target_move'] == 'all' else target_move
        target_move = 'All Posted Entries' if data['form']['target_move'] == 'posted' else target_move
        sheet.merge_range('F'+str(row)+':G'+str(row),'Target Moves : ' + target_move, formats['hleft'])
        sortby = ''
        sortby = 'Date' if data['form']['sortby'] == 'sort_date' else sortby
        sortby = 'Journal and Partner' if data['form']['sortby'] == 'sort_journal_partner' else sortby
        sheet.merge_range('H'+str(row)+':J'+str(row),'Sorted By : ' + sortby, formats['hright'])
        row += 1

        for account in data['accounts']:
            sheet.merge_range('A'+str(row)+':C'+str(row),'Journals : ' + account['code'] +' '+ account['name'], formats['hleft'])
            row += 1

            sheet.write('A'+str(row), 'Date', formats['tcenter'])
            sheet.write('B'+str(row), 'JRNL', formats['tcenter'])
            sheet.write('C'+str(row), 'Number', formats['tleft'])
            sheet.write('D'+str(row), 'Source Document', formats['tleft'])
            sheet.write('E'+str(row), 'Reference', formats['tleft'])
            sheet.write('F'+str(row), 'Description', formats['tleft'])
            sheet.write('G'+str(row), 'Contact', formats['tleft'])
            sheet.write('H'+str(row), 'Analytic', formats['tleft'])
            sheet.write('I'+str(row), 'Tags', formats['tleft'])
            sheet.write('J'+str(row), 'Debit', formats['tright'])
            sheet.write('K'+str(row), 'Credit', formats['tright'])
            sheet.write('L'+str(row), 'Balance', formats['tright'])
            row += 1

            for line in account['move_lines']:
                date = time.strftime('%d/%m/%Y',time.strptime(line['ldate'],'%Y-%m-%d')) if line['ldate'] else ''
                sheet.write('A'+str(row), date, formats['center'])
                sheet.write('B'+str(row), line['lcode'], formats['center'])
                sheet.write('C'+str(row), line['move_name'], formats['left'])
                sheet.write('D'+str(row), line['origin'], formats['left'])
                sheet.write('E'+str(row), line['lref'], formats['left'])
                sheet.write('F'+str(row), line['lname'], formats['left'])
                sheet.write('G'+str(row), line['partner_name'], formats['left'])
                sheet.write('H'+str(row), line['analytic'] if line['analytic'] else '', formats['left'])
                tags = ', '.join([ lt or '' for lt in line['tags'] ]) if line['tags'] else ''
                sheet.write('I'+str(row), tags, formats['left'])
                sheet.write('J'+str(row), line.get('debit'), formats['num'])
                sheet.write('K'+str(row), line.get('credit'), formats['num'])
                sheet.write('L'+str(row), line.get('balance'), formats['num'])
                row += 1

            sheet.write('J'+str(row), sum(line.get('debit') for line in account['move_lines'] if line['ldate']), formats['tnum'])
            sheet.write('K'+str(row), sum(line.get('credit') for line in account['move_lines'] if line['ldate']), formats['tnum'])
            sheet.write('L'+str(row), account['balance'], formats['tnum'])
            row += 1

        return workbook
