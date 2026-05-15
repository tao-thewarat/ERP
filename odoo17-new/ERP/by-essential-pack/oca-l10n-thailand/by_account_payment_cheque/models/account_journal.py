from odoo import api, Command, fields, models, _

class AccountJournal(models.Model):
    _inherit = "account.journal"

    non_manual_starting_check_number = fields.Char(
        string='Starting cheque number for non manual numbering',
        help='The starting cheque number if we set this Account Journal to non manual numbering',
        default='1',
    )


    def _default_inbound_payment_methods(self):
        res = super()._default_inbound_payment_methods()
        if self._is_payment_method_available('check_received'):
            res |= self.env.ref('by_account_payment_cheque.account_payment_method_check_receive')
        # # # if self._is_payment_method_available('cash_received'):
        # # #     res |= self.env.ref('by_account_payment_cheque.account_payment_method_cash_receive')
        return res
    
    # # # def _default_outbound_payment_methods(self):
    # # #     res = super()._default_outbound_payment_methods()
    # # #     if self._is_payment_method_available('cash_payment'):
    # # #         res |= self.env.ref('by_account_payment_cheque.account_payment_method_cash_payment')
    # # #     return res