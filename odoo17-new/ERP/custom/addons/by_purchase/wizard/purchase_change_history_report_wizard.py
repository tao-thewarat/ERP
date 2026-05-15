from odoo import api, fields, models
from odoo.tools.safe_eval import safe_eval


class PurchaseChangeHistoryReportWizard(models.TransientModel):
    _name = "purchase.change.history.report.wizard"
    _description = "Purchase Order Change History Report Wizard"

    date_from = fields.Date(string="Start Date", default=fields.Date.context_today)
    date_to = fields.Date(string="End Date", default=fields.Date.context_today)
    company_ids = fields.Many2many(
        comodel_name="res.company",
        string="Company",
        default=lambda self: self.env.company,
    )
    order_ids = fields.Many2many(
        comodel_name="purchase.order",
        string="Purchase Order",
        domain="[('company_id', 'in', company_ids)]",
    )

    def _prepare_po_change_history_report(self):
        return {
            "date_from": self.date_from or "1900-01-01",
            "date_to": self.date_to or fields.Date.context_today(self),
            "company_ids": self.company_ids.ids or None,
            "order_ids": self.order_ids.ids or None,
        }

    def button_view(self):
        filters = self._prepare_po_change_history_report()

        # Retrieve the action associated with the report's tree view
        action = self.env.ref(
            "by_purchase.action_purchase_change_history_report_tree_view"
        )
        vals = action.sudo().read()[0]

        # Update context with filters
        context = vals.get("context", {})
        if context:
            context = safe_eval(context)
        context["filters"] = filters
        vals["context"] = context

        return vals
