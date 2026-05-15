# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
import logging
from datetime import timedelta
from odoo import api, fields, models, tools, _
from operator import itemgetter
import pytz
import time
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


class wht_statement_report(models.AbstractModel):

    _name = 'report.ac_account_thai.wht_statement_report'

    @api.model
    def get_details(self, data):
        rec = []
        date_from = data['date_from']
        date_to = data['date_to']
        tax_type = data['tax_type']
        wht_type = data['wht_type']
        branch_id = data['branch_id']
        target_move = data['target_move']
        sum_base = sum_amount = 0.0
        count = 1

        sql = " SELECT tl.ref,\
                       tl.date,\
                       tl.invoice_id,\
                       tl.advance_clear_id,\
                       tl.petty_id,\
                       tl.payment_id,\
                       m.name,\
                       tl.partner_id,\
                       tl.name,\
                       tl.base,\
                       tl.tax_id,\
                       tl.amount,\
                       tl.state\
                FROM account_tax_line tl,\
                     account_move m,\
                     account_tax t,\
                     account_tax_group g\
                WHERE tl.move_id = m.id\
                  AND tl.tax_id = t.id\
                  AND t.tax_group_id = g.id\
                  AND g.tax_type = 'wht'\
                  AND tl.type_tax_use = '%s' " %(tax_type)

        if date_from and date_to:
            sql += " and tl.date >= '%s' and tl.date <= '%s' "%(date_from,date_to)

        if target_move == 'all':
            sql += " and m.state in ('draft','posted') "
        elif target_move == 'draft':
            sql += " and m.state = 'draft' "
        else:
            sql += " and m.state = 'posted' "

        if tax_type == 'sale':
            sql += " and tl.wht_type in ('pnd53','pnd3') "
        else:
            sql += " and tl.wht_type = '%s' "%(wht_type)
        if branch_id:
            sql += " and tl.branch_id = '%s' "%(branch_id[0])


        self.env.cr.execute(sql + " order by tl.date , tl.ref ")
        res = self.env.cr.fetchall()

        for ref , date , invoice_id , advance_clear_id , petty_id , payment_id , move_name , partner_id , des , base , tax_id , amount , state in res:
            iv_obj = self.env['account.invoice'].browse(invoice_id)
            tax_obj = self.env['account.tax'].browse(tax_id)
            pn_obj = self.env['res.partner'].browse(partner_id)

            if move_name:
                number = move_name
            if invoice_id:
                number = iv_obj.number
            if advance_clear_id:
                number = self.env['account.advance.clear'].browse(advance_clear_id).name
            if petty_id:
                number = self.env['account.petty.payment'].browse(petty_id).name
            # if payment_id:
            #     number = self.env['account.payment'].browse(payment_id).name


            rec.append({
                    'no': count,
                    'wht_no': ref and ref or '',
                    'date': date,
                    'name': number,
                    'partner_id': pn_obj and pn_obj.name or False,
                    'des': des,
                    'base': base,
                    'rate': tax_obj.amount,
                    'amount': amount,
                    'state': state,
                })

            count += 1
            if state != 'canceled':
                sum_base += base
                sum_amount += amount

        get = itemgetter('no','date','wht_no')
        rec.sort(key = get)
        month = time.strptime(date_from, '%Y-%m-%d').tm_mon
        year = time.strptime(date_from, '%Y-%m-%d').tm_year
        month_name = ''
        if month == 1:
            month_name = 'มกราคม'
        elif month == 2:
            month_name = 'กุมภาพันธ์'
        elif month == 3:
            month_name = 'มีนาคม'
        elif month == 4:
            month_name = 'เมษายน'
        elif month == 5:
            month_name = 'พฤษภาคม'
        elif month == 6:
            month_name = 'มิถุนายน'
        elif month == 7:
            month_name = 'กรกฎาคม'
        elif month == 8:
            month_name = 'สิงหาคม'
        elif month == 9:
            month_name = 'กันยายน'
        elif month == 10:
            month_name = 'ตุลาคม'
        elif month == 11:
            month_name = 'พฤศจิกายน'
        elif month == 12:
            month_name = 'ธันวาคม'

        if wht_type == 'pnd3':
            wht_type_name = 'ภงด.3'
        elif wht_type == 'pnd53':
            wht_type_name = 'ภงด.53'
        else:
            wht_type_name = 'ภงด.2'
        if tax_type == 'sale':
            wht_type_name = ''


        data.update({'sum_base': sum_base,
                     'sum_amount': sum_amount,
                     'month_year': month_name+' '+str(year+543),
                     'wht_type_name': wht_type_name,
                     'branch_id': branch_id and self.env['res.company'].browse(branch_id[0]).name or '',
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

class wht_statement_report_xls(models.AbstractModel):

    _name = 'report.ac_account_thai.wht_statement_report_xls'

    @api.multi
    def create_xlsx_report(self, docids, data):
        data = self.get_details(docids, data)
        file_data = io.BytesIO()
        workbook = xlsxwriter.Workbook(file_data, {'in_memory': True, 'encoding':'UTF-8'})
        workbook = self.generate_xlsx_report(workbook, data)
        return self.get_workbook_read(file_data, workbook)

    @api.model
    def get_details(self , docids, data):
        rec = []
        obj = self.env['wizard.wht.statement'].browse(docids)
        date_from = obj.date_from
        date_to = obj.date_to
        tax_type = obj.tax_type
        wht_type = obj.wht_type
        branch_id = obj.branch_id
        target_move = obj.target_move
        sum_base = sum_amount = 0.0
        count = 1

        sql = " SELECT tl.ref,\
                       tl.date,\
                       tl.invoice_id,\
                       tl.advance_clear_id,\
                       tl.petty_id,\
                       tl.payment_id,\
                       m.name,\
                       tl.partner_id,\
                       tl.name,\
                       tl.base,\
                       tl.tax_id,\
                       tl.amount,\
                       tl.state\
                FROM account_tax_line tl,\
                     account_move m,\
                     account_tax t,\
                     account_tax_group g\
                WHERE tl.move_id = m.id\
                  AND tl.tax_id = t.id\
                  AND t.tax_group_id = g.id\
                  AND g.tax_type = 'wht'\
                  AND tl.type_tax_use = '%s' " %(tax_type)

        if date_from and date_to:
            sql += " and tl.date >= '%s' and tl.date <= '%s' "%(date_from,date_to)

        if target_move == 'all':
            sql += " and m.state in ('draft','posted') "
        elif target_move == 'draft':
            sql += " and m.state = 'draft' "
        else:
            sql += " and m.state = 'posted' "

        if tax_type == 'sale':
            sql += " and tl.wht_type in ('pnd53','pnd3') "
        else:
            sql += " and tl.wht_type = '%s' "%(wht_type)
        if branch_id:
            sql += " and tl.branch_id = '%s' "%(branch_id.id)


        self.env.cr.execute(sql + " order by tl.date , tl.ref ")
        res = self.env.cr.fetchall()

        for ref , date , invoice_id , advance_clear_id , petty_id , payment_id , move_name , partner_id , des , base , tax_id , amount , state in res:
            iv_obj = self.env['account.invoice'].browse(invoice_id)
            tax_obj = self.env['account.tax'].browse(tax_id)
            pn_obj = self.env['res.partner'].browse(partner_id)

            if move_name:
                number = move_name
            if invoice_id:
                number = iv_obj.number
            if advance_clear_id:
                number = self.env['account.advance.clear'].browse(advance_clear_id).name
            if petty_id:
                number = self.env['account.petty.payment'].browse(petty_id).name
            if payment_id:
                number = self.env['account.payment'].browse(payment_id).name


            rec.append({
                    'no': count,
                    'wht_no': ref and ref or '',
                    'date': date,
                    'name': number,
                    'partner_id': pn_obj and pn_obj.name or False,
                    'des': des,
                    'base': base,
                    'rate': tax_obj.amount,
                    'amount': amount,
                    'state': state,
                })

            count += 1
            if state != 'canceled':
                sum_base += base
                sum_amount += amount

        get = itemgetter('no','date','wht_no')
        rec.sort(key = get)
        month = time.strptime(date_from, '%Y-%m-%d').tm_mon
        year = time.strptime(date_from, '%Y-%m-%d').tm_year
        month_name = ''
        if month == 1:
            month_name = 'มกราคม'
        elif month == 2:
            month_name = 'กุมภาพันธ์'
        elif month == 3:
            month_name = 'มีนาคม'
        elif month == 4:
            month_name = 'เมษายน'
        elif month == 5:
            month_name = 'พฤษภาคม'
        elif month == 6:
            month_name = 'มิถุนายน'
        elif month == 7:
            month_name = 'กรกฎาคม'
        elif month == 8:
            month_name = 'สิงหาคม'
        elif month == 9:
            month_name = 'กันยายน'
        elif month == 10:
            month_name = 'ตุลาคม'
        elif month == 11:
            month_name = 'พฤศจิกายน'
        elif month == 12:
            month_name = 'ธันวาคม'

        if wht_type == 'pnd3':
            wht_type_name = 'ภงด.3'
        elif wht_type == 'pnd53':
            wht_type_name = 'ภงด.53'
        else:
            wht_type_name = 'ภงด.2'
        if tax_type == 'sale':
            wht_type_name = ''


        data.update({'sum_base': sum_base,
                     'sum_amount': sum_amount,
                     'month_year': month_name+' '+str(year+543),
                     'wht_type_name': wht_type_name,
                     'branch_id': branch_id and branch_id.name or '',
                     'branch': branch_id and '['+branch_id.code+']'+' '+branch_id.name or '',
                     'logo': obj.company_id.logo,
                     'company_id': obj.company_id,
                     'target_move' : target_move,
                     'tax_type': tax_type,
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
        column_head_format = workbook.add_format({'align': 'center' , 'valign': 'vcenter' , 'font_name': 'Loma' , 'font_size':9 , 'bold' : 1})
        column_head_format.set_text_wrap()
        column_left_format = workbook.add_format({'align': 'left' , 'valign': 'vcenter' , 'font_name': 'Loma' , 'font_size':9 })
        column_right_format = workbook.add_format({'align': 'right' , 'valign': 'vcenter' , 'font_name': 'Loma' , 'font_size':9 ,'num_format': '#,##0.00'})
        column_center_format = workbook.add_format({'align': 'center' , 'valign': 'vcenter' , 'font_name': 'Loma' , 'font_size':9 })
        column_date_format = workbook.add_format({'num_format': 'dd/mm/yyyy','align': 'center','valign': 'vcenter','font_name': 'Loma' , 'font_size':9 })
        merge_format_total = workbook.add_format({'align': 'right' , 'valign': 'vcenter' , 'font_name': 'Loma' , 'font_size':9 , 'bold' : 1,'num_format': '#,##0.00' , 'bottom' : 1 , 'top' : 1})

        company_id = data['data']['company_id']
        company_name = company_id.name + (company_id.partner_id.branch_ref == '00000' and ' (สำนักงานใหญ่)' or '')
        sheet.merge_range('C1:L1',company_name ,merge_format_head)
        company_address =  (company_id.partner_id.street and company_id.partner_id.street+' ' or '')+(company_id.partner_id.street2 and company_id.partner_id.street2+' ' or '') + (company_id.partner_id.city and company_id.partner_id.city+' ' or '') + (company_id.partner_id.state_id and company_id.partner_id.state_id.name + ' ' or '') + (company_id.partner_id.zip and company_id.partner_id.zip or '')
        sheet.merge_range('C2:L2',company_address ,merge_format_child)
        company_phone = 'Tel '+ company_id.partner_id.phone
        sheet.merge_range('C3:L3',company_phone ,merge_format_child)
        company_email = (company_id.partner_id.email or '') + (company_id.partner_id.website or '')
        sheet.merge_range('C4:L4',company_email ,merge_format_child)
        company_tin = 'เลขประจำตัวผู้เสียภาษี ' + company_id.partner_id.tin
        sheet.merge_range('C5:L5',company_tin ,merge_format_child)
        sheet.merge_range('A6:L6','')

        if data['data']['tax_type'] == 'sale':
           report_name = 'ทะเบียนภาษีถูกหัก ณ ที่จาย'
        else:
           report_name = 'ทะเบียนภาษีหัก ณ ที่จ่าย ' + data['data']['wht_type_name']

        sheet.merge_range('A7:L8',report_name ,merge_format_report_name)
        sheet.merge_range('A9:L9','ประจำเดือน : '+ data['data']['month_year'],merge_format_report_name)
        sheet.merge_range('A10:I10',data['data']['branch'],merge_format_child)
        sheet.merge_range('J10:L10','สถานะ : ' + data['data']['target_move'],merge_format_right)

        sheet.merge_range('A11:A12','ลำดับ',column_head_format)
        sheet.merge_range('B11:B12','เลขที่เอกสาร',column_head_format)
        sheet.merge_range('C11:C12','วันที่เอกสาร',column_head_format)
        sheet.merge_range('D11:D12', 'เลขที่ใบสำคัญจ่าย', column_head_format)
        sheet.merge_range('E11:F12', 'เจ้าหนี้', column_head_format)
        sheet.merge_range('G11:H12', 'ประเภทรายการ', column_head_format)
        sheet.merge_range('I11:I12', 'ฐานภาษี', column_head_format)
        sheet.merge_range('J11:J12', 'อัตราภาษี', column_head_format)
        sheet.merge_range('K11:K12', 'จำนวนเงิน', column_head_format)
        sheet.merge_range('L11:L12', 'สถานะ', column_head_format)

        x = 12

        for i in data['lines']:
            y = 0
            for k,v in i.items():
                if k == date:
                    date_av = i['date']
                    date_av = datetime.strptime(date_av, '%Y-%m-%d')
                    sheet.write_datetime(x,y, date_av, column_date_format)
                elif k in ('base','rate','amount'):
                    if k in ('base','amount') and i['state'] != 'open':
                       sheet.write(x,y,'', column_right_format)
                    else:
                       sheet.write(x,y,i[k] , column_right_format)
                elif k == 'partner_id':
                    sheet.merge_range('E'+str(x+1)+':'+'F'+str(x+1),i[k] , column_left_format)
                    y += 1
                elif k == 'des':
                    sheet.merge_range('G'+str(x+1)+':'+'H'+str(x+1),i[k] , column_left_format)
                    y += 1
                elif k == 'state':
                     if v == 'open':
                        sheet.write(x,y,'ใช้งาน', column_center_format)
                     else:
                        sheet.write(x,y,'ไม่ใช้งาน' , column_center_format)
                else:
                    sheet.write(x,y,i[k] , column_center_format)
                y += 1
            x += 1

        sheet.write(x,8,data['data']['sum_base'], merge_format_total)
        sheet.write(x,10,data['data']['sum_amount'], merge_format_total)

        return workbook


