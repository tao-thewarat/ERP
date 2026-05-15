from odoo import models, fields, api
from datetime import date, timedelta
import calendar

class BillingSchedule(models.Model):
    _name = 'billing.schedule'
    _description = 'Vendor Billing Schedule'

    name = fields.name = fields.Char(string="Schedule Name", required=True)
    line_ids = fields.One2many('billing.schedule.line', 'schedule_id', string="Monthly Rules")
    active = fields.Boolean(default=True)


class BillingScheduleLine(models.Model):
    _name = 'billing.schedule.line'
    _description = 'Monthly Billing Rule'
    _rec_name= 'invoice_month'
    _order = 'invoice_month'


    schedule_id = fields.Many2one('billing.schedule', string="Schedule Reference", ondelete='cascade')
    
    # 1. เดือนของ Invoice
    invoice_month = fields.Selection([
        ('1', 'มกราคม'), ('2', 'กุมภาพันธ์'), ('3', 'มีนาคม'), ('4', 'เมษายน'),
        ('5', 'พฤษภาคม'), ('6', 'มิถุนายน'), ('7', 'กรกฎาคม'), ('8', 'สิงหาคม'),
        ('9', 'กันยายน'), ('10', 'ตุลาคม'), ('11', 'พฤศจิกายน'), ('12', 'ธันวาคม')
    ], string="Invoice เดือน", required=True)

    # 2. ช่วงวันที่รับวางบิล (เช่น 2-3)
    submit_start_day = fields.Integer(string="วันที่เริ่มวางบิล")
    submit_end_day = fields.Integer(string="วันที่จบวางบิล")
    
    # 3. เดือนที่รับวางบิล (มักจะเป็นเดือนถัดไปจาก Invoice month)
    submit_month_offset = fields.Integer(string="เดือนที่รับวางบิล (Offset)", default=1, 
                                         help="ระบุจำนวนเดือนถัดไป เช่น 1 คือเดือนถัดไปจากบิล")

    # 4. รายละเอียดวันรับเช็ค
    payment_day = fields.Integer(string="วันที่รับเช็ค")
    is_last_day = fields.Boolean(string="รับเช็คสิ้นเดือน")

    # 5. ช่วงเวลา (ตามไฟล์แนบคือ 13.30 - 16.00)
    time_start = fields.Float(string="ตั้งแต่เวลา", help="ใช้รูปแบบ Decimal เช่น 13.5 = 13:30")
    time_end = fields.Float(string="จนถึงเวลา", help="เช่น 16.0 = 16:00")

    _sql_constraints = [
        ('unique_month', 'unique(schedule_id, invoice_month)', 'Month must be unique per schedule!')
    ]