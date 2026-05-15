from odoo import models

class AccountPayment(models.Model):
    _inherit = 'account.payment'
    
    def action_create_withholding_tax_cert(self):
        for record in self:
            if record.move_id:
                record.move_id.create_wht_cert()