from odoo import models


class AccountPartialReconcile(models.Model):
    _inherit = "account.partial.reconcile"

    def _create_tax_cash_basis_moves(self):
        moves = super()._create_tax_cash_basis_moves()
        self.env.cr.commit()
        return moves._compute_amount()
