from odoo import api, fields, models


class AccountWithholdingMove(models.Model):
    _name = "account.withholding.move"
    _inherit = ['account.withholding.move', 'mail.thread']

    display_document_numbers = fields.Char(string='Invoice No. / Bill No.', compute='_compute_display_document_numbers',
                                           store=False)
    tax_type = fields.Selection(string='Tax Type',
                                related='wht_tax_id.tax_type',
                                store=True, readonly=True)

    partner_vendor_title = fields.Many2one('res.partner.title')
    partner_vendor_firstname = fields.Char('Vendor First Name')
    partner_vendor_lastname = fields.Char('Vendor Last Name')
    partner_vendor_name_company = fields.Char('Vendor Company Name')
    partner_vendor_vat = fields.Char('Tax ID')
    partner_vendor_branch = fields.Char('Tax Branch')
    partner_vendor_address_street = fields.Char('Street')
    partner_vendor_address_street2 = fields.Char('Street2')
    partner_vendor_address_zip = fields.Char('Zip')
    partner_vendor_address_city = fields.Char('City')
    partner_vendor_address_state_id = fields.Many2one('res.country.state', string='State')
    partner_vendor_address_country_id = fields.Many2one('res.country', string='Country')
    partner_vendor_is_company = fields.Boolean('Vendor is company')
    partner_vendor_display_name = fields.Char(compute='_compute_vendor_display_name')
    base_amount = fields.Monetary(
        string="Base Amount",
        compute='_compute_base_amount'
    )
    move_state = fields.Selection(related='move_id.state')
    company_id = fields.Many2one(related='move_id.company_id')

    @api.depends('amount_income')
    def _compute_base_amount(self):
        for record in self:
            record.base_amount = abs(record.amount_income)

    @api.depends('partner_vendor_firstname', 'partner_vendor_lastname')
    def _compute_vendor_display_name(self):
        for record in self:
            record.partner_vendor_display_name = " ".join(
                [
                    record.partner_vendor_firstname or "",
                    record.partner_vendor_lastname or ""
                ]
            )
            
    @api.onchange('partner_id')
    def _update_wht_partner_information(self):
        for record in self:
            record.partner_vendor_address_street = record.partner_id.street if record.partner_id.street else ''
            record.partner_vendor_address_street2 = record.partner_id.street2 if record.partner_id.street2 else ''
            record.partner_vendor_address_zip = record.partner_id.zip if record.partner_id.zip else ''
            record.partner_vendor_address_city = record.partner_id.city if record.partner_id.city else ''
            record.partner_vendor_address_state_id = record.partner_id.state_id if record.partner_id.state_id else ''
            record.partner_vendor_address_country_id = record.partner_id.country_id if record.partner_id.country_id else ''
            # # record.partner_vendor_firstname = record.partner_id.firstname if not record.partner_id.is_company else ''
            # # record.partner_vendor_lastname = record.partner_id.lastname if not record.partner_id.is_company else ''
            record.partner_vendor_title = record.partner_id.title if not record.partner_id.is_company else ''
            record.partner_vendor_branch = record.partner_id.branch
            record.partner_vendor_name_company = record.partner_id.name_company if record.partner_id.is_company else ''
            record.partner_vendor_vat = record.partner_id.vat
            record.partner_vendor_is_company = record.partner_id.is_company

    @api.depends('move_id', 'payment_id')
    def _compute_display_document_numbers(self):
        """
        Compute the display document numbers for the record.

        This method concatenates the names of the related move and payment records
        into a single string, separated by a comma and a space, and assigns it to
        the `display_doc_numbers` field.

        The method iterates over each record in the model, checks if the record has
        related move and payment records, and appends their names to a list. The
        list is then joined into a single string and assigned to the `display_doc_numbers`
        field of the record.
        """

        user_defined_date_fmt = self.env.user.lang and self.env['res.lang'].search(
            [('code', '=', self.env.user.lang)]
            , limit=1).date_format or "%d/%m/%Y"
        for rec in self:

            doc_numbers = []
            for i_invoice in rec.payment_id.reconciled_invoice_ids:

                formatted_date = i_invoice.invoice_date.strftime(user_defined_date_fmt)
                i_invoice_no_fmt = f"{i_invoice.name} ({formatted_date})"
                doc_numbers.append(i_invoice_no_fmt)

            for i_bill in rec.payment_id.reconciled_bill_ids:
                formatted_date = i_bill.invoice_date.strftime(user_defined_date_fmt)
                i_bill_no_formated = f"{i_bill.name} ({formatted_date})"
                doc_numbers.append(i_bill_no_formated)

            rec.write({'display_document_numbers': ', '.join(doc_numbers)})
        
    def create(self, vals):
        if self.env.context.get("is_reverse"):
            for val in vals:
                val['amount_income'] = -val['amount_income']
                val['amount_wht'] = -val['amount_wht']
        return super().create(vals)