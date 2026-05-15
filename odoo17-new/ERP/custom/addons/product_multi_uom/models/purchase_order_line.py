# Part of Odoo. See LICENSE file for full copyright and licensing details.
from datetime import datetime, time
from dateutil.relativedelta import relativedelta
from pytz import UTC

from odoo import api, fields, models, _
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT, get_lang
from odoo.tools.float_utils import float_compare, float_round
from odoo.exceptions import UserError


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    product_qty = fields.Float(compute="_compute_product_qty", store=True, readonly=False)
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
        default=0.0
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


    @api.depends('product_qty', 'price_unit', 'taxes_id', 'discount', 'is_secondary_readonly', 'secondary_product_uom_qty')
    def _compute_amount(self):
        super()._compute_amount()
        
        for line in self.filtered('is_secondary_readonly'):
            # 1. ดึง Dictionary พื้นฐานออกมา
            tax_base_line_dict = line._convert_to_tax_base_line_dict()
            # 2. อัปเดตค่าที่ต้องการคำนวณใหม่เข้าไปใน Dict
            tax_base_line_dict.update({
                'quantity': line.secondary_product_uom_qty,
            })
            
            # 3. ส่ง Dict ที่แก้ไขแล้วไปคำนวณภาษี
            tax_results = self.env['account.tax']._compute_taxes([tax_base_line_dict])           
            # 4. ดึงผลลัพธ์มาอัปเดต record
            totals = next(iter(tax_results['totals'].values()))
            amount_untaxed = totals['amount_untaxed']
            amount_tax = totals['amount_tax']

            line.update({
                'price_subtotal': amount_untaxed,
                'price_tax': amount_tax,
                'price_total': amount_untaxed + amount_tax,
            })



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


    @api.depends('is_secondary_readonly',  'product_uom', 'product_id')
    def _compute_ratio_qty(self):
        for line in self:
            if line.is_secondary_readonly and line.product_id and line.product_uom:
                # หา Ratio จาก Template
                secondary_line = line.product_id.secondary_uom_ids.filtered(
                    lambda l: l.secondary_uom_id == line.product_uom
                )
                if secondary_line:
                    line.ratio  =  secondary_line[0].secondary_uom_ratio or 1.0
                    continue # ข้ามไปบรรทัดถัดไปเลย
            line.ratio  = 1.0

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
                    line.product_qty = line.secondary_product_uom_qty * ratio
                    continue # ข้ามไปบรรทัดถัดไปเลย
            
            # ถ้าไม่ใช่โหมด Secondary หรือไม่เจอ Ratio ให้ใช้ค่าเดิมหรือ Logic มาตรฐาน
            line.product_qty = line.secondary_product_uom_qty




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



    def _prepare_account_move_line(self, move=False):
        res = super(PurchaseOrderLine, self)._prepare_account_move_line(move=move)
        # # # # if self.order_id.manual_currency:
        # # # #     manual_rate = self.order_id.manual_currency_rate
        # # # #     if manual_rate > 0:
        # # # #         # กรณีเรทเป็น THB per 1 Currency (เช่น 32.40)
        # # # #         # เราต้องเอา ราคาหน้า PO (Foreign) คูณด้วย Manual Rate เพื่อหาค่า Price Unit ของ Bill
        # # # #         # หมายเหตุ: Odoo Bill มักจะเก็บ Price Unit เป็นสกุลเงินของ Bill เอง
        # # # #         res['price_unit'] = self.price_unit * manual_rate

        # 3. จัดการเรื่อง QTY (ตามที่คุณระบุ: is_secondary_readonly)
        if self.is_secondary_readonly: # ตัวอย่างเงื่อนไข
             # บังคับอัปเดตค่า QTY หรือฟิลด์ที่คุณต้องการให้ Re-compute
             res['secondary_product_uom_qty'] = self.secondary_product_uom_qty  # หรือใส่ Logic line.QTY = line.QTY
             res['ratio'] = self.ratio 
             
        return res



    def _prepare_stock_move_vals(self, picking, price_unit, product_uom_qty, product_uom):

        res = super(PurchaseOrderLine, self)._prepare_stock_move_vals(
            picking, price_unit, product_uom_qty, product_uom
        )
        
        # เพิ่มค่าที่ต้องการนำไปใช้ใน Stock Move
        res.update({
            'secondary_product_uom_qty': self.secondary_product_uom_qty,
            'secondary_product_uom_id': self.product_uom.id,
            'ratio': self.ratio,
            'is_secondary_readonly': self.is_secondary_readonly,
        })
        return res




class PurchaseRequestLine(models.Model):
    _inherit = "purchase.request.line"

    product_qty = fields.Float(compute="_compute_product_qty", store=True, readonly=False)

    secondary_uom_ids = fields.Many2many(
        'uom.uom', 
        string="Secondary Uom Ids",
        compute='_compute_secondary_product_uom',
        store=False,   # ใช้ True หากต้องการให้ค้นหา (Search) ได้ หรือ False หากต้องการประหยัดพื้นที่ DB
        readonly=False
    )


    secondary_product_uom_id = fields.Many2one(
        'uom.uom', string='Secondary UoM',
        help="Select the Secondary Uom",
        domain="[('id', 'in', secondary_uom_ids)]")

    secondary_product_uom_qty = fields.Float(
        string='Secondary Quantity',
        digits='Product Unit of Measure',
        default=0.0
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
    
    @api.depends('product_qty', 'estimated_cost', 'taxes_id', 'discount', 'is_secondary_readonly', 'secondary_product_uom_qty')
    def _compute_amount(self):
        super()._compute_amount()
        
        for line in self.filtered('is_secondary_readonly'):
            # 1. ดึง Dictionary พื้นฐานออกมา
            tax_base_line_dict = line._convert_to_tax_base_line_dict()
            
            # 2. อัปเดตค่าที่ต้องการคำนวณใหม่เข้าไปใน Dict
            tax_base_line_dict.update({
                'price_unit': line.estimated_cost,
                'quantity': line.secondary_product_uom_qty,
            })
            
            # 3. ส่ง Dict ที่แก้ไขแล้วไปคำนวณภาษี
            tax_results = self.env['account.tax']._compute_taxes([tax_base_line_dict])
            
            # 4. ดึงผลลัพธ์มาอัปเดต record
            totals = next(iter(tax_results['totals'].values()))
            line.update({
                # 'amount_subtotal': totals['amount_untaxed'],
                'price_total': totals['amount_untaxed'] + totals['amount_tax'],
            })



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
                    # # line.product_uom_id = uom_ids[0].id
                    line.secondary_product_uom_qty = 1
                    line.estimated_cost = base_cost * ratio
     
            else:
                line.estimated_cost = 0.0
        return res

    # --- Business Logic / Onchange ---
    # # # @api.onchange('product_uom_id','product_qty')
    # # # def _onchange_secondary_uom_logic(self):
    # # #     for line in self:
    # # #         # ใช้ context เช็คเล็กน้อยเพื่อป้องกัน infinite loop หากจำเป็น
    # # #         if line.is_secondary_readonly:
    # # #             if not (line.product_id and line.product_uom_id):
    # # #                 continue
                
    # # #             tmpl = line.product_id.product_tmpl_id
    # # #             if not tmpl.is_need_secondary_uom:
    # # #                 continue

    # # #             # กรองหาบรรทัด UoM ที่ตรงกัน
    # # #             secondary_line = tmpl.secondary_uom_ids.filtered(
    # # #                 lambda l: l.secondary_uom_id == line.product_uom_id
    # # #             )
                
    # # #             if secondary_line:
    # # #                 ratio = secondary_line[0].secondary_uom_ratio
    # # #                 line.ratio = ratio
    # # #                 # คำนวณใหม่ทุกครั้งที่ UoM เปลี่ยน
    # # #                 # line.product_qty = line.secondary_product_uom_qty * ratio
    # # #             else:
    # # #                 # ถ้าเปลี่ยน UoM ไปเป็นตัวที่ไม่มีในตาราง Ratio ให้ Reset หรือแจ้งเตือน
    # # #                 line.ratio = 1.0
    # # #                 # line.product_qty = line.secondary_product_uom_qty

    # # #         else:
    # # #             # โหมดปกติ Sync 1:1
    # # #             line.secondary_product_uom_qty = line.product_qty



    @api.depends('is_secondary_readonly',  'product_uom_id', 'product_id')
    def _compute_ratio_qty(self):
        for line in self:
            if line.is_secondary_readonly and line.product_id and line.product_uom_id:
                # หา Ratio จาก Template
                secondary_line = line.product_id.secondary_uom_ids.filtered(
                    lambda l: l.secondary_uom_id == line.product_uom_id
                )
                if secondary_line:
                    line.ratio  =  secondary_line[0].secondary_uom_ratio or 1.0
                    continue # ข้ามไปบรรทัดถัดไปเลย
            line.ratio  = 1.0

    @api.depends('is_secondary_readonly', 'secondary_product_uom_qty', 'product_uom_id', 'product_id','ratio')
    def _compute_product_qty(self):
        for line in self:
            if line.is_secondary_readonly and line.product_id and line.product_uom_id:
                # หา Ratio จาก Template
                secondary_line = line.product_id.secondary_uom_ids.filtered(
                    lambda l: l.secondary_uom_id == line.product_uom_id
                )
                if secondary_line:
                    ratio = line.ratio or  secondary_line[0].secondary_uom_ratio
                    # line.ratio = ratio
                    line.product_qty = line.secondary_product_uom_qty * ratio
                    continue # ข้ามไปบรรทัดถัดไปเลย
            
            # ถ้าไม่ใช่โหมด Secondary หรือไม่เจอ Ratio ให้ใช้ค่าเดิมหรือ Logic มาตรฐาน
            line.product_qty = line.secondary_product_uom_qty

