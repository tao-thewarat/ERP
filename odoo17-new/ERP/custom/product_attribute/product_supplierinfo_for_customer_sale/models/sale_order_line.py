# Copyright 2013-2017 Agile Business Group sagl
#     (<http://www.agilebg.com>)
# Copyright 2021 ForgeFlow S.L. (https://www.forgeflow.com)
# Copyright 2024 Tecnativa - Víctor Martínez
# Copyright 2024 Tecnativa - Pedro M. Baeza
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import api, fields, models

class ProductProduct(models.Model):
    _inherit = 'product.product'

    # # def _prepare_domain_customerinfo(self, params):
    # #     """ 
    # #     สืบทอด Domain เดิม และเพิ่มเงื่อนไข secondary_product_uom_id 
    # #     หากมีการส่งค่ามาใน params
    # #     """
    # #     # 1. ดึง Domain พื้นฐานจาก Super ก่อน (เพื่อรักษาความสามารถมาตรฐานไว้)
    # #     domain = super()._prepare_domain_customerinfo(params)

    # #     # 2. ตรวจสอบว่าใน params มีการส่ง secondary_product_uom_id มาหรือไม่
    # #     # การเช็ค 'in params' เป็นวิธีที่ปลอดภัยที่สุดใน Odoo 17
    # #     if params and 'secondary_product_uom_id' in params:
    # #         uom_id = params.get('secondary_product_uom_id')
            
    # #         # 3. เพิ่มเงื่อนไขเข้าไปใน List ของ Domain
    # #         # หมายเหตุ: ตรวจสอบให้แน่ใจว่า field ใน product.customerinfo ชื่อตรงกัน
    # #         domain += [('secondary_product_uom_id', '=', uom_id.id)]

    # #     return domain
    
class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    product_customer_code = fields.Char(
        compute="_compute_product_customer_code",
    )

    @api.depends("product_id")
    def _compute_product_customer_code(self):
        for line in self:
            if line.product_id:
                supplierinfo = line.product_id._select_customerinfo(
                    partner=line.order_partner_id
                )
                code = supplierinfo.product_code
            else:
                code = "-"
            line.product_customer_code = code


    api.depends('product_id')
    def _compute_name(self):
        # 1. จัดการ line ที่ไม่มี product ก่อนตามมาตรฐาน
        empty_lines = self.filtered(lambda x: not x.product_id)
        super(SaleOrderLine, empty_lines)._compute_name()
        
        # 2. จัดการ line ที่มี product
        for item in (self - empty_lines):
            customerinfo = item.product_id._select_customerinfo(
                partner=item.order_partner_id
            )
            
            # เรียก super แบบปิด default_code เพื่อดึงชื่อสินค้ามาตรฐานมาเก็บไว้ก่อน
            super(SaleOrderLine, item.with_context(display_default_code=False))._compute_name()
            standard_name = item.name # ชื่อสินค้าปกติจาก Odoo
            
            description_parts = []
            
            # --- บรรทัดที่ 1: Internal Reference (รหัสสินค้าของเรา) ---
            # # # # if item.product_id.default_code:
            # # # #     description_parts.append(item.product_id.default_code)
            
            # --- บรรทัดที่ 2: ชื่อสินค้า (Customer Name แทนที่ Standard Name) ---
            # ถ้ามีชื่อสินค้าฝั่งลูกค้า ให้ใช้ชื่อนั้นแทนที่ชื่อมาตรฐานทันที
            if customerinfo and customerinfo.product_name:
                description_parts.append(customerinfo.product_name)
            else:
                description_parts.append(standard_name)
                
            # --- บรรทัดที่ 3: Customer Product Code (รหัสสินค้าของลูกค้า) ---
            if customerinfo and customerinfo.product_code:
                description_parts.append(customerinfo.product_code)
            
            # 3. รวมทุกส่วนเข้าด้วยกัน
            item.name = "\n".join(description_parts)




    # # # # ยกเลิก เพราะ ระบบไปดึง Ratio จาก customerInfo
    # # # def _convert_to_tax_base_line_dict(self, **kwargs):
    # # #     self.ensure_one()

    # # #     discount_percent = self._get_discount_from_fixed_discount()

    # # #     # ถ้ามี secondary uom → ปรับ quantity
    # # #     quantity = self.product_uom_qty
    # # #     if self.secondary_product_uom_id and self.secondary_product_uom_qty:


    # # #         if self.product_id:
    # # #             customerinfo = self.product_id._select_customerinfo(
    # # #                 partner=self.order_partner_id
    # # #             )
    # # #             if customerinfo.secondary_uom_ratio:
    # # #                 quantity = self.secondary_product_uom_qty


    # # #     return self.env["account.tax"]._convert_to_tax_base_line_dict(
    # # #         self,
    # # #         partner=self.order_id.partner_id,
    # # #         currency=self.order_id.currency_id,
    # # #         product=self.product_id,
    # # #         taxes=self.tax_id,
    # # #         price_unit=self.price_unit,
    # # #         quantity=quantity,
    # # #         discount=discount_percent,   # ส่งเป็นเปอร์เซ็นต์เสมอ
    # # #         price_subtotal=self.price_subtotal,
    # # #         **kwargs,
    # # #     )


    # # # @api.onchange('secondary_product_uom_id', 'secondary_product_uom_qty')
    # # # def _onchange_secondary_product_uom_id(self):
    # # #     """Function that update the product_uom_qty as the value in the
    # # #      secondary uom quantity"""
    # # #     all_uom = []
    # # #     domain = [('secondary_uom_id', '=', self.secondary_product_uom_id.id)]

    # # #     if self.product_template_id.is_need_secondary_uom:
    # # #         self.is_secondary_readonly = True
    # # #         domain.append(('product_template_id', '=', self.product_template_id.id))
    # # #         for uom in self.product_template_id.secondary_uom_ids:
    # # #             all_uom.append(uom.secondary_uom_id.id)
    # # #     elif self.product_template_id.attribute_line_ids and self.product_id.is_need_secondary_uom:
    # # #         self.is_secondary_readonly = True
    # # #         domain.append(('product_id', '=', self.product_id.id))
    # # #         for uom in self.product_id.secondary_uom_ids:
    # # #             all_uom.append(uom.secondary_uom_id.id)

    # # #     if self.is_secondary_readonly:
    # # #         self.product_uom_readonly = True
            
    # # #         if self.secondary_product_uom_id.id in all_uom:
    # # #             # 1. เตรียม params เฉพาะส่วนที่เราต้องการเพิ่ม
    # # #             custom_params = {
    # # #                 'secondary_product_uom_id': self.secondary_product_uom_id,
    # # #             }
    # # #             # 2. เรียกใช้โดยส่งทั้ง partner (ที่เป็น record) และ params (ที่เป็น dict)
    # # #             # วิธีนี้จะทำให้ params.update({"partner_id": partner.id}) ในฟังก์ชันเป้าหมายไม่พัง
    # # #             customerinfo = self.product_id._select_customerinfo(
    # # #                 partner=self.order_partner_id,      # ส่งแบบ Recordset เพื่อให้มี .id
    # # #                 params=custom_params   
    # # #             )

    # # #             if customerinfo and customerinfo.secondary_uom_ratio:
    # # #                 self.product_uom_qty = self.secondary_product_uom_qty * customerinfo.secondary_uom_ratio
    # # #             else:
    # # #                 # กรณีไม่พบข้อมูล หรือ Ratio เป็น 0
    # # #                 self.product_uom_qty = 0.0
    # # #                 return {
    # # #                     'warning': {
    # # #                         'title': "ไม่พบข้อมูลรหัสสินค้า/UoM",
    # # #                         'message': f"ไม่พบการตั้งค่า Ratio สำหรับลูกค้า {self.order_partner_id.name} และ UoM {self.secondary_product_uom_id.name} ในข้อมูลสินค้า"
    # # #                     }
    # # #                 }






    # # # @api.onchange("product_id")
    # # # def _onchange_product_id_warning(self):
    # # #     """Assign the mininum quantity if set."""
    # # #     res = super()._onchange_product_id_warning()
    # # #     for line in self:
    # # #         if line.product_id:
    # # #             customerinfo = line.product_id._select_customerinfo(
    # # #                 partner=line.order_partner_id
    # # #             )
    # # #             if customerinfo.min_qty:
    # # #                 line.product_uom_qty = customerinfo.min_qty

    # # #             if customerinfo.secondary_product_uom_id:
    # # #                 line.secondary_product_uom_id = customerinfo.secondary_product_uom_id  
    # # #                 line.secondary_product_uom_qty = customerinfo.min_qty
       
    # # #     return res




    # # # def _get_pricelist_price(self):
    # # #     # เรียกใช้ logic เดิมของ Odoo มาก่อน
    # # #     res = super(SaleOrderLine, self)._get_pricelist_price()
    # # #     if not self.product_id:
    # # #         return res
    # # #     # เรียกใช้ method _select_customerinfo (ที่น่าจะมีอยู่แล้วใน product.product/template)
    # # #     customerinfo = self.product_id._select_customerinfo(
    # # #         partner=self.order_id.partner_id
    # # #     )
    # # #     # ถ้าพบข้อมูล customerinfo และมีการระบุราคาไว้
    # # #     if customerinfo and customerinfo.price:
    # # #         return customerinfo.price
    # # #     # หากไม่พบราคาพิเศษ ให้คืนค่าเดิมที่ได้จาก Super (Pricelist ปกติ)
    # # #     return res


    # # # def _prepare_invoice_line(self, **optional_values):
    # # #     """
    # # #     คำนวณ secondary_product_uom_qty สำหรับ Invoice 
    # # #     โดยใช้ ratio จาก customerinfo (ถ้ามี)
    # # #     """
    # # #     res = super(SaleOrderLine, self)._prepare_invoice_line(**optional_values)
        
    # # #     # 1. ดึงจำนวนที่จะเปิดบิลจริง (ตาม Policy: Ordered หรือ Delivered)
    # # #     qty_to_invoice = self.qty_to_invoice 
        
    # # #     # 2. หาค่า Ratio จาก Customer Info
    # # #     customerinfo = self.product_id._select_customerinfo(
    # # #         partner=self.order_partner_id
    # # #     )
        
    # # #     # 3. กำหนดค่าเริ่มต้นของ Secondary Qty (เผื่อกรณีไม่เข้าเงื่อนไข Ratio)
    # # #     # ใช้ logic มาตรฐาน: คำนวณจากสัดส่วนปัจจุบันใน SOL
    # # #     current_ratio = 0.0
    # # #     if self.product_uom_qty:
    # # #         current_ratio = self.secondary_product_uom_qty / self.product_uom_qty
        
    # # #     secondary_inv_qty = qty_to_invoice * current_ratio

    # # #     # 4. ถ้ามี Ratio พิเศษจาก Customer Info ให้ใช้คำนวณแทน (ตามสูตรที่คุณให้มา)
    # # #     # จากสูตร: product_uom_qty = secondary_qty * ratio
    # # #     # ดังนั้น: secondary_qty = product_uom_qty / ratio
    # # #     if customerinfo and customerinfo.secondary_uom_ratio:
    # # #         # ป้องกันการหารด้วยศูนย์ (DivisionByZero)
    # # #         ratio = customerinfo.secondary_uom_ratio
    # # #         if ratio != 0:
    # # #             secondary_inv_qty = qty_to_invoice / ratio

    # # #     res.update({
    # # #         'secondary_uom_ids': [(6, 0, self.secondary_uom_ids.ids)],
    # # #         'secondary_product_uom_id': self.secondary_product_uom_id.id,
    # # #         'secondary_product_uom_qty': secondary_inv_qty,
    # # #         'is_secondary_readonly': self.is_secondary_readonly,
    # # #     })
    # # #     return res