# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import _, api, fields, models

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    route_id = fields.Many2one('logistic.route', string='เส้นทางขนส่ง', store=True, readonly=False)
    vehicle_id = fields.Many2one('fleet.vehicle', string='รถที่จะใช้จริง', store=True, readonly=False)

    # # @api.onchange('partner_shipping_id')
    # # def _onchange_partner_shipping_id_route(self):
    # #     """ เมื่อเปลี่ยนที่อยู่จัดส่ง ให้ดึงสายรถจากจังหวัดของที่อยู่นั้น """
    # #     if self.partner_shipping_id and self.partner_shipping_id.state_id:
    # #         # ค้นหาสายรถที่มีจังหวัดตรงกับที่อยู่จัดส่ง
    # #         route = self.env['logistic.route'].search([
    # #             ('state_ids', 'in', self.partner_shipping_id.state_id.id)
    # #         ], limit=1)
    # #         if route:
    # #             self.route_id = route.id
    # #             self.vehicle_id = route.vehicle_id.id
    # #         else:
    # #             self.route_id = False
    # #             self.vehicle_id = False


    @api.onchange('partner_shipping_id')
    def _onchange_partner_shipping_id_route(self):
        """ เมื่อเปลี่ยนที่อยู่จัดส่ง ให้ดึงสายรถจาก Zipcode """
        if self.partner_shipping_id and self.partner_shipping_id.zip:
            current_zip = self.partner_shipping_id.zip.strip()
            
            # ค้นหาสายรถที่มีรหัสไปรษณีย์นี้ระบุอยู่ในฟิลด์ zip_ids
            # ใช้ operator 'ilike' เพื่อหาเลขในข้อความ Char
            route = self.env['logistic.route'].search([
                ('zip_ids', 'ilike', current_zip)
            ], limit=1)
            
            if route:
                self.route_id = route.id
                self.vehicle_id = route.vehicle_id.id
            else:
                # ถ้าไม่เจอตามรหัสไปรษณีย์ ให้ลองหาตามจังหวัด (Backup Logic)
                if self.partner_shipping_id.state_id:
                    route_by_state = self.env['logistic.route'].search([
                        ('state_ids', 'in', self.partner_shipping_id.state_id.id)
                    ], limit=1)
                    if route_by_state:
                        self.route_id = route_by_state.id
                        self.vehicle_id = route_by_state.vehicle_id.id
                    else:
                        self.route_id = False
                        self.vehicle_id = False




    @api.onchange('route_id')
    def _onchange_route_id(self):
        """ เมื่อเปลี่ยนสายรถ ให้เปลี่ยนรถตามสายรถนั้นอัตโนมัติ """
        if self.route_id:
            self.vehicle_id = self.route_id.vehicle_id.id

    # # def _prepare_picking(self):
    # #     """ ส่งค่า route_id และ vehicle_id จาก Sale Order ไปยัง Picking (Delivery Order) """
    # #     res = super(SaleOrder, self)._prepare_picking()
    # #     res.update({
    # #         'route_id': self.route_id.id,
    # #         'vehicle_id': self.vehicle_id.id,
    # #     })
    # #     return res

class StockPicking(models.Model):
    _inherit = 'stock.picking'

    # ดึงค่าผ่าน sale_id โดยตรง (ต้องตั้ง store=True เพื่อให้ Search/Group by ได้)
    route_id = fields.Many2one(
        related='sale_id.route_id', 
        string='เส้นทางขนส่ง', 
        store=True, 
        readonly=False # อนุญาตให้คลังแก้ไขได้ตามโจทย์ของคุณ
    )
    vehicle_id = fields.Many2one(
        related='sale_id.vehicle_id', 
        string='รถที่ใช้จริง', 
        store=True, 
        readonly=False
    )
    total_weight = fields.Float(string='น้ำหนักรวม (กก.)', compute='_compute_total_weight', store=True)

    @api.depends('move_ids_without_package.product_id', 'move_ids_without_package.product_uom_qty')
    def _compute_total_weight(self):
        for picking in self:
            weight = 0.0
            for line in picking.move_ids_without_package:
                # คำนวณน้ำหนัก: (น้ำหนักสินค้า * จำนวนสินค้า)
                weight += (line.product_id.weight * line.product_uom_qty)
            picking.total_weight = weight



class FleetVehicle(models.Model):
    _inherit = 'fleet.vehicle'

    bill_count = fields.Integer(compute='_compute_bill_count', string='Vendor Bills Count')

    def _compute_bill_count(self):
        for record in self:
            # ค้นหาจำนวนบิล (Vendor Bills) ในโมดูลบัญชีที่ระบุรถคันนี้
            # โดยปกติจะอิงจากฟิลด์ vehicle_id ใน account.move (ถ้าคุณมีฟิลด์นั้น)
            res = self.env['account.move'].search_count([
                ('move_type', '=', 'in_invoice'),
                ('vehicle_id', '=', record.id) # ตรวจสอบชื่อฟิลด์ใน account.move ด้วย
            ])
            record.bill_count = res



class AccountMove(models.Model):
    _inherit = 'account.move'

    # สร้างฟิลด์ Many2one เพื่อเชื่อมโยงไปยัง Model รถยนต์ (Fleet Vehicle)
    vehicle_id = fields.Many2one(
        'fleet.vehicle', 
        string='Vehicle',
        help="เลือกรถที่เกี่ยวข้องกับค่าใช้จ่ายหรือบิลใบนี้"
    )


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    # เพิ่มฟิลด์ที่ขาดหายไป
    need_vehicle = fields.Boolean(
        string='Need Vehicle', 
        default=False,
        help="ติ๊กถูกหากรายการนี้จำเป็นต้องใช้รถขนส่ง"
    )

    vehicle_id = fields.Many2one(
        'fleet.vehicle', 
        related='move_id.vehicle_id', # ดึงค่าจาก vehicle_id ที่อยู่ใน account.move
        string='Vehicle',
        store=True,   # เก็บข้อมูลลง Database เพื่อให้ทำรายงานได้
        readonly=True # โดยปกติบรรทัดสินค้าควรอ่านตามหัวบิล
    )