# Copyright 2018 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from collections import defaultdict

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_is_zero


class BlanketOrderWizard(models.TransientModel):
    _inherit = "sale.blanket.order.wizard"


    @api.model
    def _default_lines(self):
        blanket_order_line_obj = self.env["sale.blanket.order.line"]
        blanket_order_line_ids = self.env.context.get("active_ids", False)
        active_model = self.env.context.get("active_model", False)

        if active_model == "sale.blanket.order":
            bo_lines = self._default_order().line_ids
        else:
            bo_lines = blanket_order_line_obj.browse(blanket_order_line_ids)

        self._check_valid_blanket_order_line(bo_lines)

        lines = [

            fields.Command.create(
                {
                    "blanket_line_id": bol.id,
                    "date_schedule": bol.date_schedule,
                    "secondary_product_uom_qty": bol.secondary_product_uom_qty,
                    "qty": bol.product_uom_qty,
                },
            )
            for bol in bo_lines.filtered(
                lambda bo_line: not bo_line.display_type
            )

            # # # fields.Command.create(
            # # #     {
            # # #         "blanket_line_id": bol.id,
            # # #         "date_schedule": bol.date_schedule,
            # # #         # # "qty": bol.remaining_uom_qty,
            # # #         "qty": bol.product_uom_qty,
            # # #     },
            # # # )
            # # # for bol in bo_lines.filtered(
            # # #     lambda bo_line: not bo_line.display_type
            # # #     and bo_line.remaining_uom_qty != 0.0
            # # # )
        ]
        return lines


    def _prepare_so_line_vals(self, line):
        # # qty = line.secondary_product_uom_qty if line.is_secondary_readonly else line.qty

        return {
            "analytic_distribution": line.analytic_distribution,
            "product_id": line.product_id.id,
            "name": line.product_id.name,
            "product_uom": line.product_uom.id,
            "sequence": line.blanket_line_id.sequence,
            "price_unit": line.blanket_line_id.price_unit,
            "blanket_order_line": line.blanket_line_id.id,
            "product_uom_qty": line.qty,
            "tax_id": [fields.Command.set(line.taxes_id.ids)],

            'secondary_product_uom_qty': line.secondary_product_uom_qty,
            'secondary_uom_ids': [(6, 0, line.secondary_uom_ids.ids)],
            'is_secondary_readonly': line.is_secondary_readonly,
            'ratio': line.ratio,


        }

    def _prepare_so_vals(
        self,
        customer,
        user_id,
        currency_id,
        pricelist_id,
        payment_term_id,
        client_order_ref,
        tag_ids,
        order_lines_by_customer,
    ):
        return {
            "partner_id": customer,
            "origin": self.blanket_order_id.name,
            "user_id": user_id,
            "currency_id": currency_id,
            "pricelist_id": pricelist_id,
            "payment_term_id": payment_term_id,
            "order_line": order_lines_by_customer[customer],
            "analytic_account_id": self.blanket_order_id.analytic_account_id.id,
            "client_order_ref": client_order_ref,
            "tag_ids": [(6, 0, tag_ids.ids)] if tag_ids else False,
        }



    def create_sale_order(self):
        """
        สร้าง Sales Order จาก Blanket Order Lines 
        และบังคับให้ Re-compute SOL Name ตาม Logic ของ Customer Info
        """
        order_lines_by_customer = defaultdict(list)
        
        # ใช้มาตรฐาน False แทน 0 สำหรับตัวแปรที่เก็บค่า ID หรือ Object
        currency_id = False
        pricelist_id = False
        user_id = False
        payment_term_id = False
        client_order_ref = False
        tag_ids = False

        # กรองเฉพาะบรรทัดที่มีจำนวน (qty)
        relevant_lines = self.line_ids.filtered(lambda l: l.qty != 0.0)
        
        if not relevant_lines:
            raise UserError(_("An order can't be empty"))

        for line in relevant_lines:
            # เตรียมค่าสำหรับ Sale Order Line
            vals = self._prepare_so_line_vals(line)
            order_lines_by_customer[line.partner_id.id].append((0, 0, vals))

            # ตรวจสอบความสอดคล้องของข้อมูล (Consistencies)
            currency_id = self._check_consistency(
                currency_id, line.blanket_line_id.order_id.currency_id.id
            )
            pricelist_id = self._check_consistency(
                pricelist_id, line.blanket_line_id.pricelist_id.id
            )
            user_id = self._check_consistency(
                user_id, line.blanket_line_id.user_id.id
            )
            payment_term_id = self._check_consistency(
                payment_term_id, line.blanket_line_id.payment_term_id.id
            )
            client_order_ref = self._check_consistency(
                client_order_ref, line.blanket_line_id.order_id.client_order_ref
            )
            tag_ids = self._check_consistency(
                tag_ids, line.blanket_line_id.order_id.tag_ids
            )

        if not currency_id:
            raise UserError(_("Can not create Sale Order from Blanket Order lines with different currencies"))

        created_so_ids = []
        for customer_id, lines in order_lines_by_customer.items():
            order_vals = self._prepare_so_vals(
                customer_id,
                user_id,
                currency_id,
                pricelist_id,
                payment_term_id,
                client_order_ref,
                tag_ids,
                order_lines_by_customer,
            )
            
            # 1. สร้าง Sale Order
            sale_order = self.env["sale.order"].create(order_vals)
            
            # 2. มืออาชีพ: สั่ง Re-compute Name ของ SOL ทันที 
            # เพื่อให้ฟังก์ชัน _compute_name ใน sale.order.line ที่คุณเขียนไว้ทำงาน
            # การเรียกผ่าน sale_order.order_line จะช่วยให้ context ของ partner และ product ครบถ้วน
            if sale_order.order_line:
                sale_order.order_line._compute_name()
            
            created_so_ids.append(sale_order.id)

        return {
            "name": _("Sales Orders"),
            "type": "ir.actions.act_window",
            "res_model": "sale.order",
            "view_mode": "tree,form",
            "domain": [("id", "in", created_so_ids)],
            "context": {"from_sale_order": True},
        }





class BlanketOrderWizardLine(models.TransientModel):
    _inherit = "sale.blanket.order.wizard.line"



    # --- Related Fields Definition ---
    qty = fields.Float(compute="_compute_product_qty", store=True, readonly=False)
    # ดึงรายการ UoM ที่อนุญาตมาจาก Blanket Order Line เพื่อใช้ทำ Domain ใน XML
    secondary_uom_ids = fields.Many2many(
        related='blanket_line_id.secondary_uom_ids',
        string="Secondary UoMs Available"
    )


    secondary_product_uom_qty = fields.Float(
        string='Secondary Quantity',
        digits='Product Unit of Measure',
        default=1.0
    )

    is_secondary_readonly = fields.Boolean(
        related='blanket_line_id.is_secondary_readonly',
        string="Is Secondary UoM Active"
    )


    ratio = fields.Float(
        related='blanket_line_id.ratio',
        string='Ratio',
        digits=(16, 4)  
    )



    @api.depends('is_secondary_readonly', 'secondary_product_uom_qty', 'product_uom', 'product_id','ratio')
    def _compute_product_qty(self):
        for line in self:
            if line.is_secondary_readonly and line.product_id and line.product_uom:
                # หา Ratio จาก Template
                secondary_line = line.product_id.secondary_uom_ids.filtered(
                    lambda l: l.secondary_uom_id == line.product_uom
                )
                if secondary_line:
                    ratio = line.ratio 
                    # line.ratio = ratio
                    line.qty = line.secondary_product_uom_qty * ratio
                    continue # ข้ามไปบรรทัดถัดไปเลย
            
            # ถ้าไม่ใช่โหมด Secondary หรือไม่เจอ Ratio ให้ใช้ค่าเดิมหรือ Logic มาตรฐาน
            line.qty = line.secondary_product_uom_qty