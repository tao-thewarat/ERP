# Copyright 2019 Tecnativa - Pedro M. Baeza
# Copyright 2019 ForgeFlow S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

class ProductCustomerInfo(models.Model):
    _inherit = "product.supplierinfo"
    _name = "product.customerinfo"
    _description = "Customer Pricelist"

    partner_id = fields.Many2one("res.partner", string="Customer", help="Customer of this product")
    product_name = fields.Text(string="Customer Product Name", help="Name of this product")
    product_code = fields.Char(string="Customer Product Code")


 
    # # example_ratio = fields.Char(string='Ratio', readonly=True,
    # #                             help="Ratio of base Uom and the secondary Uom",
    # #                             store=True)

    # # secondary_uom_ratio = fields.Float(
    # #     string='Ratio',
    # #     help="Choose the ratio with the base Unit of Measure.",
    # #     digits=(16, 4)   # 16 คือ precision รวม, 3 คือทศนิยม
    # # )





    # # # 1. ปรับ Many2many ให้เป็น Compute Field แบบสมบูรณ์
    # # secondary_uom_ids = fields.Many2many(
    # #     'uom.uom',
    # #     string="Secondary UoM List",
    # #     compute='_compute_secondary_uom_data', # ใช้เมธอดร่วมกันเพื่อประสิทธิภาพ
    # #     help="Technical field to store available secondary UoMs for this product"
    # # )

    # # # 2. ปรับ Many2one ให้เป็น Compute และ Store
    # # secondary_product_uom_id = fields.Many2one(
    # #     'uom.uom', 
    # #     string='Secondary UoM',
    # #     compute='_compute_secondary_uom_data',
    # #     store=True, 
    # #     readonly=False,

    # # )

    # # @api.depends('product_id','partner_id', 'product_tmpl_id.is_need_secondary_uom')
    # # def _compute_secondary_uom_data(self):
    # #     """ 
    # #     มืออาชีพ: คำนวณทั้งรายการ UoM ที่เลือกได้ และค่าเริ่มต้นในคราวเดียว 
    # #     หลีกเลี่ยงการใช้ .write() ใน compute เด็ดขาด
    # #     """
    # #     for rec in self:
    # #         # ดึง Template จาก Product
    # #         product_tmpl = rec.product_tmpl_id
            
    # #         # --- จัดการ secondary_uom_ids (รายการที่เลือกได้) ---
    # #         if product_tmpl.is_need_secondary_uom:
    # #             uom_ids = product_tmpl.secondary_uom_ids.mapped('secondary_uom_id').ids or rec.product_id.secondary_uom_ids.mapped('secondary_uom_id').ids

    # #             rec.secondary_uom_ids = [(6, 0, uom_ids)]
    # #         else:
    # #             rec.secondary_uom_ids = [(5, 0, 0)]

    # #         # --- จัดการ secondary_product_uom_id (ค่า Default) ---
    # #         # ถ้ายังไม่มีค่า หรือ สินค้าเปลี่ยน ให้ตั้งเป็นหน่วยหลักของสินค้าก่อน
    # #         if not rec.secondary_product_uom_id or rec.product_id:
    # #              rec.secondary_product_uom_id = rec.product_id.uom_id

    # # @api.onchange('secondary_product_uom_id', 'secondary_uom_ratio' ,'product_tmpl_id.uom_id')
    # # def _onchange_secondary_uom_id(self):
    # #     if self.secondary_product_uom_id and self.secondary_uom_ratio:
    # #         uom = self.product_tmpl_id and self.product_tmpl_id.uom_id or False
    # #         self.example_ratio = (f" 1 {self.secondary_product_uom_id.name}  = "
    # #                               f" {self.secondary_uom_ratio} "
    # #                               f"{uom and uom.name or False}")


    @api.model
    def get_import_templates(self):
        return [
            {
                "label": _("Import Template for Customer Pricelists"),
                "template": "/product_supplierinfo_for_customer/static/xls/"
                "product_customerinfo.xls",
            }
        ]
