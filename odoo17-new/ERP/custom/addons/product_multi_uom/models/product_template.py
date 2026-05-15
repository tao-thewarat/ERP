# -*- coding: utf-8 -*-
#############################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2024-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: Ammu Raj (<https://www.cybrosys.com>)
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


class ProductTemplate(models.Model):
    """Inherits the 'product.template' for adding the secondary uom"""
    _inherit = "product.template"

    is_need_secondary_uom = fields.Boolean(string="Need Secondary UoM's",
                                           help="Enable this field for "
                                                "using the secondary uom")
    # เก็บข้อมูลหลักไว้ที่ Template
    secondary_uom_ids = fields.One2many(
        'secondary.uom.line', 
        'product_template_id',
        string="Secondary UoM's",
        copy=True
    )

    # # @api.onchange('is_need_secondary_uom', 'uom_id')
    # # def _onchange_is_need_secondary_uom(self):
    # #     """Function that write the default Uom and their ratio to the
    # #     secondary uom"""
    # #     base_uom = self.env['uom.uom'].sudo().search(
    # #         [('category_id', '=', self.uom_id.category_id.id)],
    # #         limit=5   # ✅ ดึงมาแค่ 5 รายการ
    # #     )
    # #     if not self.secondary_uom_ids or self.uom_id.id not in self.secondary_uom_ids.mapped('secondary_uom_id').ids:
    # #         self.secondary_uom_ids = [fields.Command.clear()]
    # #         for uom in base_uom:
    # #             self.write({
    # #                 'secondary_uom_ids': [(0, 0, {
    # #                     'secondary_uom_id': uom.id,
    # #                     'secondary_uom_ratio': float(uom.factor_inv),
    # #                     'example_ratio': f" 1 {uom.name} = {uom.factor_inv} {self.uom_id.name}",
    # #                 })]
    # #             })





    # # # @api.onchange('is_need_secondary_uom', 'uom_id')
    # # # def _onchange_is_need_secondary_uom(self):
    # # #     """ฟังก์ชันอัปเดต UoM รายการรองอัตโนมัติ"""
    # # #     if not self.is_need_secondary_uom or not self.uom_id:
    # # #         return

    # # #     base_uom = self.env['uom.uom'].sudo().search(
    # # #         [('category_id', '=', self.uom_id.category_id.id)],
    # # #         limit=5
    # # #     )
        
    # # #     # ตรวจสอบว่าต้องสร้างรายการใหม่หรือไม่
    # # #     existing_uom_ids = self.secondary_uom_ids.mapped('secondary_uom_id').ids
    # # #     if self.uom_id.id not in existing_uom_ids:
    # # #         # ✅ สร้าง List ของคำสั่ง (0, 0, vals) เพื่อส่งให้ UI
    # # #         commands = [fields.Command.clear()]
    # # #         for uom in base_uom:
    # # #             commands.append(fields.Command.create({
    # # #                 'secondary_uom_id': uom.id,
    # # #                 'secondary_uom_ratio': float(uom.factor_inv),
    # # #                 'example_ratio': f" 1 {uom.name} = {uom.factor_inv} {self.uom_id.name}",
    # # #             }))
            
    # # #         # ✅ กำหนดค่าให้ฟิลด์โดยตรง (Assignment)
    # # #         self.secondary_uom_ids = commands






    # # # # ### Advanced  AI
    # # # # @api.onchange('is_need_secondary_uom', 'uom_id')
    # # # # def _onchange_is_need_secondary_uom(self):
    # # # #     """เลือก UoM จาก 5 หมวดที่ถูกใช้ใน products มากที่สุด"""
    # # # #     # 1. หา top 5 category ที่ถูกใช้ใน product.template
    # # # #     category_counts = self.env['product.template'].read_group(
    # # # #         [('uom_id', '!=', False)],
    # # # #         ['uom_id'],
    # # # #         ['uom_id']
    # # # #     )

    # # # #     # แปลงเป็น dict {category_id: count}
    # # # #     category_usage = {}
    # # # #     for rec in category_counts:
    # # # #         uom = self.env['uom.uom'].browse(rec['uom_id'][0])
    # # # #         if uom.category_id:
    # # # #             category_usage[uom.category_id.id] = category_usage.get(uom.category_id.id, 0) + rec['uom_id_count']

    # # # #     # sort ตามจำนวนการใช้งาน
    # # # #     top_categories = sorted(category_usage.items(), key=lambda x: x[1], reverse=True)
    # # # #     top_category_ids = [cat_id for cat_id, _ in top_categories[:5]]

    # # # #     # 2. ถ้าได้ไม่ครบ 5 → เติม category อื่น ๆ
    # # # #     if len(top_category_ids) < 5:
    # # # #         extra_categories = self.env['uom.category'].search([
    # # # #             ('id', 'not in', top_category_ids)
    # # # #         ], limit=(5 - len(top_category_ids)))
    # # # #         top_category_ids += extra_categories.ids

    # # # #     # 3. ดึง UoM ของ category เหล่านี้
    # # # #     base_uoms = self.env['uom.uom'].sudo().search([
    # # # #         ('category_id', 'in', top_category_ids)
    # # # #     ])

    # # # #     # 4. เขียนลง secondary_uom_ids
    # # # #     if not self.secondary_uom_ids or self.uom_id.id not in self.secondary_uom_ids.mapped('secondary_uom_id').ids:
    # # # #         self.secondary_uom_ids = [fields.Command.clear()]
    # # # #         for uom in base_uoms:
    # # # #             self.write({
    # # # #                 'secondary_uom_ids': [(0, 0, {
    # # # #                     'secondary_uom_id': uom.id,
    # # # #                     'secondary_uom_ratio': float(uom.factor_inv),
    # # # #                     'example_ratio': f"1 {uom.name} = {uom.factor_inv} {self.uom_id.name}",
    # # # #                 })]
    # # # #             })





    # # # @api.model_create_multi
    # # # def create(self, vals_list):
    # # #     """Assign default value to the product variants"""
    # # #     res = super().create(vals_list)
    # # #     for product in res:
    # # #         if product.is_need_secondary_uom:
    # # #             product.product_variant_ids.is_need_secondary_uom = True
    # # #     return res
