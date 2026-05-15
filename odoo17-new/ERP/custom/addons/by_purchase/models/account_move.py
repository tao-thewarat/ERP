from odoo import models, api, fields, _

class AccountMove(models.Model):
    _inherit = 'account.move'

    partner_domain = fields.Char(compute="_compute_partner_domain")
    partner_shipping_id = fields.Many2one(
        comodel_name='res.partner',
        domain=lambda self: self._domain_partner_shipping_id()
    )

    @api.onchange('move_type')
    def _compute_partner_domain(self):
        domain = [('company_id', 'in', (False, self.company_id.id))]
        addition_domain = []
        if self.move_type in ['out_invoice', 'out_refund']:  #Sales
            addition_domain = [('is_a_vendor', '=', False), ('customer_type', '=', 'customer')]
        elif self.move_type in ['in_invoice', 'in_refund']:  #Purchase
            addition_domain = [('is_a_vendor', '=', True), ('customer_type', '=', False)]

        self.partner_domain = domain + addition_domain


    def _domain_partner_shipping_id(self):
        return [('is_a_vendor', '=', False),('customer_type', '=', 'customer')]
