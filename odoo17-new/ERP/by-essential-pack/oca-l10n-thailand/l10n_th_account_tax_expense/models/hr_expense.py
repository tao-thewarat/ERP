# Copyright 2020 Ecosoft Co., Ltd (http://ecosoft.co.th/)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html)

from odoo import api, fields, models


class HrExpense(models.Model):
    _inherit = "hr.expense"

    bill_partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Vendor",
        tracking=True,
    )
    wht_tax_id = fields.Many2one(
        comodel_name="account.withholding.tax",
        string="WHT",
        compute="_compute_wht_tax_id",
        store=True,
        readonly=False,
        tracking=True,
        ondelete="restrict",
    )
    reference = fields.Char("Bill Reference")

    @api.onchange("tax_ids", "wht_tax_id")
    def _onchange_tax(self):
        self.bill_partner_id = False

    @api.depends("product_id")
    def _compute_wht_tax_id(self):
        for rec in self:
            rec.wht_tax_id = rec.product_id.supplier_wht_tax_id or False

    def _prepare_move_lines_vals(self):
        self.ensure_one()
        move_line_values_by_expense = super()._prepare_move_lines_vals()
        wht_tax_dict = {"wht_tax_id": self.wht_tax_id.id}
        if wht_tax_dict:
            move_line_values_by_expense.update(wht_tax_dict)
        return move_line_values_by_expense

    def _prepare_move_values(self):
        move_values = super()._prepare_move_values()
        move_values.update({"ref": self.sheet_id.number})
        return move_values
    
    def _get_move_line_src(self, move_line_name, partner_id):
        self.ensure_one()
        ml_src_dict = super()._get_move_line_src(move_line_name, partner_id)
        wht_tax_dict = {"wht_tax_id": self.wht_tax_id.id}
        if wht_tax_dict:
            ml_src_dict.update(wht_tax_dict)
        return ml_src_dict
