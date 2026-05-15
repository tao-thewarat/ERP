# -*- encoding: utf-8 -*-

from odoo import api, fields, models, tools, _
from odoo.tools.safe_eval import safe_eval
from odoo.exceptions import UserError
from datetime import timedelta
from datetime import datetime
from dateutil.relativedelta import relativedelta
from operator import itemgetter
import pytz
import logging
import time
from io import BytesIO
import xlsxwriter


class wizard_report_partner_aged(models.TransientModel):
    _name = 'wizard.report.partner_aged'

    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env['res.company']._company_default_get())
    branch_id = fields.Many2one('res.company', string='Branch')
    invoice_type = fields.Selection([('rec', 'Receivable'),('pay', 'Payable')], string='Type', default='rec', required=True)

    date_from = fields.Date('Star Date')
    date_to = fields.Date('End Date', required=True)

    date_compute = fields.Date('Compute Date', required=True)
    type_compute = fields.Selection([('due', 'Invoice Due Date'),('bill', 'Bill Issue Due Date')], string='Compute Type', default='due', required=True)
    range = fields.Integer('Range', default=30, required=True)

    aging_type = fields.Selection([('aging', 'Invoice Aging'),('over', 'Over Due')], string='Aging Type', default='aging', required=True)

    partner_ids = fields.Many2many('res.partner', string='Partner')
    category_ids = fields.Many2many('res.partner.category', string='Category')

    #print_type = fields.Selection([('dt', 'Detail'),('sum', 'Summary')], string='Print Type', default='dt')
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
                result = self.env.ref('ac_account_thai.wizard_report_partner_aged').report_action(self, data=data)
            if data['form']['output_type'] == 'xlsx':
                result = self.env.ref('ac_account_thai.wizard_xlsx_partner_aged').report_action(self, data=data)
        return result


class report_partner_aged(models.AbstractModel):
    _name = 'report.ac_account_thai.report_partner_aged'

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        result = self.get_details(data['form'])
        data.update(result)
        return data

    @api.multi
    def get_details(self, data):
        company_id = branch_id = False
        if data['company_id']:
            company_id = data['company_id'][0]
        if data['branch_id']:
            branch_id = data['branch_id'][0]

        date_from = data['date_from']
        date_to = data['date_to']

        invoice_type = data['invoice_type']
        type_compute = data['type_compute']
        date_compute = data['date_compute']
        ranges = abs(data['range'])
        aging_type = data['aging_type']
        partner_ids = data['partner_ids']
        category_ids = data['category_ids']

        filters = []
        if company_id:
            filters.append(('company_id','=',company_id))
        if branch_id:
            filters.append(('branch_id','=',branch_id))
        if date_from:
            filters.append(('date_invoice','>=',date_from))
        if date_to:
            filters.append(('date_invoice','<=',date_to))

        if invoice_type == 'rec':
            filters.append(('type','=','out_invoice'))
        if invoice_type == 'pay':
            filters.append(('type','=','in_invoice'))

        #if date_compute:
            #filters.append(('date_due','>=',date_compute))

        filters_partner = []
        if partner_ids:
            filters_partner.append(('id','in',partner_ids))
        if category_ids:
            filters_partner.append(('category_id','in',category_ids))

        obj_partner = self.env['res.partner'].search(filters_partner, order='ref, name')
        obj_partner = [o for o in obj_partner if o.customer or o.supplier]
        if obj_partner:
            partners = [o.id for o in obj_partner]
            filters.append(('partner_id','in',partners))
        groups = {x: {'count':0,'lines':[],'values':[]} for x in obj_partner}
        #groups = {x: {} for x in obj_partner}

        filters.append(('state','in',['open']))
        filters.append(('reconciled','=',False))

        docids = self.env['account.invoice'].search(filters, order='partner_id, date_invoice, number, date_due')

        ranges_int = []
        ranges_str = []
        num = 0
        for n in [1,2,3,4,5]:
            if n < 5:
                ranges_str.append(str(num+1) +'-'+ str(num+ranges))
                ranges_int.append([num, num + ranges, n-1])
            else:
                ranges_str.append('+'+ str(num))
                ranges_int.append([num, -1, n-1])
            num += ranges
        data.update({
            'range1':ranges_str[0]+' วัน',
            'range2':ranges_str[1]+' วัน',
            'range3':ranges_str[2]+' วัน',
            'range4':ranges_str[3]+' วัน',
            'range5':ranges_str[4]+' วัน',
            })


        for obj in docids:
            key = obj.partner_id
            if key in groups:
                aged_now = aged_due = 0
                date_tmp = False
                if obj.date_invoice:
                    aged_now = (datetime.strptime(date_compute,'%Y-%m-%d') - datetime.strptime(obj.date_invoice,'%Y-%m-%d')).days
                #if obj.date_due:
                    #aged_due = (datetime.strptime(date_compute,'%Y-%m-%d') - datetime.strptime(obj.date_due,'%Y-%m-%d')).days
                if type_compute == 'due':
                    if obj.date_due:
                        date_tmp = obj.date_due
                if type_compute == 'bill':
                    if obj.date_due_bill_issue:
                        date_tmp = obj.date_due_bill_issue
                    elif obj.date_due:
                        date_tmp = obj.date_due
                if date_tmp:
                    aged_due = (datetime.strptime(date_compute,'%Y-%m-%d') - datetime.strptime(date_tmp,'%Y-%m-%d')).days

                if aging_type == 'aging' and not(aged_due <= 0 and date_tmp):
                    continue
                if aging_type == 'over' and not(aged_due > 0 or not date_tmp):
                    continue

                groups[key]['count'] += 1
                col = [0.0, 0.0, 0.0, 0.0, 0.0]
                num = 0
                for arr in ranges_int:
                    if aged_now > arr[0] and (aged_now <= arr[1] or arr[1] < 0):
                        col[arr[2]] = obj.residual_company_signed
                        num = (arr[2] +1)

                down = over = 0.0
                if aged_due <= 0 and obj.date_due:
                    down = obj.residual_company_signed
                if aged_due > 0 or not obj.date_due:
                    over = obj.residual_company_signed
                values = {
                    'number': obj.number ,
                    'date_invoice': obj.date_invoice ,
                    'date_due': obj.date_due ,
                    'date_due_bill_issue': obj.date_due_bill_issue ,
                    'date_tmp': date_tmp ,
                    'payment_term_id': obj.payment_term_id ,
                    'origin': obj.origin ,
                    'type': obj.type ,
                    'state': obj.state ,
                    'amount_total': obj.amount_total_company_signed ,
                    'residual': obj.residual_company_signed ,
                    'reconciled': obj.reconciled ,
                    'down': down ,
                    'over': over ,
                    'aged_now': aged_now ,
                    'aged_over': aged_due ,
                    'range1': col[0] ,
                    'range2': col[1] ,
                    'range3': col[2] ,
                    'range4': col[3] ,
                    'range5': col[4] ,
                    'column': num ,
                    #'': obj. ,
                    }
                groups[key]['values'].append(values)
                #groups[key]['lines'].append(obj)

        lines = []
        for o in groups:
            lines.append({
                'partner_id': o ,
                'code': o.ref if o.ref else '' ,
                'name': o.name if o.name else '' ,
                'payment_term_id': o.property_payment_term_id ,
                'count': groups[o]['count'],
                'values': groups[o]['values'],
                #'lines': groups[o]['lines'],
                })

        get = itemgetter('code','name')
        lines.sort(key = get)


        result = {'data': data, 'docids': docids, 'lines': lines,}
        return result


class xlsx_partner_aged(models.AbstractModel):
    _name = 'report.ac_account_thai.xlsx_partner_aged'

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
        objs = self.env['wizard.report.partner_aged'].browse(docids)
        data['form'] = objs.read(['company_id', 'branch_id', 'invoice_type', 'date_from', 'date_to', 'date_compute', 'range', 'aging_type', 'partner_ids', 'category_ids', 'output_type'])[0]
        result = self.env['report.ac_account_thai.report_partner_aged'].get_details(data['form'])
        data.update({'docids':result['docids'],'lines':result['lines'],})
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        docids = data['docids']
        lines = data['lines']

        sheet = workbook.add_worksheet() # self.get_report_name()
        workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

        sheet.set_column('A:A', 10)
        sheet.set_column('B:B', 12)
        sheet.set_column('C:M', 10)

        sheet.merge_range('A7:M7','Partner Aged Report', formats['title'])
        cdate = 'Compute Date ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_compute'],'%Y-%m-%d')) if data['form']['date_compute'] else ''
        sheet.merge_range('A8:M8', cdate, formats['hcenter'])

        row = 9
        if data['form']['branch_id']:
            sheet.merge_range('A'+str(row)+':E'+str(row), 'สาขา : ' + data['form']['branch_id'][1], formats['hleft'])
            row += 1

        sdate = ' วันที่เริ่มต้น ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
        edate = ' วันที่สิ้นสุด ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
        sheet.merge_range('A'+str(row)+':D'+str(row), sdate + edate, formats['hleft'])
        invoice_type = ''
        invoice_type = 'Receivable' if data['form']['invoice_type'] == 'rec' else invoice_type
        invoice_type = 'Payable' if data['form']['invoice_type'] == 'pay' else invoice_type
        sheet.merge_range('E'+str(row)+':G'+str(row), 'ประเภทคู่ค้า : ' + invoice_type, formats['hleft'])
        aging_type = ''
        aging_type = 'Invoice Aging' if data['form']['aging_type'] == 'aging' else aging_type
        aging_type = 'Over Due' if data['form']['aging_type'] == 'over' else aging_type
        sheet.merge_range('K'+str(row)+':M'+str(row), 'ประเภท : ' + aging_type, formats['hleft'])
        row += 1

        sheet.write('A'+str(row), 'วันที่', formats['tcenter'])
        sheet.write('B'+str(row), 'รายละเอียด', formats['tcenter'])
        sheet.write('C'+str(row), 'วันครบกำหนด', formats['tcenter'])
        sheet.write('D'+str(row), 'อายุหนี้(วัน)', formats['tcenter'])
        sheet.write('E'+str(row), 'เกินกำหนด(วัน)', formats['tcenter'])
        sheet.write('F'+str(row), 'จำนวนเงิน', formats['tcenter'])
        sheet.write('G'+str(row), 'ยังไม่ครบกำหนด', formats['tcenter'])
        sheet.write('H'+str(row), 'ยอดคงค้าง', formats['tcenter'])
        sheet.write('I'+str(row), data['form']['range1'], formats['tcenter'])
        sheet.write('J'+str(row), data['form']['range2'], formats['tcenter'])
        sheet.write('K'+str(row), data['form']['range3'], formats['tcenter'])
        sheet.write('L'+str(row), data['form']['range4'], formats['tcenter'])
        sheet.write('M'+str(row), data['form']['range5'], formats['tcenter'])
        row += 1

        for sub in lines:
            if sub.get('count') > 0:
                partner = ''
                partner += '[' + sub.get('partner_id').ref + ']' if sub.get('partner_id').ref else ''
                partner += sub.get('partner_id').name if sub.get('partner_id').name else ''
                sheet.merge_range('A'+str(row)+':C'+str(row), partner, formats['bleft'])
                sheet.merge_range('D'+str(row)+':F'+str(row), 'เครดิตเทอม : ' + (sub.get('payment_term_id').name if sub.get('payment_term_id') else ''), formats['bleft'])
                row += 1

                for line in sub.get('values'):
                    idate = time.strftime('%d/%m/%Y',time.strptime(line.get('date_invoice'),'%Y-%m-%d')) if line.get('date_invoice') else ''
                    sheet.write('A'+str(row), idate, formats['date'])
                    sheet.write('B'+str(row), line.get('number'), formats['left'])
                    ddate = time.strftime('%d/%m/%Y',time.strptime(line.get('date_due'),'%Y-%m-%d')) if line.get('date_due') else ''
                    sheet.write('C'+str(row), ddate, formats['date'])
                    sheet.write('D'+str(row), line.get('aged_now'), formats['center'])
                    sheet.write('E'+str(row), line.get('aged_over'), formats['center'])
                    sheet.write('F'+str(row), line.get('residual'), formats['num'])
                    sheet.write('G'+str(row), line.get('down'), formats['num'])
                    sheet.write('H'+str(row), line.get('over'), formats['num'])
                    sheet.write('I'+str(row), line.get('range1'), formats['num'])
                    sheet.write('J'+str(row), line.get('range2'), formats['num'])
                    sheet.write('K'+str(row), line.get('range3'), formats['num'])
                    sheet.write('L'+str(row), line.get('range4'), formats['num'])
                    sheet.write('M'+str(row), line.get('range5'), formats['num'])
                    row += 1

                sheet.merge_range('B'+str(row)+':C'+str(row), 'จำนวน  ' + str(sub.get('count')) + ' รายการ', formats['bleft'])
                sheet.merge_range('D'+str(row)+':E'+str(row), 'ยอดรวม', formats['bright'])
                sheet.write('F'+str(row), sum(line.get('residual') for line in sub.get('values')), formats['tnum'])
                sheet.write('G'+str(row), sum(line.get('down') for line in sub.get('values')), formats['tnum'])
                sheet.write('H'+str(row), sum(line.get('over') for line in sub.get('values')), formats['tnum'])
                sheet.write('I'+str(row), sum(line.get('range1') for line in sub.get('values')), formats['tnum'])
                sheet.write('J'+str(row), sum(line.get('range2') for line in sub.get('values')), formats['tnum'])
                sheet.write('K'+str(row), sum(line.get('range3') for line in sub.get('values')), formats['tnum'])
                sheet.write('L'+str(row), sum(line.get('range4') for line in sub.get('values')), formats['tnum'])
                sheet.write('M'+str(row), sum(line.get('range5') for line in sub.get('values')), formats['tnum'])
                row += 1

        row += 1
        sheet.merge_range('B'+str(row)+':C'+str(row), 'จำนวนทั้งหมด  ' + str(sum(sub.get('count') for sub in lines)) + ' รายการ', formats['bleft'])
        sheet.merge_range('D'+str(row)+':E'+str(row), 'ยอดรวมทั้งหมด', formats['bright'])
        sheet.write('F'+str(row), sum([sum(line.get('residual') for line in sub.get('values')) for sub in lines]), formats['tnum'])
        sheet.write('G'+str(row), sum([sum(line.get('down') for line in sub.get('values')) for sub in lines]), formats['tnum'])
        sheet.write('H'+str(row), sum([sum(line.get('over') for line in sub.get('values')) for sub in lines]), formats['tnum'])
        sheet.write('I'+str(row), sum([sum(line.get('range1') for line in sub.get('values')) for sub in lines]), formats['tnum'])
        sheet.write('J'+str(row), sum([sum(line.get('range2') for line in sub.get('values')) for sub in lines]), formats['tnum'])
        sheet.write('K'+str(row), sum([sum(line.get('range3') for line in sub.get('values')) for sub in lines]), formats['tnum'])
        sheet.write('L'+str(row), sum([sum(line.get('range4') for line in sub.get('values')) for sub in lines]), formats['tnum'])
        sheet.write('M'+str(row), sum([sum(line.get('range5') for line in sub.get('values')) for sub in lines]), formats['tnum'])




        return workbook
