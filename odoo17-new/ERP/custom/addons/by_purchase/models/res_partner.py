import re
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ResPartner(models.Model):
    _inherit = 'res.partner'
    
    enable_send_po_manual = fields.Boolean(string='Enable Manual')
    enable_send_po_email = fields.Boolean(string='Enable Email')
    enable_send_po_edi = fields.Boolean(string='Enable EDI')
    po_email = fields.Char(string='PO Email')
    po_edi_email = fields.Char(string='PO EDI Email')

    is_non_vat = fields.Boolean(string='Non VAT')

    eft_email = fields.Char(string='EFT Email')

    _sql_constraints = [
        ('unique_vendor_code', 'unique(vendor_code)', 'The vendor code must be unique!'),
        ('unique_customer_code_company', 'unique(customer_code, company_id)', 'The customer code must be unique within the same company!')
    ]

    # The postgres will ignore checking on a null value,
    # so we need to add a Python constraint to check it.
    @api.constrains('customer_code', 'company_id')
    def _check_unique_customer_code(self):
        for partner in self:
            if partner.customer_code:

                domain_all = [
                    ('customer_code', '=', partner.customer_code),
                    ('id', '!=', partner.id),
                    ("active", "in", (True, False)),
                ]                
                existing_partners_all = self.search(domain_all)
                is_duplicated = False
                if existing_partners_all:
                    if not existing_partners_all[0].company_id:
                        is_duplicated = True
                    
                    if existing_partners_all[0].company_id and not partner.company_id:
                        is_duplicated = True
             
                domain = [
                    ('customer_code', '=', partner.customer_code),
                    ('company_id', '=', partner.company_id.id),
                    ("active", "in", (True, False)),
                ]
                partner_ids = self.search(domain)
                if len(partner_ids) > 1 or is_duplicated:
                    raise ValidationError(
                        'The customer code must be unique within the same company!'
                    )
    def _get_next_vendor_code(self):
        vendor_code = f'{self.id}'
        while self.search([
            ('vendor_code', '=', f'V{vendor_code}'),
            ('company_id', '=', self.company_id.id),
            ("active", "in", (True, False)),
        ]):
            vendor_code = '0' + vendor_code
        return f'V{vendor_code}'
    
    def _get_next_customer_code(self):
        customer_code = f'{self.id}'
        while self.search([
            ('customer_code', '=', f'C{customer_code}'),
            ('company_id', '=', self.company_id.id),
            ("active", "in", (True, False)),
        ]):
            customer_code = '0' + customer_code
        return f'C{customer_code}'
            

    def write(self, vals):
        final_state = self.env['res.partner.stage'].search([('code', 'in', self._state_to)], limit=1)
        if 'stage_id' in vals:
            stage_id = vals.get('stage_id')
            if stage_id == final_state.id:
                if self.is_a_vendor and not self.vendor_code:
                    vals['vendor_code'] = self._get_next_vendor_code()
                    
                if self.customer_type == 'customer' and not self.customer_code:
                    vals['customer_code'] = self._get_next_customer_code()

        # Ensure VAT consistency if `vat` is updated and partner has a parent
        for record in self:
            if record.parent_id and 'vat' in vals:
                if vals['vat'] != record.parent_id.vat and vals['vat'] != record.vat:
                    pass
                elif vals['vat'] == record.parent_id.vat:
                    vals['vat'] = record.vat
        
        return super(ResPartner, self).write(vals)

    def _validate_email_format(self, emails):
        email_regex = re.compile(
            r'^([a-zA-Z0-9][-a-zA-Z0-9_+.]*)@((?:[\w-]+\.)*\w[\w-]{0,66})\.([a-zA-Z]{2,63}(?:\.[a-zA-Z]{2})?)$'
        )

        for email in emails:
            stripped_email = email.strip()

            if not email_regex.match(stripped_email):
                raise ValidationError(_('Invalid email address: %s') % stripped_email)

        return True

    def _check_email_requirements(self, email_string, contact_type):
        if not email_string:
            error_message = _('Please provide an email address for sending PO by %s') % (contact_type,)
            return False, error_message

        email_list = email_string.split(',')
        self._validate_email_format(email_list)
        return True, ''

    @api.constrains('enable_send_po_email', 'enable_send_po_edi', 'po_email', 'po_edi_email')
    def _check_email_requirements_constrains(self):
        for record in self:
            error_msgs = []

            if record.enable_send_po_email:
                email_valid, error_message = self._check_email_requirements(record.po_email, 'Email')
                if not email_valid:
                    error_msgs.append(error_message)

            if record.enable_send_po_edi:
                email_valid, error_message = self._check_email_requirements(record.po_edi_email, 'EDI')
                if not email_valid:
                    error_msgs.append(error_message)

            if error_msgs:
                raise ValidationError('\n'.join(error_msgs))
    
    @api.constrains('eft_email')
    def _check_eft_email(self):
        for record in self:
            if record.eft_email:
                email_list = record.eft_email.split(',')
                record._validate_email_format(email_list)
                
    def _compute_display_name(self):
        super()._compute_display_name()
        for record in self:
            partner_code = []
            if record.customer_code or record.vendor_code:
                if record.customer_code:
                    partner_code.append(record.customer_code)
                if record.vendor_code:
                    partner_code.append(record.vendor_code)
                display_name = "(%s) %s" % (','.join(partner_code), record.display_name)
                record.display_name = display_name
        
    @api.model_create_multi
    def create(self, vals_list):
        partner_search_mode = self.env.context.get('res_partner_search_mode')
        if partner_search_mode:
            for vals in vals_list:
                if partner_search_mode == 'supplier' and vals.get('is_a_vendor') == True:
                    vals.update({'is_a_vendor': True})
                elif partner_search_mode == 'customer' and not vals.get('customer_type'):
                    vals.update({'customer_type': 'lead'})
        return super().create(vals_list)
    
    def action_reset_to_draft(self):
        super().action_reset_to_draft()
        supplier = self.env['product.supplierinfo'].sudo().search([('partner_id', '=', self.id)])
        supplier.write({'active': False})
    
    def action_confirm(self):
        super().action_confirm()
        supplier = self.env['product.supplierinfo'].sudo().search([('partner_id', '=', self.id),('active', '=', False)])
        supplier.write({'active': True})