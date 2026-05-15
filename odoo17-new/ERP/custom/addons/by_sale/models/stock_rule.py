from odoo import models, fields, api
import logging
_logger = logging.getLogger(__name__)
from odoo.exceptions import UserError

# # class StockRule(models.Model):
# #     _inherit = 'stock.rule'

# #     def _run_pull(self, procurements):
# #         """
# #         Overriding _run_pull เพื่อดักจับการสร้าง Picking
# #         """
# #         # เพิ่ม context เพื่อไปดักในระดับ Picking หรือเพื่อให้รู้ว่ามาจาก Rule นี้
# #         return super(StockRule, self.with_context(force_picking_draft=True))._run_pull(procurements)


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    subject = fields.Char( string='WH Address' , required=False)

    # # # @api.model
    # # # def get_views(self, views, options=None):
    # # #     """
    # # #     Overwrite get_views เพื่อกรองเมนูในปุ่ม Print ตามเงื่อนไข
    # # #     """
    # # #     res = super().get_views(views, options=options)
        
    # # #     # ตรวจสอบว่ามีข้อมูล 'print' (Report actions) ในผลลัพธ์หรือไม่
    # # #     if 'print' in res.get('actions', {}):
    # # #         new_print_actions = []
            
    # # #         # ดึง Context หรือข้อมูลประกอบเพื่อระบุ Picking Type
    # # #         # หมายเหตุ: get_views มักจะทำงานในระดับภาพรวมของ View 
    # # #         # หากต้องการเช็คละเอียดถึงระดับ Record ต้องเช็คผ่าน default_picking_type_id ใน context
    # # #         context = self.env.context
    # # #         picking_type_id = context.get('default_picking_type_id') or context.get('active_id')
            
    # # #         # ค้นหาข้อมูล Picking Type เพื่อดูว่าเป็น 'outgoing' หรือไม่
    # # #         picking_type = False
    # # #         if picking_type_id:
    # # #             picking_type = self.env['stock.picking.type'].browse(picking_type_id)

    # # #         for action in res['actions']['print']:
    # # #             # สมมติว่า XML ID ของ Picking Operations คือ 'stock.action_report_picking'
    # # #             # และเราต้องการลบออกเมื่อเป็นการส่งออก (outgoing)
    # # #             is_picking_ops = action.get('xml_id') == 'stock.action_report_picking'
                
    # # #             if is_picking_ops:
    # # #                 # Logic: ถ้าเป็น OUT ให้ข้าม (ลบออก) ไม่ต้องเพิ่มลงในลิสต์ใหม่
    # # #                 if picking_type and picking_type.code == 'outgoing':
    # # #                     continue
                
    # # #             new_print_actions.append(action)
            
    # # #         # อัปเดตรายการ Action ใหม่กลับเข้าไป
    # # #         res['actions']['print'] = new_print_actions

    # # #     return res

class StockMove(models.Model):
    _inherit = "stock.move"



    # ฟังก์ชันของ Odoo 17 ที่ใช้ดึงค่าจาก Sale Order Line มาลง Stock Move
    def _get_new_picking_values(self):
        res = super(StockMove, self)._get_new_picking_values()
        # ดึงค่า subject จาก Sale Order ต้นทางมาใส่ใน Picking
        if self.sale_line_id and self.sale_line_id.order_id.subject:
            res['subject'] = self.sale_line_id.order_id.subject

        if self.sale_line_id and self.sale_line_id.order_id.department_id:
            res['department_id'] = self.sale_line_id.order_id.department_id.id
        return res


    # # def _action_confirm(self, merge=True, merge_into=False):
    # #     # 1. รัน Standard Logic เพื่อให้เกิดการสร้าง Picking และเชื่อมโยง Move
    # #     res = super(StockMove, self)._action_confirm(merge=merge, merge_into=merge_into)
    # #     # 2. เช็กสัญญาณจาก Context ที่ส่งมาจาก Sale Order
    # #     if self.env.context.get('stay_at_draft_move'):
    # #         # บังคับสถานะ Move ในชุดนี้ให้กลับเป็น draft
    # #         res.write({'state': 'draft'})
    # #         if res.picking_id:
    # #             res.picking_id.write({'state': 'draft'})
    # #     return res