from odoo import fields, models, api, _
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)


class AccountPaymentDeduction(models.TransientModel):
    _inherit = "account.payment.deduction"

    selected_move_id = fields.Many2one("account.move", string="Number")
    available_move_ids = fields.Many2many(
        comodel_name="account.move",
        string="Found Moves",
        compute="_compute_available_move_ids",
        store=False,
    )

    amount_to_be_set_by_open = fields.Boolean(default=False)

    def _get_moves(self):
        active_model = self.env.context.get("active_model")
        active_ids = self.env.context.get("active_ids")
        if active_model == "account.move":
            records = self.env["account.move"].browse(active_ids)
        elif active_model == "account.move.line":
            records = self.env["account.move.line"].browse(active_ids).move_id
        return records

    @api.depends("selected_move_id")
    def _compute_available_move_ids(self):
        for record in self:
            moves = record._get_moves()
            record.available_move_ids = [(6, 0, moves.ids)]

    @api.onchange("is_open", "selected_move_id")
    def _onchange_is_open(self):
        if self.is_open:
            self.amount_to_be_set_by_open = True
            if len(self.available_move_ids.ids) >= 1 and not self.selected_move_id:
                self.selected_move_id = self.available_move_ids.ids[0]

    @api.onchange(
        'payment_id',
        'account_id',
        'is_open',
        'amount',
        'name',
        'selected_move_id',
        'partner_id',
        'wht_tax_id',
        'wht_amount_base',
        # 'analytic_distribution',
    )
    def _onchange_deduction_line(self):
        self.payment_id._compute_prev_line()
