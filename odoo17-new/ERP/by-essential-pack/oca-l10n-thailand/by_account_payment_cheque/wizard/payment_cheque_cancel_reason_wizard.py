from odoo import api, models, fields

class AccountPaymentChequeCancelledReasonWizard(models.TransientModel):
    _name = "account.payment.cheque.cancelled.reason.wizard"

    cheque_cancelled_reason = fields.Text("Cheque Cancelled Reason", required=False)

    def cheque_cancel(self):
        context = self.env.context

        payments = self.env["account.payment"].browse([context.get("acc_payment_jd")])
        if payments.is_move_sent and payments.state == "posted":
            payments.write({"is_move_sent": False})

        reason = self.env["account.payment.cheque"].browse(context.get("active_id"))
        if reason:
            reason.write({"state": "cancelled", "cheque_cancelled_reason": self.cheque_cancelled_reason})
        return {"type": "ir.actions.act_window_close"}
