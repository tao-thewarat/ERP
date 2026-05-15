from odoo import models, fields, api
from odoo.tools import frozendict

class AccountMove(models.Model):
    _inherit = 'account.move'

    # บังคับให้ Recompute tax_totals เมื่อฟิลด์ที่เกี่ยวข้องใน Line มีการเปลี่ยนแปลง
    @api.depends('invoice_line_ids.secondary_product_uom_qty', 'invoice_line_ids.price_unit', 'invoice_line_ids.tax_ids')
    def _compute_tax_totals(self):
        super(AccountMove, self)._compute_tax_totals()



class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    # # discount_fixed = fields.Float('Fixed Disc.', digits='Product Price', default=0.0)
    # # subtotal_before_discount = fields.Monetary(
    # #     string="Base Total",
    # #     compute='_compute_amount',
    # #     store=True, precompute=True)
    
    # # discount_amount = fields.Monetary(
    # #     string="Disc Value",
    # #     compute='_compute_amount',
    # #     store=True, precompute=True)
    



    quantity = fields.Float(compute="_compute_product_ratio_qty", store=True, readonly=False)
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

    @api.depends('is_secondary_readonly', 'product_uom_id',  'secondary_product_uom_qty','product_id', 'partner_id')
    def _compute_ratio_qty(self):
        for line in self:
            # กำหนดค่าเริ่มต้นเป็น 1.0 เสมอเพื่อความปลอดภัย
            line.ratio = 1.0
            if not (line.is_secondary_readonly and line.product_id and line.product_uom_id):
                continue
            # ลำดับที่ 1: ค้นหา Ratio เฉพาะรายลูกค้า (Customer Specific Ratio)
            if line.partner_id:
                customer_specific_line = line.product_id.customer_ids.filtered(
                    lambda c: c.partner_id == line.partner_id and \
                              c.secondary_product_uom_id == line.product_uom_id
                )
                if customer_specific_line:
                    line.ratio = customer_specific_line[0].secondary_uom_ratio or 1.0
                    continue

            # ลำดับที่ 2: ถ้าไม่เจอของลูกค้า ให้ค้นหาจาก Standard Secondary UoM ใน Template
            secondary_line = line.product_id.secondary_uom_ids.filtered(
                lambda l: l.secondary_uom_id == line.product_uom_id
            )
            if secondary_line:
                line.ratio = secondary_line[0].secondary_uom_ratio or 1.0


    @api.depends('is_secondary_readonly', 'secondary_product_uom_qty', 'product_uom_id', 'product_id','ratio')
    def _compute_product_ratio_qty(self):
        for line in self:
            if line.is_secondary_readonly and line.product_id and line.product_uom_id:
                # หา Ratio จาก Template
                secondary_line = line.product_id.secondary_uom_ids.filtered(
                    lambda l: l.secondary_uom_id == line.product_uom_id
                )
                if secondary_line:
                    ratio = line.ratio or  secondary_line[0].secondary_uom_ratio
                    # line.ratio = ratio
                    line.quantity = line.secondary_product_uom_qty * ratio
                    continue # ข้ามไปบรรทัดถัดไปเลย
            
            # ถ้าไม่ใช่โหมด Secondary หรือไม่เจอ Ratio ให้ใช้ค่าเดิมหรือ Logic มาตรฐาน
            line.quantity = line.secondary_product_uom_qty




    @api.depends('product_id', 'product_id.is_need_secondary_uom','ratio')
    def _compute_is_secondary_readonly(self):
        """ ตรวจสอบว่าสินค้าจำเป็นต้องใช้ Secondary UoM หรือไม่ """
        for line in self:
            product_template_id = line.product_id.product_tmpl_id
            line.is_secondary_readonly = product_template_id.is_need_secondary_uom or line.ratio != 1.0














    @api.depends('tax_ids', 'currency_id', 'partner_id', 'analytic_distribution', 'balance', 'move_id.partner_id', 'price_unit', 'quantity', 'secondary_product_uom_qty', 'is_secondary_readonly')
    def _compute_all_tax(self):
        # เรียก super เพื่อเตรียมโครงสร้างพื้นฐาน (หรือจะเขียนทับกรณีต้องการควบคุม 100%)
        # อย่างไรก็ตาม ในกรณีนี้แนะนำให้เขียน logic ครอบคลุมเพื่อป้องกันการคำนวณซ้ำ
        for line in self:
            sign = line.move_id.direction_sign
            if line.display_type == 'tax':
                line.compute_all_tax = {}
                line.compute_all_tax_dirty = False
                continue

            if line.display_type == 'product' and line.move_id.is_invoice(True):
                # 1. จัดการเลือก Quantity ที่ถูกต้อง (Standard หรือ Secondary)
                quantity = line.secondary_product_uom_qty if line.is_secondary_readonly else line.quantity
                
                # 2. คำนวณราคาสุทธิหลังหักส่วนลด Fixed และ ส่วนลด %
                # สูตร: (ราคาต่อหน่วย * (1 - ลด%)) - (ลดเงินสด / จำนวน)
                price_unit_after_disc_pct = line.price_unit * (1 - line.discount / 100)
                
                # ดึงส่วนลด Fixed (สมมติว่ามาจาก SO หรือสร้างฟิลด์รองรับใน Move Line)
                discount_fixed = getattr(line, 'discount_fixed', 0.0)
                fixed_per_unit = (discount_fixed / quantity) if discount_fixed and quantity else 0.0
                
                # ราคาที่ส่งเข้า compute_all ต้องเป็นราคา "สุทธิ" ต่อหน่วย
                amount_currency = sign * (price_unit_after_disc_pct - fixed_per_unit)
                handle_price_include = True
            else:
                amount_currency = line.amount_currency
                handle_price_include = False
                quantity = 1

            # 3. ส่งค่าที่ถูกปรับปรุงแล้วเข้า engine ของ Odoo
            compute_all_currency = line.tax_ids.compute_all(
                amount_currency,
                currency=line.currency_id,
                quantity=quantity,
                product=line.product_id,
                partner=line.move_id.partner_id or line.partner_id,
                is_refund=line.is_refund,
                handle_price_include=handle_price_include,
                include_caba_tags=line.move_id.always_tax_exigible,
                fixed_multiplicator=sign,
            )

            # 4. ส่วนที่เหลือใช้ Logic เดิมของ Odoo เพื่อสร้าง Dictionary ของบรรทัดภาษี
            rate = line.amount_currency / line.balance if (line.amount_currency and line.balance) else line.currency_rate
            line.compute_all_tax_dirty = True
            line.compute_all_tax = {
                frozendict({
                    'tax_repartition_line_id': tax['tax_repartition_line_id'],
                    'group_tax_id': tax['group'] and tax['group'].id or False,
                    'account_id': tax['account_id'] or line.account_id.id,
                    'currency_id': line.currency_id.id,
                    'analytic_distribution': (tax['analytic'] or not tax['use_in_tax_closing']) and line.analytic_distribution,
                    'tax_ids': [(6, 0, tax['tax_ids'])],
                    'tax_tag_ids': [(6, 0, tax['tag_ids'])],
                    'partner_id': line.move_id.partner_id.id or line.partner_id.id,
                    'move_id': line.move_id.id,
                    'display_type': line.display_type,
                }): {
                    'name': tax['name'] + (' ' + _('(Discount)') if line.display_type == 'epd' else ''),
                    'balance': tax['amount'] / rate,
                    'amount_currency': tax['amount'],
                    'tax_base_amount': tax['base'] / rate * (-1 if line.tax_tag_invert else 1),
                }
                for tax in compute_all_currency['taxes']
                if tax['amount']
            }
            if not line.tax_repartition_line_id:
                line.compute_all_tax[frozendict({'id': line.id})] = {
                    'tax_tag_ids': [(6, 0, compute_all_currency['base_tags'])],
                }







    


    def _convert_to_tax_base_line_dict(self):
        res = super()._convert_to_tax_base_line_dict()
        qty = self.secondary_product_uom_qty if self.is_secondary_readonly else self.quantity
        if self.is_secondary_readonly:
            res['quantity'] = qty
            # # res['price_unit'] = self.price_unit / (self.ratio or 1)

        # # # ตรวจสอบว่าถ้ามาจาก Sale Order ให้ใช้ logic เดียวกัน
        # # if self.sale_line_ids:
        # #     sale_line = self.sale_line_ids[0]
        # #     # ใช้ Qty และ Price สุทธิจาก Sale Line ที่เราคำนวณไว้แล้ว
        # #     # ป้องกันการที่ Account Move ไปคำนวณ Qty ใหม่เองจนพลาด
        # #     qty = sale_line.secondary_product_uom_qty if sale_line.is_secondary_readonly else sale_line.product_uom_qty
            
        # #     # คำนวณราคา Net ต่อหน่วย (หลังหักส่วนลดทั้งหมด)
        # #     net_price_unit = sale_line.price_subtotal / qty if qty else 0.0

        # #     res.update({
        # #         'quantity': qty,
        # #         'price_unit': net_price_unit,
        # #         'discount': 0.0, # หักไปใน price_unit แล้ว
        # #     })


        return res





    @api.depends('quantity', 'discount', 'price_unit', 'tax_ids', 'is_secondary_readonly','secondary_product_uom_qty')
    def _compute_totals(self):
        for line in self:
            # ตรวจสอบว่าต้องใช้หน่วยที่สองในการคำนวณหรือไม่
            if line.is_secondary_readonly and line.secondary_product_uom_qty:
                # คำนวณราคาหลังหักส่วนลดต่อหน่วย
                price_unit_after_discount = line.price_unit * (1 - (line.discount / 100.0))
                
                # ใช้ compute_all โดยส่งจำนวนตามหน่วยที่สองเข้าไป
                taxes_res = line.tax_ids.compute_all(
                    price_unit_after_discount,
                    currency=line.currency_id,
                    quantity=line.secondary_product_uom_qty, # ใช้ยอดหน่วยที่สองที่นี่
                    product=line.product_id,
                    partner=line.partner_id,
                    is_refund=line.move_id.move_type in ('out_refund', 'in_refund')
                )
                
                line.price_subtotal = taxes_res['total_excluded']
                line.price_total = taxes_res['total_included']
            else:
                super(AccountMoveLine, line)._compute_totals()


    # # # # # # def _get_discount_from_fixed_discount(self):
    # # # # # #     self.ensure_one()
    # # # # # #     if not getattr(self, 'discount_fixed', 0.0):
    # # # # # #         return self.discount or 0.0

    # # # # # #     # คำนวณยอดรวมก่อนลดโดยใช้ Secondary Qty ถ้ามี
    # # # # # #     qty = self.secondary_product_uom_qty if self.is_secondary_readonly else self.quantity
    # # # # # #     subtotal = self.price_unit * qty
        
    # # # # # #     if subtotal <= 0:
    # # # # # #         return 0.0
    # # # # # #     return (self.discount_fixed / subtotal) * 100
    


    # # # @api.depends('product_id', 'product_uom_id', 'move_id.partner_id', 'move_id.date')
    # # # def _compute_price_unit(self):
    # # #     # 1. เรียก super() ก่อน เพื่อให้ได้ราคามาตรฐานจากสินค้าหรือระบบปกติ
    # # #     super()._compute_price_unit()

    # # #     for line in self:
    # # #         # ตรวจสอบเงื่อนไขเบื้องต้น: ต้องเป็น Invoice (ไม่ใช่ Journal Entry ทั่วไป) และมีสินค้า/คู่ค้า
    # # #         if not line.move_id.is_invoice() or not line.product_id or not line.move_id.partner_id:
    # # #             continue

    # # #         # 2. ดึงราคาพิเศษจาก customerinfo (โดยใช้ฟังก์ชันมาตรฐาน _select_customerinfo)
    # # #         # ฟังก์ชันนี้จะเช็คเรื่องวันที่ (Validity) ให้เราโดยอัตโนมัติ
    # # #         customerinfo = line.product_id._select_customerinfo(
    # # #             partner=line.move_id.partner_id
    # # #             # # date=line.move_id.date, # เช็คราคาตามวันที่ใน Invoice
    # # #             # # quantity=line.quantity  # เช็คราคาตาม Tier จำนวน (ถ้ามี)
    # # #         )

    # # #         info = customerinfo[:1] # เลือกรายการที่เหมาะสมที่สุดเพียง 1 รายการ
            
    # # #         if info and info.price:
    # # #             # 3. จัดการเรื่องหน่วยนับ (UoM Conversion)
    # # #             # หากหน่วยใน Invoice (line.product_uom_id) ไม่ตรงกับหน่วยฐานของสินค้า (line.product_id.uom_id)
    # # #             price_unit = info.price
    # # #             if line.product_uom_id and line.product_uom_id != line.product_id.uom_id:
    # # #                 price_unit = line.product_id.uom_id._compute_price(
    # # #                     price_unit, 
    # # #                     line.product_uom_id
    # # #                 )
                
    # # #             # 4. อัปเดตราคาเข้าไปที่ field
    # # #             line.price_unit = price_unit


