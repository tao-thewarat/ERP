# Part of BrowseInfo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class StockPicking(models.Model):
    _inherit = 'stock.picking'

# 1. กำหนดฟิลด์และผูกเข้ากับ default method
    department_id = fields.Many2one(
        'hr.department', 
        string='Department', 
        default=lambda self: self._get_default_department()
    )
    
    branch_id = fields.Many2one(
        'res.branch', # เปลี่ยนชื่อโมเดลสาขาให้ตรงกับโมดูลที่คุณใช้งานจริง (เช่น res.branch หรือ res.company.branch)
        string='Branch', 
        default=lambda self: self._get_default_branch()
    )

    # 2. ฟังก์ชันหาค่า Default สำหรับ Department
    @api.model
    def _get_default_department(self):
        user = self.env.user
        # หาข้อมูลพนักงานของ User ปัจจุบันที่กำลังกดสร้างเอกสาร
        employee = self.env['hr.employee'].sudo().search([('user_id', '=', user.id)], limit=1)
        
        if employee and employee.department_id:
            return employee.department_id.id
        return False

    # 3. ฟังก์ชันหาค่า Default สำหรับ Branch
    @api.model
    def _get_default_branch(self):
        user = self.env.user
        if user.branch_id:
            return user.branch_id.id
        return False


    @api.onchange('branch_id')
    def _onchange_branch_id(self):
        selected_brach = self.branch_id
        if selected_brach:
            user_id = self.env['res.users'].browse(self.env.uid)
            user_branch = user_id.sudo().branch_id
            if user_branch and user_branch.id != selected_brach.id:
                raise UserError("Please select active branch only. Other may create the Multi branch issue. \n\ne.g: If you wish to add other branch then Switch branch from the header and set that.")