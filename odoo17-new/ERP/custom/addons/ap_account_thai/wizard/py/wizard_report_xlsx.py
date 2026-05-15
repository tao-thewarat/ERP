# -*- encoding: utf-8 -*-

from odoo import api, fields, models, tools, _
from odoo.tools.safe_eval import safe_eval
from odoo.exceptions import UserError
from datetime import timedelta
from operator import itemgetter
from io import BytesIO
from urllib.request import urlopen
from PIL import Image
import xlsxwriter
import time
import base64
import codecs
import os.path


class ReportXlsxAbstract(models.AbstractModel):
    _name = 'report.ac_account_thai.report_xlsx'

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
        return workbook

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
        if self.env.context.get('active_model'):
            objs = self.env[self.env.context.get('active_model')].browse(docids)
            data['form'] = objs.read()[0]
            result = objs.get_details(data['form'])
            data.update({'docids':result['docids'],'lines':result['lines'],})
        return data

    @api.multi
    def generate_xlsx_report(self, workbook, data):
        docids = data['docids'] if data['docids'] else []
        lines = data['lines'] if data['lines'] else []

        sheet = workbook.add_worksheet('report_name') # self.get_report_name()
        workbook, sheet, formats = self.get_header_xlsx(sheet)

        return workbook

    @api.multi
    def get_header_xlsx(self, workbook, sheet, header=False):
        formats = self.get_format(workbook)
        row = 1
        if header:
            company_id = self.env['res.company']._company_default_get()
            #user = self.env['res.users'].browse(self.env.context['uid'])
            company_name = company_id.name + (company_id.partner_id.branch_ref == '00000' and ' (สำนักงานใหญ่)' or '')
            #company_address = company_id.partner_id.full_address or ''
            company_address =  ((company_id.partner_id.street and company_id.partner_id.street+' ' or '')
                + (company_id.partner_id.street2 and company_id.partner_id.street2+' ' or '')
                + (company_id.partner_id.city and company_id.partner_id.city+' ' or '')
                + (company_id.partner_id.state_id and company_id.partner_id.state_id.name + ' ' or '')
                + (company_id.partner_id.zip and company_id.partner_id.zip or ''))
            company_phone = 'Tel '+ (company_id.partner_id.phone or '')
            company_email = (company_id.partner_id.email or '') + (company_id.partner_id.website or '')
            company_tin = 'เลขประจำตัวผู้เสียภาษี ' + (company_id.partner_id.tin or '')
            # company_id.logo

            my_path = os.path.abspath(os.path.dirname(__file__))
            image_path = os.path.join(my_path, "../static/image/image.png")
            #image_path = '/home/odoo11/source/addons-internal-11.0/ac_account_thai/static/image/image.png'
            bound_width_height = (140, 100)
            x_scale, y_scale = self.calculate_scale(image_path, bound_width_height)
            sheet.insert_image('A1', image_path, {'x_scale': x_scale, 'y_scale': y_scale})
            #sheet.insert_image('A1', image_path, {'x_scale': 0.15, 'y_scale': 0.15})

            tspace = '                    '
            sheet.merge_range('A1:J1', tspace + '   ' + company_name ,formats['comp'])
            sheet.merge_range('A2:J2', tspace + '          ' + company_address ,formats['left'])
            sheet.merge_range('A3:J3', tspace + '          ' + company_phone ,formats['left'])
            sheet.merge_range('A4:J4', tspace + '          ' + company_email ,formats['left'])
            sheet.merge_range('A5:J5', tspace + '          ' + company_tin ,formats['left'])
            sheet.merge_range('A6:J6', '')
            #sheet.set_row(5, 30)
            row = 7

        #sheet.write_string('A2', 'text here')
        #sheet.write_number('A2', 2.3451)
        #sheet.write_datetime('A2', datetime, date_format)
        #sheet.write_boolean('A2', False)
        #sheet.write_blank('A2', None, format)
        #sheet.write_formula('A6', '=SUM(B1:B5)')
        #sheet.write_url('A3', 'https://www.python.org/')

        return workbook, sheet, formats

    @api.multi
    def get_format(self, workbook):
        #sheet = workbook.add_worksheet(sheet_name)
        merge_format = workbook.add_format({'align': 'center', 'valign': 'vcenter'})
        format_comp = workbook.add_format({'align': 'left', 'valign': 'vcenter', 'font_name': 'Loma', 'font_size':11, 'bold' : 1})
        format_addr = workbook.add_format({'align': 'left', 'valign': 'vcenter', 'font_name': 'Loma', 'font_size':9, 'bold' : 1})
        format_title = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'font_name': 'Loma', 'font_size':14, 'bold' : 1})

        format_hcenter = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'font_name': 'Loma', 'font_size':11, 'bold' : 1})
        format_hleft = workbook.add_format({'align': 'left', 'valign': 'vcenter', 'font_name': 'Loma', 'font_size':11, 'bold' : 1})
        format_hright = workbook.add_format({'align': 'right', 'valign': 'vcenter', 'font_name': 'Loma', 'font_size':11, 'bold' : 1})

        format_tcenter = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'font_name': 'Loma', 'font_size':9, 'bold': 1, 'top': 1, 'bottom': 1 })
        format_tleft = workbook.add_format({'align': 'left', 'valign': 'vcenter', 'font_name': 'Loma', 'font_size':9, 'bold': 1, 'top': 1, 'bottom': 1 })
        format_tright = workbook.add_format({'align': 'right', 'valign': 'vcenter', 'font_name': 'Loma', 'font_size':9, 'bold': 1, 'top': 1, 'bottom': 1 })
        format_tnum = workbook.add_format({'align': 'right', 'valign': 'top', 'font_name': 'Loma', 'font_size':9, 'bold': 1, 'top': 1, 'bottom': 1, 'num_format': '#,##0.00', 'text_wrap': 1})

        format_bcenter = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'font_name': 'Loma', 'font_size':9, 'bold': 1})
        format_bleft = workbook.add_format({'align': 'left', 'valign': 'vcenter', 'font_name': 'Loma', 'font_size':9, 'bold': 1})
        format_bright = workbook.add_format({'align': 'right', 'valign': 'vcenter', 'font_name': 'Loma', 'font_size':9, 'bold': 1})
        format_bnum = workbook.add_format({'align': 'right', 'valign': 'top', 'font_name': 'Loma', 'font_size':9, 'bold': 1, 'num_format': '#,##0.00', 'text_wrap': 1})

        format_center = workbook.add_format({'align': 'center', 'valign': 'top', 'font_name': 'Loma', 'font_size':9, 'text_wrap': 1})
        format_left = workbook.add_format({'align': 'left', 'valign': 'top', 'font_name': 'Loma', 'font_size':9, 'text_wrap': 1})
        format_right = workbook.add_format({'align': 'right', 'valign': 'top', 'font_name': 'Loma', 'font_size':9, 'text_wrap': 1})

        format_num = workbook.add_format({'align': 'right', 'valign': 'top', 'font_name': 'Loma', 'font_size':9, 'num_format': '#,##0.00', 'text_wrap': 1})
        format_date = workbook.add_format({'align': 'center', 'valign': 'top', 'font_name': 'Loma', 'font_size':9, 'num_format': 'dd/mm/yyyy', 'text_wrap': 1})

        formats = {
            'comp': format_comp ,
            'addr': format_addr ,
            'title': format_title ,
            'hcenter': format_hcenter ,
            'hleft': format_hleft ,
            'hright': format_hright ,
            'tcenter': format_tcenter ,
            'tleft': format_tleft ,
            'tright': format_tright ,
            'tnum': format_tnum ,
            'bcenter': format_bcenter ,
            'bleft': format_bleft ,
            'bright': format_bright ,
            'bnum': format_bnum ,
            'center': format_center ,
            'left': format_left ,
            'right': format_right ,
            'num': format_num ,
            'date': format_date ,
            }

        return formats

    @api.multi
    def calculate_scale(self, file_path, bound_size):
        # check the image size without loading it into memory
        im = Image.open(file_path)
        #im.resize(bound_size, Image.ANTIALIAS)
        original_width, original_height = im.size
        #im.show()
        #im.seek(0)

        # calculate the resize factor, keeping original aspect and staying within boundary
        bound_width, bound_height = bound_size
        x_scale = float(bound_width) / original_width
        y_scale = float(bound_height) / original_height
        return x_scale, y_scale

    @api.multi
    def get_char(self, num):
        # ord('char') A-Z =>> 65-90
        # chr(num) 65-90 =>> A-Z
        arr = []
        if num > 26:
            arr.append((num - (num % 26)) / 26)
            arr.append(num % 26)
        else:
            arr.append(num % 26)

        char = ''.join([chr(int(o)+64) for o in arr])
        #char = ''
        #for o in arr:
            #char += chr(int(o)+64)

        #count = 0
        #while count < 5:
            #count += 1

        result = char
        return result

