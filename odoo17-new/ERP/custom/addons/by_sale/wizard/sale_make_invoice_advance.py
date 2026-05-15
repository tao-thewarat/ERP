from odoo import models


class SaleAdvancePaymentInv(models.TransientModel):
    _inherit = "sale.advance.payment.inv"

    def create_invoices(self):
        invoice_result = super(SaleAdvancePaymentInv, self).create_invoices()

        res_id = invoice_result.get("res_id")
        if res_id:
            move = self.env["account.move"].browse(res_id)
            move.insert_payment_information(self.sale_order_ids.partner_id)
            move.invoice_type = "invoice"

        return invoice_result
