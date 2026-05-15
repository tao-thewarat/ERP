# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _get_order_type(self):
        return self.env['sale.order.type'].search([], limit=1) or None

    def _get_po_type(self):
        return self.env['purchase.order.type'].search([], limit=1) or None

    purchase_type_id = fields.Many2one(
        comodel_name='purchase.order.type',
        string='purchase Type', default=_get_po_type)

    sale_type_id = fields.Many2one(
        comodel_name='sale.order.type',
        string='Sale Type', default=_get_order_type)


    sale_id = fields.Many2one('sale.order', copy=False, tracking=True,string='Sale Order')

    # @api.onchange('partner_id', 'company_id')
    # def _onchange_partner_id(self):
    #     res = super(AccountMove, self)._onchange_partner_id()

    #     if self.is_sale_document(include_receipts=True):
    #         sale_type = (self.partner_id.sale_type or self.partner_id.commercial_partner_id.sale_type)
    #         if sale_type:
    #             self.sale_type_id = sale_type

    #     elif self.is_purchase_document(include_receipts=True):
    #         purchase_type = (self.partner_id.purchase_type or self.partner_id.commercial_partner_id.purchase_type)
    #         if purchase_type:
    #             self.purchase_type_id = purchase_type
    #     return res

    @api.onchange('sale_type_id')
    def onchange_sale_type_id(self):
        if self.sale_type_id.payment_term_id:
            self.invoice_payment_term_id = self.sale_type_id.payment_term_id.id
        if self.sale_type_id.journal_id:
            if not self.journal_id:
                self.journal_id = self.sale_type_id.journal_id and self.sale_type_id.journal_id.id or False

    @api.onchange('purchase_type_id')
    def onchange_purchase_type_id(self):
        if self.purchase_type_id.payment_term_id:
            self.invoice_payment_term_id = self.purchase_type_id.payment_term_id.id
        if self.purchase_type_id.journal_id:
            if not self.journal_id:
                self.journal_id = self.purchase_type_id.journal_id and self.purchase_type_id.journal_id.id or False

    # # Load all unsold PO lines

    # @api.onchange('purchase_vendor_bill_id', 'purchase_id')
    # def _onchange_purchase_auto_complete(self):
    #     res = super(AccountMove, self)._onchange_purchase_auto_complete()
    #     self.purchase_order_type = self.purchase_id.order_type.id
    #     if self.purchase_id.payment_term_id:
    #         self.payment_term_id = self.purchase_id.payment_term_id
    #     if self.purchase_id.purchase_payment_method_id:
    #         self.payment_method_id = self.purchase_id.purchase_payment_method_id
    #     return res