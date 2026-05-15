# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError
import time
from io import BytesIO
import xlsxwriter


class wizard_report_tax(models.TransientModel):
    _name = 'wizard.report.tax'

    branch_id = fields.Many2one('res.company', string='Branch')
    date_from = fields.Date('Star Date')
    date_to = fields.Date('End Date')
    print_type = fields.Selection([('dt', 'Detail'),('sum', 'Summary')], string='Print Type', default='dt')
    output_type = fields.Selection([('pdf', 'PDF'),('xlsx', 'Excel')], string='Output Type', default='pdf', required=True)

    @api.multi
    def generate_report(self):
        self.ensure_one()
        data = {}
        data['ids'] = self.env.context.get('active_ids', [])
        data['model'] = self.env.context.get('active_model', 'ir.ui.menu')
        data['form'] = self.read(['date_from', 'date_to', 'branch_id', 'output_type'])[0]
        result = {}
        if data['form']:
            if data['form']['output_type'] == 'pdf':
                result = self.env.ref('ac_account_thai.wizard_report_tax').report_action(self, data=data)
            if data['form']['output_type'] == 'xlsx':
                result = self.env.ref('ac_account_thai.wizard_xlsx_tax').report_action(self, data=data)
        return result


class report_tax(models.AbstractModel):
    #_inherit = 'report.account.report_tax'
    _name = 'report.ac_account_thai.report_tax'

    @api.multi
    def get_report_values(self, docids, data=None):
        if not data.get('form'):
            raise UserError(_("Form content is missing, this report cannot be printed."))

        result = self.get_data(data['form'])
        data.update(result)
        return data

    @api.multi
    def get_data(self, data):
        branch_id = data['branch_id'][0] if data['branch_id'] else False

        date_from = data['date_from'] or False
        date_to = data['date_to'] or False

        filters = []
        if branch_id:
            filters.append(('branch_id','=',branch_id))
        if date_from:
            filters.append(('date','>=',date_from))
        if date_to:
            filters.append(('date','<=',date_to))

        filters.append(('state','=','open'))
        filters.append(('tax_group','=','vat'))
        filters.append(('move_id','!=',False))
        #filters.append(('type_tax_use','=','purchase'))
        #filters.append(('type_tax_use','=','sale'))

        docids = self.env['account.tax.line'].search(filters, order="type_tax_use, tax_id, date")

        group = {}
        # [(o.id, o.company_id, o.branch_id, o.tax_id, o.type_tax_use) for o in docids]
        for obj in docids:
            key = obj.type_tax_use, obj.tax_id
            if key in group:
                group[key]['base'] += obj.base
                group[key]['amount'] += obj.amount
                group[key]['count'] += 1
            else:
                group[key] = {
                    'tax_id': obj.tax_id ,
                    'base': obj.base ,
                    'amount': obj.amount ,
                    'count': 1 ,
                }

        lines = []
        for o in group:
            line = {
                'group': o[0] ,
                'tax_id': group[o]['tax_id'] ,
                'base': group[o]['base'] ,
                'amount': group[o]['amount'] ,
                'count': group[o]['count'] ,
                }
            lines.append(line)


        result = {'data': data, 'docids': docids, 'lines': lines, }
        return result


class xlsx_tax(models.AbstractModel):
    _name = 'report.ac_account_thai.xlsx_tax'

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
        objs = self.env['wizard.report.tax'].browse(docids)
        data['form'] = objs.read(['date_from', 'date_to', 'branch_id', 'output_type'])[0]
        result = self.env['report.ac_account_thai.report_tax'].get_data(data['form'])
        data.update({'docids':result['docids'],'lines':result['lines'],})
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        docids = data['docids']
        lines = data['lines']

        sheet = workbook.add_worksheet() # self.get_report_name()
        workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

        sheet.set_column('A:B', 15)
        sheet.set_column('C:D', 20)

        sheet.merge_range('A7:D7','Tax Report', formats['title'])
        sdate = ' From ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
        edate = ' To ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
        sheet.merge_range('A8:D8', sdate + edate, formats['hcenter'])

        row = 9
        if data['form']['branch_id']:
            sheet.merge_range('A'+str(row)+':D'+str(row), 'สาขา : ' + data['form']['branch_id'][1], formats['hleft'])
            row += 1

        row += 1
        sheet.merge_range('A'+str(row)+':B'+str(row), 'Sale', formats['tleft'])
        sheet.write('C'+str(row), 'Base Amount', formats['tright'])
        sheet.write('D'+str(row), 'Tax Amount', formats['tright'])
        row += 1
        for line in [line for line in lines if line.get('group') == 'sale']:
            sheet.merge_range('A'+str(row)+':B'+str(row), line.get('tax_id').name, formats['left'])
            sheet.write('C'+str(row), line.get('base'), formats['num'])
            sheet.write('D'+str(row), line.get('amount'), formats['num'])
            row += 1


        row += 1
        sheet.merge_range('A'+str(row)+':B'+str(row), 'Purchase', formats['tleft'])
        sheet.write('C'+str(row), 'Base Amount', formats['tright'])
        sheet.write('D'+str(row), 'Tax Amount', formats['tright'])
        row += 1
        for line in [line for line in lines if line.get('group') == 'purchase']:
            sheet.merge_range('A'+str(row)+':B'+str(row), line.get('tax_id').name, formats['left'])
            sheet.write('C'+str(row), line.get('base'), formats['num'])
            sheet.write('D'+str(row), line.get('amount'), formats['num'])
            row += 1



        return workbook

