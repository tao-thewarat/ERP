from odoo import api, fields, models, _
from collections import defaultdict

class AutomaticEntryWizard(models.TransientModel):
    _inherit = 'account.automatic.entry.wizard'

    quantity = fields.Float('Quantity')

    def default_get(self, fields):
        res = super().default_get(fields)
        move_line_ids = self.env['account.move.line'].browse(self.env.context['active_ids'])
        quantity = 0
        for move_line in move_line_ids:
            if move_line.debit > 0 and move_line.quantity > 0:
                quantity += move_line.quantity
        res['quantity'] = quantity
        return res

    def _get_move_dict_vals_change_account(self):
        res = super()._get_move_dict_vals_change_account()
        new_line_ids = []
        for line in res[0]['line_ids']:
            quantity = 0
            if line[2]['debit'] > 0:
                for move_line in self.move_line_ids:
                    quantity = move_line.quantity
                    if move_line.display_type == 'product':
                        if move_line.debit == line[2]['debit']:
                            if quantity > 1:
                                new_debit = line[2]['debit'] / quantity
                                new_amount_currency = line[2]['amount_currency'] / quantity
                                for i in range(int(quantity)):
                                    new_line = line[:]
                                    new_line[2]['debit'] = new_debit
                                    new_line[2]['amount_currency'] = new_amount_currency
                                    new_line_ids.append(new_line)
                            else:
                                new_line_ids.append(line)
                    else:
                        new_line_ids.append(line)
            else:
                new_line_ids.append(line)
        res[0]['line_ids'] = new_line_ids
        return res

    def _do_action_change_account(self, move_vals):
        new_move = self.env['account.move'].create(move_vals)
        # stop posting new move --> HE-1380: "Please pause the posting of the journal entry"
        # new_move._post()

        # Group lines
        grouped_lines = defaultdict(lambda: self.env['account.move.line'])
        destination_lines = self.move_line_ids.filtered(lambda x: x.account_id == self.destination_account_id)
        for line in self.move_line_ids - destination_lines:
            grouped_lines[(line.partner_id, line.currency_id, line.account_id)] += line

        # Reconcile
        for (partner, currency, account), lines in grouped_lines.items():
            if account.reconcile:
                to_reconcile = lines + new_move.line_ids.filtered(lambda x: x.account_id == account and x.partner_id == partner and x.currency_id == currency)
                to_reconcile.reconcile()

            if destination_lines and self.destination_account_id.reconcile:
                to_reconcile = destination_lines + new_move.line_ids.filtered(lambda x: x.account_id == self.destination_account_id and x.partner_id == partner and x.currency_id == currency)
                to_reconcile.reconcile()

        # Log the operation on source moves
        acc_transfer_per_move = defaultdict(lambda: defaultdict(lambda: 0))  # dict(move, dict(account, balance))
        for line in self.move_line_ids:
            acc_transfer_per_move[line.move_id][line.account_id] += line.balance

        for move, balances_per_account in acc_transfer_per_move.items():
            message_to_log = self._format_transfer_source_log(balances_per_account, new_move)
            if message_to_log:
                move.message_post(body=message_to_log)

        # Log on target move as well
        new_move.message_post(body=self._format_new_transfer_move_log(acc_transfer_per_move))

        return {
            'name': _("Transfer"),
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'account.move',
            'res_id': new_move.id,
        }