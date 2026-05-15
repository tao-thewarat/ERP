# -*- coding: utf-8 -*-

import time
from datetime import datetime
from dateutil.relativedelta import relativedelta
from odoo import api, fields, models, _
from odoo.exceptions import UserError
from io import BytesIO
import xlsxwriter


class AccountAgedTrialBalance(models.TransientModel):
    _inherit = 'account.aged.trial.balance'
    #_inherit = 'account.common.partner.report'
    #_name = 'account.aged.trial.balance'

    output_type = fields.Selection([('pdf', 'PDF'),('xlsx', 'Excel')], string='Output Type', default='pdf', required=True)

    def _print_report(self, data):
        res = {}
        data = self.pre_print_report(data)
        data['form'].update(self.read(['period_length', 'output_type'])[0])
        period_length = data['form']['period_length']
        if period_length<=0:
            raise UserError(_('You must set a period length greater than 0.'))
        if not data['form']['date_from']:
            raise UserError(_('You must set a start date.'))

        start = datetime.strptime(data['form']['date_from'], "%Y-%m-%d")

        for i in range(5)[::-1]:
            stop = start - relativedelta(days=period_length - 1)
            res[str(i)] = {
                'name': (i!=0 and (str((5-(i+1)) * period_length) + '-' + str((5-i) * period_length)) or ('+'+str(4 * period_length))),
                'stop': start.strftime('%Y-%m-%d'),
                'start': (i!=0 and stop.strftime('%Y-%m-%d') or False),
            }
            start = stop - relativedelta(days=1)
        data['form'].update(res)
        #return self.env.ref('account.action_report_aged_partner_balance').with_context(landscape=True).report_action(self, data=data)
        result = {}
        if data['form']:
            if data['form']['output_type'] == 'pdf':
                result = self.env.ref('ac_account_thai.action_report_aged_partner_balance').with_context(landscape=True).report_action(self, data=data)
            if data['form']['output_type'] == 'xlsx':
                result = self.env.ref('ac_account_thai.action_xlsx_aged_partner_balance').with_context(landscape=True).report_action(self, data=data)
        return result


class report_agedpartnerbalance(models.AbstractModel):
    _inherit = 'report.account.report_agedpartnerbalance'
    _name = 'report.ac_account_thai.report_agedpartnerbalance'

    @api.model
    def get_report_values(self, docids, data=None):
        if not data.get('form') or not self.env.context.get('active_model'): # or not self.env.context.get('active_id'):
            raise UserError(_("Form content is missing, this report cannot be printed."))

        total = []
        model = self.env.context.get('active_model')
        docs = self.env[model].browse(docids)
        #docs = self.env[model].browse(self.env.context.get('active_id'))

        target_move = data['form'].get('target_move', 'all')
        date_from = data['form'].get('date_from', time.strftime('%Y-%m-%d'))

        if data['form']['result_selection'] == 'customer':
            account_type = ['receivable']
        elif data['form']['result_selection'] == 'supplier':
            account_type = ['payable']
        else:
            account_type = ['payable', 'receivable']

        movelines, total, dummy = self._get_partner_move_lines(account_type, date_from, target_move, data['form']['period_length'])

        return {
            'doc_ids': self.ids,
            'doc_model': model,
            'data': data['form'],
            'docs': docs,
            'time': time,
            'get_partner_lines': movelines,
            'get_direction': total,
            }


class xlsx_agedpartnerbalance(models.AbstractModel):
    _name = 'report.ac_account_thai.xlsx_agedpartnerbalance'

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
        objs = self.env['account.aged.trial.balance'].browse(docids)
        data['form'] = objs.read()[0]
        used_context = objs._build_contexts(data)
        data['form']['used_context'] = dict(used_context, lang=objs.env.context.get('lang') or 'en_US')
        res = {}
        start = datetime.strptime(data['form']['date_from'], "%Y-%m-%d")
        period_length = data['form']['period_length']
        for i in range(5)[::-1]:
            stop = start - relativedelta(days=period_length - 1)
            res[str(i)] = {
                'name': (i!=0 and (str((5-(i+1)) * period_length) + '-' + str((5-i) * period_length)) or ('+'+str(4 * period_length))),
                'stop': start.strftime('%Y-%m-%d'),
                'start': (i!=0 and stop.strftime('%Y-%m-%d') or False),
                }
            start = stop - relativedelta(days=1)
        data['form'].update(res)
        result = self.env['report.ac_account_thai.report_agedpartnerbalance'].get_report_values(docids, data)
        data.update(result)
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):

        sheet = workbook.add_worksheet()
        workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

        sheet.set_column('A:B', 15)
        sheet.set_column('C:I', 10)

        sheet.merge_range('A7:I7','Aged Partner Balance', formats['title'])
        sdate = ' Start Date ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
        edate = ' End Date ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
        sheet.merge_range('A8:I8', sdate + edate, formats['hcenter'])

        row = 9
        sheet.merge_range('A'+str(row)+':C'+str(row), 'Period Length (days) : ' + str(data['form']['period_length']), formats['hleft'])
        selection = ''
        selection = 'Receivable Accounts' if data['form']['result_selection'] == 'customer' else selection
        selection = 'Payable Accounts' if data['form']['result_selection'] == 'supplier' else selection
        selection = 'Receivable and Payable Accounts' if data['form']['result_selection'] == 'customer_supplier' else selection
        sheet.merge_range('D'+str(row)+':F'+str(row), "Partner's : " + selection, formats['hright'])
        target_move = ''
        target_move = 'All Entries' if data['form']['target_move'] == 'all' else target_move
        target_move = 'All Posted Entries' if data['form']['target_move'] == 'posted' else target_move
        sheet.merge_range('G'+str(row)+':I'+str(row), 'Target Moves : ' + target_move, formats['hright'])
        row += 1

        sheet.merge_range('A'+str(row)+':B'+str(row), 'Partners', formats['tleft'])
        sheet.write('C'+str(row), 'Not due', formats['tright'])
        sheet.write('D'+str(row), data['form']['4']['name'], formats['tright'])
        sheet.write('E'+str(row), data['form']['3']['name'], formats['tright'])
        sheet.write('F'+str(row), data['form']['2']['name'], formats['tright'])
        sheet.write('G'+str(row), data['form']['1']['name'], formats['tright'])
        sheet.write('H'+str(row), data['form']['0']['name'], formats['tright'])
        sheet.write('I'+str(row), 'Total', formats['tright'])
        row += 1

        for partner in data['get_partner_lines']:
            sheet.merge_range('A'+str(row)+':B'+str(row), partner['name'], formats['left'])
            sheet.write('C'+str(row), partner['direction'], formats['num'])
            sheet.write('D'+str(row), partner['4'], formats['num'])
            sheet.write('E'+str(row), partner['3'], formats['num'])
            sheet.write('F'+str(row), partner['2'], formats['num'])
            sheet.write('G'+str(row), partner['1'], formats['num'])
            sheet.write('H'+str(row), partner['0'], formats['num'])
            sheet.write('I'+str(row), partner['total'], formats['num'])
            row += 1

        get_direction = data['get_direction']
        sheet.merge_range('A'+str(row)+':B'+str(row), 'Account Total', formats['bright'])
        sheet.write('C'+str(row), get_direction[6], formats['tnum'])
        sheet.write('D'+str(row), get_direction[4], formats['tnum'])
        sheet.write('E'+str(row), get_direction[3], formats['tnum'])
        sheet.write('F'+str(row), get_direction[2], formats['tnum'])
        sheet.write('G'+str(row), get_direction[1], formats['tnum'])
        sheet.write('H'+str(row), get_direction[0], formats['tnum'])
        sheet.write('I'+str(row), get_direction[5], formats['tnum'])


        return workbook
