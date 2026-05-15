from odoo import fields, models

class ResCompany(models.Model):
    _inherit = "res.company"

    account_check_printing_layout = fields.Selection(
        selection_add=[
            (   "by_account_payment_cheque.action_report_cheque_bay",
                "Print Cheque (BAY)",
            ),
        ]
    )
