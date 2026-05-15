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


class wizard_report_partner_card(models.TransientModel):
    _name = 'wizard.report.partner.card'

    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env['res.company']._company_default_get())
    branch_id = fields.Many2one('res.company', string='Branch')

    account_type = fields.Selection([('rec', 'Receivable Account'),('pay', 'Payable Account')], string='Partner', default='rec', required=True)
    target = fields.Selection([('post', 'All Posted Entries'),('all', 'All Entries')], string='Target Moves', default='post', required=True)
    order_by = fields.Selection([('code', 'Partner Code'),('name', 'Partner Name')], string='Order By', default='code', required=True)
    sort_by = fields.Selection([('date', 'Date'),('jrn', 'Journal')], string='Sort By', default='date', required=True)

    date_from = fields.Date('Star Date', required=True)
    date_to = fields.Date('End Date', required=True)

    partner_ids = fields.Many2many('res.partner', string='Partner')
    category_ids = fields.Many2many('res.partner.category', string='Category')

    print_type = fields.Selection([('dt', 'Detail'),('sum', 'Summary'),('card', 'Card')], string='Print Type', default='dt')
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
                result = self.env.ref('ac_account_thai.wizard_report_partner_card').report_action(self, data=data)
            if data['form']['output_type'] == 'xlsx':
                result = self.env.ref('ac_account_thai.wizard_xlsx_partner_card').report_action(self, data=data)
        return result


class report_partner_card(models.AbstractModel):
    _name = 'report.ac_account_thai.report_partner_card'

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        result = self.get_details(data['form'])
        data.update(result)
        return data

    @api.multi
    def get_details(self, data):
        company_id = branch_id = account_type = target = order_by = False

        if data['company_id']:
            company_id = data['company_id'][0]
        if data['branch_id']:
            branch_id = data['branch_id'][0]
        if data['account_type']:
            account_type = data['account_type']
        if data['target']:
            target = data['target']
        if data['order_by']:
            order_by = data['order_by']

        partner_ids = data['partner_ids']
        category_ids = data['category_ids']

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

        #filters.append(('full_reconcile_id','=',False))

        user_type_id = self.env['account.account.type']
        if account_type == 'pay':
            user_type_id = self.env['account.account.type'].search([('type','=','payable')])
        if account_type == 'rec':
            user_type_id = self.env['account.account.type'].search([('type','=','receivable')])
        if user_type_id:
            type_ids = [o.id for o in user_type_id]
            filters.append(('user_type_id','in',type_ids))

        filters_partner = partners = []
        if partner_ids:
            filters_partner.append(('id','in',partner_ids))
        if category_ids:
            filters_partner.append(('category_id','in',category_ids))
        obj_partner = self.env['res.partner'].search(filters_partner)
        obj_partner = [o for o in obj_partner if o.customer or o.supplier]
        if obj_partner and (partner_ids or category_ids):
            partners = [o.id for o in obj_partner]
            filters.append(('partner_id','in',partners))
        initial = {x: {} for x in obj_partner}
        #initial = {x: dict((fn, 0.0) for fn in ['credit', 'debit', 'balance']) for x in partner}

        before = self.env['account.move.line']
        if date_from:
            date_st = str(time.strptime(date_from,"%Y-%m-%d").tm_year) + '-01-01'
            # tm_year, tm_mon, tm_mday, tm_hour, tm_min, tm_sec, tm_wday, tm_yday, tm_isdst
            filter_bf = [o for o in filters]
            filter_bf.append(('date','>=',date_st))
            filter_bf.append(('date','<',date_from))
            before = before.search(filter_bf)

        if date_from:
            filters.append(('date','>=',date_from))
        if date_to:
            filters.append(('date','<=',date_to))

        docids = self.env['account.move.line'].search(filters, order="partner_id, date, move_id, journal_id")

        groups = {}
        for obj in obj_partner:
            initial[obj]['debit'] = sum(o.debit for o in before if o.partner_id.id == obj.id)
            initial[obj]['credit'] = sum(o.credit for o in before if o.partner_id.id == obj.id)
            initial[obj]['balance'] = sum(o.balance for o in before if o.partner_id.id == obj.id)
            line = {
                'count': 0 ,
                'debit': 0.0 ,
                'credit': 0.0 ,
                'balance': initial[obj]['balance'] ,
                'begin': initial[obj]['balance'] ,
                'lines': [] ,
                #'values': [initial[obj]] ,
                'values': [{
                    'date': '' ,
                    'move_id': ' Initial Balance' ,
                    'journal_id': '' ,
                    'account_id': '' ,
                    'origin': '' ,
                    'debit': initial[obj]['debit'] ,
                    'credit': initial[obj]['credit'] ,
                    'balance': initial[obj]['balance'] ,
                    'sort': 0 ,
                    }],
                }
            groups[obj] = line


        docids = sorted(docids, key=lambda o: [o.partner_id, o.date, o.move_id.name, 1 if o.debit >= o.credit else 2])
        #docids = sorted(docids, key=lambda o: [o.partner_id, o.date], reverse=True)
        #[(o.move_id.name, o.move_id.origin, o.invoice_id.state, o.invoice_id.type, o.invoice_id.number, o.payment_id.name) for o in docids]

        lines = []
        for obj in docids:
            key = obj.partner_id
            if key in groups:
                groups[key]['count'] += 1
                groups[key]['debit'] += obj.debit
                groups[key]['credit'] += obj.credit
                groups[key]['balance'] += obj.balance
                groups[key]['lines'].append(obj)
                info = []
                if obj.invoice_id and not obj.payment_id:
                    info = [o.name for o in obj.invoice_id.payment_ids]
                if obj.invoice_id and obj.payment_id:
                    info = [obj.invoice_id.number]
                values = {
                    'date': obj.date ,
                    'move_id': obj.move_id.name ,
                    'journal_id': obj.journal_id.display_name ,
                    'account_id': obj.account_id.code + ' ' + obj.account_id.name ,
                    'invoice_id': obj.invoice_id ,
                    'payment_id': obj.payment_id ,
                    'origin': obj.move_id.origin ,
                    'info': info ,
                    'debit': obj.debit ,
                    'credit': obj.credit ,
                    'balance': groups[key]['balance'] ,
                    'sort': 1 if obj.debit >= obj.credit else 2 ,
                    }
                groups[key]['values'].append(values)
                #continue

        for o in groups:
            if groups[o]['values'][0]['debit'] == 0 and groups[o]['values'][0]['credit'] == 0 and groups[o]['values'][0]['balance'] == 0:
                if groups[o]['count'] == 0:
                    continue
                else:
                    groups[o]['values'].pop(0)

            category = o.category_id[0] if len(o.category_id) > 1 else o.category_id
            lines.append({
                'partner_id': o ,
                'code': o.ref if o.ref else '' ,
                'name': o.name if o.name else '' ,
                'category_id': category ,
                'count': groups[o]['count'] ,
                'debit': groups[o]['debit'] ,
                'credit': groups[o]['credit'] ,
                'balance': groups[o]['balance'] ,
                'begin': groups[o]['begin'] ,
                'lines': groups[o]['lines'] ,
                'values': groups[o]['values'] ,
                })

        if order_by == 'code':
            get = itemgetter('code','name')
            lines.sort(key = get)
        if order_by == 'name':
            get = itemgetter('name','code')
            lines.sort(key = get)

        result = {'data': data, 'docids': docids, 'lines': lines, }
        return result


class xlsx_partner_card(models.AbstractModel):
    _name = 'report.ac_account_thai.xlsx_partner_card'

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
        objs = self.env['wizard.report.partner.card'].browse(docids)
        data['form'] = objs.read(['company_id', 'branch_id', 'account_type', 'date_from', 'date_to', 'partner_ids', 'category_ids', 'target', 'order_by', 'print_type', 'output_type'])[0]
        result = self.env['report.ac_account_thai.report_partner_card'].get_details(data['form'])
        data.update({'docids':result['docids'],'lines':result['lines'],})
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        docids = data['docids']
        lines = data['lines']

        for sub in lines:
            sheet = workbook.add_worksheet(sub.get('partner_id').ref if sub.get('partner_id') else '')
            workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

            sheet.set_column('A:A', 10)
            sheet.set_column('B:C', 20)
            sheet.set_column('D:F', 10)
            sheet.set_column('G:G', 20)

            sheet.merge_range('A7:G7', 'Partner Balance Detail', formats['title'])
            sdate = ' วันที่เริ่มต้น ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
            edate = ' วันที่สิ้นสุด ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
            sheet.merge_range('A8:G8', sdate + edate, formats['hcenter'])

            row = 9
            if data['form']['branch_id']:
                sheet.merge_range('A'+str(row)+':C'+str(row), ' สาขา : ' + data['form']['branch_id'][1], formats['hleft'])
                row += 1

            account_type = ''
            account_type = 'All Account' if data['form']['account_type'] == 'all' else account_type
            account_type = 'Receivable Account' if data['form']['account_type'] == 'rec' else account_type
            account_type = 'Payable Account' if data['form']['account_type'] == 'pay' else account_type
            sheet.merge_range('A'+str(row)+':B'+str(row), ' ประเภทคู่ค้า : ' + account_type, formats['hleft'])
            target = ''
            target = 'All Posted Entries' if data['form']['target'] == 'post' else target
            target = 'All Entries' if data['form']['target'] == 'all' else target
            sheet.merge_range('C'+str(row)+':D'+str(row), ' แสดงผล : ' + target, formats['hleft'])
            order_by = ''
            order_by = 'Partner Code' if data['form']['order_by'] == 'code' else order_by
            order_by = 'Partner Name' if data['form']['order_by'] == 'name' else order_by
            sheet.merge_range('F'+str(row)+':G'+str(row), 'เรียงลำดับ : ' + order_by, formats['hright'])
            row += 1

            partner = ''
            partner += '['+ sub.get('partner_id').ref +'] ' if sub.get('partner_id').ref else ''
            partner += sub.get('partner_id').name
            sheet.merge_range('A'+str(row)+':C'+str(row), ' ชื่อบัญชี : ' + partner, formats['hleft'])
            row += 1

            sheet.write('A'+str(row), 'วันที่', formats['tcenter'])
            sheet.write('B'+str(row), 'เลขที่เอกสาร', formats['tleft'])
            sheet.write('C'+str(row), 'เอกสารอ้างอิง', formats['tleft'])
            sheet.write('D'+str(row), 'เดบิต', formats['tright'])
            sheet.write('E'+str(row), 'เครดิต', formats['tright'])
            sheet.write('F'+str(row), 'คงเหลือ', formats['tright'])
            sheet.write('G'+str(row), 'Info(ref)', formats['tleft'])
            row += 1

            for line in sub.get('values'):
                date = time.strftime('%d/%m/%Y',time.strptime(line.get('date'),'%Y-%m-%d')) if line.get('date') else ''
                sheet.write('A'+str(row), date, formats['date'])
                sheet.write('B'+str(row), line.get('move_id'), formats['left'])
                sheet.write('C'+str(row), line.get('origin'), formats['left'])
                sheet.write('D'+str(row), line.get('debit'), formats['num'])
                sheet.write('E'+str(row), line.get('credit'), formats['num'])
                sheet.write('F'+str(row), line.get('balance'), formats['num'])
                sheet.write('G'+str(row), ', '.join([lt or '' for lt in line.get('info')] if line.get('info') else ''), formats['left'])
                row += 1

            sheet.write('C'+str(row), 'รวม', formats['bright'])
            begin = sub.get('begin')
            debit = sum(line.get('debit') for line in sub.get('values') if line.get('date'))
            credit = sum(line.get('credit') for line in sub.get('values') if line.get('date'))
            sheet.write('D'+str(row), debit, formats['tnum'])
            sheet.write('E'+str(row), credit, formats['tnum'])
            sheet.write('F'+str(row), begin + (debit - credit), formats['tnum'])

        return workbook

