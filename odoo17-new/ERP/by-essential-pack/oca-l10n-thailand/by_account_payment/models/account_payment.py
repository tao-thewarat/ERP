from odoo import _, fields, models, api
from odoo.exceptions import ValidationError


class AccountPayment(models.Model):
    _inherit = "account.payment"

    email_for_payment = fields.Many2many('res.partner.email.view', string='E-mail for Payment', 
        help='Select one or more email addresses from available emails.', 
        domain="[('commercial_partner_id', '=', partner_id)]")
    selected_payment_emails = fields.Json(string='Selected Payment Emails',
        compute='_compute_selected_payment_emails',
        store=True)
    payment_reference = fields.Char(string='Payment Reference')

    @api.depends('email_for_payment')
    def _compute_selected_payment_emails(self):
        for record in self:
            record.selected_payment_emails = [email.email for email in record.email_for_payment]