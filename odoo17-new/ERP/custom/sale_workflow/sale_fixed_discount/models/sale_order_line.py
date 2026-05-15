# Copyright 2017-20 ForgeFlow S.L.
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.float_utils import float_compare, float_round


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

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
    

    def _convert_to_tax_base_line_dict(self, **kwargs):
        res = super()._convert_to_tax_base_line_dict(**kwargs)
        qty = self.product_uom_qty
        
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
            'discount_fixed' )
    def _compute_amount(self):
        super()._compute_amount()
        
        for line in self:
            # 1. เตรียมข้อมูลพื้นฐาน (ดึงทีเดียวลด Overhead)
            qty = line.product_uom_qty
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
        
        return res




    # # def _prepare_procurement_values(self, group_id=False):
    # #     """ส่งค่า Secondary UoM จาก Sale Line ไปยัง Procurement"""
    # #     res = super(SaleOrderLine, self)._prepare_procurement_values(group_id=group_id)
    # #     res.update({
    # #         'secondary_product_uom_id': self.product_uom.id,
    # #         'secondary_product_uom_qty': self.secondary_product_uom_qty,
    # #         'ratio': self.ratio,
    # #     })
    # #     return res
    


    def _prepare_invoice_line(self, **optional_values):
        res = super()._prepare_invoice_line(**optional_values)
        res.update({"discount_fixed": self.discount_fixed})
        return res
