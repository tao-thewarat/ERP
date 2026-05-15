# © 2024 Ecosoft (ecosoft.co.th).
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = "sale.order"

    order_sequence = fields.Boolean(
        string="Is Order Sequence",
        readonly=True, 
        index=True,
        copy=False,
    )
    quote_id = fields.Many2one(
        comodel_name="sale.order",
        string="Quotation Reference",
        readonly=True,
        ondelete="restrict",
        copy=False,
        help="Reference to the source quotation.",
    )
    order_id = fields.Many2one(
        comodel_name="sale.order",
        string="Sales Order Reference",
        readonly=True,
        ondelete="restrict",
        copy=False,
        help="Reference to the generated sales order.",
    )
    quotation_state = fields.Selection(
        related="state",
        string="Quotation Status",
        readonly=True,
    )

    @api.model
    def is_using_quotation_number(self, vals):
        """ Determine if the record should use the quotation sequence. """
        order_sequence = vals.get("order_sequence") or self.env.context.get("order_sequence")
        return not order_sequence

    # # # def _prepare_order_from_quotation(self):
    # # #     """ Prepare the dictionary for the new Sales Order. """
    # # #     self.ensure_one()
    # # #     # ดึง Sequence สำหรับ Sale Order โดยเฉพาะ
    # # #     new_name = self.env["ir.sequence"].next_by_code("sale.order.confirm") or "/"
    # # #     return {
    # # #         "name": new_name,
    # # #         "order_sequence": True,
    # # #         "quote_id": self.id,
    # # #         "client_order_ref": self.client_order_ref,
    # # #         "origin": self.name,  # ใส่ที่มาเพื่อให้ Traceability ดีขึ้น
    # # #     }


    def _prepare_order_from_quotation(self):
        self.ensure_one()
        sequence_code = "sale.order.confirm" # หรือ "sale.order" ตามที่คุณตั้งค่าใน Data
        
        # เรียก Sequence โดยระบุวันที่ เพื่อให้เลขรันตามเดือน/ปี ของเอกสาร
        new_name = self.env["ir.sequence"].with_company(self.company_id).next_by_code(
            sequence_code, 
            sequence_date=self.date_order
        ) or "/"

        return {
            "name": new_name,
            "order_sequence": True,
            "quote_id": self.id,
            "client_order_ref": self.client_order_ref,
            "company_id": self.company_id.id,
            "date_order": self.date_order, # ใช้วันที่เดิมจาก Quotation
        }


    def action_convert_to_order(self):
        """ Business logic to convert a quotation into a standalone order. """
        self.ensure_one()
        
        if self.order_sequence:
            raise UserError(_("Only a quotation can be converted to an order."))
        
        if self.order_id:
            raise UserError(_("This quotation has already been converted."))

        # สร้าง Order ใหม่จากการ Copy
        order_vals = self._prepare_order_from_quotation()
        new_order = self.copy(order_vals)
        
        self.write(
            {
                'order_id': new_order.id,
                'note': False,
                'state': 'release'
            })

        # ใน Odoo 17, 'done' state มักถูกแทนด้วย 'sale' หรือการ lock
        # หากต้องการปิด Quotation เดิมทันที:
        # # if self.state in ['draft', 'sent']:
        # #     self.action_cancel() # หรือ self.write({'state': 'cancel'}) ตาม Business Flow
        # #     self.write({'state': 'cancel'}) 

        return self.sudo().action_view_converted_order()




    def action_view_converted_order(self):
        """ Return an action to open the newly created Sales Order. """
        self.ensure_one()
        action = self.env.ref("sale.action_orders").read()[0]
        action.update({
            "view_mode": "form",
            "view_id": False,
            "res_id": self.order_id.id,
            "context": {"default_order_sequence": True},
            "views": [(False, "form")],
        })
        return action