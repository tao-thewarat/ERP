from odoo import fields, models, api, _

INCOME_TAX_FORM = [
    ("pnd1", "PND1"),
    ("pnd2", "PND2"),
    ("pnd3", "PND3"),
    ("pnd3a", "PND3a"),
    ("pnd53", "PND53"),
]

class WithholdingTaxCert(models.Model):
    _inherit = 'withholding.tax.cert'

    handwritten_doc_name = fields.Char('Handwritten', help='Handwritten document name')

    partner_choose_vendor_id = fields.Many2one('res.partner', string='Choose Payment To')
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
    income_tax_form = fields.Selection(
        selection=INCOME_TAX_FORM,
        required=False,
        copy=False,
        tracking=True,
        store=True,
        compute='_compute_income_tax_form'
    )

    @api.depends("income_tax_form", "company_id")
    def _compute_name(self):
        for record in self:
            # If record.name already has a value, skip the computation
            if record.name and record.name != '-':
                continue
            # If there is a sequence set for the income tax form, we will use
            # the sequence to generate the name
            sequence = self.env['account.withholding.tax.form.sequence'].search([
                ('income_tax_form', '=', record.income_tax_form),
                ('company_id', '=', record.company_id.id),
            ])
            if isinstance(record.id, models.NewId) or not sequence.sequence_id:
                record.name = '-'
            elif sequence.sequence_id:
                record.name = sequence.sequence_id.next_by_id()

    @api.depends('partner_vendor_firstname', 'partner_vendor_lastname')
    def _compute_vendor_display_name(self):
        for record in self:
            record.partner_vendor_display_name = " ".join(
                [
                    record.partner_vendor_firstname or "",
                    record.partner_vendor_lastname or ""
                ]
            ) if not record.partner_vendor_is_company else record.partner_vendor_name_company

    @api.depends('partner_id')
    def _compute_income_tax_form(self):
        for record in self:
            record.income_tax_form = "pnd53" if record.partner_id.sudo().is_company else "pnd3"

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        for record in self:
            record.partner_choose_vendor_id = record.partner_id
            
    @api.onchange('partner_choose_vendor_id')
    def _update_wht_partner_information(self):
        for record in self:
            record.partner_vendor_address_street = record.partner_choose_vendor_id.street if record.partner_choose_vendor_id.street else ''
            record.partner_vendor_address_street2 = record.partner_choose_vendor_id.street2 if record.partner_choose_vendor_id.street2 else ''
            record.partner_vendor_address_zip = record.partner_choose_vendor_id.zip if record.partner_choose_vendor_id.zip else ''
            record.partner_vendor_address_city = record.partner_choose_vendor_id.city if record.partner_choose_vendor_id.city else ''
            record.partner_vendor_address_state_id = record.partner_choose_vendor_id.state_id if record.partner_choose_vendor_id.state_id else ''
            record.partner_vendor_address_country_id = record.partner_choose_vendor_id.country_id if record.partner_choose_vendor_id.country_id else ''
            # # record.partner_vendor_firstname = record.partner_choose_vendor_id.firstname if not record.partner_choose_vendor_id.is_company else ''
            # # record.partner_vendor_lastname = record.partner_choose_vendor_id.lastname if not record.partner_choose_vendor_id.is_company else ''
            record.partner_vendor_title = record.partner_choose_vendor_id.title if not record.partner_choose_vendor_id.is_company else ''
            record.partner_vendor_branch = record.partner_choose_vendor_id.branch
            record.partner_vendor_name_company = record.partner_choose_vendor_id.name if record.partner_choose_vendor_id.is_company else ''
            record.partner_vendor_vat = record.partner_choose_vendor_id.vat
            record.partner_vendor_is_company = record.partner_choose_vendor_id.is_company
