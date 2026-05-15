from odoo import api, Command, fields, models, SUPERUSER_ID, _
from odoo.exceptions import UserError


# # class StockPicking(models.Model):
# #     _inherit = 'stock.picking'

# #     stock_request_id = fields.Many2one(
# #         'stock.request',
# #         string="Stock Request",
# #         ondelete="set null"
# #     )

# #     dest_warehouse = fields.Many2one(
# #             comodel_name='stock.warehouse',
# #             string='To Warehouse')

class StockRequestLine(models.Model):
    _inherit = 'stock.request.line'
    _description = 'Stock Request Line'

    # --- Fields Definition ---

    # เพิ่ม store=True เพื่อให้ Domain ทำงานใน List View ได้เสถียรขึ้น
    secondary_uom_ids = fields.Many2many(
        'uom.uom', 
        string="Secondary Uom Ids",
        compute='_compute_secondary_product_uom',
        store=False,   # ใช้ True หากต้องการให้ค้นหา (Search) ได้ หรือ False หากต้องการประหยัดพื้นที่ DB
        readonly=False
    )


    secondary_product_uom_id = fields.Many2one(
        'uom.uom', string='Secondary UoM',
        compute='_compute_secondary_product_uom', store=True, readonly=False,
        help="Select the Secondary Uom",
        domain="[('id', 'in', secondary_uom_ids)]"
        )


    secondary_product_uom_qty = fields.Float(
        string='Secondary Quantity',
        digits='Product Unit of Measure',
        default=1.0
    )

    is_secondary_readonly = fields.Boolean(
        string="Is Secondary UoM Active",
        compute='_compute_is_secondary_readonly'
    )
    ratio = fields.Float(
        string='Ratio',
        help="Choose the ratio with the base Unit of Measure.",
        default=1.0 ,
        digits=(16, 4)  
    )

    # --- Compute Methods ---
    @api.depends('quantity', 'unit_price', 'is_secondary_readonly', 'secondary_product_uom_qty')
    def _compute_amount(self):
        # 1. รัน Logic เดิมของ Parent ก่อน (ถ้ามี)
        super()._compute_amount()
        
        # 2. ทำ Logic เพิ่มเติมเฉพาะส่วนของเรา
        for line in self:
            if line.is_secondary_readonly:
                # กรณีเป็น Secondary ให้คำนวณทับค่าเดิม (Override value)
                line.amount_subtotal = (line.secondary_product_uom_qty or 0.0) * (line.unit_price or 0.0)



    @api.depends('product_id')
    def _compute_secondary_product_uom(self):
        """Compute the available secondary uoms in real-time"""
        for rec in self:
            product_tmpl = rec.product_id.product_tmpl_id
            # 1. ตรวจสอบว่าสินค้าต้องใช้ Secondary UoM หรือไม่
            if product_tmpl and product_tmpl.is_need_secondary_uom:
                # ดึงรายการ uom_id ทั้งหมดจาก secondary_uom_ids ของสินค้า
                all_secondary_uoms = product_tmpl.secondary_uom_ids.mapped('secondary_uom_id')
                rec.secondary_uom_ids = [(6, 0, all_secondary_uoms.ids)]
                # กำหนดค่าเริ่มต้นให้กับฟิลด์ตัวเลือกหลัก (ถ้าจำเป็น)
                if not rec.secondary_product_uom_id:
                    rec.secondary_product_uom_id = product_tmpl.uom_id
            else:
                # ถ้าไม่เข้าเงื่อนไข ให้ล้างค่าว่าง
                rec.secondary_uom_ids = [(5, 0, 0)]


    @api.depends('product_id', 'product_id.is_need_secondary_uom')
    def _compute_is_secondary_readonly(self):
        """ ตรวจสอบว่าสินค้าจำเป็นต้องใช้ Secondary UoM หรือไม่ """
        for line in self:
            product_template_id = line.product_id.product_tmpl_id
            line.is_secondary_readonly = product_template_id.is_need_secondary_uom



    @api.onchange("product_id")
    def _onchange_product_id_secondary(self): # เปลี่ยนชื่อให้สื่อความหมาย
        """ดึงค่าต้นทุนและหน่วยรองเมื่อเปลี่ยนสินค้า"""
        # เรียกใช้งานฟังก์ชัน onchange เดิมของ Odoo (ถ้ามี)
        res = super()._onchange_product_id() if hasattr(super(), '_onchange_product_id') else {}
        
        for line in self:
            if line.product_id:
                product_tmpl = line.product_id.product_tmpl_id
                
                # --- ส่วนดึงราคาต้นทุน (Cost Price) ---
                # ใช้ standard_price จากสินค้ามาใส่ใน unit_price
                line.unit_price = line.product_id.standard_price

                # --- ส่วนจัดการ Secondary UoM เดิมของคุณ ---
                uom_ids = product_tmpl.secondary_uom_ids.mapped('secondary_uom_id')
                
                if uom_ids:
                    line.secondary_product_uom_id = uom_ids[0].id
                    line.secondary_product_uom_qty = 0.0
                else:
                    line.secondary_product_uom_id = False
                    
            else:
                line.unit_price = 0.0
        return res



    # --- Business Logic / Onchange ---

    @api.onchange('uom_id', 'secondary_product_uom_qty')
    def _onchange_secondary_uom_logic(self):
        """ คำนวณกลับมาเป็น Quantity หลัก โดยใช้ Ratio จากตาราง secondary.uom.line """
        for line in self:
            # Guard Clauses: ข้ามถ้าเงื่อนไขไม่ครบ
            if not (line.is_secondary_readonly and line.product_id and line.uom_id):
                continue
            tmpl = line.product_id.product_tmpl_id
            if not tmpl.is_need_secondary_uom:
                continue
            # ค้นหา Ratio จาก secondary_uom_ids ของ Template โดยตรง (เร็วกว่า search ใน database ใหม่)
            secondary_line = tmpl.secondary_uom_ids.filtered(
                lambda l: l.secondary_uom_id == line.uom_id
            )
            if secondary_line:
                # ใช้ค่าจากบรรทัดแรกที่เจอ
                ratio = secondary_line[0].secondary_uom_ratio
                line.ratio = ratio
                line.quantity = line.secondary_product_uom_qty * ratio


    # --- Integration with Sale Order ---
    def _prepare_stock_move_vals(self, picking, price_unit, product_uom_qty, product_uom, group):
        """ 
        ส่งค่า Secondary UoM ไปยัง Stock Move เมื่อมีการเรียกใช้งาน
        """
        res = super()._prepare_stock_move_vals(picking, price_unit, product_uom_qty, product_uom, group)
        
        # อัปเดตค่าใหม่เพิ่มเข้าไปใน Dictionary
        res.update({
            'secondary_product_uom_id': self.secondary_product_uom_id.id, # แนะนำเช็คชื่อฟิลด์ให้ตรงกับ model ปลายทาง
            'secondary_product_uom_qty': self.secondary_product_uom_qty,
            'secondary_uom_ids': [(6, 0, self.secondary_uom_ids.ids)],
            'is_secondary_readonly': self.is_secondary_readonly,
        })
        return res
    
