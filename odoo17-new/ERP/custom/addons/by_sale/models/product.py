# -*- coding: utf-8 -*-
# Part of Softhealer Technologies.
from odoo import models, fields, api, _
from odoo.osv import expression
from datetime import datetime


class ProductGroup(models.Model):
    _name = 'product.group'
    _description = 'Product Type Group'

    name = fields.Char('ประเภท', required=True, index=True) # e.g., 4JK1, 2JZ, Skyactiv-G



class ProductBrand(models.Model):
    _name = 'product.brand'
    _description = 'Product brand'

    name = fields.Char('ยี้ห้อ', required=True, index=True) # e.g., 4JK1, 2JZ, Skyactiv-G



class ProductTemplate(models.Model):
    _inherit = 'product.template'

    product_group_id = fields.Many2one('product.group', string='Type', help="e.g. Oil, Aerosol")
    product_brand_id = fields.Many2one('product.brand', string='Brand', help="e.g. iBiotec, Roly")



    # def action_open_product(self):
    #     # 'self' ในที่นี้ถ้าเรียกจากบรรทัดใน Tree จะหมายถึง product.template record
    #     return {
    #         'type': 'ir.actions.act_window',
    #         'res_model': 'product.template',
    #         'view_mode': 'form',
    #         'res_id': self.id,
    #         'views': [(self.env.ref('master_search.product_template_car_spec_form_view').id, 'form')],
    #         'target': 'current',
    #     }






