from odoo import models, fields, api, _
from odoo.exceptions import ValidationError,UserError
import re
from odoo.osv import expression

class ResPartner(models.Model):
    _inherit = 'res.partner'

    main_contact_person = fields.Char(
        'Main Contact Person',
        help='Main Contact for this partner')
    
    ref = fields.Char(
        'Ref',
        default='/',
        help='Code for this partner')
     
    CUSTOMER_TYPES = [
        ('lead', 'Lead'),
        ('customer', 'Customer')
    ]


    firstname = fields.Char("First name", index=True)
    lastname = fields.Char("Last name", index=True)
    
    def _display_address(self, without_company=False):

        address_format, args = self._prepare_display_address(without_company)
        return address_format % args

    @api.model
    def _get_default_address_format(self):
        # เริ่มต้นด้วยถนน (ปกติจะไม่ว่าง)
        format_parts = ["%(street)s", "%(street2)s"]
        
        # ส่วนของเมือง จังหวัด รหัสไปรษณีย์
        # เราจะสร้างกลุ่มก้อนนี้ขึ้นมา โดยเช็คว่าอันไหนมีค่าบ้าง
        city_state_zip = []
        if "%(city)s":
            city_state_zip.append("%(city)s")
        if "%(state_code)s":
            city_state_zip.append("%(state_code)s")
        if "%(zip)s":
            city_state_zip.append("%(zip)s")
        
        # รวมส่วน City/State/Zip เข้าด้วยกันด้วยช่องว่าง
        if city_state_zip:
            format_parts.append(" ".join(city_state_zip))
        
        # รวมทุกบรรทัดด้วย \n และไม่ใส่ %(country_name)s ตามโจทย์
        return "\n".join(format_parts)

    @api.model
    def _get_address_format(self):
        return  self._get_default_address_format()
    # # is_invoice_available = fields.Boolean(
    # #     compute='_compute_is_available',
    # #     search='_search_is_available'
    # # )

    # # @api.depends('type', 'parent_id')
    # # def _compute_is_available(self):
    # #     for rec in self:
    # #         parent = rec.parent_id
    # #         has_valid_policy = (
    # #             parent and parent.child_ids
    # #             and parent.child_ids.filtered_domain([('type', '=', 'invoice')])
    # #         )
    # #         rec.is_invoice_available = has_valid_policy



    # # def _search_is_available(self, operator, value):
    # #     if operator != '=':
    # #         raise UserError(_('Operation not supported'))


    # #     policies = self.env['res.partner'].search([
    # #         ('parent_id', '!=', False),
    # #         ('id', 'in', True)
    # #     ])
    # #     parent = rec.parent_id
    # #     domain = expression.OR([
    # #         [('parent_id', '!=', False)],
    # #         [('company_policy_ids', 'in', policies.ids)]
    # #     ])


    # #     user = self.env.user
    # #     if user.department_id:
    # #         dept_policy = self.env['product.department.use'].search([
    # #             ('department_id', '=', user.department_id.id)
    # #         ])
    # #         categ_ids = [x.product_category.id for x in dept_policy]
    # #         domain.append(('categ_id', 'in', categ_ids))
    # #     if not value:
    # #         domain = expression.distribute_not(domain)
    # #     return domain
    

    def default_get(self, fields_list):
        defaults = super(ResPartner, self).default_get(fields_list)
        defaults['type'] = 'contact'
        return defaults
    
    def _get_default_customer_type(self):
        partner_search_mode = self.env.context.get('res_partner_search_mode')
        customer_type = False
        if partner_search_mode and partner_search_mode == 'customer':
            customer_type = 'lead'
        return customer_type
    
    def _get_default_is_a_vendor(self):
        partner_search_mode = self.env.context.get('res_partner_search_mode')
        is_a_vendor = False
        if partner_search_mode and partner_search_mode == 'supplier':
            is_a_vendor = True
        return is_a_vendor
    
    def _get_default_is_a_customer(self):
        partner_search_mode = self.env.context.get('res_partner_search_mode')
        is_a_vendor = False
        if partner_search_mode and partner_search_mode == 'customer':
            is_a_vendor = True
        return is_a_vendor
    


    # # partner_category_id = fields.Many2one(
    # #     'partner.category',
    # #     string='Partner Category',
    # #     help='เลือกหมวดหมู่หลักของคู่ค้า (Many2one)'
    # # )

    is_default_contact = fields.Boolean(string="Set as default contact")
    delievery_lead_time = fields.Integer("Delivery Lead Time")
    total_sale_discount = fields.Float("Total Discount % ", digits='Discount')
    minimun_amount = fields.Float("Minimum Amount")
    bill_email = fields.Char("Bill Email")
    total_purchase_discount = fields.Float("Total Discount % ", digits='Discount')
    customer_type = fields.Selection(CUSTOMER_TYPES, string='Customer Type', default=_get_default_customer_type)
    is_a_vendor = fields.Boolean(string='Is a Vendor', default=_get_default_is_a_vendor)
    is_a_customer = fields.Boolean(string='Is a Customer', default=_get_default_is_a_vendor)
    vendor_code = fields.Char(string='Vendor Code', size=15, copy=False, index=True)
    customer_code = fields.Char(string='Customer Code', size=15, copy=False, index=True)
    edi_information_ids = fields.One2many('res.partner.edi.information', 'partner_id', string='EDI Information')
    state_name = fields.Char(related="state_id.name")
    country_name = fields.Char(related="country_id.name")

    branch = fields.Char(
        string="Tax Branch",
        size=5,
        copy=False,
        help="Branch ID, e.g., 00000, 00001, ...",
    )
    vat_branch_name = fields.Text("Tax Branch Name")
    payment_term = fields.Char( string="เงื่อนไขการชำระ (ระบุ)" ,copy=False)

    # Adding a name field with _en suffix
    name_en = fields.Char(string='Name (English)', required=False)

    # Adding address fields with _en suffix
    street_en = fields.Char(string='Street (English)')
    street2_en = fields.Char(string='Street2 (English)')
    city_en = fields.Char(string='City (English)')


    @api.constrains('bill_email')
    def _check_bill_email(self):
        for record in self:
            if record.bill_email:
                email_regex = re.compile(
                    r'^([a-zA-Z0-9][-a-zA-Z0-9_+.]*)@((?:[\w-]+\.)*\w[\w-]{0,66})\.([a-zA-Z]{2,63}(?:\.[a-zA-Z]{2})?)$'
                )
                emails = record.bill_email.split(',')
                for email in emails:
                    stripped_email = email.strip()
                    if not email_regex.match(stripped_email):
                        raise ValidationError(_('Invalid email address: %s') % stripped_email)

    @api.onchange('delievery_lead_time')
    def _onchange_delievery_lead_time(self):
        for record in self:
            if record.delievery_lead_time < 0:
                record.delievery_lead_time = 0
    
    @api.onchange('total_sale_discount')
    def _onchange_total_sale_discount(self):
        for record in self:
            if record.total_sale_discount < 0:
                record.total_sale_discount = 0
    
    @api.onchange('minimun_amount')
    def _onchange_minimun_amount(self):
        for record in self:
            if record.minimun_amount < 0:
                record.minimun_amount = 0
    
    @api.onchange('total_purchase_discount')
    def _onchange_total_purchase_discount(self):
        for record in self:
            if record.total_purchase_discount < 0:
                record.total_purchase_discount = 0

    @api.constrains('delievery_lead_time')
    def _check_delievery_lead_time(self):
        for record in self:
            if record.delievery_lead_time < 0:
                raise ValidationError(_("Delivery Lead Time cannot be negative!"))
    
    @api.constrains('total_sale_discount')
    def _check_total_sale_discount(self):
        for record in self:
            if record.total_sale_discount < 0:
                raise ValidationError(_("Total Discount(Sale) cannot be negative!"))
    
    @api.constrains('minimun_amount')
    def _check_minimun_amount(self):
        for record in self:
            if record.minimun_amount < 0:
                raise ValidationError(_("Minimum Amount cannot be negative!"))

    @api.constrains('total_purchase_discount')
    def _check_total_purchase_discount(self):
        for record in self:
            if record.total_purchase_discount < 0:
                raise ValidationError(_("Total Discount(Purchase) cannot be negative!"))

    def _clear_default_contact(self, company_id, exclude_ids=None):
        if exclude_ids is None:
            exclude_ids = []

        exclude_ids = [id for id in exclude_ids if isinstance(id, int)]
        # Define the domain to search for the default contacts
        domain = [
            ('company_id', '=', company_id),
            ('id', 'not in', exclude_ids),
            ('is_default_contact', '=', True)
        ]

        # Search for the contacts and update them
        partners = self.env['res.partner'].with_context(active_test=False).search(domain)
        if partners:
            partners.write({'is_default_contact': False})

    @api.onchange('is_default_contact')
    def _onchange_is_default_contact(self):
        if self.is_default_contact and self.company_id:
            self._clear_default_contact(self.company_id.id, exclude_ids=[self.id])

    @api.model
    def create(self, vals):
        record = super(ResPartner, self).create(vals)
        return record


    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            # ตรวจสอบเงื่อนไข Boolean: is_a_vendor
            # และตรวจสอบว่ายังไม่มีการระบุรหัส (ref) มาก่อน
            if vals.get('is_a_vendor') and (not vals.get('ref') or vals.get('ref') == '/'):
                
                # ดึง Company ID เพื่อรองรับระบบหลายบริษัท
                # หาก vals ไม่มี company_id ให้ใช้บริษัทปัจจุบันของผู้ใช้
                company_id = vals.get('company_id') or self.env.company.id
                
                # เรียกใช้ Sequence ตาม Code ที่เราตั้งไว้ใน XML
                sequence_code = 'res.partner.vendor'
                vals['ref'] = self.env['ir.sequence'].next_by_code(sequence_code) or '/'

            elif vals.get('is_a_customer') and (not vals.get('ref') or vals.get('ref') == '/'):
                
                # ดึง Company ID เพื่อรองรับระบบหลายบริษัท
                # หาก vals ไม่มี company_id ให้ใช้บริษัทปัจจุบันของผู้ใช้
                company_id = vals.get('company_id') or self.env.company.id
                
                # เรียกใช้ Sequence ตาม Code ที่เราตั้งไว้ใน XML
                sequence_code = 'res.partner.customer'

                vals['ref'] = self.env['ir.sequence'].with_context(force_company=company_id).next_by_code(sequence_code) or '/'
                
        return super(ResPartner, self).create(vals_list)




    def write(self, vals):
        result = super(ResPartner, self).write(vals)
        for rec in self:
            if rec.is_default_contact:
                rec._clear_default_contact(rec.company_id.id, exclude_ids=[rec.id])
        return result


    @api.onchange('is_default_contact')
    def _onchange_is_default_contact(self):
        if not self.is_default_contact:
            return

        parent_partner = self.browse(getattr(self.parent_id.id, 'origin'))
        if not parent_partner:
            return

        # Set the main contact person of the parent partner to this partner
        parent_partner.write({
            'main_contact_person': self.main_contact_person
        })