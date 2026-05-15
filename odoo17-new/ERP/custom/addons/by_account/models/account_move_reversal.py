from odoo import models, fields, _

class AccountMoveReversal(models.TransientModel):
    _inherit = 'account.move.reversal'

    is_auto_reversed = fields.Boolean(store=False)



    def _prepare_default_reversal(self, move):
        # Call the super method to get default values
        default_values = super(AccountMoveReversal, self)._prepare_default_reversal(move)
        # Check that this is not an already Auto-Reversed document
        if not self.is_auto_reversed:
            default_values['ref'] = _('Cancelled of: %(move_name)s, %(reason)s', move_name=move.name, reason=self.reason) if self.reason else _('Cancelled of: %s', move.name)
        if self.is_auto_reversed:
            default_values['auto_reverse'] = False
            default_values['reversal_date'] = None
            default_values['reverse_journal_id'] = None
            default_values['reversed_uid'] = None
        default_values['refund_bill_date_ref'] = move.invoice_date
        default_values['refund_bill_amount_ref'] = move.amount_untaxed
        default_values['refund_remark_reason'] = self.reason
        # Set the discount to 0.0 for each line in the original move
        if move.line_ids:
            line_values = []
            for line in move.line_ids:
                line_data = line.copy_data()[0]  # Get the first element as a dictionary
                line_discount_price_unit = line.price_unit * (1 - (line.discount / 100.0))
                line_data['price_unit'] = line_discount_price_unit
                line_data['discount'] = 0.0  # Set the discount to 0.0
                line_values.append((0, 0, line_data))  # Use (0, 0, data) to create new lines
            # Add the modified line_ids to the default values
            default_values['line_ids'] = line_values
        return default_values