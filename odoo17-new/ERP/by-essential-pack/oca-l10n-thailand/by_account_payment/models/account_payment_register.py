from odoo import api, models, fields, _
from odoo.exceptions import UserError


class AccountRegisterPayments(models.TransientModel):
    _inherit = "account.payment.register"

    prev_line_account_id = fields.Many2one('account.account', compute='_compute_prev_line')
    prev_line_is_open = fields.Boolean(compute='_compute_prev_line')
    prev_line_amount = fields.Monetary(compute='_compute_prev_line')
    prev_line_name = fields.Char(compute='_compute_prev_line')
    prev_line_selected_move_id = fields.Many2one('account.move', compute='_compute_prev_line')
    prev_line_partner_id = fields.Many2one('res.partner', compute='_compute_prev_line')
    prev_line_wht_tax_id = fields.Many2one('account.withholding.tax', compute='_compute_prev_line')
    prev_line_wht_amount_base = fields.Monetary(compute='_compute_prev_line')
    prev_line_analytic_distribution = fields.Json(compute='_compute_prev_line')

    @api.depends('deduction_ids')
    def _compute_prev_line(self):
        self.prev_line_account_id = None
        self.prev_line_is_open = False
        self.prev_line_amount = 0.0
        self.prev_line_name = ''
        self.prev_line_selected_move_id = None
        self.prev_line_partner_id = None
        self.prev_line_wht_tax_id = None
        self.prev_line_wht_amount_base = 0.0
        self.prev_line_analytic_distribution = None
    
        if len(self.deduction_ids) >= 1:
            last_line = self.deduction_ids[-1]
            self.prev_line_account_id = last_line.account_id
            self.prev_line_is_open = last_line.is_open
            self.prev_line_amount = last_line.amount
            self.prev_line_name = last_line.name
            self.prev_line_selected_move_id = last_line.selected_move_id.id
            self.prev_line_partner_id = last_line.partner_id.id
            self.prev_line_wht_tax_id = last_line.wht_tax_id.id
            self.prev_line_wht_amount_base = last_line.wht_amount_base
            self.prev_line_analytic_distribution = last_line.analytic_distribution

    def action_create_payments(self):
        res = super().action_create_payments()

        if self.amount > self.source_amount:
            currency_symbol = self.currency_id.symbol or ""
            error_message = _(
                f"The total amount should not exceed {currency_symbol}{self.source_amount}"
            )
            raise UserError(error_message)

        return res
    
    @api.depends('payment_difference', 'deduction_ids')
    def _compute_deduct_residual(self):
        # We override the OCA account_payment/account_payment_multi_deduction by
        # summing only the not-open deduction line and then assign to all
        # opened line as amount.
        for rec in self:
            amounts = [
                deduction.amount if not deduction.amount_to_be_set_by_open else 0
                for deduction in rec.deduction_ids
            ]
            rec.deduct_residual = rec.payment_difference - sum(amounts)
            for d in rec.deduction_ids:
                if d.is_open and d.amount_to_be_set_by_open:
                    d.amount = rec.deduct_residual
                    d.amount_to_be_set_by_open = False
