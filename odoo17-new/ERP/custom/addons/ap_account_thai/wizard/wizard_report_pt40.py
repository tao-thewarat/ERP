# -*- encoding: utf-8 -*-

from odoo import api, fields, models, tools, _
from odoo.tools.safe_eval import safe_eval
from odoo.exceptions import UserError
from datetime import datetime
from datetime import timedelta
from operator import itemgetter
from dateutil.relativedelta import relativedelta
import pytz
import logging
import time
import base64
import os
import webbrowser
from io import StringIO



class wizard_report_pt40(models.TransientModel):
    _name = 'wizard.report.pt40'

    @api.multi
    def _get_year(self):
        tmp = int(datetime.now().strftime('%Y')) + 543 # '%Y-%m-%d'
        year = self.env['account.tax_year'].search([('name','=',tmp)])
        if not year:
            year = self.env['account.tax_year'].create({'name':tmp})
        return year.id

    @api.multi
    def _get_month(self):
        month = datetime.now().strftime('%m') # '%Y-%m-%d'
        return month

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

    company_id = fields.Many2one('res.company', 'Company', required=True, default=lambda self: self.env['res.company']._company_default_get())
    branch_id = fields.Many2one('res.company', 'Branch')

    date_from = fields.Date('Start Date', required=True, default=_get_date_start)
    date_to = fields.Date('End Date', required=True, default=_get_date_end)

    check01 = fields.Boolean(string='1. การธนาคาร')
    check02 = fields.Boolean(string='2. การประกอบธุรกิจเงินทุน')
    check03 = fields.Boolean(string='3. การประกอบธุรกิจหลักทรัพย์')
    check04 = fields.Boolean(string='4. การประกอบธุรกิจเครดิตฟองซิเอร์')
    check05 = fields.Boolean(string='5. การรับประกันชีวิต')
    check06 = fields.Boolean(string='6. การรับจำนำ')
    check07 = fields.Boolean(string='7. การประกอบกิจการโดยปกติเยี่ยงธนาคารพาณิชย์')
    check08 = fields.Boolean(string='8. การขายอสังหาริมทรัพย์เปนทางค้าหรือหากำไร')
    check09 = fields.Boolean(string='9. การซื้อและขายคืนหลักทรัพย์')
    check10 = fields.Boolean(string='10. การประกอบธุรกิจแฟกเตอริง')
    check11 = fields.Boolean(string='11. การประกอบกิจการตามพระราชกฤษฎีกาฉบับที่ 469')

    check07_1 = fields.Boolean(string='ต้องจดทะเบียนภาษีธุรกิจเฉพาะ')
    check07_2 = fields.Boolean(string='ไม่ต้องจดทะเบียนภาษีธุรกิจเฉพาะ')

    check08_1 = fields.Boolean(string='ต้องจดทะเบียนภาษีธุรกิจเฉพาะ')
    check08_2 = fields.Boolean(string='ไม่ต้องจดทะเบียนภาษีธุรกิจเฉพาะ')
    check08_a = fields.Boolean(string='3.0%')
    check08_b = fields.Boolean(string='0.1%')

    check11_1 = fields.Boolean(string='ต้องจดทะเบียนภาษีธุรกิจเฉพาะ')
    check11_2 = fields.Boolean(string='ไม่ต้องจดทะเบียนภาษีธุรกิจเฉพาะ')

    base1_1 = fields.Float(string='1.1')
    base1_2 = fields.Float(string='1.2')
    base2_1 = fields.Float(string='2.1')
    base2_2 = fields.Float(string='2.2')
    base3_1 = fields.Float(string='3.1')
    base3_2 = fields.Float(string='3.2')
    base4_1 = fields.Float(string='4.1')
    base4_2 = fields.Float(string='4.2')
    base5_1 = fields.Float(string='5.1')
    base6_1 = fields.Float(string='6.1')
    base6_2 = fields.Float(string='6.2')
    base7_1 = fields.Float(string='7.1')
    base7_2 = fields.Float(string='7.2')
    base8_1 = fields.Float(string='8.1')
    base9_1 = fields.Float(string='9.1')
    base10_1 = fields.Float(string='10.1')
    base11_1 = fields.Float(string='11.1')
    base11_2 = fields.Float(string='11.2')
    base11_3 = fields.Float(string='11.3')
    #base12 = fields.Float(string='12. รวมยอดภาษีธุรกิจเฉพาะ')
    #base13 = fields.Float(string='13. เงินเพิ่ม (ถ้ามี)')
    #base14 = fields.Float(string='14. เบี้ยปรับ (ถ้ามี)')

    tax1_1 = fields.Float(string='1.1')
    tax1_2 = fields.Float(string='1.2')
    tax2_1 = fields.Float(string='2.1')
    tax2_2 = fields.Float(string='2.2')
    tax3_1 = fields.Float(string='3.1')
    tax3_2 = fields.Float(string='3.2')
    tax4_1 = fields.Float(string='4.1')
    tax4_2 = fields.Float(string='4.2')
    tax5_1 = fields.Float(string='5.1')
    tax6_1 = fields.Float(string='6.1')
    tax6_2 = fields.Float(string='6.2')
    tax7_1 = fields.Float(string='7.1')
    tax7_2 = fields.Float(string='7.2')
    tax8_1 = fields.Float(string='8.1')
    tax9_1 = fields.Float(string='9.1')
    tax10_1 = fields.Float(string='10.1')
    tax11_1 = fields.Float(string='11.1')
    tax11_2 = fields.Float(string='11.2')
    tax11_3 = fields.Float(string='11.3')
    tax12 = fields.Float(string='12. รวมยอดภาษีธุรกิจเฉพาะ')
    tax13 = fields.Float(string='13. เงินเพิ่ม (ถ้ามี)')
    tax14 = fields.Float(string='14. เบี้ยปรับ (ถ้ามี)')
    tax15 = fields.Float(string='15')
    tax16 = fields.Float(string='16')
    tax17 = fields.Float(string='17')

    send_type = fields.Selection([
        ('out','แยกยื่นเป็นรายสถานประกอบการ เป็นแบบ ของ'),
        ('in','ยื่นรวมกันที่ (ตามที่ได้ยื่นคำขอ และได้รับอนุมัติแล้ว)'),
        ], string='Send Type', default='out', required=True)
    print_type = fields.Selection([('att', 'Attach'),('cov', 'Cover')], string='Print Type', default='cov', required=True)

    #year = fields.Many2one('account.tax_year', string='Year', default= _get_year)
    year = fields.Char(string='Year')
    month = fields.Selection([
        ('01','มกราคม'),
        ('02','กุมภาพันธ์'),
        ('03','มีนาคม'),
        ('04','เมษายน'),
        ('05','พฤษภาคม'),
        ('06','มิถุนายน'),
        ('07','กรกฎาคม'),
        ('08','สิงหาคม'),
        ('09','กันยายน'),
        ('10','ตุลาคม'),
        ('11','พฤศจิกายน'),
        ('12','ธันวาคม'),
        ], string='Month') # default= _get_month
    month_th = fields.Char(string='Month th')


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
        result = self._print_report(data)
        return result

    @api.multi
    def _print_report(self, data):
        result = {}
        if data['form']['print_type'] in ('att'):
            result = self.env.ref('ac_account_thai.wizard_report_pt40_attach').report_action(self, data=data)
        if data['form']['print_type'] in ('cov'):
            result = self.env.ref('ac_account_thai.wizard_report_pt40_cover').report_action(self, data=data)
        return result


class report_pt40(models.AbstractModel):
    _name = 'report.ac_account_thai.report_pt40'

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        result = self.get_details(data['form'])
        data.update(result)
        return data

    @api.model
    def get_details(self, data):
        obj_id = data['id']
        docids = self.env['wizard.report.pt40'].browse(obj_id)
        #docids = self.env['wizard.report.pt40'].search(filters)

        date_from = data['date_from']
        date_to = data['date_to']

        total = 0
        for obj in docids:

            if obj.check01:
                obj.tax1_1 = obj.base1_1 * 0.03
                obj.tax1_2 = obj.base1_2 * 0.03
                total += obj.tax1_1 + obj.tax1_2
            else:
                obj.base1_1 = obj.base1_2 = 0
                obj.tax1_1 = obj.tax1_2 = 0

            if obj.check02:
                obj.tax2_1 = obj.base2_1 * 0.03
                obj.tax2_2 = obj.base2_2 * 0.03
                total += obj.tax2_1 + obj.tax2_2
            else:
                obj.base2_1 = obj.base2_2 = 0
                obj.tax2_1 = obj.tax2_2 = 0

            if obj.check03:
                obj.tax3_1 = obj.base3_1 * 0.03
                obj.tax3_2 = obj.base3_2 * 0.03
                total += obj.tax3_1 + obj.tax3_2
            else:
                obj.base3_1 = obj.base3_2 = 0
                obj.tax3_1 = obj.tax3_2 = 0

            if obj.check04:
                obj.tax4_1 = obj.base4_1 * 0.03
                obj.tax4_2 = obj.base4_2 * 0.03
                total += obj.tax4_1 + obj.tax4_2
            else:
                obj.base4_1 = obj.base4_2 = 0
                obj.tax4_1 = obj.base4_2 = 0

            if obj.check05:
                obj.tax5_1 = obj.base5_1 * 0.025
                total += obj.tax5_1
            else:
                obj.base5_1 = 0
                obj.tax5_1 = 0

            if obj.check06:
                obj.tax6_1 = obj.base6_1 * 0.025
                obj.tax6_2 = obj.base6_2 * 0.025
                total += obj.tax6_1 + obj.tax6_2
            else:
                obj.base6_1 = obj.base6_2 = 0
                obj.tax6_1 = obj.tax6_2 = 0

            if obj.check07:
                obj.tax7_1 = obj.base7_1 * 0.03
                obj.tax7_2 = obj.base7_2 * 0.03
                total += obj.tax7_1 + obj.tax7_2
            else:
                obj.base7_1 = obj.base7_2 = 0
                obj.tax7_1 = obj.tax7_2 = 0

            if obj.check08:
                tax = 0
                tax = 0.03 if obj.check08_a else tax
                tax = 0.001 if obj.check08_b else tax
                obj.tax8_1 = obj.base8_1 * tax
                total += obj.tax8_1
            else:
                obj.base8_1 = obj.tax8_1 = 0

            if obj.check09:
                obj.tax9_1 = obj.base9_1 * 0.03
                total += obj.tax9_1
            else:
                obj.base9_1 = obj.tax9_1 = 0

            if obj.check10:
                obj.tax10_1 = obj.base10_1 * 0.03
                total += obj.tax10_1
            else:
                obj.base10_1 = obj.tax10_1 = 0

            if obj.check11:
                obj.tax11_1 = obj.base11_1 * 0.001
                obj.tax11_2 = obj.base11_2 * 0.001
                obj.tax11_3 = obj.base11_3 * 0.001
                total += obj.tax11_1 + obj.tax11_2 + obj.tax11_3
            else:
                obj.base11_1 = obj.base11_2 = obj.base11_3 = 0
                obj.tax11_1 = obj.tax11_2 = obj.tax11_3 = 0

            obj.tax12 = total
            if obj.print_type != 'cov':
                obj.tax13 = 0
                obj.tax14 = 0
            obj.tax15 = obj.tax12 + obj.tax13 + obj.tax14
            obj.tax16 = obj.tax15 * 0.1
            obj.tax17 = obj.tax15 + obj.tax16

            year = time.strftime('%Y',time.strptime(date_to,'%Y-%m-%d'))
            month = time.strftime('%m',time.strptime(date_to,'%Y-%m-%d'))
            obj.year = str(int(year) + 543)
            obj.month = month
            obj.month_th = self.get_month_th(obj.month)


        lines = []

        data.update(docids.read()[0])
        result = {'data': data, 'docids': docids, 'lines': lines,}
        return result

    @api.model
    def get_month_th(self, data):
        result = ''
        if data == '01':
            result = 'มกราคม' #       ( January)
        if data == '02':
            result = 'กุมภาพันธ์' #    ( February)
        if data == '03':
            result = 'มีนาคม' #         ( March)
        if data == '04':
            result = 'เมษายน' #         ( April)
        if data == '05':
            result = 'พฤษภาคม' #    ( May)
        if data == '06':
            result = 'มิถุนายน' #      ( June)
        if data == '07':
            result = 'กรกฎาคม' #    ( July)
        if data == '08':
            result = 'สิงหาคม' #      ( August)
        if data == '09':
            result = 'กันยายน' #      ( September)
        if data == '10':
            result = 'ตุลาคม' #         ( October)
        if data == '11':
            result = 'พฤศจิกายน' #  ( November)
        if data == '12':
            result = 'ธันวาคม' #       ( December)
        return result


class report_pt40_attach(models.AbstractModel):
    _inherit = 'report.ac_account_thai.report_pt40'
    _name = 'report.ac_account_thai.report_pt40_attach'

class report_pt40_cover(models.AbstractModel):
    _inherit = 'report.ac_account_thai.report_pt40'
    _name = 'report.ac_account_thai.report_pt40_cover'


class account_tax_year(models.Model):
    _name = 'account.tax_year'
    _order = 'name desc'

    name = fields.Char(string='Year')
