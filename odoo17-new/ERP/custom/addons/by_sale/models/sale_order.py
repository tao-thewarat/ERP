import json
import base64
from odoo import models, api, fields, _ , tools
from datetime import timedelta
from odoo.exceptions import UserError
from functools import lru_cache

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    date_quotation = fields.Datetime(
        string="Quotation Date",
        required=True, copy=False,
        help="Creation date of draft/sent Quotation,\nConfirmation date of confirmed orders.",
        default=fields.Datetime.now)
    
    subject = fields.Char( string='WH Address' , required=False)
    
    contact_person = fields.Char( string='Contact name')
    contact_phone = fields.Char( string='Phone')
    contact_email = fields.Char( string='Email')

    warranty = fields.Char( string='Warranty')

    discount_total = fields.Monetary(string="Discount Total", store=True, compute='_compute_amounts', tracking=4)
    total = fields.Monetary(string="Total", store=True, compute='_compute_amounts', tracking=4)


    partner_invoice_children_ids = fields.Binary(tring='Partners and Children',compute='_compute_partner_and_children')
    partner_delivery_children_ids = fields.Binary(tring='Partners and Children',compute='_compute_partner_and_children')
    
    create_uid = fields.Many2one(
        'res.users',
        string='Created By',
        default=lambda self: self.env.uid,
        readonly=True
    )

    sale_employee_id = fields.Many2one(
        'hr.employee',
        string='Sale Employee',
        help='พนักงานขายที่รับผิดชอบออเดอร์นี้'
    )
    carrier_id = fields.Many2one(
        "delivery.carrier",
        string="Delivery Method",
        help="Carrier used for shipping this order",
    )
    delivery_condition = fields.Text(
        string="Delivery Condition",
        help="Specify delivery terms or conditions for this order"
    )
    validity_date = fields.Date(
        compute='_compute_validity_date', 
        store=True, 
        readonly=False
    )


    # แต่ถ้าคุณมีฟิลด์ custom ชื่อ date_quotation ให้เปลี่ยนชื่อใน depends
    @api.depends('date_quotation')
    def _compute_validity_date(self):
        for record in self:
            if record.date_quotation:
                # บวกเพิ่ม 30 วัน
                record.validity_date = record.date_quotation + timedelta(days=30)
            else:
                # ถ้าไม่มีวันที่ ให้ว่างไว้หรือใช้วันที่ปัจจุบัน
                record

    # # @api.onchange('carrier_id')
    # # def _onchange_carrier_id(self):
    # #     if self.carrier_id:
    # #         # สมมติว่าใน delivery.carrier มีฟิลด์ note หรือ terms ไว้เก็บเงื่อนไข
    # #         self.delivery_condition = self.carrier_id.delivery_note or ""

    # # @api.depends('partner_id', 'partner_id.child_ids')
    # # def _compute_partner_and_children(self):
    # #     for order in self:
    # #         partners = [order.partner_id]  # Start with the partner_id  
    # #         partners.extend(order.partner_id.child_ids)  # Add child_ids
    # #         ids = [x.id for x in partners]
    # #         order.partner_and_children_ids =[('id', 'in', ids)]

    @api.depends('partner_id', 'partner_id.child_ids')
    def _compute_partner_and_children(self):
        for order in self:
            child_ids = order.partner_id.child_ids
            ids = child_ids.filtered(lambda child: child.type == 'invoice').mapped('id')
            ids.append(order.partner_id.id)  # Append the parent ID
            order.partner_invoice_children_ids = [('id', 'in', ids)]
            ids = child_ids.filtered(lambda child: child.type == 'delivery').mapped('id')
            ids.append(order.partner_id.id)  # Append the parent ID
            order.partner_delivery_children_ids = [('id', 'in', ids)]




    @api.depends('order_line.price_subtotal', 'order_line.price_tax')
    def _compute_amounts(self):
        super(SaleOrder, self)._compute_amounts()
        for order in self:
            # Calculate total discount subtotal_before_discount
            discount_total = sum(order.order_line.mapped('discount_amount')) 
            total = sum(order.order_line.mapped('subtotal_before_discount')) 
            order.total = total
            order.discount_total = discount_total



    # # # tax_totals = fields.Binary(compute='_compute_tax_totals', exportable=False)
    
    # # # @api.depends('order_line.price_subtotal', 'order_line.price_tax', 'order_line.discount')
    # # # def _compute_tax_totals(self):
    # # #     for order in self:
    # # #         tax_totals = {
    # # #             'amount_untaxed': 0.0,
    # # #             'amount_tax': 0.0,
    # # #             'discount_total': 0.0,
    # # #         }
    # # #         for line in order.order_line:
    # # #             if not line.display_type:
    # # #                 tax_totals['amount_untaxed'] += line.price_subtotal
    # # #                 tax_totals['amount_tax'] += line.price_tax
    # # #                 tax_totals['discount_total'] += (line.discount_amount or 0.0)
    # # #         tax_totals['amount_total'] = tax_totals['amount_untaxed'] + tax_totals['amount_tax'] - tax_totals['discount_total']
    # # #         # Convert the dictionary to a JSON string
    # # #         json_string = json.dumps(tax_totals)
    # # #         # Encode the JSON string to bytes and then to base64
    # # #         order.tax_totals = base64.b64encode(json_string.encode('utf-8'))


    @api.onchange('partner_id')
    def onchange_partner_id(self):
        # Clear the shipping address if no partner is selected
        if not self.partner_id:
            self.partner_invoice_id = False
            self.partner_shipping_id = False
            return
        # Get all child addresses once
        child_addresses = self.partner_id.child_ids
        invoice_addresses = child_addresses.filtered(lambda r: r.type == 'invoice')
        shipping_addresses = child_addresses.filtered(lambda r: r.type == 'delivery')
        contact_addresses = child_addresses.filtered(lambda r: r.type == 'contact')
        
        # Set default contact address if available
        default_contact = contact_addresses.filtered(lambda r: r.is_default_contact) or contact_addresses
        if default_contact:
            partner = default_contact[0]
            self.contact_person = partner.name or False
            self.contact_phone = partner.phone or False
            self.contact_email = partner.email or False
        # Set partner shipping and invoice IDs
        self.partner_shipping_id = shipping_addresses[0] if shipping_addresses else self.partner_id.id
        self.partner_invoice_id = invoice_addresses[0] if invoice_addresses else self.partner_id.id

        self.delivery_condition = self.partner_id.payment_note or False
        # # if self.partner_id and self.partner_id.comment:
        # #     # ใช้ tools.html2text เพื่อล้าง Tag HTML ออกให้เหลือแต่ตัวอักษร
        # #     self.delivery_condition = tools.html2text(self.partner_id.comment).strip()
        # # else:
        # #     self.delivery_condition = False

        # Get the list of partners (main partner + children)
        # # # partners = self.get_partner_and_children()
        # # # partner_ids = [partner.id for partner in partners]
        # # # return {
        # # #     'domain': {
        # # #         'partner_id_id': [('id', 'in', partner_ids)]
        # # #     }
        # # # }

    # # # # def get_partner_and_children(self):
    # # # #     # Method to get the list of partner_id and child_ids
    # # # #     partners = [self.partner_id]
    # # # #     partners.extend(self.partner_id.child_ids)
    # # # #     return partners

    def _prepare_invoice(self):
        res = super(SaleOrder, self)._prepare_invoice()
        res['contact_person'] = self.contact_person or False
        res['contact_phone'] = self.contact_phone or False
        res['contact_email'] = self.contact_email or False

        res['narration'] = False

        return res

    @lru_cache
    def _query_ar_email(self):
        list_email_ar = []
        ar_group = self.env.ref('account.group_account_invoice')
        ar_users = self.env['res.users'].search([
            ('groups_id', '=', ar_group.id),
            ('company_id', '=', self.company_id.id)
        ])
        for user in ar_users:
            list_email_ar.append(user.email)
        return list_email_ar

    def _get_sale_order_url(self):
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url')
        action_id = self.env.ref('sale.action_orders').id
        menu_id = self.env.ref('sale.menu_sale_quotations').id

        model = "sale.order"
        view_type = "form"
        
        url = f"{base_url}/web?#id={self.id}&cids=1&menu_id={menu_id}&action={action_id}&model={model}&view_type={view_type}"

        return url

    # # def _send_mail(self,list_receiver_email):
    # #     subject = f"Quotation #{self.name} is ready to be invoiced."
    # #     document_url = self._get_sale_order_url()
    # #     body = f'<p>Quotation #{self.name} is ready to be invoiced. Please create an invoice.</p><p><a href="{document_url}">Click here to view the invoice</a></p>'
    # #     self.env['mail.mail'].sudo().create({
    # #         'subject': subject,
    # #         'body_html': body,
    # #         'email_to': ','.join(list_receiver_email),
    # #         'auto_delete': True,
    # #     }).send()

    # # @api.depends('state', 'order_line.invoice_status')
    # # def _compute_invoice_status(self):
        
    # #     prev_invoice_status = {}
    # #     after_invoice_status = {}
    # #     for record in self:
    # #         prev_invoice_status[record.id] = record.invoice_status
    # #     super(SaleOrder, self)._compute_invoice_status()
    # #     for record in self:
    # #         after_invoice_status[record.id] = record.invoice_status

    # #     for record_id in prev_invoice_status:
    # #         prev = prev_invoice_status[record_id]
    # #         after = after_invoice_status[record_id]
    # #         if (after == "to invoice") and (prev != after):
    # #             list_email_ar = self._query_ar_email()
    # #             self._send_mail(list_email_ar)

    # # # def action_confirm(self):
    # # #     for order in self:
    # # #         # สร้างเลขใหม่จาก sequence ของ sale.order
    # # #         new_name = self.env['ir.sequence'].next_by_code('sale.order.confirm')
    # # #         if not new_name:
    # # #             raise UserError(_("ไม่พบ sequence สำหรับ Sale Order"))

    # # #         # เขียนทับเลขเดิม
    # # #         order.name = new_name

    # # #     return super(SaleOrder, self).action_confirm()
    

    def action_cancel(self):
        if any(order.invoice_status == 'invoiced' for order in self):
            raise UserError(_("Do not cancel the quotation until the invoice is canceled."))
        return super().action_cancel()

    def action_pdf_quotation(self):
        report_id = self.env.ref('by_sale.jasper_report_sale_quotation_form')
        run_report = self.env['jasper.report'].browse(report_id.id).run_report(self.ids)
        return  run_report
    
    def action_pdf_sale_order(self):
        report_id = self.env.ref('by_sale.jasper_report_sale_order_form_pdf')
        run_report = self.env['jasper.report'].browse(report_id.id).run_report(self.ids)
        return  run_report
    
    def action_pdf_sale_booking(self):
        report_id = self.env.ref('by_sale.jasper_report_sale_delivery_form')
        run_report = self.env['jasper.report'].browse(report_id.id).run_report(self.ids)
        return  run_report
    
    def action_pdf_sale_job(self):
        report_id = self.env.ref('by_sale.jasper_report_sale_job_order_form')
        run_report = self.env['jasper.report'].browse(report_id.id).run_report(self.ids)
        return  run_report