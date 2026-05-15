from odoo import api, fields, models

from odoo.addons.base.models.res_bank import sanitize_account_number


class BankPaymentExportLine(models.Model):
    _inherit = "bank.payment.export.line"
    
    def clear_payment_exported(self):
        res = super(BankPaymentExportLine, self).clear_payment_exported()
        if self.payment_id.account_move_line_ids:
            move_lines = self.payment_id.account_move_line_ids
            move_lines.write({"batch_id": False})
        return res