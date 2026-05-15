# -*- encoding: utf-8 -*-

from odoo import api, fields, models, tools, _
from odoo.tools.safe_eval import safe_eval
from odoo.exceptions import UserError
from datetime import datetime, timedelta
from operator import itemgetter
from dateutil.relativedelta import relativedelta
import pytz
import logging
import time
from io import BytesIO
import xlsxwriter
from pprint import pprint as pp



class wizard_report_partner_balance(models.TransientModel):
    _name = 'wizard.report.partner.balance'

    @api.multi
    def _get_date_start(self):
        date_start = datetime.now() + relativedelta(day=1)
        date_end = datetime.now() + relativedelta(months=+1,day=1,days=-1)
        return date_start

    @api.multi
    def _get_date_end(self):
        date_start = datetime.now() + relativedelta(day=1)
        date_end = datetime.now() + relativedelta(months=+1,day=1,days=-1)
        return date_end

    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env['res.company']._company_default_get())
    branch_id = fields.Many2one('res.company', string='Branch')

    account_type = fields.Selection([('all' ,'All Account'),('rec', 'Receivable Account'),('pay', 'Payable Account')], string='Partner', default='all', required=True)
    target = fields.Selection([('post', 'All Posted Entries'),('all', 'All Entries')], string='Target Moves', default='post', required=True)
    order_by = fields.Selection([('code', 'Partner Code'),('name', 'Partner Name')], string='Order By', default='code', required=True)
    sort_by = fields.Selection([('date', 'Date'),('jrn', 'Journal')], string='Sort By', default='date', required=True)

    date_from = fields.Date('Star Date', required=True, default=_get_date_start)
    date_to = fields.Date('End Date', required=True, default=_get_date_end)

    partner_ids = fields.Many2many('res.partner', string='Partner')
    category_ids = fields.Many2many('res.partner.category', string='Category')

    print_type = fields.Selection([('dt', 'Detail'),('sum', 'Summary')], string='Print Type', default='dt', required=True)
    output_type = fields.Selection([('pdf', 'PDF'),('xlsx', 'Excel')], string='Output Type', default='pdf', required=True)


    @api.onchange('date_from')
    def _onchange_start_date(self):
        if self.date_from and self.date_to and self.date_to < self.date_from:
            self.date_to = self.date_from
        if self.date_from:
            date_tmp = time.strptime(self.date_from,'%Y-%m-%d')
            self.date_to = datetime(year=date_tmp.tm_year,month=date_tmp.tm_mon,day=date_tmp.tm_mday) + relativedelta(months=+1,day=1,days=-1)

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
                if data['form']['print_type'] in ('dt'):
                    result = self.env.ref('ac_account_thai.wizard_report_partner_balance_detail').report_action(self, data=data)
                if data['form']['print_type'] in ('sum'):
                    result = self.env.ref('ac_account_thai.wizard_report_partner_balance_summary').report_action(self, data=data)
            if data['form']['output_type'] == 'xlsx':
                if data['form']['print_type'] in ('dt'):
                    result = self.env.ref('ac_account_thai.wizard_xlsx_partner_balance_detail').report_action(self, data=data)
                if data['form']['print_type'] in ('sum'):
                    result = self.env.ref('ac_account_thai.wizard_xlsx_partner_balance_summary').report_action(self, data=data)
        #return self._print_report(data)
        return result


class report_partner_balance_detail(models.AbstractModel):
    _name = 'report.ac_account_thai.report_partner_balance_detail'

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

        # not upport case back date
        #filters.append(('full_reconcile_id','=',False))

        user_type_id = self.env['account.account.type']
        user_type = []
        if account_type in ['pay','all']:
            user_type.append('payable')
        if account_type in ['rec','all']:
            user_type.append('receivable')
        if user_type:
            user_type_id = self.env['account.account.type'].search([('type','in',user_type)])
        if user_type_id:
            type_ids = [o.id for o in user_type_id]
            filters.append(('user_type_id','in',type_ids))

        filters_partner = []
        if partner_ids:
            filters_partner.append(('id','in',partner_ids))
        if category_ids:
            filters_partner.append(('category_id','in',category_ids))

        partners = []
        obj_partner = self.env['res.partner'].search(filters_partner)
        obj_partner = [o for o in obj_partner if o.customer or o.supplier]
        if obj_partner and (partner_ids or category_ids):
            partners = [o.id for o in obj_partner]
            filters.append(('partner_id','in',partners))

        invoice = self.env['account.invoice']
        payment = self.env['account.payment']
        move_line = self.env['account.move.line']

        #date_st = str(time.strptime(date_from,"%Y-%m-%d").tm_year) + '-01-01'
        # tm_year, tm_mon, tm_mday, tm_hour, tm_min, tm_sec, tm_wday, tm_yday, tm_isdst
        filter_bf = [o for o in filters]
        #filter_bf.append(('date','>=',date_st))
        filter_bf.append(('date','<',date_from))
        filter_bf.append(('invoice_id','!=',False))

        before = move_line.search(filter_bf, order="partner_id, invoice_id, date, payment_id, id")
        # [(obj.move_id.name, obj.invoice_id.id, obj.payment_id.id, obj.full_reconcile_id.id, obj.user_type_id.type) for obj in before]
        # [(obj.move_id.name, obj.date, obj.invoice_id.id, obj.full_reconcile_id.id, obj.debit, obj.credit, obj.balance) for obj in before]
        list_partner = {x: {'count':0, 'debit':0.0, 'credit':0.0, 'balance':0.0, 'begin':0.0, 'values':[]} for x in obj_partner}
        for prt in list_partner:
            debit = sum(o.balance for o in before if o.partner_id == prt and o.user_type_id.type == 'receivable')
            credit = sum(o.balance for o in before if o.partner_id == prt and o.user_type_id.type == 'payable')
            balance = sum(o.balance for o in before if o.partner_id == prt)
            list_partner[prt]['debit'] = debit
            list_partner[prt]['credit'] = credit * -1
            list_partner[prt]['begin'] = debit + credit
            #list_partner[prt]['balance'] = balance
            #list_partner[prt]['begin'] = balance
            values = {
                'date': '' ,
                'move_id': 'Initial Balance' ,
                'journal_id': '' ,
                'account_id': '' ,
                'origin': '' ,
                'debit': list_partner[prt]['debit'] ,
                'credit': list_partner[prt]['credit'] ,
                'balance': list_partner[prt]['balance'] ,
                'matching': '' ,
                }
            list_partner[prt]['values'].append(values)
        #before = self.env['account.move.line'].browse([o.id for o in obj_before])

        if date_from:
            filters.append(('date','>=',date_from))
        if date_to:
            filters.append(('date','<=',date_to))

        docids = self.env['account.move.line'].search(filters, order="partner_id, invoice_id, date, payment_id, id")
        # [(obj.move_id.name, obj.date, obj.invoice_id.id, obj.payment_id.id, obj.full_reconcile_id.id) for obj in docids]
        # [(obj.move_id.name, obj.date, obj.full_reconcile_id.id, obj.debit, obj.credit, obj.balance) for obj in docids]

        list_inv = {}
        for obj in docids:
            key = obj.partner_id, obj.invoice_id
            if key in list_inv:
                list_inv[key]['move_lines'] += obj
            else:
                if type(obj.move_id.aref) != type(invoice):
                    if not obj.payment_id:
                        continue
                    prt = obj.partner_id
                    list_partner[prt]['begin'] += obj.balance
                    list_partner[prt]['credit'] -= obj.balance if obj.balance >= 0 else 0
                    list_partner[prt]['debit'] += obj.balance if obj.balance < 0 else 0
                    if list_partner[prt]['values']:
                        list_partner[prt]['values'][0]['debit'] += obj.balance if obj.balance < 0 else 0
                        list_partner[prt]['values'][0]['credit'] -= obj.balance if obj.balance >= 0 else 0
                    continue
                if type(obj.move_id.aref) == type(invoice):
                    if obj.invoice_id.state == 'cancel':
                        continue
                values = {
                    'date': obj.date or '' ,
                    'move_id': obj.move_id.name ,
                    'journal_id': obj.journal_id.display_name ,
                    'account_id': obj.account_id.display_name ,
                    'origin': (obj.move_id.origin or '') , # + (' ' + obj.full_reconcile_id.name if obj.full_reconcile_id else '') ,
                    'debit': 0.0 ,
                    'credit': 0.0 ,
                    'balance': 0.0 ,
                    'matching': obj.full_reconcile_id.name or '' ,
                    }
                list_inv[key] = {
                    'values': values ,
                    'move_lines': obj ,
                    }

        for o in list_inv:
            key = o[0]
            move_lines = list_inv[o]['move_lines']
            values = list_inv[o]['values']
            #balance = list_partner[key]['balance']
            factor = sum(obj.balance for obj in move_lines)
            if factor >= 0:
                values['debit'] = factor
            else:
                values['credit'] = factor * -1
            values['balance'] = factor
            if values['debit'] != 0 or values['credit'] != 0:
                list_partner[key]['count'] += 1
                #list_partner[key]['debit'] += values['debit']
                #list_partner[key]['credit'] += values['credit']
                #list_partner[key]['balance'] += factor
                list_partner[key]['values'].append(values)

        lines = []
        for o in list_partner:
            #list_partner[o]['values'].sort(key = itemgetter('date','move_id'))
            values = list_partner[o]['values']
            values.sort(key = itemgetter('date','move_id'))
            if values[0]['debit'] == 0 and values[0]['credit'] == 0 and values[0]['balance'] == 0:
                if list_partner[o]['count'] == 0:
                    continue
                else:
                    values.pop(0)
            balance = list_partner[o]['begin']
            #balance = list_partner[o]['balance']
            for v in values:
                balance += v['balance']
                v['balance'] = balance
                list_partner[o]['debit'] += v['debit']
                list_partner[o]['credit'] += v['credit']
                list_partner[o]['balance'] = balance

            line = {
                'partner_id': o ,
                'code': o.ref if o.ref else '' ,
                'name': o.name if o.name else '' ,
                'category_id': o.category_id[0] if len(o.category_id) > 1 else o.category_id ,
                'count': list_partner[o]['count'] ,
                'debit': list_partner[o]['debit'] ,
                'credit': list_partner[o]['credit'] ,
                'balance': list_partner[o]['balance'] ,
                'begin': list_partner[o]['begin'] ,
                'values': list_partner[o]['values'] ,
                #'lines': list_partner[o]['lines'] ,
                }
            lines.append(line)

        if order_by == 'code':
            get = itemgetter('code','name')
            lines.sort(key = get)
        if order_by == 'name':
            get = itemgetter('name','code')
            lines.sort(key = get)

        result = {'data': data, 'docids': docids, 'lines': lines, }
        return result

class report_partner_balance_summary(models.AbstractModel):
    _name = 'report.ac_account_thai.report_partner_balance_summary'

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

        # not upport case back date
        #filters.append(('full_reconcile_id','=',False))

        user_type_id = self.env['account.account.type']
        user_type = []
        if account_type in ['pay','all']:
            user_type.append('payable')
        if account_type in ['rec','all']:
            user_type.append('receivable')
        if user_type:
            user_type_id = self.env['account.account.type'].search([('type','in',user_type)])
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

        invoice = self.env['account.invoice']
        payment = self.env['account.payment']
        move_line = self.env['account.move.line']

        date_st = str(time.strptime(date_from,"%Y-%m-%d").tm_year) + '-01-01'
        # tm_year, tm_mon, tm_mday, tm_hour, tm_min, tm_sec, tm_wday, tm_yday, tm_isdst
        filter_bf = [o for o in filters]
        #filter_bf.append(('date','>=',date_st))
        filter_bf.append(('date','<',date_from))
        filter_bf.append(('invoice_id','!=',False))

        before = move_line.search(filter_bf, order="partner_id, invoice_id, date, payment_id, id")
        groups = {}
        list_partner = {x: {'debit':0.0, 'credit':0.0, 'balance':0.0, 'begin':0.0, 'values':{}} for x in obj_partner}
        for prt in list_partner:
            balance = sum(o.balance for o in before if o.partner_id == prt)
            #list_partner[prt]['balance'] = balance
            list_partner[prt]['begin'] = balance
            tag = prt.category_id[0] if len(prt.category_id) > 1 else prt.category_id
            list_partner[prt]['category_id'] = tag
            if tag in groups:
                groups[tag] += prt
            else:
                groups[tag] = prt

        if date_from:
            filters.append(('date','>=',date_from))
        if date_to:
            filters.append(('date','<=',date_to))

        docids = self.env['account.move.line'].search(filters, order="partner_id, invoice_id, date, payment_id, id")

        for obj in docids:
            key = obj.partner_id
            if key in list_partner:
                check = False
                if obj.invoice_id in list_partner[key]['values']:
                    list_partner[key]['values'][obj.invoice_id] += obj
                    check = True
                else:
                    if type(obj.move_id.aref) == type(invoice):
                        if obj.invoice_id.state == 'cancel':
                            continue
                        list_partner[key]['values'][obj.invoice_id] = obj
                        check = True
                    else:
                        if obj.payment_id:
                            list_partner[key]['begin'] += obj.balance
                            list_partner[key]['balance'] += obj.balance
                if check:
                    begin = list_partner[key]['begin']
                    list_partner[key]['debit'] += obj.debit
                    list_partner[key]['credit'] += obj.credit
                    list_partner[key]['balance'] += obj.balance

        lines = []
        for ct in groups:
            values = []
            for prt in groups[ct]:
                partner = list_partner[prt]
                if partner['begin'] == 0 and partner['debit'] == 0 and partner['credit'] == 0 and partner['balance'] == 0:
                    continue
                begin = partner['begin']
                factor = partner['debit'] - partner['credit']
                debit = factor if factor >= 0 else 0
                credit = (factor * -1) if factor < 0 else 0
                balance = begin + factor
                values.append({
                    'partner_id': prt ,
                    'code': prt.ref if prt.ref else '' ,
                    'name': prt.name if prt.name else '' ,
                    'category_id': partner['category_id'] ,
                    'begin': partner['begin'] ,
                    'debit': debit ,
                    'credit': credit ,
                    'balance': balance ,
                    })

            if order_by == 'code':
                get = itemgetter('code','name')
                values.sort(key = get)
            if order_by == 'name':
                get = itemgetter('name','code')
                values.sort(key = get)

            lines.append({'group': ct , 'values': values ,})

        result = {'data': data, 'docids': docids, 'lines': lines, }
        return result


class xlsx_partner_balance_detail(models.AbstractModel):
    _name = 'report.ac_account_thai.xlsx_partner_balance_detail'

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
        objs = self.env['wizard.report.partner.balance'].browse(docids)
        data['form'] = objs.read()[0]
        result = self.env['report.ac_account_thai.report_partner_balance_detail'].get_details(data['form'])
        data.update({'docids':result['docids'],'lines':result['lines'],})
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        docids = data['docids']
        lines = data['lines']

        groups = {}
        for js in lines:
            key = js['category_id']
            if key in groups:
                groups[key].append(js)
            else:
                groups[key] = [js]

        for key in groups:
            sheet = workbook.add_worksheet(key.name or 'None')
            workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

            sheet.set_column('A:A', 10)
            sheet.set_column('B:B', 12)
            sheet.set_column('C:E', 30)
            sheet.set_column('F:H', 10)

            sheet.merge_range('A7:H7', 'Partner Balance Detail', formats['title'])
            sdate = ' วันที่เริ่มต้น ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_from'],'%Y-%m-%d')) if data['form']['date_from'] else ''
            edate = ' วันที่สิ้นสุด ' + time.strftime('%d/%m/%Y',time.strptime(data['form']['date_to'],'%Y-%m-%d')) if data['form']['date_to'] else ''
            sheet.merge_range('A8:H8', sdate + edate, formats['hcenter'])

            row = 9
            if data['form']['branch_id']:
                sheet.merge_range('A'+str(row)+':C'+str(row), ' สาขา : ' + data['form']['branch_id'][1], formats['hleft'])
                row += 1

            if key:
                sheet.merge_range('A'+str(row)+':C'+str(row), ' กลุ่มคู่ค้า : ' + key.display_name, formats['hleft'])
            #if sub.get('category_id'):
                #sheet.merge_range('A'+str(row)+':C'+str(row), ' กลุ่มคู่ค้า : ' + sub.get('category_id').display_name, formats['hleft'])

            account_type = ''
            account_type = 'All Account' if data['form']['account_type'] == 'all' else account_type
            account_type = 'Receivable Account' if data['form']['account_type'] == 'rec' else account_type
            account_type = 'Payable Account' if data['form']['account_type'] == 'pay' else account_type
            sheet.write('D'+str(row), ' ประเภทคู่ค้า : ' + account_type, formats['hleft'])
            #sheet.merge_range('D'+str(row)+':D'+str(row), ' ประเภทคู่ค้า : ' + account_type, formats['hleft'])
            target = ''
            target = 'All Posted Entries' if data['form']['target'] == 'post' else target
            target = 'All Entries' if data['form']['target'] == 'all' else target
            sheet.write('E'+str(row), ' แสดงผล : ' + target, formats['hleft'])
            #sheet.merge_range('E'+str(row)+':E'+str(row), ' แสดงผล : ' + target, formats['hleft'])
            order_by = ''
            order_by = 'Partner Code' if data['form']['order_by'] == 'code' else order_by
            order_by = 'Partner Name' if data['form']['order_by'] == 'name' else order_by
            sheet.merge_range('F'+str(row)+':H'+str(row), 'เรียงลำดับ : ' + order_by, formats['hright'])
            row += 1

            for sub in groups[key]:
                partner = ''
                partner += '['+ sub.get('partner_id').ref +'] ' if sub.get('partner_id').ref else ''
                partner += sub.get('partner_id').name
                sheet.merge_range('A'+str(row)+':C'+str(row), ' ชื่อบัญชี : ' + partner, formats['bleft'])
                row += 1

                sheet.write('A'+str(row), 'วันที่', formats['tcenter'])
                sheet.write('B'+str(row), 'เลขที่เอกสาร', formats['tleft'])
                sheet.write('C'+str(row), 'สมุดรายวัน', formats['tleft'])
                sheet.write('D'+str(row), 'บัญชี', formats['tleft'])
                sheet.write('E'+str(row), 'เอกสารอ้างอิง', formats['tleft'])
                sheet.write('F'+str(row), 'เดบิต', formats['tright'])
                sheet.write('G'+str(row), 'เครดิต', formats['tright'])
                sheet.write('H'+str(row), 'คงเหลือ', formats['tright'])
                row += 1

                for line in sub.get('values'):
                    date = time.strftime('%d/%m/%Y',time.strptime(line.get('date'),'%Y-%m-%d')) if line.get('date') else ''
                    sheet.write('A'+str(row), date, formats['date'])
                    sheet.write('B'+str(row), line.get('move_id'), formats['left'])
                    sheet.write('C'+str(row), line.get('journal_id'), formats['left'])
                    sheet.write('D'+str(row), line.get('account_id'), formats['left'])
                    sheet.write('E'+str(row), line.get('origin'), formats['left'])
                    sheet.write('F'+str(row), line.get('debit'), formats['num'])
                    sheet.write('G'+str(row), line.get('credit'), formats['num'])
                    sheet.write('H'+str(row), line.get('balance'), formats['num'])
                    row += 1

                sheet.write('E'+str(row), 'รวม', formats['bright'])
                begin = sub.get('begin')
                debit = sum(line.get('debit') for line in sub.get('values') if line.get('date'))
                credit = sum(line.get('credit') for line in sub.get('values') if line.get('date'))
                sheet.write('F'+str(row), debit, formats['tnum'])
                sheet.write('G'+str(row), credit, formats['tnum'])
                sheet.write('H'+str(row), begin + (debit - credit), formats['tnum'])
                row += 1

        return workbook

class xlsx_partner_balance_summary(models.AbstractModel):
    _name = 'report.ac_account_thai.xlsx_partner_balance_summary'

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
        objs = self.env['wizard.report.partner.balance'].browse(docids)
        data['form'] = objs.read()[0]
        result = self.env['report.ac_account_thai.report_partner_balance_summary'].get_details(data['form'])
        data.update({'docids':result['docids'],'lines':result['lines'],})
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        docids = data['docids']
        lines = data['lines']

        for sub in lines:
            sheet = workbook.add_worksheet(sub.get('group').name if sub.get('group') else 'None')
            workbook, sheet, formats = self.env['report.ac_account_thai.report_xlsx'].get_header_xlsx(workbook, sheet)

            sheet.set_column('A:A', 10)
            sheet.set_column('B:C', 20)
            sheet.set_column('D:G', 10)

            sheet.merge_range('A7:G7', 'Partner Balance Summary', formats['title'])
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

            if sub.get('group'):
                sheet.merge_range('A'+str(row)+':C'+str(row), ' กลุ่มคู่ค้า : ' + sub.get('group').display_name, formats['hleft'])
                row += 1

            sheet.write('A'+str(row), 'รหัส', formats['tleft'])
            sheet.merge_range('B'+str(row)+':C'+str(row), 'บัญชี/คู่ค้า', formats['tleft'])
            sheet.write('D'+str(row), 'ยอดยกมา', formats['tright'])
            sheet.write('E'+str(row), 'เดบิต', formats['tright'])
            sheet.write('F'+str(row), 'เครดิต', formats['tright'])
            sheet.write('G'+str(row), 'คงเหลือ', formats['tright'])
            row += 1

            for line in sub.get('values'):
                sheet.write('A'+str(row), line.get('partner_id').ref if line.get('partner_id').ref else '', formats['left'])
                sheet.merge_range('B'+str(row)+':C'+str(row), line.get('partner_id').name if line.get('partner_id') else '', formats['left'])
                sheet.write('D'+str(row), line.get('begin'), formats['num'])
                sheet.write('E'+str(row), line.get('debit'), formats['num'])
                sheet.write('F'+str(row), line.get('credit'), formats['num'])
                sheet.write('G'+str(row), line.get('balance'), formats['num'])
                row += 1

            sheet.merge_range('A'+str(row)+':C'+str(row), 'รวม', formats['bright'])
            sheet.write('D'+str(row), sum(line.get('begin') for line in sub.get('values')), formats['tnum'])
            sheet.write('E'+str(row), sum(line.get('debit') for line in sub.get('values')), formats['tnum'])
            sheet.write('F'+str(row), sum(line.get('credit') for line in sub.get('values')), formats['tnum'])
            sheet.write('G'+str(row), sum(line.get('balance') for line in sub.get('values')), formats['tnum'])


        return workbook

