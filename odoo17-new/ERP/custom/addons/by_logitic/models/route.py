# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import _, api, fields, models

class LogisticRoute(models.Model):
    _name = 'logistic.route'
    _description = 'Logistic Route'

    name = fields.Char('ชื่อสายรถ', required=True) # เช่น สายเหนือ-1, สายอีสาน-ตอนล่าง
    state_ids = fields.Many2many('res.country.state', string='จังหวัดในเส้นทาง')
    vehicle_id = fields.Many2one('fleet.vehicle', string='รถประจำสาย') # เชื่อมกับโมดูล Fleet
    driver_id = fields.Many2one('res.users', string='คนขับรถประจำ')

    # เปลี่ยนจากการใช้จังหวัด มาเป็นรหัสไปรษณีย์ (หรือใช้ควบคู่กัน)
    zip_ids = fields.Char(
        string='รหัสไปรษณีย์ในเส้นทาง', 
        help="ระบุรหัสไปรษณีย์ที่อยู่ในสายนี้ แยกด้วยเครื่องหมายคอมม่า เช่น 10110, 10120"
    )