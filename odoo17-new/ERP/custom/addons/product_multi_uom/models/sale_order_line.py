# -*- coding: utf-8 -*-
#############################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2024-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: Saneen K (<https://www.cybrosys.com>)
#
#    You can modify it under the terms of the GNU AFFERO
#    GENERAL PUBLIC LICENSE (AGPL v3), Version 3.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU AFFERO GENERAL PUBLIC LICENSE (AGPL v3) for more details.
#
#    You should have received a copy of the GNU AFFERO GENERAL PUBLIC LICENSE
#    (AGPL v3) along with this program.
#    If not, see <http://www.gnu.org/licenses/>.
#
#############################################################################
from odoo import api, fields, models


class SaleOrderLine(models.Model):
    """Inherits the class sale.order.line for adding the fields for
    secondary uom and the secondary uom Quantity"""
    _inherit = 'sale.order.line'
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
    



    product_uom_qty = fields.Float(compute="_compute_product_ratio_qty", store=True, readonly=False)
    secondary_uom_ids = fields.Many2many(
        'uom.uom', 
        string="Secondary Uom Ids",
        compute='_compute_secondary_product_uom',
        store=False,   # ใช้ True หากต้องการให้ค้นหา (Search) ได้ หรือ False หากต้องการประหยัดพื้นที่ DB
        readonly=False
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
        compute="_compute_ratio_qty", store=True, readonly=False,
        help="Choose the ratio with the base Unit of Measure.",
        default=1.0 ,
        digits=(16, 4)  
    )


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
    def _compute_product_ratio_qty(self):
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




    @api.depends('product_id', 'product_id.is_need_secondary_uom','ratio')
    def _compute_is_secondary_readonly(self):
        """ ตรวจสอบว่าสินค้าจำเป็นต้องใช้ Secondary UoM หรือไม่ """
        for line in self:
            product_template_id = line.product_id.product_tmpl_id
            line.is_secondary_readonly = product_template_id.is_need_secondary_uom or line.ratio != 1.0

    def _convert_to_tax_base_line_dict(self, **kwargs):
        
        res = super()._convert_to_tax_base_line_dict(**kwargs)
        qty = self.secondary_product_uom_qty if self.is_secondary_readonly else self.product_uom_qty
        
        # คำนวณหา Price Unit สุทธิที่แท้จริง (Net Price)
        # วิธีที่ถูกต้อง: (ราคาเต็ม * (1-ลด%)) - (ลดเงินสด/จำนวน)
        base_price = self.price_unit * (1 - (self.discount or 0.0) / 100.0)
        fixed_discount_per_unit = (self.discount_fixed / qty) if self.discount_fixed and qty else 0.0
        
        net_price_unit = base_price - fixed_discount_per_unit

        res.update({
            'quantity': qty,
            'price_unit': net_price_unit,
            'discount': 0.0,  # เซตเป็น 0 เพราะเราคำนวณหักออกไปใน price_unit แล้วป้องกันการลดซ้ำซ้อน
        })
        return res

    @api.depends(
            'product_uom_qty', 
            'price_unit', 
            'tax_id', 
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


            tax_results = self.env['account.tax'].with_company(line.company_id)._compute_taxes([
                line._convert_to_tax_base_line_dict()
            ])

            gross_subtotal = qty * line.price_unit


            totals = list(tax_results['totals'].values())[0]

            net_subtotal = totals['amount_untaxed']
            total_discount_value = gross_subtotal - net_subtotal
            amount_untaxed = totals['amount_untaxed']
            amount_tax = totals['amount_tax']

            line.update({
                'subtotal_before_discount': gross_subtotal,
                'discount_amount': total_discount_value,
                'price_subtotal': amount_untaxed,
                'price_tax': amount_tax,
                'price_total': amount_untaxed + amount_tax,
            })


    def _get_pricelist_price(self):
        # เรียกใช้ logic เดิมของ Odoo มาก่อน
        res = super(SaleOrderLine, self)._get_pricelist_price()
        if not self.product_id:
            return res
        

        # ลำดับที่ 1: ค้นหา Ratio เฉพาะรายลูกค้า (Customer Specific Ratio)
        if self.is_secondary_readonly and self.order_id.partner_id:
            customerinfo = self.product_id.customer_ids.filtered(
                lambda c: c.partner_id == self.order_id.partner_id and \
                            c.secondary_product_uom_id == self.product_uom
            )
            # ถ้าพบข้อมูล customerinfo และมีการระบุราคาไว้
            if customerinfo and customerinfo.price:
                return customerinfo.price
            
        elif self.order_id.partner_id:
            # เรียกใช้ method _select_customerinfo (ที่น่าจะมีอยู่แล้วใน product.product/template)
            customerinfo = self.product_id._select_customerinfo(
                partner=self.order_id.partner_id
            )
            # ถ้าพบข้อมูล customerinfo และมีการระบุราคาไว้
            if customerinfo and customerinfo.price:
                return customerinfo.price
        return res


    def x_get_pricelist_price(self):
        # เรียกใช้ logic เดิมของ Odoo มาก่อน
        res = super(SaleOrderLine, self)._get_pricelist_price()
        if not self.product_id:
            return res
        # เรียกใช้ method _select_customerinfo (ที่น่าจะมีอยู่แล้วใน product.product/template)
        customerinfo = self.product_id._select_customerinfo(
            partner=self.order_id.partner_id
        )
        # ถ้าพบข้อมูล customerinfo และมีการระบุราคาไว้
        if customerinfo and customerinfo.price:
            return customerinfo.price
        # หากไม่พบราคาพิเศษ ให้คืนค่าเดิมที่ได้จาก Super (Pricelist ปกติ)
        return res



    def _prepare_invoice_line(self, **optional_values):
        """Extend to pass secondary uom fields to invoice line"""
        res = super(SaleOrderLine, self)._prepare_invoice_line(**optional_values)
        res.update({
            'secondary_uom_ids': [(6, 0, self.secondary_uom_ids.ids)],
            'product_uom_id': self.product_uom.id,
            'secondary_product_uom_qty': self.secondary_product_uom_qty,
            'is_secondary_readonly': self.is_secondary_readonly,
            'ratio': self.ratio,
        })
        return res


    def _prepare_procurement_values(self, group_id=False):
        """ส่งค่า Secondary UoM จาก Sale Line ไปยัง Procurement"""
        res = super(SaleOrderLine, self)._prepare_procurement_values(group_id=group_id)
        res.update({
            'secondary_product_uom_id': self.product_uom.id,
            'secondary_product_uom_qty': self.secondary_product_uom_qty,
            'ratio': self.ratio,
            'sale_line_description': self.name, 

        })
        return res



    @api.onchange('product_uom', 'product_id')
    def _onchange_product_uom_check_category(self):
        # ปกติ Odoo จะเช็ค category ที่นี่ 
        # การทำ pass จะช่วยให้ bypass onchange บนหน้าจอได้
        pass

    def _check_uom_category_id(self):
        """ 
        Bypass การตรวจสอบหมวดหมู่หน่วยนับ 
        Warning: การทำแบบนี้จะทำให้การคำนวณ qty_delivered ผิดพลาดได้
        """
        return True
