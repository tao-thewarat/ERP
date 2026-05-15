# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools import float_is_zero
from odoo.tools.misc import format_date

class BlanketOrderLine(models.Model):
    _name = "sale.blanket.order.line"
    _description = "Blanket Order Line"
    _inherit = ["mail.thread", "mail.activity.mixin", "analytic.mixin"]

    @api.depends(
        "original_uom_qty",
        "price_unit",
        "taxes_id",
        "order_id.partner_id",
        "product_id",
        "currency_id",
    )
    def _compute_amount(self):
        for line in self:
            price = line.price_unit
            taxes = line.taxes_id.compute_all(
                price,
                line.currency_id,
                line.original_uom_qty,
                product=line.product_id,
                partner=line.order_id.partner_id,
            )
            line.update(
                {
                    "price_tax": sum(
                        t.get("amount", 0.0) for t in taxes.get("taxes", [])
                    ),
                    "price_total": taxes["total_included"],
                    "price_subtotal": taxes["total_excluded"],
                }
            )

    name = fields.Char("Description", tracking=True)
    sequence = fields.Integer()
    order_id = fields.Many2one("sale.blanket.order", required=True, ondelete="cascade")
    product_id = fields.Many2one(
        "product.product",
        string="Product",
        domain=[("sale_ok", "=", True)],
    )
    product_uom = fields.Many2one("uom.uom", string="Unit of Measure")
    price_unit = fields.Float(string="Price", digits="Product Price")
    taxes_id = fields.Many2many(
        comodel_name="account.tax",
        context={"active_test": False},
        check_company=True,
    )
    date_schedule = fields.Date(string="Scheduled Date")
    original_uom_qty = fields.Float(
        string="Original quantity", default=1, digits="Product Unit of Measure"
    )

    product_uom_qty = fields.Float(
        string='Quantity',
        digits='Product Unit of Measure',
        default=1.0,
        help="Initial quantity requested in the quotation stage."
    )
    ordered_uom_qty = fields.Float(
        string="Ordered quantity", compute="_compute_quantities", store=True
    )
    invoiced_uom_qty = fields.Float(
        string="Invoiced quantity", compute="_compute_quantities", store=True
    )
    remaining_uom_qty = fields.Float(
        string="Remaining quantity", compute="_compute_quantities", store=True
    )
    remaining_qty = fields.Float(
        string="Remaining quantity in base UoM",
        compute="_compute_quantities",
        store=True,
    )
    delivered_uom_qty = fields.Float(
        string="Delivered quantity", compute="_compute_quantities", store=True
    )
    sale_lines = fields.One2many(
        "sale.order.line",
        "blanket_order_line",
        string="Sale order lines",
        readonly=True,
        copy=False,
    )
    company_id = fields.Many2one(
        related="order_id.company_id", store=True, index=True, precompute=True
    )

    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("open", "Open"),
            ("done", "Done"),
            ("expired", "Expired"),
        ],
        related="order_id.state",

    )


    currency_id = fields.Many2one("res.currency", related="order_id.currency_id")
    partner_id = fields.Many2one(related="order_id.partner_id", string="Customer")
    user_id = fields.Many2one(related="order_id.user_id", string="Responsible")
    payment_term_id = fields.Many2one(
        related="order_id.payment_term_id", string="Payment Terms"
    )
    pricelist_id = fields.Many2one(related="order_id.pricelist_id", string="Pricelist")

    price_subtotal = fields.Monetary(
        compute="_compute_amount", string="Subtotal", store=True
    )
    price_total = fields.Monetary(compute="_compute_amount", string="Total", store=True)
    price_tax = fields.Float(compute="_compute_amount", string="Tax", store=True)
    display_type = fields.Selection(
        [("line_section", "Section"), ("line_note", "Note")],
        default=False,
        help="Technical field for UX purpose.",
    )
    pricelist_item_id = fields.Many2one(
        comodel_name="product.pricelist.item", compute="_compute_pricelist_item_id"
    )

    @api.depends(
        "order_id.name", "date_schedule", "remaining_uom_qty", "product_uom.name"
    )
    @api.depends_context("from_sale_order")
    def _compute_display_name(self):
        if self.env.context.get("from_sale_order"):
            for record in self:
                name = "[%s]" % record.order_id.name
                if record.date_schedule:
                    formatted_date = format_date(record.env, record.date_schedule)
                    name += " - {}: {}".format(_("Date Scheduled"), formatted_date)
                name += " ({}: {} {})".format(
                    _("remaining"),
                    record.remaining_uom_qty,
                    record.product_uom.name,
                )
                record.display_name = name
        else:
            return super()._compute_display_name()

    def _get_real_price_currency(self, product, rule_id, qty, uom, pricelist_id):
        """Retrieve the price before applying the pricelist
        :param obj product: object of current product record
        :param float qty: total quentity of product
        :param tuple price_and_rule: tuple(price, suitable_rule) coming
               from pricelist computation
        :param obj uom: unit of measure of current order line
        :param integer pricelist_id: pricelist id of sale order"""
        # Copied and adapted from the sale module
        PricelistItem = self.env["product.pricelist.item"]
        field_name = "lst_price"
        currency_id = None
        product_currency = None
        if rule_id:
            pricelist_item = PricelistItem.browse(rule_id)
            if pricelist_item.pricelist_id.discount_policy == "without_discount":
                while (
                    pricelist_item.base == "pricelist"
                    and pricelist_item.base_pricelist_id
                    and pricelist_item.base_pricelist_id.discount_policy
                    == "without_discount"
                ):
                    price, rule_id = pricelist_item.base_pricelist_id.with_context(
                        uom=uom.id
                    )._get_product_price_rule(product, qty, uom)
                    pricelist_item = PricelistItem.browse(rule_id)

            if pricelist_item.base == "standard_price":
                field_name = "standard_price"
            if pricelist_item.base == "pricelist" and pricelist_item.base_pricelist_id:
                field_name = "price"
                product = product.with_context(
                    pricelist=pricelist_item.base_pricelist_id.id
                )
                product_currency = pricelist_item.base_pricelist_id.currency_id
            currency_id = pricelist_item.pricelist_id.currency_id

        product_currency = (
            product_currency
            or (product.company_id and product.company_id.currency_id)
            or self.env.company.currency_id
        )
        if not currency_id:
            currency_id = product_currency
            cur_factor = 1.0
        else:
            if currency_id.id == product_currency.id:
                cur_factor = 1.0
            else:
                cur_factor = currency_id._get_conversion_rate(
                    product_currency, currency_id
                )

        product_uom = product.uom_id.id
        if uom and uom.id != product_uom:
            # the unit price is in a different uom
            uom_factor = uom._compute_price(1.0, product.uom_id)
        else:
            uom_factor = 1.0

        return product[field_name] * uom_factor * cur_factor, currency_id.id

    def _get_display_price(self):
        # Copied and adapted from the sale module
        self.ensure_one()
        self.product_id.ensure_one()

        pricelist_price = self.pricelist_item_id._compute_price(
            product=self.product_id,
            quantity=self.original_uom_qty or 1.0,
            uom=self.product_uom,
            date=fields.Date.today(),
            currency=self.currency_id,
        )

        if self.order_id.pricelist_id.discount_policy == "with_discount":
            return pricelist_price

        if not self.pricelist_item_id:
            # No pricelist rule found => no discount from pricelist
            return pricelist_price

        base_price = self._get_pricelist_price_before_discount()

        # negative discounts (= surcharge) are included in the display price
        return max(base_price, pricelist_price)

    def _get_pricelist_price_before_discount(self):
        # Copied and adapted from the sale module
        self.ensure_one()
        self.product_id.ensure_one()

        return self.pricelist_item_id._compute_price_before_discount(
            product=self.product_id,
            quantity=self.product_uom_qty or 1.0,
            uom=self.product_uom,
            date=fields.Date.today(),
            currency=self.currency_id,
        )


    @api.onchange('product_id', 'original_uom_qty')
    def onchange_product(self):

        if not self.product_id:
            return

        # --- 1. Basic Product Info & Taxes ---
        precision = self.env["decimal.precision"].precision_get("Product Unit of Measure")
        
        # กำหนดชื่อสินค้า (แบบมาตรฐาน Odoo)
        self.name = self.product_id.get_product_multiline_description_sale()
        
        if not self.product_uom:
            self.product_uom = self.product_id.uom_id

        # กำหนดภาษีตาม Fiscal Position
        fpos = self.order_id.fiscal_position_id
        self.taxes_id = fpos.map_tax(
            self.product_id.taxes_id._filter_taxes_by_company(self.company_id)
        )

  
        # --- 3. Apply Customer Info Logic ---
        # กำหนดราคาขายเบื้องต้น
        if float_is_zero(self.price_unit, precision_digits=precision):
            self.price_unit = self._get_display_price()



    @api.depends(
        "sale_lines.order_id.state",
        "sale_lines.blanket_order_line",
        "sale_lines.product_uom_qty",
        "sale_lines.product_uom",
        "sale_lines.qty_delivered",
        "sale_lines.qty_invoiced",
        "original_uom_qty",
        "product_uom",
    )
    def _compute_quantities(self):
        for line in self:
            sale_lines = line.sale_lines
            line.ordered_uom_qty = sum(
                sl.product_uom._compute_quantity(sl.product_uom_qty, line.product_uom)
                for sl in sale_lines
                if sl.order_id.state != "cancel" and sl.product_id == line.product_id
            )
            line.invoiced_uom_qty = sum(
                sl.product_uom._compute_quantity(sl.qty_invoiced, line.product_uom)
                for sl in sale_lines
                if sl.order_id.state != "cancel" and sl.product_id == line.product_id
            )
            line.delivered_uom_qty = sum(
                sl.product_uom._compute_quantity(sl.qty_delivered, line.product_uom)
                for sl in sale_lines
                if sl.order_id.state != "cancel" and sl.product_id == line.product_id
            )
            line.remaining_uom_qty = line.original_uom_qty - line.ordered_uom_qty
            line.remaining_qty = line.product_uom._compute_quantity(
                line.remaining_uom_qty, line.product_id.uom_id
            )

    @api.depends("product_id", "product_uom", "original_uom_qty")
    def _compute_pricelist_item_id(self):
        # Copied and adapted from the sale module
        for line in self:
            if (
                not line.product_id
                or line.display_type
                or not line.order_id.pricelist_id
            ):
                line.pricelist_item_id = False
            else:
                line.pricelist_item_id = line.order_id.pricelist_id._get_product_rule(
                    line.product_id,
                    quantity=line.original_uom_qty or 1.0,
                    uom=line.product_uom,
                    date=fields.Date.today(),
                )

    def _validate(self):
        try:
            for line in self:
                assert (
                    not line.display_type and line.original_uom_qty > 0.0
                ) or line.display_type, _("Quantity must be greater than zero")
        except AssertionError as e:
            raise UserError(e) from e
        

    @api.model_create_multi
    def create(self, vals_list):
        for values in vals_list:
            if values.get(
                "display_type", self.default_get(["display_type"])["display_type"]
            ):
                values.update(product_id=False, price_unit=0, product_uom=False)

        return super().create(vals_list)

    _sql_constraints = [
        (
            "accountable_required_fields",
            """
            CHECK(
                display_type IS NOT NULL OR (
                    product_id IS NOT NULL AND product_uom IS NOT NULL
                    )
            )
            """,
            "Missing required fields on accountable sale order line.",
        ),
        (
            "non_accountable_null_fields",
            """
            CHECK(
                display_type IS NULL OR (
                    product_id IS NULL AND price_unit = 0 AND product_uom IS NULL
                    )
            )
            """,
            "Forbidden values on non-accountable sale order line",
        ),
    ]

    def write(self, values):
        if "display_type" in values and self.filtered(
            lambda line: line.display_type != values.get("display_type")
        ):
            raise UserError(
                _(
                    """
                    You cannot change the type of a sale order line.
                    Instead you should delete the current line and create a new line
                    of the proper type.
                    """
                )
            )
        return super().write(values)

    # --- New Fields ---
    quotation_date = fields.Date(
        string='Quotation Date', 
        default=fields.Date.context_today,
        help="The date this quotation was issued."
    )
    delivery_term = fields.Char(
        string='Delivery Term',
        help="Terms of delivery (e.g., CIF, FOB, 7-10 Days)"
    )
    remark = fields.Text(
        string='Remark'
    )
    revision_number = fields.Integer(
        string='Revision Version', 
        default=0, 
        copy=False,
        readonly=True
    )
    is_revised = fields.Boolean(
        string="Has Revision", 
        default=False, 
        copy=False
    )


    # ชี้กลับไปที่เอกสารเดิม (ใบแม่)
    parent_id = fields.Many2one(
        'sale.blanket.order', 
        string='Original Order', 
        readonly=True, 
        copy=False
    )

    # รายการเอกสารที่ถูก Revise ออกไปจากใบนี้ (ใบลูกๆ)
    revision_ids = fields.One2many(
        'sale.blanket.order', 
        'parent_id', 
        string='Revision History', 
        readonly=True
    )

    def action_create_revision(self):
        for order in self:
            # เตรียมค่าสำหรับใบใหม่
            # ใช้ self.id เป็น parent_id ของใบใหม่
            new_name = f"{order.name.split('-R')[0]}-R{order.revision_number + 1}"
            
            copy_context = {
                'name': new_name,
                'revision_number': order.revision_number + 1,
                'parent_id': order.id, # เก็บ Link เชื่อมโยง
                'state': 'draft',
            }
            
            new_order = order.copy(copy_context)

            # ปรับสถานะใบเก่าเป็น Expired หรือ Cancel ตามความเหมาะสม
            order.write({
                'is_revised': True,
                # 'state': 'expired', # ถ้ามีสถานะนี้
            })

            # บันทึก log ใน Chatter ของทั้งสองใบ
            order.message_post(body=f"This order has been revised to {new_order.name}")
            new_order.message_post(body=f"This order is a revision of {order.name}")

            return {
                'type': 'ir.actions.act_window',
                'view_mode': 'form',
                'res_model': 'sale.blanket.order',
                'res_id': new_order.id,
                'target': 'current',
            }






  ###################################################################### MULTI  UOM ##############3




    # # # # # --- Fields Definition ---
    # # # # secondary_uom_ids = fields.Many2many(
    # # # #     'uom.uom', 
    # # # #     string="Secondary UoMs",
    # # # #     compute='_compute_secondary_uom_ids',
    # # # #     help="Technical field to store available secondary UoMs for domain filtering"
    # # # # )
    # # # # secondary_product_uom_id = fields.Many2one(
    # # # #     'uom.uom', 
    # # # #     string='Secondary UoM',
    # # # #     compute='_compute_secondary_product_uom', 
    # # # #     store=True, 
    # # # #     readonly=False,
    # # # #     domain="[('id', 'in', secondary_uom_ids)]"
    # # # # )
    # # # # secondary_product_uom_qty = fields.Float(
    # # # #     string='Secondary Quantity',
    # # # #     digits='Product Unit of Measure',
    # # # #     default=1.0
    # # # # )
    # # # # is_secondary_readonly = fields.Boolean(
    # # # #     string="Is Secondary UoM Active",
    # # # #     compute='_compute_is_secondary_readonly'
    # # # # )

    # # # # # --- Compute Methods ---
    
    # # # # @api.depends('product_id')
    # # # # def _compute_secondary_uom_ids(self):
    # # # #     """ ดึงรายการ Secondary UoM จาก Product Template มาเก็บไว้เพื่อใช้ทำ Domain """
    # # # #     for line in self:
    # # # #         product_tmpl = line.product_id.product_tmpl_id
    # # # #         if product_tmpl.is_need_secondary_uom:
    # # # #             uom_ids = product_tmpl.secondary_uom_ids.mapped('secondary_uom_id').ids
    # # # #             line.secondary_uom_ids = [(6, 0, uom_ids)]
    # # # #         else:
    # # # #             line.secondary_uom_ids = [(5, 0, 0)]

    # # # # @api.depends('product_id')
    # # # # def _compute_secondary_product_uom(self):
    # # # #     """ กำหนดค่า Default ให้ Secondary UoM เมื่อเปลี่ยนสินค้า """
    # # # #     for line in self:
    # # # #         if line.product_id:
    # # # #             # กรณีต้องการให้ Default เป็น UoM หลักของสินค้า
    # # # #             line.secondary_product_uom_id = line.product_id.uom_id
    # # # #         else:
    # # # #             line.secondary_product_uom_id = False





    # # # # @api.depends('product_id', 'product_id.is_need_secondary_uom')
    # # # # def _compute_is_secondary_readonly(self):
    # # # #     """ ตรวจสอบว่าสินค้าจำเป็นต้องใช้ Secondary UoM หรือไม่ """
    # # # #     for line in self:
    # # # #         product_template_id = line.product_id.product_tmpl_id
    # # # #         line.is_secondary_readonly = product_template_id.is_need_secondary_uom





    # # # # # --- Business Logic / Onchange ---

    # # # # @api.onchange('secondary_product_uom_id', 'secondary_product_uom_qty')
    # # # # def _onchange_secondary_uom_logic(self):
    # # # #     """ 
    # # # #     คำนวณกลับมาเป็น Quantity หลัก (product_uom_qty) 
    # # # #     โดยใช้ Ratio จากตาราง secondary.uom.line
    # # # #     """
    # # # #     for line in self:
    # # # #         if not line.is_secondary_readonly or not line.secondary_product_uom_id:
    # # # #             continue


    # # # #         if line.product_id and line.is_secondary_readonly and  line.secondary_product_uom_id:

    # # # #             customerinfo = line.product_id._select_customerinfo(
    # # # #                 partner=line.partner_id
    # # # #             )
    # # # #             if customerinfo.secondary_uom_ratio:
    # # # #                 line.product_uom_qty = line.secondary_product_uom_qty * customerinfo.secondary_uom_ratio


    # --- Integration with Sale Order ---

    # # def _prepare_sale_order_line_values(self, sale_order):
    # #     """ 
    # #     ส่งค่า Secondary UoM ไปยัง Sale Order เมื่อมีการเรียกใช้งาน (Release) 
    # #     จาก Blanket Order
    # #     """
    # #     res = super()._prepare_sale_order_line_values(sale_order)
    # #     res.update({
    # #         'secondary_product_uom_id': self.secondary_product_uom_id.id,
    # #         'secondary_product_uom_qty': self.secondary_product_uom_qty,
    # #         'secondary_uom_ids': [(6, 0, self.secondary_uom_ids.ids)],
    # #         'is_secondary_readonly': self.is_secondary_readonly,
    # #     })
    # #     return res