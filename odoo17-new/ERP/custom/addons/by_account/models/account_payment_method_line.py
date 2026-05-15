from odoo import api, fields, models

class AccountPaymentMethodLine(models.Model):
    _inherit = 'account.payment.method.line'

    payment_account_id = fields.Many2one(
        comodel_name='account.account',
        check_company=True,
        copy=False,
        ondelete='restrict',
        domain="[('deprecated', '=', False), ('account_type', 'in', ('asset_current', 'liability_current', 'asset_cash', 'expense'))]"
    )