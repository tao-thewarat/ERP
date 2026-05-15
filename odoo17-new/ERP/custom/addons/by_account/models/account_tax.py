from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

TYPE_TAXES = [
        ('vat', 'VAT'), 
        ('wht', 'WHT'),
        ('PND1', 'PND1'),
        ('PND2', 'PND2'),
        ('PND3', 'PND3'),
        ('PND53', 'PND53'), 
        ('other', 'Other')]
class AccountTax(models.Model):
    _inherit = 'account.tax'

    tax_group = fields.Selection(string='Tax Type', selection=TYPE_TAXES,  store=True, index=True)
    amortized_tax_id = fields.Many2one('account.tax', string='Amortized Tax', index=True)

    wht_payment_method = fields.Selection([('pm1', '(1) With holding tax'),
                                     ('pm2', '(2) Forever'),
                                     ('pm3', '(3) Once'),
                                     ('pm4', '(4) Other'),
                                     ], string='WHT Method', default='pm1')



    allocation_of_input_tax = fields.Boolean(string='Allocation of Input Tax', store=True)
    claim = fields.Float(string='Claim', store=True,
                         help="Percentage of claim. The sum of 'Claim' and 'Non-Claim' must equal 100%."

                         )
    non_claim = fields.Float(string='Non-Claim', compute='_compute_non_claim', store=True,
                             help="Percentage of non-claim. The sum of 'Claim' and 'Non-Claim' must equal 100%."
                             )

    @api.model
    def create(self, vals):

        if vals.get('allocation_of_input_tax') and not vals.get('claim'):
            raise ValidationError(_("Claim must be set when 'Allocation of Input Tax' is True."))
        return super(AccountTax, self).create(vals)

    def write(self, vals):

        return super(AccountTax, self).write(vals)

    @api.depends('claim', 'allocation_of_input_tax')
    def _compute_non_claim(self):
        for record in self:
            if record.allocation_of_input_tax:
                if 0 <= record.claim <= 100:
                    record.non_claim = 100 - record.claim
                else:
                    record.non_claim = 0
            else:
                record.non_claim = 0

    @api.onchange('allocation_of_input_tax')
    def _onchange_allocation_of_input_tax(self):
        if not self.allocation_of_input_tax:
            self.claim = 100
            self.non_claim = 0
        else:
            self._compute_non_claim()

    @api.onchange('allocation_of_input_tax', 'claim')
    def _onchange_claim(self):
        if self.allocation_of_input_tax:
            self._compute_non_claim()
            self._check_claim_non_claim()
        else:
            self.claim = 100
            self.non_claim = 0

    @api.constrains('claim', 'non_claim')
    def _check_claim_non_claim(self):
        for record in self:
            if record.allocation_of_input_tax:
                if (record.claim + record.non_claim) < 0 or (record.claim + record.non_claim) > 100:
                    raise ValidationError(_("The sum of 'Claim' and 'Non-Claim' must equal 100%."))
