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
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class SecondaryUomLine(models.Model):
    """Model Class for Secondary Uom Line
    This class represents the secondary unit of measure (UOM) line in the
    system.
    It is designed to store information related to secondary UOMs."""
    _name = "secondary.uom.line"
    _description = "Secondary Uom Line"


    product_template_id = fields.Many2one(
        'product.template', 
        string='Product Template', 
        ondelete='cascade'
    )
    # เพิ่มฟิลด์นี้เพื่อให้รองรับการทำงานระดับ Variant ได้ลึกขึ้นในอนาคต
    product_id = fields.Many2one(
        'product.product', 
        string='Product Variant',
        store=True,
        readonly=False
    )


    secondary_uom_id = fields.Many2one('uom.uom', string='Secondary UoM',
                                       help="Select the Secondary UoM",
                                       required=True)
    
    secondary_uom_ratio = fields.Float(
        string='Secondary UoM Ratio',
        help="Choose the ratio with the base Unit of Measure.",
        default=1.0 ,
        digits=(16, 4)   # 16 คือ precision รวม, 3 คือทศนิยม
    )

    # เปลี่ยนเป็น Compute field
    example_ratio = fields.Char(
        string='Ratio', 
        compute='_compute_example_ratio',
        store=True, # store=True เพื่อให้ค้นหาหรือโชว์ใน list view ได้เร็ว
        help="Ratio of base Uom and the secondary Uom"
    )

    @api.depends('secondary_uom_id', 'secondary_uom_ratio', 'product_template_id.uom_id')
    def _compute_example_ratio(self):
        for line in self:
            # ดึงค่า UoM จาก Template ตามที่คุณต้องการ
            uom = line.product_template_id.uom_id if line.product_template_id else False
            
            if line.secondary_uom_id and line.secondary_uom_ratio and uom:
                line.example_ratio = (f" 1 {line.secondary_uom_id.name} = "
                                      f"{line.secondary_uom_ratio:.4f} "
                                      f"{uom.name}")
            else:
                line.example_ratio = ""

    # ส่วนของ Validation ยังคงไว้ที่ Onchange หรือเปลี่ยนเป็น Constrains ก็ได้
    @api.onchange('secondary_uom_id')
    def _onchange_check_duplicate_uom(self):
        if self.secondary_uom_id and self.product_template_id:
            # ตรวจสอบรายการที่มีอยู่แล้วในหน้าจอ (ยังไม่ลง DB)
            existing_lines = self.product_template_id.secondary_uom_ids
            # นับว่ามี UoM นี้ซ้ำไหม (ยกเว้นตัวมันเอง)
            duplicates = existing_lines.filtered(lambda l: l.secondary_uom_id == self.secondary_uom_id and l._origin != self)
            
            # # if duplicates:
            # #     raise ValidationError(
            # #         _('This Unit of Measure already exists in the secondary uom list.'))
    



    # # @api.depends('product_template_id')
    # # def _compute_product_id(self):
    # #     for line in self:
    # #         # ถ้า template มี variant เดียว ให้ผูกกับตัวนั้นอัตโนมัติ
    # #         if line.product_template_id and len(line.product_template_id.product_variant_ids) == 1:
    # #             line.product_id = line.product_template_id.product_variant_ids[0]
    # #         else:
    # #             line.product_id = False

