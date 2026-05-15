from odoo import models, fields, api, _

# Tax form types, copy from the 
# l10n_th_account_tax/models/withholding_tax_cert.py
INCOME_TAX_FORM = [
    ("pnd1", "PND1"),
    ("pnd2", "PND2"),
    ("pnd3", "PND3"),
    ("pnd3a", "PND3a"),
    ("pnd53", "PND53"),
]

class AccountWithholdingTaxFormSequence(models.Model):
    _name = 'account.withholding.tax.form.sequence'
    _description = 'Binding between withholding tax forms and sequences'
    _check_company_auto = True

    income_tax_form = fields.Selection(selection=INCOME_TAX_FORM, 
                                string='Income Tax Form', 
                                readonly=True, required=True)
    
    company_id = fields.Many2one('res.company', 
                                 domain=lambda self: self.env.companies.ids,
                                 default=lambda self: self.env.company.id, 
                                 readonly=True, required=True)
    
    sequence_id = fields.Many2one(
        'ir.sequence', required=False, check_company=True)

    @api.model
    def generate_records(self):
        for code, _ in INCOME_TAX_FORM:
            if not self.search_count([
                ('income_tax_form', '=', code),
                ('company_id', '=', self.env.company.id),
            ]):
                self.create({
                    'income_tax_form': code,
                    'company_id': self.env.company.id,
                })
