from odoo import models, fields, api, _
from odoo.exceptions import UserError

class StockLocation(models.Model):
    _inherit = 'stock.location'

    def write(self, vals):
        # ตรวจสอบว่ามีการพยายามแก้ไขฟิลด์ที่กำหนดหรือไม่
        protected_fields = ['name', 'parent_id']
        
        # เช็คว่าใน vals มีการส่งค่าของฟิลด์ที่ต้องการป้องกันมาหรือไม่
        if any(f in vals for f in protected_fields):
            # 1. เช็คว่าเป็น Superuser (Admin) หรือไม่
            is_admin = self.env.is_admin()
            
            # 2. เช็คว่าอยู่ในกลุ่ม "No One" (Technical Features) หรือไม่
            # xml_id ของกลุ่ม No One คือ base.group_no_one
            is_no_one = self.env.user.has_group('base.group_no_one')
            
            if not (is_admin or is_no_one):
                raise UserError(_("คุณไม่มีสิทธิ์แก้ไขชื่อหรือตำแหน่งหลักของสถานที่จัดเก็บสินค้า "
                                  "(เฉพาะผู้ดูแลระบบหรือโหมดเทคนิคเท่านั้น)"))

        return super(StockLocation, self).write(vals)
    

class CustomStockValuationLayer(models.Model):
    _inherit = 'stock.valuation.layer'

    avg_cost = fields.Float(
        string='Average Cost',
        readonly=True,
        digits='Product Price',
        group_operator=None
    )
    accum_value = fields.Float(
        string='Accumulated Value',
        readonly=True,
        digits='Product Price',
        group_operator=None
    )
    accum_onhand = fields.Float(
        string='Accumulated Onhand',
        readonly=True,
        group_operator=None
    )

    value = fields.Monetary(digits='Product Price',)

    @api.model
    def create(self, vals):
        product_id = vals.get('product_id')
        current_quantity = vals.get('quantity', 0)
        current_value = vals.get('value', 0)

        # Fetch the total quantity and value of the stock before this movement
        previous_layers = self.search([
            ('product_id', '=', product_id),
            ('company_id', '=', vals.get('company_id'))
        ], order='create_date desc, id desc', limit=1)

        # Calculate total current stock and value after the move
        current_onhand = previous_layers.accum_onhand + current_quantity
        current_accum_value = previous_layers.accum_value + current_value

        # Calculate average cost
        avg_cost = current_accum_value / current_onhand if current_onhand > 0 else 0

        vals.update({
            'accum_onhand': current_onhand,
            'accum_value': current_accum_value,
            'avg_cost': avg_cost,
        })

        return super(CustomStockValuationLayer, self).create(vals)

    def action_recalculate_valuation(self):
        return {
            "res_model": "stock.valuation.recalculation",
            "views": [[False, "form"]],
            "target": "new",
            "type": "ir.actions.act_window",
        }
