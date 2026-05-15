from odoo import models, fields, api
from odoo.exceptions import UserError

class UoM(models.Model):
    _inherit = 'uom.uom'

    def write(self, vals):
        # ตรวจสอบว่ามีการพยายามแก้ไขฟิลด์ 'name' หรือไม่
        if 'name' in vals:
            # ตรวจสอบสิทธิ์กลุ่ม Debug Mode (Technical Features)
            if not self.env.user.has_group('base.group_no_one'):
                raise UserError("คุณไม่มีสิทธิ์แก้ไขชื่อหน่วยนับ (Name) กรุณาเปิด Debug Mode หรือติดต่อผู้ดูแลระบบ")
        
        return super(UoM, self).write(vals)