# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _

class POSOrderInherit(models.Model):
    _inherit = 'pos.order'
    _description = 'Backend POS Order'

    # ใน Odoo 17 ฟิลด์ตัวเลขที่เกี่ยวข้องกับการคำนวณเงินแนะนำให้ใช้ Monetary 
    # หากมีการอ้างอิง currency_id ในโมเดล เพื่อความถูกต้องของทศนิยม
    amount_tax = fields.Float(string='Taxes', digits=0, readonly=True, required=False)
    amount_total = fields.Float(string='Total', digits=0, readonly=True, required=False)
    
    # การปรับปรุง: ยกเลิก states={'draft': [('readonly', False)]} 
    # และใช้ readonly=lambda self: self.state != 'draft' หรือกำหนดใน XML
    # อย่างไรก็ตาม ในระดับ Python แนะนำให้ใช้ readonly=True เป็นพื้นฐาน 
    # แล้วไปปลดล็อกใน XML view เพื่อความยืดหยุ่น
    amount_paid = fields.Float(
        string='Paid', 
        readonly=True, 
        digits=0, 
        required=False
    )
    
    amount_return = fields.Float(string='Returned', digits=0, required=False, readonly=True)

    # ตัวอย่างการเขียนฟังก์ชันเพื่อรองรับ Business Logic ใน Odoo 17 
    # หากต้องการให้ amount_paid แก้ไขได้เฉพาะตอน draft ในระดับ ORM


    amount_discount = fields.Monetary(string='ส่วนลดรวม', compute='_compute_amount_all', store=True)

    # 1. ยอดรวมก่อนหักส่วนลด (Gross Amount)
    amount_base = fields.Monetary(string='ยอดรวมก่อนลด', compute='_compute_amount_all', store=True)
    
    # 2. ยอดเงินที่รับชำระจริง (Total Paid)
    amount_paid = fields.Monetary(string='เงินรับชำระ', compute='_compute_amount_all', store=True)
    
    # 3. เงินทอน (Change)
    amount_return = fields.Monetary(string='เงินทอน', compute='_compute_amount_all', store=True)


    discount_total = fields.Monetary(
        string='Total Discount', 
        compute='_compute_discount_total', 
        store=True, 
        currency_field='currency_id'
    )

    @api.depends('lines.discount_amount')
    def _compute_discount_total(self):
        for order in self:
            # รวมยอด discount_amount จากทุก Line
            order.discount_total = sum(order.lines.mapped('discount_amount'))



    @api.depends('lines.price_subtotal', 'lines.discount', 'lines.discount_fixed', 'payment_ids.amount')
    def _compute_amount_all(self):
        for order in self:
            amount_untaxed = amount_tax = 0.0
            total_discount = 0.0
            total_base = 0.0
            
            for line in order.lines:
                # คำนวณยอด Base (ราคาก่อนลด x จำนวน)
                total_base += line.price_unit * line.qty
                
                # Logic ส่วนลดเดิม
                line_discount_amount = (line.discount_fixed * line.qty) + \
                                       ((line.price_unit - line.discount_fixed) * (line.discount / 100.0) * line.qty)
                total_discount += line_discount_amount
                
                # คำนวณภาษีและยอดสุทธิ
                taxes = line.tax_ids.compute_all(
                    line.price_unit * (1 - line.discount/100.0) - line.discount_fixed,
                    order.pricelist_id.currency_id, line.qty, product=line.product_id, partner=order.partner_id)
                amount_untaxed += taxes['total_excluded']
                amount_tax += taxes['total_included'] - taxes['total_excluded']

            # คำนวณเงินรับชำระและเงินทอน
            paid = sum(payment.amount for payment in order.payment_ids)
            
            order.update({
                'amount_base': total_base,
                # # 'amount_untaxed': amount_untaxed,
                'amount_tax': amount_tax,
                'amount_total': amount_untaxed + amount_tax,
                'amount_discount': total_discount,
                'amount_paid': paid,
                'amount_return': paid - (amount_untaxed + amount_tax) if paid > (amount_untaxed + amount_tax) else 0.0
            })
    
    @api.onchange('amount_paid')
    def _onchange_amount_paid(self):
        if self.state != 'draft':
            raise models.ValidationError(_("You can only modify the paid amount in draft state."))
        


class PosOrderLine(models.Model):
    _inherit = 'pos.order.line'

    # ปลดล็อกฟิลด์ที่เกี่ยวข้องกับภาษีให้สามารถเขียนค่าลงไปได้ (readonly=False)
    desc = fields.Text(string='Description')
    tax_ids = fields.Many2many('account.tax', string='Taxes', readonly=False)
    tax_ids_after_fiscal_position = fields.Many2many('account.tax', string='Taxes', readonly=False)

    discount_fixed = fields.Float(string='Discount (Fixed)', default=0.0, digits='Product Price')

    discount_amount = fields.Float(string='Discount Amount', compute='_compute_discount_amount', store=True)

    @api.depends('price_unit', 'qty', 'discount', 'discount_fixed')
    def _compute_discount_amount(self):
        for line in self:
            # คำนวณส่วนลดรวม (Fix + %)
            total_before_discount = line.price_unit * line.qty
            price_after_fixed = (line.price_unit - line.discount_fixed)
            price_after_percent = price_after_fixed * (1 - (line.discount / 100.0))
            
            # Discount Amount = ราคาเต็ม - ราคาหลังหักส่วนลดทั้งหมด
            line.discount_amount = total_before_discount - (price_after_percent * line.qty)


    @api.onchange('price_unit', 'tax_ids', 'qty', 'discount', 'discount_fixed', 'product_id')
    def _onchange_amount_line_all(self):
        for line in self:
            res = line._compute_amount_line_all()
            line.update(res)



    def _compute_amount_line_all(self):
        """ Inherit เพื่อคำนวณราคาสุทธิใหม่โดยรวม discount_fixed """
        self.ensure_one()
        
        # 1. คำนวณราคาก่อนภาษี (หักลบ Fixed ก่อน แล้วค่อยหัก %)
        # Logic: (Price - Fixed) * (1 - Discount%)
        price_after_fixed = self.price_unit - self.discount_fixed
        price_final = price_after_fixed * (1 - (self.discount or 0.0) / 100.0)
        
        # 2. ใช้ Logic มาตรฐานของ Odoo ในการจัดการ Fiscal Position และ Taxes
        fpos = self.order_id.fiscal_position_id
        tax_ids_after_fiscal_position = fpos.map_tax(self.tax_ids)
        
        taxes = tax_ids_after_fiscal_position.compute_all(
            price_final, 
            self.order_id.currency_id, 
            self.qty, 
            product=self.product_id, 
            partner=self.order_id.partner_id
        )
        
        return {
            'price_subtotal_incl': taxes['total_included'],
            'price_subtotal': taxes['total_excluded'],
        }

    @api.onchange('discount')
    def _onchange_discount_percent(self):
        if self.discount > 0:
            self.discount_fixed = 0.0

    @api.onchange('discount_fixed')
    def _onchange_discount_fixed(self):
        if self.discount_fixed > 0:
            self.discount = 0.0