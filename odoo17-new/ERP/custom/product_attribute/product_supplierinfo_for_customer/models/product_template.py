# Copyright 2015 OdooMRP team
# Copyright 2015 AvanzOSC
# Copyright 2015 Tecnativa
# Copyright 2019 Tecnativa - Pedro M. Baeza
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
from odoo import api, fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    customer_ids = fields.One2many(
        comodel_name="product.customerinfo",
        inverse_name="product_tmpl_id",
        string="Customer",
    )

    variant_customer_ids = fields.One2many(
        comodel_name="product.customerinfo",
        inverse_name="product_tmpl_id",
        string="Variant Customer",
    )



    def _compute_display_name(self):
        # 1. ดึง partner_id จาก context (ส่งมาจาก XML ใน Sale Order)
        partner_id = self.env.context.get('partner_id')
        
        # ถ้าไม่มี partner_id ให้ใช้ค่ามาตรฐานของ Odoo ทันที
        if not partner_id:
            return super()._compute_display_name()

        partner = self.env['res.partner'].browse(partner_id)

        for template in self:
            product_variant = template.product_variant_id
            
            customer_info = False
            if product_variant:
                # 3. Call เมธอดที่คุณต้องการจาก product.product
                customer_info = product_variant._select_customerinfo(partner=partner)

            # 4. การแสดงผล [รหัสเรา/รหัสลูกค้า] ชื่อสินค้า
            if customer_info and customer_info.product_code:
                our_code = template.default_code
                cust_code = customer_info.product_code
                
                if our_code:
                    template.display_name = f"[{our_code}/{cust_code}] {template.name}"
                else:
                    template.display_name = f"[{cust_code}] {template.name}"
            else:
                # กรณีไม่เจอข้อมูลลูกค้า ให้ใช้ชื่อมาตรฐาน
                super(ProductTemplate, template)._compute_display_name()


    @api.model
    def _search(self, domain, offset=0, limit=None, order=None, access_rights_uid=None):
        """ ทำให้พิมพ์ค้นหาจากรหัสลูกค้าในช่อง Product ได้เลย """
        partner_id = self.env.context.get('partner_id')
        if partner_id:
            # เพิ่มเงื่อนไขการค้นหา: ถ้าคำค้นหาไปตรงกับ product_code ใน customerinfo
            # ให้แสดง product_template นั้นๆ ขึ้นมาด้วย
            for arg in domain:
                if isinstance(arg, (list, tuple)) and arg[0] in ('name', 'default_code'):
                    search_term = arg[2]
                    # สร้าง domain เพิ่มเพื่อค้นหาในตาราง seller_ids (product.customerinfo)
                    customer_code_domain = [('seller_ids.product_code', 'ilike', search_term), 
                                            ('seller_ids.partner_id', '=', partner_id)]
                    domain = ['|'] + domain + customer_code_domain
                    break
        return super()._search(domain, offset, limit, order, access_rights_uid)