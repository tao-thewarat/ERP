from odoo import models, api, fields

class WithholdingTaxCertLine(models.Model):
    _inherit = "withholding.tax.cert.line"
    
    computed_address = fields.Char(
        compute="_compute_computed_address",
        store=False,
        help="To use address format in country first."
    )

    @api.depends('cert_id.company_id.country_id')
    def _compute_computed_address(self):
        for line in self:
            if line.cert_id.partner_id.country_id:
                address_fields = line.cert_id.partner_id.country_id.get_address_fields()
                address_parts = [
                    getattr(line.cert_id.partner_id, field, '') 
                    for field in address_fields if getattr(line.cert_id.partner_id, field, '')
                ]
                line.computed_address = ' '.join(address_parts)
            else:
                line.computed_address = ''
    
    @api.onchange('wht_tax_id')
    def _onchange_wht_tax_id(self):
        for record in self:
            if record.wht_tax_id:
                wht_tax = record.wht_tax_id
                record.wht_cert_income_desc = wht_tax.description
                
    @api.onchange("wht_cert_income_type")
    def _onchange_wht_cert_income_type(self):
        WHT_CODE_INCOME = self.env["withholding.tax.code.income"]
        self.wht_cert_income_code = False
        if self.wht_cert_income_type:
            income_code = WHT_CODE_INCOME.search(
                [
                    ("wht_cert_income_type", "=", self.wht_cert_income_type),
                    ("income_tax_form", "=", self.cert_id.income_tax_form),
                    ("is_default", "=", True),
                ]
            )
            self.wht_cert_income_code = income_code or False

    @api.model
    def create(self, vals):
        if 'wht_tax_id' in vals:
            wht_tax = self.env['account.withholding.tax'].browse(vals['wht_tax_id'])
            if wht_tax:
                vals['wht_cert_income_desc'] = wht_tax.description
        return super(WithholdingTaxCertLine, self).create(vals)
