from odoo import _, api, fields, models
from odoo.exceptions import UserError


class BankPaymentExport(models.Model):
    _inherit = "bank.payment.export"
    
    def action_confirm(self):
        res = super(BankPaymentExport, self).action_confirm()
        for line in self.export_line_ids:
            if self.name and line.payment_id.account_move_line_ids:
                move_lines = line.payment_id.account_move_line_ids
                move_lines.write({"batch_id": self.name})
        return res