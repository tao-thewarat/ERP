# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
import logging
from odoo import api, fields, models, tools, _
from operator import itemgetter
import pytz
from odoo import http
from odoo.http import content_disposition, request
from odoo.addons.web.controllers.main import _serialize_exception
from odoo.tools import html_escape
import io
import json
from PIL import Image
from datetime import timedelta, datetime, date

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    # TODO saas-17: remove the try/except to directly import from misc
    import xlsxwriter


_logger = logging.getLogger(__name__)


class advance_report(models.AbstractModel):

    _name = 'report.ac_account_thai.advance_report'

    @api.model
    def get_details(self, data):

        date_from = data['date_from']
        date_to = data['date_to']
        employee_id = data['employee_id']
        number = data['name']
        branch_id = data['branch_id']
        rec = []
        sum_ad_amount_total = sum_clear_amount = sum_receive = sum_paid = 0.0

        sql = " SELECT ad.id,\
                       ad.date,\
                       ad.date_due,\
                       ad.name,\
                       ad.employee_id,\
                       ad.amount_total,\
                       ad.currency_id\
                FROM account_advance ad\
                WHERE ad.state = 'confirmed' "

        sql_clear = " SELECT cl.id,\
                             ad.date,\
                             ad.date_due,\
                             ad.name,\
                             ad.employee_id,\
                             ad.amount_total,\
                             ad.currency_id,\
                             cl.date,\
                             cl.name,\
                             cl.amount_total,\
                             cl.state\
                        FROM account_advance ad,\
                             account_advance_clear cl\
                        WHERE ad.id = cl.advance_id\
                          AND ad.state IN ('done',\
                                           'confirmed')\
                          AND cl.state IN ('draft',\
                                           'posted') "
        if date_from and date_to:
            sql += " and ad.date >= '%s' and ad.date <= '%s' "%(date_from,date_to)
            sql_clear += " and ad.date >= '%s' and ad.date <= '%s' "%(date_from,date_to)
        if employee_id:
            sql += " and ad.employee_id = %s "%(employee_id[0])
            sql_clear += " and ad.employee_id = %s "%(employee_id[0])
        if number:
            sql += " and ad.name = '%s'"%(number)
            sql_clear += " and ad.name = '%s'"%(number)
        if branch_id:
            sql += " and ad.branch_id = '%s'"%(branch_id[0])
            sql_clear += " and ad.branch_id = '%s'"%(branch_id[0])


        self.env.cr.execute(sql)
        res = self.env.cr.fetchall()
        for ad_id , date , date_due , name , employee_id , amount_total , currency_id in res:
            ad_obj = self.env['account.advance'].browse(ad_id)
            cr_obj = self.env['res.currency'].browse(currency_id)
            em_obj = self.env['hr.employee'].browse(employee_id)

            if ad_obj.clear_ids:
                continue

            rec.append({
                    'date': date,
                    'number': name,
                    'employee_id': em_obj.name,
                    'date_due': date_due,
                    'amount_total': amount_total,
                    'currency_id': cr_obj.name,
                    'clear_date': False,
                    'clear_number': False,
                    'clear_amount': False,
                    'receive': 0.0,
                    'paid': 0.0,
                    'remain_amount': ad_obj.amount_remaining or 0.0,
                    'convert_remain_amount': ad_obj.amount_remaining or 0.0,
                    'hide': 0,
                })
            sum_ad_amount_total += amount_total

        self.env.cr.execute(sql_clear+" order by ad.date  , ad.name , cl.state desc , cl.date , cl.name ")
        res_clear = self.env.cr.fetchall()
        list_number = []
        for cl_id , date , date_due , name , employee_id  , amount_total , currency_id , cl_date , cl_name , cl_amount_total ,cl_state in res_clear:
            cl_obj = self.env['account.advance.clear'].browse(cl_id)
            cr_obj = self.env['res.currency'].browse(currency_id)
            em_obj = self.env['hr.employee'].browse(employee_id)
            amount_in = amount_out = 0.0

            for line in cl_obj.cash_moves:
                if line.type == 'in':
                    amount_in += line.amount
                else:
                    amount_out += line.amount

            for line in cl_obj.cheques:
                if line.type == 'in':
                    amount_in += line.amount
                else:
                    amount_out += line.amount

            for line in cl_obj.credit_cards:
                if line.type == 'in':
                    amount_in += line.amount
                else:
                    amount_out += line.amount

            for line in cl_obj.bank_moves:
                if line.type == 'in':
                    amount_in += line.amount
                else:
                    amount_out += line.amount

            if name not in list_number:
                sum_group = amount_total
                if cl_state == 'draft':
                    rec.append({
                            'date': date,
                            'number': name,
                            'employee_id': em_obj.name,
                            'date_due': date_due,
                            'amount_total': amount_total,
                            'currency_id': cr_obj.name,
                            'clear_date': '',
                            'clear_number': '',
                            'clear_amount': 0.0,
                            'receive': 0.0,
                            'paid': 0.0,
                            'remain_amount': amount_total,
                            'convert_remain_amount': amount_total,
                            'hide': 0,
                        })
                else:
                    sum_group -= cl_amount_total + amount_in - amount_out
                    rec.append({
                            'date': date,
                            'number': name,
                            'employee_id': em_obj.name,
                            'date_due': date_due,
                            'amount_total': amount_total,
                            'currency_id': cr_obj.name,
                            'clear_date': cl_date,
                            'clear_number': cl_name,
                            'clear_amount': cl_amount_total,
                            'receive': amount_in or 0.0,
                            'paid': amount_out or 0.0,
                            'remain_amount': sum_group,
                            'convert_remain_amount': sum_group,
                            'hide': 0,
                        })

                    sum_clear_amount += cl_amount_total
                    sum_receive += amount_in
                    sum_paid += amount_out
                list_number.append(name)
                sum_ad_amount_total += amount_total

            else:
                if cl_state == 'draft':
                    continue
                sum_group -= cl_amount_total + amount_in - amount_out
                rec.append({
                        'date': date,
                        'number': name,
                        'employee_id': em_obj.name,
                        'date_due': date_due,
                        'amount_total': amount_total,
                        'currency_id': cr_obj.name,
                        'clear_date': cl_date,
                        'clear_number': cl_name,
                        'clear_amount': cl_amount_total,
                        'receive': amount_in or 0.0,
                        'paid': amount_out or 0.0,
                        'remain_amount': sum_group,
                        'convert_remain_amount': sum_group,
                        'hide': 1,
                    })

                sum_clear_amount += cl_amount_total
                sum_receive += amount_in
                sum_paid += amount_out

        get = itemgetter('date','number','clear_date','hide')
        rec.sort(key = get)

        data.update({'sum_ad_amount_total': sum_ad_amount_total,
                     'sum_clear_amount': sum_clear_amount,
                     'sum_receive': sum_receive,
                     'sum_paid': sum_paid,
                     'branch': branch_id and branch_id[1] or ''
                     })
        return {
            'data' : data,
            'lines': rec,

        }

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        data.update(self.get_details(data['form']))
        return data

class advance_report_xls(models.AbstractModel):
    _name = 'report.ac_account_thai.advance_report_xls'

    @api.multi
    def create_xlsx_report(self, docids, data):
        data = self.get_details(docids, data)
        file_data = io.BytesIO()
        workbook = xlsxwriter.Workbook(file_data, {'in_memory': True, 'encoding':'UTF-8'})
        workbook = self.generate_xlsx_report(workbook, data)
        return self.get_workbook_read(file_data, workbook)

    @api.model
    def get_details(self , docids, data):
        obj = self.env['wizard.advance.report'].browse(docids)
        date_from = obj.date_from
        date_to = obj.date_to
        employee_id = obj.employee_id
        number = obj.name
        branch_id = obj.branch_id
        rec = []
        sum_ad_amount_total = sum_clear_amount = sum_receive = sum_paid = 0.0

        sql = " SELECT ad.id,\
                       ad.date,\
                       ad.date_due,\
                       ad.name,\
                       ad.employee_id,\
                       ad.amount_total,\
                       ad.currency_id\
                FROM account_advance ad\
                WHERE ad.state = 'confirmed' "

        sql_clear = " SELECT cl.id,\
                             ad.date,\
                             ad.date_due,\
                             ad.name,\
                             ad.employee_id,\
                             ad.amount_total,\
                             ad.currency_id,\
                             cl.date,\
                             cl.name,\
                             cl.amount_total,\
                             cl.state\
                        FROM account_advance ad,\
                             account_advance_clear cl\
                        WHERE ad.id = cl.advance_id\
                          AND ad.state IN ('done',\
                                           'confirmed')\
                          AND cl.state IN ('draft',\
                                           'posted') "
        if date_from and date_to:
            sql += " and ad.date >= '%s' and ad.date <= '%s' "%(date_from,date_to)
            sql_clear += " and ad.date >= '%s' and ad.date <= '%s' "%(date_from,date_to)
        if employee_id:
            sql += " and ad.employee_id = %s "%(employee_id.id)
            sql_clear += " and ad.employee_id = %s "%(employee_id.id)
        if number:
            sql += " and ad.name = '%s'"%(number)
            sql_clear += " and ad.name = '%s'"%(number)
        if branch_id:
            sql += " and ad.branch_id = '%s'"%(branch_id.id)
            sql_clear += " and ad.branch_id = '%s'"%(branch_id.id)


        self.env.cr.execute(sql)
        res = self.env.cr.fetchall()
        for ad_id , date , date_due , name , employee_id , amount_total , currency_id in res:
            ad_obj = self.env['account.advance'].browse(ad_id)
            cr_obj = self.env['res.currency'].browse(currency_id)
            em_obj = self.env['hr.employee'].browse(employee_id)

            if ad_obj.clear_ids:
                continue

            rec.append({
                    'date': date,
                    'number': name,
                    'employee_id': em_obj.name,
                    'date_due': date_due,
                    'amount_total': amount_total,
                    'currency_id': cr_obj.name,
                    'clear_date': False,
                    'clear_number': False,
                    'clear_amount': False,
                    'receive': 0.0,
                    'paid': 0.0,
                    'remain_amount': ad_obj.amount_remaining or 0.0,
                    'convert_remain_amount': ad_obj.amount_remaining or 0.0,
                    'hide': 0,
                })
            sum_ad_amount_total += amount_total

        self.env.cr.execute(sql_clear+" order by ad.date  , ad.name , cl.state desc , cl.date , cl.name ")
        res_clear = self.env.cr.fetchall()
        list_number = []
        for cl_id , date , date_due , name , employee_id  , amount_total , currency_id , cl_date , cl_name , cl_amount_total ,cl_state in res_clear:
            cl_obj = self.env['account.advance.clear'].browse(cl_id)
            cr_obj = self.env['res.currency'].browse(currency_id)
            em_obj = self.env['hr.employee'].browse(employee_id)
            amount_in = amount_out = 0.0

            for line in cl_obj.cash_moves:
                if line.type == 'in':
                    amount_in += line.amount
                else:
                    amount_out += line.amount

            for line in cl_obj.cheques:
                if line.type == 'in':
                    amount_in += line.amount
                else:
                    amount_out += line.amount

            for line in cl_obj.credit_cards:
                if line.type == 'in':
                    amount_in += line.amount
                else:
                    amount_out += line.amount

            for line in cl_obj.bank_moves:
                if line.type == 'in':
                    amount_in += line.amount
                else:
                    amount_out += line.amount

            if name not in list_number:
                sum_group = amount_total
                if cl_state == 'draft':
                    rec.append({
                            'date': date,
                            'number': name,
                            'employee_id': em_obj.name,
                            'date_due': date_due,
                            'amount_total': amount_total,
                            'currency_id': cr_obj.name,
                            'clear_date': '',
                            'clear_number': '',
                            'clear_amount': 0.0,
                            'receive': 0.0,
                            'paid': 0.0,
                            'remain_amount': amount_total,
                            'convert_remain_amount': amount_total,
                            'hide': 0,
                        })
                else:
                    sum_group -= cl_amount_total + amount_in - amount_out
                    rec.append({
                            'date': date,
                            'number': name,
                            'employee_id': em_obj.name,
                            'date_due': date_due,
                            'amount_total': amount_total,
                            'currency_id': cr_obj.name,
                            'clear_date': cl_date,
                            'clear_number': cl_name,
                            'clear_amount': cl_amount_total,
                            'receive': amount_in or 0.0,
                            'paid': amount_out or 0.0,
                            'remain_amount': sum_group,
                            'convert_remain_amount': sum_group,
                            'hide': 0,
                        })

                    sum_clear_amount += cl_amount_total
                    sum_receive += amount_in
                    sum_paid += amount_out
                list_number.append(name)
                sum_ad_amount_total += amount_total

            else:
                if cl_state == 'draft':
                    continue
                sum_group -= cl_amount_total + amount_in - amount_out
                rec.append({
                        'date': date,
                        'number': name,
                        'employee_id': em_obj.name,
                        'date_due': date_due,
                        'amount_total': amount_total,
                        'currency_id': cr_obj.name,
                        'clear_date': cl_date,
                        'clear_number': cl_name,
                        'clear_amount': cl_amount_total,
                        'receive': amount_in or 0.0,
                        'paid': amount_out or 0.0,
                        'remain_amount': sum_group,
                        'convert_remain_amount': sum_group,
                        'hide': 1,
                    })

                sum_clear_amount += cl_amount_total
                sum_receive += amount_in
                sum_paid += amount_out

        get = itemgetter('date','number','clear_date','hide')
        rec.sort(key = get)

        data.update({'sum_ad_amount_total': sum_ad_amount_total,
                     'sum_clear_amount': sum_clear_amount,
                     'sum_receive': sum_receive,
                     'sum_paid': sum_paid,
                     'branch': branch_id and '['+branch_id.code+']'+' '+branch_id.name or '',
                     'logo': obj.company_id.logo,
                     'company_id': obj.company_id,
                     'date_from': date_from,
                     'date_to': date_to
                     })
        return {
            'data' : data,
            'lines': rec,

        }

    @api.multi
    def get_workbook_read(self, file_data, workbook):
        workbook.close()
        file_data.seek(0)
        return file_data.read(), 'xlsx'

    @api.multi
    def calculate_scale(self, file_path, bound_size):
        im = Image.open(file_path)
        original_width, original_height = im.size
        bound_width, bound_height = bound_size
        x_scale = float(bound_width) / original_width
        y_scale = float(bound_height) / original_height
        return x_scale, y_scale


    def generate_xlsx_report(self, workbook, data):

        sheet = workbook.add_worksheet()
        sheet.set_column(0, 0, 10)
        sheet.set_column(0, 1, 10)
        sheet.set_column(0, 2, 10)
        sheet.set_column(0, 3, 10)
        sheet.set_column(0, 4, 10)
        sheet.set_column(0, 5, 10)
        sheet.set_column(0, 6, 10)
        sheet.set_column(0, 7, 10)
        sheet.set_column(0, 8, 10)
        sheet.set_column(0, 9, 10)
        sheet.set_column(0, 10, 10)
        sheet.set_column(0, 11, 10)
        sheet.set_column(0, 12, 10)
        sheet.set_column(0, 13, 10)
        image_path = '/home/odoo11/source/link-addons/ac_account_thai/static/image/image.png'
        bound_width_height = (140, 100)
        x_scale, y_scale = self.calculate_scale(image_path, bound_width_height)
        sheet.insert_image('A1', image_path, {'x_scale': x_scale, 'y_scale': y_scale})

        merge_format_head = workbook.add_format({'align': 'left' , 'valign': 'vcenter' , 'font_name': 'Loma' , 'font_size':12 , 'bold' : 1})
        merge_format_child = workbook.add_format({'align': 'left' , 'valign': 'vcenter' , 'font_name': 'Loma' , 'font_size':9 , 'bold' : 1})
        merge_format_report_name = workbook.add_format({'align': 'center','valign': 'vcenter','font_name': 'Loma' , 'font_size':14 , 'bold' : 1})
        merge_format_right = workbook.add_format({'align': 'right' , 'valign': 'vcenter' , 'font_name': 'Loma' , 'font_size':9 , 'bold' : 1})
        date_format = workbook.add_format({'num_format': 'dd/mm/yyyy','align': 'left','valign': 'vcenter','font_name': 'Loma' , 'font_size':9 , 'bold' : 1})
        column_head_format_1 = workbook.add_format({'align': 'center' , 'valign': 'vcenter' , 'font_name': 'Loma' , 'font_size':9 , 'bold' : 1 ,'fg_color': '#C0C0C0','border':1})
        column_head_format_1.set_text_wrap()
        column_head_format_2 = workbook.add_format({'align': 'center' , 'valign': 'vcenter' , 'font_name': 'Loma' , 'font_size':9 , 'bold' : 1 ,'fg_color': '#85C1E9','border':1})
        column_head_format_2.set_text_wrap()
        column_left_format = workbook.add_format({'align': 'left' , 'valign': 'vcenter' , 'font_name': 'Loma' , 'font_size':9 })
        column_right_format = workbook.add_format({'align': 'right' , 'valign': 'vcenter' , 'font_name': 'Loma' , 'font_size':9 ,'num_format': '#,##0.00'})
        column_center_format = workbook.add_format({'align': 'center' , 'valign': 'vcenter' , 'font_name': 'Loma' , 'font_size':9 })
        column_date_format = workbook.add_format({'num_format': 'dd/mm/yyyy','align': 'center','valign': 'vcenter','font_name': 'Loma' , 'font_size':9 })
        merge_format_total = workbook.add_format({'align': 'right' , 'valign': 'vcenter' , 'font_name': 'Loma' , 'font_size':9 , 'bold' : 1,'num_format': '#,##0.00' , 'bottom' : 1 , 'top' : 1})

        company_id = data['data']['company_id']
        company_name = company_id.name + (company_id.partner_id.branch_ref == '00000' and ' (สำนักงานใหญ่)' or '')
        sheet.merge_range('C1:N1',company_name ,merge_format_head)
        company_address =  (company_id.partner_id.street and company_id.partner_id.street+' ' or '')+(company_id.partner_id.street2 and company_id.partner_id.street2+' ' or '') + (company_id.partner_id.city and company_id.partner_id.city+' ' or '') + (company_id.partner_id.state_id and company_id.partner_id.state_id.name + ' ' or '') + (company_id.partner_id.zip and company_id.partner_id.zip or '')
        sheet.merge_range('C2:N2',company_address ,merge_format_child)
        company_phone = 'Tel '+ company_id.partner_id.phone
        sheet.merge_range('C3:N3',company_phone ,merge_format_child)
        company_email =( company_id.partner_id.email and company_id.partner_id.email or '') + (company_id.partner_id.website and company_id.partner_id.website or '')
        sheet.merge_range('C4:N4',company_email ,merge_format_child)
        company_tin = 'เลขประจำตัวผู้เสียภาษี ' + company_id.partner_id.tin
        sheet.merge_range('C5:N5',company_tin ,merge_format_child)
        sheet.merge_range('A6:N6','')

        report_name = 'Advance Report'
        sheet.merge_range('A7:N8',report_name ,merge_format_report_name)
        sheet.merge_range('A9:F9','จากวันที่',merge_format_right)
        sheet.write('H9', 'ถึงวันที่', merge_format_right)
        date_from = data['data']['date_from']
        date_from = datetime.strptime(date_from, '%Y-%m-%d')
        sheet.write_datetime('G9', date_from, date_format)
        date_to = data['data']['date_to']
        date_to = datetime.strptime(date_to, '%Y-%m-%d')
        sheet.merge_range('I9:N9',date_to,date_format)
        sheet.merge_range('A10:N10',data['data']['branch'],merge_format_child)

        sheet.merge_range('A11:A12','Payment Date',column_head_format_1)
        sheet.merge_range('B11:B12','Doc No.',column_head_format_1)
        sheet.merge_range('C11:D12', 'Employee', column_head_format_1)
        sheet.merge_range('E11:E12', 'Due Date', column_head_format_1)
        sheet.merge_range('F11:F12', 'Amount', column_head_format_1)
        sheet.merge_range('G11:G12', 'Currency', column_head_format_1)
        sheet.merge_range('H11:H12', 'Clearing Date', column_head_format_2)
        sheet.merge_range('I11:I12', 'Clearing No.', column_head_format_2)
        sheet.merge_range('J11:J12', 'Clearing Amount', column_head_format_2)
        sheet.merge_range('K11:K12', 'Received', column_head_format_2)
        sheet.merge_range('L11:L12', 'Paid', column_head_format_2)
        sheet.merge_range('M11:M12', 'Remaining Amount', column_head_format_2)
        sheet.merge_range('N11:N12', 'Convert Remaining Amount', column_head_format_2)

        x = 12


        for i in data['lines']:
            y = 0
            for k,v in i.items():
                if i['hide'] == 1 and k in ('date','employee_id','number','date_due','amount_total'):
                    if k == 'employee_id':
                        sheet.merge_range('C'+str(x+1)+':'+'D'+str(x+1),'', column_left_format)
                        y += 2
                    else:
                        y += 1
                    continue

                if not i['clear_date'] and k in ('clear_date','clear_number','clear_amount','receive','paid'):
                    sheet.write(x,y,'', column_right_format)

                elif k in ('date','date_due','clear_date'):
                    date_av = i['date']
                    date_av = datetime.strptime(date_av, '%Y-%m-%d')
                    sheet.write_datetime(x,y, date_av, column_date_format)
                elif k in ('receive','clear_amount','paid','remain_amount','convert_remain_amount','amount_total'):
                    sheet.write(x,y,i[k] , column_right_format)
                elif k == 'employee_id':
                    sheet.merge_range('C'+str(x+1)+':'+'D'+str(x+1),i[k] , column_left_format)
                    y += 1
                elif k == 'hide':
                     continue
                else:
                    sheet.write(x,y,i[k] , column_center_format)
                y += 1
            x += 1

        sheet.write(x,5,data['data']['sum_ad_amount_total'], merge_format_total)
        sheet.write(x,9,data['data']['sum_clear_amount'], merge_format_total)
        sheet.write(x,10,data['data']['sum_receive'], merge_format_total)
        sheet.write(x,11,data['data']['sum_paid'], merge_format_total)

        return workbook

