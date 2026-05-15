# -*- coding: utf-8 -*-
#############################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2025-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: Cybrosys Techno Solutions(<https://www.cybrosys.com>)
#
#    You can modify it under the terms of the GNU LESSER
#    GENERAL PUBLIC LICENSE (LGPL v3), Version 3.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
#    You should have received a copy of the GNU LESSER GENERAL PUBLIC LICENSE
#    (LGPL v3) along with this program.
#    If not, see <http://www.gnu.org/licenses/>.
#
#############################################################################
from odoo import fields, models ,api , _
from datetime import datetime

class SaleOrder(models.Model):
    """Inherits Sale order model for adding sales commission."""
    _inherit = 'sale.order'

    def _default_sales_person_ids(self):
        # คืนค่า ID ของ user ปัจจุบันในรูปแบบ list
        return [(6, 0, [self.env.user.id])]


    commission_ids = fields.One2many('commission.lines',
                                     'sale_order_id',
                                     string='Sales Commission',
                                     help="Commission")



    def Xaction_confirm(self):
        """To add the commission lines in the sale order when its confirmed."""
        res = super(SaleOrder, self).action_confirm()
        commission = self.env['sales.commission'].search(
            [('sales_person_ids', 'in', self.user_id.id)])
        for com in commission:
            commission_amount = 0.0
            description = ''
            if com.commission_type == 'standard':
                description = 'Sales Commission - Standard'
                commission_amount = self.amount_total * com.std_commission_perc / 100
            if com.commission_type == 'partner_based':
                if self.partner_id.affiliated:
                    description = 'Sales Commission - Partner based'
                    commission_amount = self.amount_total * com.affiliated_commission_perc / 100
                else:
                    description = 'Sales Commission - Partner based'
                    commission_amount = self.amount_total * com.non_affiliated_commission_perc / 100
            if com.commission_type == 'product_based':
                for rec in com.product_based_ids:
                    order_line = self.order_line.filtered(
                        lambda product: product.product_id == rec.product_id)
                    if order_line:
                        description = 'Sales Commission - Product Based'
                        commission_amount += order_line.product_id.list_price * rec.commission / 100
            if com.commission_type == 'discount_based':
                for rec in com.discount_based_ids:
                    order_line = self.order_line.filtered(
                        lambda product: product.discount >= rec.discount)
                    if order_line:
                        description = 'Sales Commission - Discount Based'
                        commission_amount += self.amount_total * rec.commission / 100
            if description and commission_amount:
                self.commission_ids = [(0, 0, {
                    'date': self.date_order,
                    'description': description,
                    'sales_person_id': self.user_id.id,
                    'order_ref': self.name,
                    'partner_id': self.partner_id.id,
                    'commission': com.name,
                    'commission_type': com.commission_type,
                    'commission_amount': commission_amount,
                })]
        return res
    



    sales_person_ids = fields.Many2many('res.users', string='Sales Persons',
                                        default=_default_sales_person_ids,
                                        help="Sales person commission")
    def action_confirm(self):
        res = super(SaleOrder, self).action_confirm()
        for order in self:
            # 1. กวาดเลือกรายการ Rules ทั้งหมดที่เกี่ยวข้อง (ระบุตัวเซลล์ หรือ Global)
            user_ids = order.sales_person_ids.ids
            commission_rules = self.env['sales.commission'].search([
                '|', 
                ('sales_person_ids', 'in', user_ids), 
                ('sales_person_ids', '=', False)
            ])

            # 2. วนลูปตาม Rule ที่เจอ
            for com in commission_rules:
                commission_amount = 0.0
                description = ''

                # --- Standard ขายปกติ ---
                if com.commission_type == 'standard':
                    description = 'Sales Commission - Standard'
                    commission_amount = order.amount_total * com.std_commission_perc / 100

                # --- Partner Based ---
                elif com.commission_type == 'partner_based':
                    description = 'Sales Commission - Partner based'
                    # ตรวจสอบฟิลด์ affiliated ใน res.partner
                    is_affiliated = getattr(order.partner_id, 'affiliated', False)
                    perc = com.affiliated_commission_perc if is_affiliated else com.non_affiliated_commission_perc
                    commission_amount = order.amount_total * perc / 100

                # --- Product Based ---
                elif com.commission_type == 'product_based':
                    description = 'Sales Commission - Product Based'
                    for rec in com.product_based_ids:
                        lines = order.order_line.filtered(lambda l: l.product_id == rec.product_id)
                        for line in lines:
                            # ใช้ list_price (ราคากลาง) ตามโค้ดที่คุณให้มา
                            commission_amount += (line.product_id.list_price * line.product_uom_qty) * rec.commission / 100

                # --- Discount Based (Logic ตามภาพ image_cec7b2.png) ---
                elif com.commission_type == 'discount_based':
                    description = 'Sales Commission - Discount Based (Rules Table)'
                    # วนคำนวณราย Line เพราะแต่ละบรรทัดส่วนลดไม่เท่ากัน ฐานคิดจึงไม่เหมือนกัน
                    for line in order.order_line:
                        if line.display_type or not line.product_id:
                            continue
                        
                        line_comm = 0.0
                        disc = line.discount
                        qty = line.product_uom_qty
                        sale_price_base = line.product_id.list_price
                        
                        # เงื่อนไขตามภาพ:
                        if disc < 10.0:
                            # ฐานราคาตั้งกลาง (Sale Price) คิด 15%
                            line_comm = (sale_price_base * qty) * 0.15
                            # ขายเกินส่วนต่าง 50%
                            if line.price_unit > sale_price_base:
                                line_comm += (line.price_unit - sale_price_base) * qty * 0.50
                        
                        elif 10.0 <= disc < 16.0:
                            # ฐานยอดขายจริง คิด 10%
                            line_comm = line.price_subtotal * 0.10
                        
                        elif 16.0 <= disc < 20.0:
                            # ฐานยอดขายจริง คิด 5%
                            line_comm = line.price_subtotal * 0.05
                        
                        commission_amount += line_comm

                # 3. บันทึกรายการลงใน commission_ids (One2many)
                if description and commission_amount:
                    # ใช้คำสั่ง (0, 0, {values}) เพื่อสร้าง record ใหม่ในตารางลูก
                    order.write({
                        'commission_ids': [(0, 0, {
                            'date': order.date_order,
                            'description': description,
                            'sales_person_id': order.user_id.id,
                            'order_ref': order.name,
                            'partner_id': order.partner_id.id,
                            'commission_rule_id': com.id, # เก็บ ID ของ rule ไว้
                            'commission_type': com.commission_type,
                            'commission_amount': commission_amount,
                        })]
                    })
        return res