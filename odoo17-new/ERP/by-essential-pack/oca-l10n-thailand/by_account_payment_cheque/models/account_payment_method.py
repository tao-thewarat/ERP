from odoo import api, fields, models
from odoo.osv import expression

class AccountPaymentMethod(models.Model):
    _inherit = 'account.payment.method'

    @api.model
    def _get_payment_method_information(self):
        res = super()._get_payment_method_information()
        res['check_received'] = {'mode': 'multi', 'domain': [('type', '=', 'bank')]}
        # # res['cash_payment'] = {'mode': 'multi', 'domain': [('type', '=', 'payment')]}
        return res
    




    # # # @api.model
    # # # def _get_payment_method_information(self):

    # # #     return {
    # # #         'manual': {'mode': 'multi', 'domain': [('type', 'in', ('bank', 'cash', 'payment', 'receipt'))]},
    # # #     }


    # # # @api.model
    # # # def _get_payment_method_domain(self, code):

    # # #     if not code:
    # # #         return []
    # # #     information = self._get_payment_method_information().get(code)

    # # #     # # currency_ids = information.get('currency_ids')
    # # #     # # country_id = information.get('country_id')
    # # #     default_domain = [('type', 'in', ('bank', 'cash','payment', 'receipt'))]
    # # #     domains = [information.get('domain', default_domain)]

    # # #     # # if currency_ids:
    # # #     # #     domains += [expression.OR([
    # # #     # #         [('currency_id', '=', False), ('company_id.currency_id', 'in', currency_ids)],
    # # #     # #         [('currency_id', 'in', currency_ids)]],
    # # #     # #     )]

    # # #     # # if country_id:
    # # #     # #     domains += [[('company_id.account_fiscal_country_id', '=', country_id)]]

    # # #     return expression.AND(domains)
