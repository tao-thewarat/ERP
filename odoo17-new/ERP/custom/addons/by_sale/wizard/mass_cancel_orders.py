from odoo import models, api, fields, _
from odoo.exceptions import UserError


class MassCancelOrders(models.TransientModel):
    _inherit = 'sale.mass.cancel.orders'

    def action_mass_cancel(self):
        if any(order.invoice_status == 'invoiced' for order in self.sale_order_ids):
            raise UserError(_("Do not cancel the quotation until the invoice is canceled."))
        self.sale_order_ids._action_cancel()
