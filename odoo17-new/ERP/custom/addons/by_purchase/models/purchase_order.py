from odoo import api, fields, models, _
from ast import literal_eval
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)

class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    contact_person = fields.Char( string='Contact name')
    contact_phone = fields.Char( string='Phone')
    contact_email = fields.Char( string='Email')

    discount_total = fields.Monetary(string="Discount Total", store=True, compute='_amount_all', tracking=4)
    total = fields.Monetary(string="Total", store=True, compute='_amount_all', tracking=4)



    warehouse_id = fields.Many2one(
        'stock.warehouse', string='Warehouse', compute='_compute_product_cate')
    department_id = fields.Many2one(string='Department', related='user_id.department_id',store=False)

    company_id = fields.Many2one('res.company', 'Company', required=True, index=True,
                                 default=lambda self: self.env.company.id, domain=lambda self: [('id', 'in', self.env.user.company_ids.ids)])
    # # discount_type = fields.Selection(
    # #     [('percent', 'Percent'), ('fixed', 'Amount (Fixed)')], string='Global Discount Type')
    # # discount_rate = fields.Float(
    # #     string='Discount Rate',
    # #     digits='Discount')
    # # discount_prorate = fields.Float(
    # #     string='Discount Prorate',
    # #     digits='Discount',
    # #     compute='_amount_all',
    # #     store=True,
    # #     readonly=True)
    # # discount = fields.Monetary(
    # #     'Global Discount', compute='_compute_global_discount')
    # # amount_subtotal = fields.Monetary(
    # #     string='Total Amount before tax and Discount', store=True, readonly=True, compute='_amount_all')
    comments = fields.Text(string='Comments')



    contact_info = fields.Many2one(
            'res.partner',
            string='Contact Information',
            domain="[('is_default_contact', '=', True), ('parent_id', '=', partner_id)]",
            default=lambda self: self._get_default_contact_info()
        )

    def _domain_partner_id(self):
        return [('is_a_vendor', '=', True), ('customer_type', '=', False)]

    partner_id = fields.Many2one(
        comodel_name='res.partner',
        domain=lambda self: self._domain_partner_id()
    )

    ship_to_address = fields.Text(string='Ship To Address')

    def button_confirm(self):
        is_by_pass_receipt = (
            self.env['ir.config_parameter']
            .sudo()
            .get_param('purchase.is_by_pass_receipt', default=False)
        )
        if not bool(is_by_pass_receipt):
            return super(PurchaseOrder, self).button_confirm()
        self.button_confirm_without_receipt()

    def button_confirm_without_receipt(self):
        for order in self:
            if order.state not in ['draft', 'sent']:
                continue
            order.order_line._validate_analytic_distribution()
            order._add_supplier_to_product()
            if order._approval_allowed():
                order.button_approve_not_create_receipt()
            else:
                order.write({'state': 'to approve'})
            if order.partner_id not in order.message_partner_ids:
                order.message_subscribe([order.partner_id.id])
        return True


    @api.onchange('partner_id')
    def onchange_partner_id(self):
        # เรียกใช้เมธอดต้นฉบับก่อนเพื่อให้ Logic อื่นๆ ทำงาน (เช่น ที่อยู่, สกุลเงิน)
        res = super(PurchaseOrder, self).onchange_partner_id()
        
        if self.partner_id:

            default_contact = self.env['res.partner'].search([
                ('is_default_contact', '=', True),
                ('parent_id', '=', self.partner_id.id)
            ], limit=1)
            self.contact_info = default_contact
    
            # บังคับดึง Payment Term จาก Vendor (Supplier Side)
            self.payment_term_id = self.partner_id.property_supplier_payment_term_id or False
            self.comments = self.partner_id.payment_note or False
            
        return res



    def _get_default_contact_info(self):
        if self.partner_id:
            default_contact = self.env['res.partner'].search([
                ('is_default_contact', '=', True),
                ('parent_id', '=', self.partner_id.id)
            ], limit=1)
            return default_contact.id
        return False



    def action_rfq_send(self):
        action = super(PurchaseOrder, self).action_rfq_send()
        # If user selects EDI, then we override the default template to the EDI template
        # For more information, please see odoo/addons/purchase/models/purchase_order.py
        # # # if self.send_po_edi:
        # # #     template_id = self.env['ir.model.data']._xmlid_lookup(
        # # #         'by_purchase.email_template_xlsx_edi_purchase')[1]
        # # #     action['context']['default_template_id'] = template_id
        # # #     action['context']['hide_attachment'] = True

        return action

    def action_create_invoice(self):
        invoice_result = super(PurchaseOrder, self).action_create_invoice()
        res_id = invoice_result.get('res_id')
        if res_id:
            move = self.env['account.move'].browse(res_id)
            # # # move.insert_payment_information(self.partner_id)

        return invoice_result


    @api.depends('order_line.price_subtotal', 'order_line.price_tax', 'order_line.discount_amount')
    def _amount_all(self):
        # 1. รัน Standard เพื่อให้ฟิลด์พื้นฐานถูก Initialize
        super(PurchaseOrder, self)._amount_all()
        
        for order in self:
            amount_untaxed = 0.0
            amount_tax = 0.0
            total_discount = 0.0
            subtotal_before_discount = 0.0

            for line in order.order_line:
                subtotal_before_discount += line.subtotal_before_discount
                amount_untaxed += line.price_subtotal
                amount_tax += line.price_tax
                total_discount += line.discount_amount

            # 2. อัปเดตค่าที่ถูกต้องกลับเข้าไปในฟิลด์ Standard
            order.update({
                'total': subtotal_before_discount,
                'discount_total': total_discount,
                'amount_untaxed': amount_untaxed,
                'amount_tax': amount_tax,
                'amount_total': amount_untaxed + amount_tax,
            })
            
            # # # # 3. สำคัญมาก: สำหรับ Odoo 17 ต้อง Update ยอดแสดงผลในหน้าจอ (Tax Totals JSON)
            # # # # เพื่อให้ตัวเลขใน Widget รวมเงินด้านล่างขวาแสดงผลตรงกับที่เราคำนวณ
            if order.order_line:
                order._compute_tax_totals()

    # สำคัญ: ใน Odoo 17 ต้อง Override การคำนวณยอดรวมเพื่อให้เรียกใช้ Base Line ใหม่
    # # @api.depends('order_line.price_subtotal')
    def _compute_tax_totals(self):
        return super()._compute_tax_totals()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _("New")) == _("New"):
                # ดึงวันที่จากเอกสาร ถ้าไม่มีให้ใช้วันที่ปัจจุบัน
                date_order = vals.get('date_order', fields.Datetime.now())
                
                # ดึง ID ของ Company
                company_id = vals.get('company_id', self.env.company.id)
                
                # วิธีระดับมืออาชีพ: เรียกใช้ sequence โดยส่ง context ของวันที่และบริษัท
                # เพื่อให้ระบบเลือกใช้ Prefix ตามปี/เดือน ที่ถูกต้องอัตโนมัติ
                vals['name'] = self.env['ir.sequence'].with_context(
                    with_company=company_id,
                    ir_sequence_date=date_order
                ).next_by_code('purchase.order') or _("New")
                
        return super(PurchaseOrder, self).create(vals_list)

class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    # ฟิลด์เพิ่มเติมสำหรับแสดงผล
    subtotal_before_discount = fields.Monetary(
        string='Subtotal Before Disc.', 
        compute='_compute_amount', 
        store=True
    )
    discount_amount = fields.Monetary(
        string='Disc. Amount', 
        compute='_compute_amount', 
        store=True
    )
    
    # ฟิลด์สำหรับกรอกข้อมูล
    discount = fields.Float(string='Discount (%)', digits='Discount', default=0.0)
    discount_fixed = fields.Monetary(string='Discount (Fixed)', default=0.0)



    def _convert_to_tax_base_line_dict(self):
        res = super()._convert_to_tax_base_line_dict()
        qty = self.product_qty
        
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





    @api.depends('product_qty', 'price_unit', 'taxes_id', 'discount', 'discount_fixed')
    def _compute_amount(self):
        super()._compute_amount()

        for line in self:
            if not line.price_unit:
                continue
            subtotal_before = line.product_qty * line.price_unit
            # 2. คำนวณราคา Net Unit Price แบบลดหลั่น (Compound)
            price_net = line.price_unit  * (1 - (line.discount or 0.0) / 100.0)
            # price_net *= (1 - (line.discount2 or 0.0) / 100.0)
            # price_net *= (1 - (line.discount3 or 0.0) / 100.0)
            # 3. หักส่วนลดแบบ Fixed (คำนวณต่อหน่วย)
            fixed_per_unit = line.discount_fixed / line.product_qty if line.product_qty else 0.0
            price_net -= fixed_per_unit
            tax_base_line_dict = line._convert_to_tax_base_line_dict()
            tax_base_line_dict.update({
                    'price_unit': price_net,
                    'discount': 0, # Ensure quantity is passed
                })
            taxes = self.env['account.tax']._compute_taxes([tax_base_line_dict])  
            totals = next(iter(taxes['totals'].values()))
            amount_untaxed = totals['amount_untaxed']
            amount_tax = totals['amount_tax']


            net_subtotal = amount_untaxed
            total_discount = subtotal_before - net_subtotal
            # 5. อัปเดตฟิลด์ทั้งหมด
            line.update({
                'subtotal_before_discount': subtotal_before,
                'discount_amount': total_discount,
                'price_tax': amount_tax,
                'price_total': amount_untaxed + amount_tax,
                'price_subtotal': amount_untaxed, # ยอดนี้จะเท่ากับ net_subtotal ถ้าภาษีเป็นแบบแยกนอก
            })



    @api.depends('product_qty', 'product_uom', 'company_id')
    def _compute_price_unit_and_date_planned_and_name(self):
        # เรียกใช้ Standard Function ก่อนเพื่อให้ Odoo คำนวณราคาและวันที่ตามปกติ
        super(PurchaseOrderLine, self)._compute_price_unit_and_date_planned_and_name()
        
        for line in self:
            # ข้ามบรรทัดที่ไม่ใช่สินค้า หรือบรรทัดที่ถูกสร้างเป็น Invoice ไปแล้ว
            if not line.product_id or line.invoice_lines:
                continue

            # ค้นหา seller (Vendor Info) อีกครั้งเพื่อดึงชื่อ
            params = line._get_select_sellers_params()
            seller = line.product_id._select_seller(
                partner_id=line.partner_id,
                quantity=line.product_qty,
                date=line.order_id.date_order and line.order_id.date_order.date() or fields.Date.context_today(line),
                uom_id=line.product_uom,
                params=params)

            # Logic: ถ้ามี seller และมีการระบุ Vendor Product Name ให้เขียนทับลงใน line.name
            if seller and seller.product_name:
                line.name = seller.product_name
            # หากไม่มี seller.product_name ระบบจะใช้ค่าเดิมที่ได้จาก super() (ซึ่งคือ Master Name) อยู่แล้ว