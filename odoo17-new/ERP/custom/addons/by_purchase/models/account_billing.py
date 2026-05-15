from odoo import models, api, fields, _

class AccountBilling(models.Model):
    _inherit = 'account.billing'

    partner_domain = fields.Char(compute="_compute_partner_domain")

    @api.onchange('bill_type')
    def _compute_partner_domain(self):
        domain = []
        addition_domain = []
        if self.bill_type == 'out_invoice':  #Sales
            addition_domain = [('is_a_vendor', '=', False), ('customer_type', '=', 'customer')]
        elif self.bill_type == 'in_invoice':  #Purchase
            addition_domain = [('is_a_vendor', '=', True), ('customer_type', '=', False)]

        self.partner_domain = domain + addition_domain