# -*- coding: utf-8 -*-
from odoo import api, fields, models


from odoo import api, fields, models, _

class SaleBlanketOrder(models.Model):
    _inherit = 'sale.blanket.order'

    # --- New Fields ---
    quotation_date = fields.Date(
        string='Quotation Date', 
        default=fields.Date.context_today,
        help="The date this quotation was issued."
    )
    delivery_term = fields.Char(
        string='Delivery Term',
        help="Terms of delivery (e.g., CIF, FOB, 7-10 Days)"
    )
    remark = fields.Text(
        string='Remark'
    )
    revision_number = fields.Integer(
        string='Revision Version', 
        default=0, 
        copy=False,
        readonly=True
    )
    is_revised = fields.Boolean(
        string="Has Revision", 
        default=False, 
        copy=False
    )


    # ชี้กลับไปที่เอกสารเดิม (ใบแม่)
    parent_id = fields.Many2one(
        'sale.blanket.order', 
        string='Original Order', 
        readonly=True, 
        copy=False
    )

    # รายการเอกสารที่ถูก Revise ออกไปจากใบนี้ (ใบลูกๆ)
    revision_ids = fields.One2many(
        'sale.blanket.order', 
        'parent_id', 
        string='Revision History', 
        readonly=True
    )

    def action_create_revision(self):
        for order in self:
            # เตรียมค่าสำหรับใบใหม่
            # ใช้ self.id เป็น parent_id ของใบใหม่
            new_name = f"{order.name.split('-R')[0]}-R{order.revision_number + 1}"
            
            copy_context = {
                'name': new_name,
                'revision_number': order.revision_number + 1,
                'parent_id': order.id, # เก็บ Link เชื่อมโยง
                'state': 'draft',
            }
            
            new_order = order.copy(copy_context)

            # ปรับสถานะใบเก่าเป็น Expired หรือ Cancel ตามความเหมาะสม
            order.write({
                'is_revised': True,
                # 'state': 'expired', # ถ้ามีสถานะนี้
            })

            # บันทึก log ใน Chatter ของทั้งสองใบ
            order.message_post(body=f"This order has been revised to {new_order.name}")
            new_order.message_post(body=f"This order is a revision of {order.name}")

            return {
                'type': 'ir.actions.act_window',
                'view_mode': 'form',
                'res_model': 'sale.blanket.order',
                'res_id': new_order.id,
                'target': 'current',
            }



class SaleBlanketOrderLine(models.Model):
    _inherit = 'sale.blanket.order.line'




    discount = fields.Float('Disc.(%)', digits='Discount', default=0.0)
    # # discount2 = fields.Float('Disc.2(%)', digits='Discount', default=0.0)
    # # discount3 = fields.Float('Disc.3(%)', digits=(16, 8) , default=0.0)
    discount_fixed = fields.Float('Fixed Disc.', digits='Product Price', default=0.0)
    subtotal_before_discount = fields.Monetary(
        string="Base Total",
        compute='_compute_amount',
        store=True, precompute=True)
    
    discount_amount = fields.Monetary(
        string="Disc Value",
        compute='_compute_amount',
        store=True, precompute=True)


    product_uom_qty = fields.Float(compute="_compute_product_qty", store=True, readonly=False)
    secondary_uom_ids = fields.Many2many(
        'uom.uom', 
        string="Secondary Uom Ids",
        compute='_compute_secondary_product_uom',
        store=False,   # ใช้ True หากต้องการให้ค้นหา (Search) ได้ หรือ False หากต้องการประหยัดพื้นที่ DB
        readonly=False
    )

    secondary_product_uom_id = fields.Many2one(
        'uom.uom', string='UoMs',
        help="Select the Secondary Uom",
        domain="[('id', 'in', secondary_uom_ids)]")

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
        compute="_compute_ratio_qty", store=True, readonly=False,
        help="Choose the ratio with the base Unit of Measure.",
        default=1.0 ,
        digits=(16, 4)  
    )

    # --- Compute Methods ---
    
    def _get_stock_move_price_unit(self):

        self.ensure_one()
        # 1. เรียกค่ามาตรฐานจาก Parent (ปกติจะคืนค่า price_unit)
        price_unit = super()._get_stock_move_price_unit()

        # 2. ถ้าเป็นโหมด Secondary ให้คำนวณราคาใหม่ตาม Ratio
        if self.is_secondary_readonly and self.ratio > 0:
            # ราคาต่อหน่วยหลัก = ราคาต่อหน่วยรอง (estimated_cost) หารด้วย Ratio
            # เช่น 120 บาทต่อโหล / 12 (ratio) = 10 บาทต่อหน่วยหลัก (ชิ้น)
            price_unit = self.price_unit / self.ratio
            
        return price_unit



    def _convert_to_tax_base_line_dict(self):
        """
        Super Inherit ระดับลึก:
        แทนที่จะไปแก้ที่ Order (ผลลัพธ์), เรามาแก้ที่ต้นทาง (ข้อมูลดิบ)
        เพื่อให้ทุกฟังก์ชันที่เรียกใช้ภาษี (รวมถึง _amount_all) ได้ค่าที่ถูกต้องทันที
        """
        res = super()._convert_to_tax_base_line_dict()
        
        if self.is_secondary_readonly:
            res.update({
                'quantity': self.secondary_product_uom_qty,
            })
        return res


    def _convert_to_tax_base_line_dict(self, **kwargs):
        self.ensure_one()
        return self.env['account.tax']._convert_to_tax_base_line_dict(
            self,
            partner=self.order_id.partner_id,
            currency=self.order_id.currency_id,
            product=self.product_id,
            taxes=self.taxes_id,
            price_unit=self.price_unit,
            quantity=self.product_uom_qty,
            discount=self.discount,
            price_subtotal=self.price_subtotal,
            **kwargs,
        )




    @api.depends(
            'product_uom_qty', 
            'price_unit', 
            'taxes_id', 
            'discount', 
            'discount_fixed', 
            'is_secondary_readonly', 
            'secondary_product_uom_qty')
    def _compute_amount(self):
        super()._compute_amount()
        
        for line in self:
            # 1. เตรียมข้อมูลพื้นฐาน (ดึงทีเดียวลด Overhead)
            is_secondary = line.is_secondary_readonly
            qty = line.secondary_product_uom_qty if is_secondary else line.product_uom_qty
            price_unit = line.price_unit * (1 - (line.discount or 0.0) / 100.0)
            
            # คำนวณส่วนลดเงินสด (Fixed) ให้เป็นราคาสุทธิก่อนหักส่วนลด %
            fixed_per_unit = (line.discount_fixed / qty) if line.discount_fixed and qty else 0.0
            price_unit -= fixed_per_unit
 
            # วิธีนี้จะทำให้ยอดภาษี (Tax) ถูกต้องแม่นยำที่สุด
            taxes = line.taxes_id.compute_all(
                price_unit, 
                line.order_id.currency_id, 
                qty, 
                product=line.product_id, 
                partner=line.order_id.partner_id
            )
            gross_subtotal = qty * line.price_unit
            net_subtotal = taxes['total_excluded']
            total_discount_value = gross_subtotal - net_subtotal
            # 5. Update ค่ากลับเข้าไปใน Field ของ Odoo
            line.price_subtotal = taxes['total_excluded']
            line.update({
                'subtotal_before_discount': gross_subtotal,
                'discount_amount': total_discount_value,
                'price_subtotal': taxes['total_excluded'],
                'price_total': taxes['total_included'],
                'price_tax': taxes['total_included'] - taxes['total_excluded'],
            })
            
            # # # # 4. อัปเดตค่าโดยใช้ Dictionary (เร็วกว่ากำหนดค่าทีละฟิลด์)
            # # # gross_subtotal = qty * line.price_unit
            # # # line.update({
            # # #     'subtotal_before_discount': gross_subtotal,
            # # #     'discount_amount': gross_subtotal - amount_untaxed,
            # # #     'price_subtotal': amount_untaxed,
            # # #     'price_tax': amount_tax,
            # # #     'price_total': amount_untaxed + amount_tax,
            # # # })


    @api.depends('product_id')
    def _compute_secondary_product_uom(self):
        """Compute the available secondary uoms in real-time"""
        for rec in self:
            # ดึงข้อมูลจาก Product Template
            product_tmpl = rec.product_id.product_tmpl_id
            
            # 1. ตรวจสอบว่าสินค้าต้องใช้ Secondary UoM หรือไม่
            if product_tmpl and product_tmpl.is_need_secondary_uom:
                # ดึงรายการ uom_id ทั้งหมดจาก secondary_uom_ids ของสินค้า
                all_secondary_uoms = product_tmpl.secondary_uom_ids.mapped('secondary_uom_id')
                
                # Assign ค่าตรงๆ (ไม่ต้องใช้ write)
                rec.secondary_uom_ids = [(6, 0, all_secondary_uoms.ids)]
                
            else:
                # ถ้าไม่เข้าเงื่อนไข ให้ล้างค่าว่าง
                rec.secondary_uom_ids = [(5, 0, 0)]


    @api.depends('is_secondary_readonly', 'product_uom',  'secondary_product_uom_qty','product_id', 'order_id.partner_id')
    def _compute_ratio_qty(self):
        for line in self:
            # กำหนดค่าเริ่มต้นเป็น 1.0 เสมอเพื่อความปลอดภัย
            line.ratio = 1.0
            if not (line.is_secondary_readonly and line.product_id and line.product_uom):
                continue
            # ลำดับที่ 1: ค้นหา Ratio เฉพาะรายลูกค้า (Customer Specific Ratio)
            if line.order_id.partner_id:
                customer_specific_line = line.product_id.customer_ids.filtered(
                    lambda c: c.partner_id == line.order_id.partner_id and \
                              c.secondary_product_uom_id == line.product_uom
                )
                if customer_specific_line:
                    line.ratio = customer_specific_line[0].secondary_uom_ratio or 1.0
                    continue

            # ลำดับที่ 2: ถ้าไม่เจอของลูกค้า ให้ค้นหาจาก Standard Secondary UoM ใน Template
            secondary_line = line.product_id.secondary_uom_ids.filtered(
                lambda l: l.secondary_uom_id == line.product_uom
            )
            if secondary_line:
                line.ratio = secondary_line[0].secondary_uom_ratio or 1.0


    @api.depends('is_secondary_readonly', 'secondary_product_uom_qty', 'product_uom', 'product_id','ratio')
    def _compute_product_qty(self):
        for line in self:
            if line.is_secondary_readonly and line.product_id and line.product_uom:
                # หา Ratio จาก Template
                secondary_line = line.product_id.secondary_uom_ids.filtered(
                    lambda l: l.secondary_uom_id == line.product_uom
                )
                if secondary_line:
                    ratio = line.ratio or  secondary_line[0].secondary_uom_ratio
                    # line.ratio = ratio
                    line.product_uom_qty = line.secondary_product_uom_qty * ratio
                    continue # ข้ามไปบรรทัดถัดไปเลย
            
            # ถ้าไม่ใช่โหมด Secondary หรือไม่เจอ Ratio ให้ใช้ค่าเดิมหรือ Logic มาตรฐาน
            line.product_uom_qty = line.secondary_product_uom_qty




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
        res = super().onchange_product_id() if hasattr(super(), 'onchange_product_id') else {}
        
        for line in self:
            if line.product_id:
                # ดึงค่า Standard Price (ต้นทุนต่อหน่วยหลัก)
                base_cost = line.product_id.standard_price
                ratio = line.ratio or 1.0
                if line.is_secondary_readonly:
                    line.price_unit = base_cost * ratio 
            else:
                line.price_unit = 0.0
        return res







    # --- Integration with Sale Order ---

    def _prepare_sale_order_line_values(self, sale_order):
        """ 
        ส่งค่า Secondary UoM ไปยัง Sale Order เมื่อมีการเรียกใช้งาน (Release) 
        จาก Blanket Order
        """
        res = super()._prepare_sale_order_line_values(sale_order)
        res.update({
            'secondary_product_uom_qty': self.secondary_product_uom_qty,
            'ratio': self.ratio,
            'secondary_uom_ids': [(6, 0, self.secondary_uom_ids.ids)],
            'is_secondary_readonly': self.is_secondary_readonly,
        })
        return res