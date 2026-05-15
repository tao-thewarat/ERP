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

class ProductProduct(models.Model):
    _inherit = "product.product"

    # 1. เชื่อม Boolean: เมื่อติ๊กที่ Variant จะไปติ๊กที่ Template ด้วย
    is_need_secondary_uom = fields.Boolean(
        related=False,
        readonly=False,
        store=True,
    )

    # 2. เชื่อม One2many: แก้ไขรายการ UoM ที่ Variant จะไปโผล่ที่ Template ทันที
    # หมายเหตุ: One2many แบบ related จะทำงานได้สมบูรณ์ใน Odoo เมื่ออ้างอิงผ่าน ID
    secondary_uom_ids = fields.One2many(
        related=False,
        readonly=False,
    )


    # def _set_is_need_secondary_uom(self):
    #     """Ensure changes on product.product update product.template"""
    #     for product in self:
    #         if product.product_tmpl_id:
    #             product.product_tmpl_id.is_need_secondary_uom = product.is_need_secondary_uom
    #             # Optional: trigger onchange logic manually
    #             product.product_tmpl_id._onchange_is_need_secondary_uom()



    # # # # @api.onchange('is_need_secondary_uom', 'uom_id')
    # # # # def _onchange_is_need_secondary_uom(self):
    # # # #     for record in self:
    # # # #         if record.product_tmpl_id:
    # # # #             # 1. ส่งค่าจาก Variant ไปที่ Template ก่อน
    # # # #             record.product_tmpl_id.is_need_secondary_uom = record.is_need_secondary_uom
    # # # #             record.product_tmpl_id.uom_id = record.uom_id
                
    # # # #             # 2. เรียก Onchange ของ Template ให้ทำงาน
    # # # #             # (Manual Call เพื่อให้ Logic ใน Template ประมวลผลต่อ)
    # # # #             record.product_tmpl_id._onchange_is_need_secondary_uom()
                
    # # # #             # 3. ดึงผลลัพธ์จาก Template กลับมาแสดงที่ Variant (ถ้าจำเป็น)
    # # # #             # record.secondary_uom_ids = record.product_tmpl_id.secondary_uom_ids

    # # # # @api.model_create_multi
    # # # # def create(self, vals_list):
    # # # #     """ Assign the default value to the secondary uom's """
    # # # #     res = super().create(vals_list)
    # # # #     for rec in res:
    # # # #         if rec.product_tmpl_id.is_need_secondary_uom:
    # # # #             rec.is_need_secondary_uom = True
    # # # #         rec._onchange_is_need_secondary_uom()
    # # # #     return res
