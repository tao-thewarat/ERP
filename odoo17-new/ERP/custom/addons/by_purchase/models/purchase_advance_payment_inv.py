from odoo import models


class PurchaseAdvancePaymentInv(models.TransientModel):
    _inherit = "purchase.advance.payment.inv"

    def _create_invoice(self, order, po_line, amount):
        invoice_result = super(PurchaseAdvancePaymentInv, self)._create_invoice(order, po_line, amount)
        
        if invoice_result:
            invoice_result.insert_payment_information(order.partner_id)

        return invoice_result
