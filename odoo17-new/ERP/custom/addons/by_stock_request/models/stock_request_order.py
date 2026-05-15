from odoo import api, Command, fields, models, SUPERUSER_ID, _
from odoo.exceptions import UserError


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    stock_request_id = fields.Many2one(
        'stock.request',
        string="Stock Request",
        ondelete="set null"
    )

    dest_warehouse = fields.Many2one(
            comodel_name='stock.warehouse',
            string='To Warehouse')

class StockRequest(models.Model):
    _name = 'stock.request'
    _description = 'Stock Request'
    _inherit = ['mail.thread', 'mail.activity.mixin'] # สำหรับรองรับ Chatter ด้านล่าง

    name = fields.Char(string='Request Reference', required=True, copy=False, readonly=False, default='New')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('waiting', 'Waiting Approve'),
        ("approved", "Approved"),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
        ('reject', 'Rejected'),
    ], string='Status', default='draft', tracking=True)

    # Header Fields
    user_id = fields.Many2one('res.users', string='Requested by', default=lambda self: self.env.user)
    date_creation = fields.Date(string='Creation date', default=fields.Date.context_today)
    date_schedule = fields.Datetime(string='Schedule Date', default=fields.Datetime.now)
    request_type_id = fields.Many2one('stock.request.type', string='Request Type', required=True)
    partner_id = fields.Many2one('res.partner', string='Customer')

    note = fields.Text(string='Note')
    remark = fields.Text(string='Remark')
    phone = fields.Char(string='Phone')
    contact_name = fields.Char(string='Contact')

    # Right Column Fields
    branch_id = fields.Many2one('res.branch', string='Branch', required=True)
    po_customer = fields.Char(string='PO Customer')
    picking_id = fields.Many2one('stock.picking', string='Picking', readonly=True)
    # pickings = fields.One2many(
    #         comodel_name='stock.picking',
    #         inverse_name='stock_request_id',
    #         string='Related Picking')
    
    pickings = fields.One2many(
            'stock.picking', 
            'stock_request_id', # ต้องไปเพิ่มฟิลด์นี้ใน stock.picking ด้วย (ดูด้านล่าง)
            string='Pickings'
        )
    

    picking_count = fields.Integer(
            string='Picking Count', 
            compute='_compute_picking_count'
        )
    
    # ดึงค่า Approver มาจาก Request Type
    user_approve_ids = fields.Many2many(
        'res.users', 
        string='Approver',
        compute='_compute_user_approve_ids', 
        store=True, 
        compute_sudo=True  # สำคัญมาก: ช่วยให้คำนวณผ่านได้โดยไม่ติดสิทธิ์ Read
    )

    # Lines
    line_ids = fields.One2many('stock.request.line', 'request_id', string='Request Lines')


    # 1. Source Warehouse: ดึงจาก picking_type_id ภายใน request_type_id
    source_warehouse_id = fields.Many2one(
        'stock.warehouse', 
        string='Source Warehouse',
        readonly=False,
        store=True
    )
    dest_warehouse_id = fields.Many2one(
            comodel_name='stock.warehouse',
            string='Destination Warehouse',
        compute='_compute_source_warehouse',
        readonly=False,
        store=True
    )
    
    # 2. Location: รับค่าเริ่มต้นจาก request_type_id และกรองตามคลังสินค้า
    location_id = fields.Many2one(
        'stock.location', 
        string='Location',
        compute='_compute_location_id',
        store=True,
        readonly=False, # ให้ compute เป็นค่าเริ่มต้นแต่ยังแก้ไขเองได้
        # # domain="[('id', 'child_of', parent_location_id)]"
    )

    # ฟิลด์ Helper สำหรับทำ Dynamic Domain ใน XML
    # # parent_location_id = fields.Many2one(
    # #     'stock.location', 
    # #     related='request_type_id.picking_type_id.warehouse_id.view_location_id'
    # # )
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    department_id = fields.Many2one(
        'hr.department',
        string='Department',
        index=True,
        required=False,
        compute='_compute_department',
        store=True
    )


    @api.depends('user_id')
    def _compute_department(self):
        for record in self:
            # Get employee linked to the current user
            employee = self.env['hr.employee'].search([('user_id', '=', record.user_id.id)], limit=1)
            record.department_id = employee.department_id.id if employee else False



    @api.depends('request_type_id')
    def _compute_user_approve_ids(self):
        for record in self:
            # ใช้ .sudo() เพื่อให้ผู้ใช้ทั่วไปสามารถ "เห็น" รายชื่อ User ในฟิลด์นี้ได้
            if record.request_type_id and record.request_type_id.is_approve:
                # ดึงข้อมูลผ่าน sudo() เพื่อข้ามสิทธิ์การอ่าน res.users
                approvers = record.request_type_id.sudo().user_approve_ids
                record.user_approve_ids = approvers
            else:
                record.user_approve_ids = False

    @api.depends('pickings')
    def _compute_picking_count(self):
        for record in self:
            record.picking_count = len(record.pickings)

    @api.depends('request_type_id')
    def _compute_source_warehouse(self):
        for record in self:
            if record.request_type_id and record.request_type_id.picking_type_id:
                picking_type_id = record.request_type_id.picking_type_id
                location_src_id = picking_type_id.default_location_src_id
                location_dest_id = record.request_type_id.stock_location_id
                warehouse1 = location_src_id.warehouse_id
                warehouse2 = location_dest_id.warehouse_id
                record.source_warehouse_id = warehouse1
                record.dest_warehouse_id = warehouse2
            else:
                record.source_warehouse_id = False
                record.dest_warehouse_id = False

    @api.depends('request_type_id')
    def _compute_location_id(self):
        for record in self:
            if record.request_type_id and record.request_type_id.picking_type_id:
                picking_type_id = record.request_type_id.picking_type_id
                record.location_id = record.request_type_id.stock_location_src_id.id
            else:
                record.location_id = False

    @api.onchange('request_type_id')
    def _onchange_request_type_id(self):
        """เมื่อเปลี่ยน Request Type ให้ดึงค่า Picking Type มาใส่ใน Header ด้วย"""
        if self.request_type_id and self.request_type_id.picking_type_id:
            # สมมติว่าคุณมีฟิลด์ picking_type_id ใน stock.request ด้วย
            if hasattr(self, 'picking_type_id'):
                self.picking_type_id = self.request_type_id.picking_type_id
        if self.request_type_id and self.request_type_id.branch_id:
            self.branch_id = self.request_type_id.branch_id

    def action_request(self):
            """ส่งคำขอสต็อก เปลี่ยนสถานะเป็น Waiting Approve"""
            for record in self:
                if record.state == 'draft':
                    # ตรวจสอบว่ามีรายการสินค้าหรือไม่ก่อนส่งขออนุมัติ
                    if not record.line_ids:
                        raise models.ValidationError("โปรดเพิ่มรายการสินค้าอย่างน้อย 1 รายการก่อนส่งคำขอ")
                    record.button_confirm()

    def button_confirm(self):
        for rec in self:
            rec.write({'state': 'approved'})
            if not rec.pickings:
                rec._create_picking()
        return True
    
    def get_picking_vals(self):
        self.ensure_one()
        # # picking_type = self.get_transfer_picking_type()
        # # if self.source_warehouse.delivery_steps in ('pick_ship', 'pick_pack_ship'):
        # #     source_location= self.source_warehouse.wh_output_stock_loc_id.id
        # # elif self.source_warehouse.delivery_steps == 'ship_only':
        # #     source_location= self.source_location_id.id

        picking_type = self.request_type_id.picking_type_id
        source_location= self.request_type_id.stock_location_src_id.id
        # # warehouse_id = source_location.get_warehouse()
        # # branch = self.source_warehouse and self.source_warehouse.branch_id or False
        picking_vals = {

            'partner_id': self.partner_id and self.partner_id.id or False,
            'scheduled_date': self.date_schedule,

            'picking_type_id' : picking_type.id,
            'stock_request_id' : self.id,
            'origin': self.name,
            'location_id': source_location,
            'location_dest_id':self.request_type_id.stock_location_id.id,
            'dest_warehouse': self.source_warehouse_id.id,
            # # 'branch_id': branch and branch.id or False
        }
        return picking_vals

    def _prepare_picking(self):
        # # if not self.group_id:
        # #     self.group_id = self.group_id.create({
        # #         'name': self.name,
        # #         'partner_id': self.partner_id.id
        # #     })
        # # if not self.partner_id.property_stock_supplier.id:
        # #     raise UserError(_("You must set a Vendor Location for this partner %s", self.partner_id.name))
        return {
            'picking_type_id': self.request_type_id.picking_type_id.id,
            'partner_id': self.partner_id.id,
            'user_id': False,
            'date': self.date_schedule,
            'origin': self.name,
            'location_dest_id': self.request_type_id.stock_location_id.id,
            'location_id': self.location_id.id,
            'company_id': self.company_id.id,
            'stock_request_id': self.id,
            'state': 'draft',
        }

    def _create_picking(self):
        StockPicking = self.env['stock.picking']
        for order in self:
            if any(product.type in ['product', 'consu'] for product in order.line_ids.product_id):
                order = order.with_company(order.company_id)
                pickings = order.pickings.filtered(lambda x: x.state not in ('done', 'cancel'))
                if not pickings:
                    res = order._prepare_picking()
                    picking = StockPicking.with_user(SUPERUSER_ID).create(res)
                    pickings = picking
                else:
                    picking = pickings[0]
                pc_group = order._get_procurement_group()
                moves = order.line_ids._create_stock_moves(picking,pc_group)
                moves = moves.filtered(lambda x: x.state not in ('done', 'cancel'))._action_confirm()
                seq = 0
                for move in sorted(moves, key=lambda move: move.date):
                    seq += 5
                    move.sequence = seq
                moves._action_assign()
                # Get following pickings (created by push rules) to confirm them as well.
                forward_pickings = self.env['stock.picking']._get_impacted_pickings(moves)
                (pickings | forward_pickings).action_confirm()
                picking.message_post_with_source(
                    'mail.message_origin_link',
                    render_values={'self': picking, 'origin': order},
                    subtype_xmlid='mail.mt_note',
                )
        return True


    def action_create_picking(self):
        for rec in self:
            picking_obj = self.env['stock.picking']
            picking_obj_fileds = picking_obj.fields_get()
            picking_default_value = picking_obj.default_get(picking_obj_fileds)



            # # if not rec.dest_warehouse.transit_location:
            # #     raise UserError(_('Set transit_location on Destination warehouse '))
            picking_vals = rec.get_picking_vals()
            # # picking_vals2=rec.get_picking_vals_second()
            # # picking = rec.pickings.sudo().create(picking_vals)
            picking = picking_obj.sudo().create(picking_vals)
            rec.picking_id = picking.id   # ถ้า stock.request มี field picking_id (Many2one)


            # # picking2 = rec.pickings.sudo().create(picking_vals2)

            if not picking:
                raise UserError(_('Set transit_location on Destination warehouse '))

            pc_group = rec._get_procurement_group()

            for line in rec.line_ids:
                move_vals = line.get_move_vals(picking, pc_group)
                # # move_vals2 = line.get_move_vals2(picking2, pc_group)
                # # move_vals.update({
                # #     # 'warehouse_id': source_location.get_warehouse().id,
                # #     'warehouse_id': rec.source_warehouse_id.id,

                # # })
                # # move_vals2.update({
                # #     'warehouse_id': rec.dest_warehouse.id,

                # # })


                # # # if not move_vals.get('location_dest_id') or not move_vals2.get('location_dest_id'):
                # # #     raise UserError(_('Set Transit Location on source warehouse '))
                # # # if not move_vals2.get('location_dest_id'):
                # # #     raise UserError(_('Set Transit Location on Destination warehouse'))
            # # #     if move_vals:
            # # #         self.env['stock.move'].create(move_vals)
            # # #         # # self.env['stock.move'].create(move_vals2)

            # # # picking.action_confirm()
            # # # picking.action_assign()

            # # picking2.action_confirm()
            # # picking2.action_assign()

            # # # if pc_group:
            # # #     a_pickings = self.env['stock.picking'].sudo().search([('group_id', '=', pc_group.id)])
            # # #     for pick in a_pickings:
            # # #         pick.write({
            # # #             # 'branch_id': rec.dest_warehouse.id
            # # #             'dest_warehouse': rec.dest_warehouse.id
            # # #             })


    @api.model
    def _prepare_procurement_group(self):
        return {'name': self.name}

    @api.model
    def _get_procurement_group(self):
        pc_groups = self.env['procurement.group'].search([('name', '=', self.name)])
        if pc_groups:
            pc_group = pc_groups[0]
        else:
            pc_vals = self._prepare_procurement_group()
            pc_group = self.env['procurement.group'].create(pc_vals)
        return pc_group or False


    def xxxaction_view_picking(self):
        action = self.env.ref('stock.action_picking_tree_all').read()[0]
        pickings = self.mapped('pickings')
        pc_group = self._get_procurement_group()
        # # # self._calc_transfer_state()

        # # # if self.state == 'picking':
        # # #     self._calc_transfer_state()
            
        # # # if pc_group:
        # # #     pickings = self.env['stock.picking'].search([('group_id', '=', pc_group.id)])
        # # # for pick in pickings.filtered(lambda x: x.state in ('draft','waiting','confirmed')):
        # # #     pick.action_assign()
        if len(pickings) > 1:
            action['domain'] = [('id', 'in', pickings.ids)]
        elif pickings:
            action['views'] = [(self.env.ref('stock.view_picking_form').id, 'form')]
            action['res_id'] = pickings.id
        return action


    def action_view_picking(self):
            self.ensure_one()
            return {
                'name': 'Related Pickings',
                'type': 'ir.actions.act_window',
                'res_model': 'stock.picking',
                'view_mode': 'tree,form',
                'domain': [('id', 'in', self.pickings.ids)],
                'context': {'create': False}
            }



    def action_reject(self):
        """ปฏิเสธคำขอ"""
        for record in self:
            record.state = 'reject'

    def action_cancel(self):
        """ยกเลิกเอกสาร"""
        for record in self:
            record.state = 'cancel'

    def action_draft(self):
        """เซตกลับเป็นฉบับร่าง (Draft) เพื่อแก้ไขใหม่"""
        for record in self:
            record.state = 'draft'

    def action_done(self):
        """ตัวอย่างฟังก์ชันยืนยันเมื่ออนุมัติเสร็จสิ้น (ถ้ามีปุ่ม Approve)"""
        for record in self:
            record.state = 'done'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                # อย่าลืมสร้าง Sequence ใน XML data นะครับ
                vals['name'] = self.env['ir.sequence'].next_by_code('stock.request') or 'New'
        return super().create(vals_list)

    def action_pdf_stock_job(self):
        report_id = self.env.ref('by_stock_request.jasper_report_job_order_form')
        run_report = self.env['jasper.report'].browse(report_id.id).run_report(self.ids)
        return  run_report

class StockRequestLine(models.Model):
    _name = 'stock.request.line'
    _description = 'Stock Request Line'

    request_id = fields.Many2one('stock.request', string='Request Reference', ondelete='cascade')
    sequence = fields.Integer(string='Sequence', default=10)
    product_id = fields.Many2one('product.product', string='Product', required=True)
    name = fields.Text(string='Description' , required=True )
    uom_id = fields.Many2one('uom.uom', string='UOM')
    quantity = fields.Float(string='Quantity', default=1.0, digits=(16, 5))
    unit_price = fields.Float(string='Unit Price', digits=(16, 3))
    amount_subtotal = fields.Float(string='Amount Subtotal', compute='_compute_amount', store=True)
    qty_onhand = fields.Float(string='Qty Onhand', related='product_id.qty_available', readonly=True)
    is_editable = fields.Boolean(string='Is editable', default=True)


    source_location = fields.Many2one(
            comodel_name='stock.location',
            string='Source Location',
            compute='_get_transfer_locations',
            store=True)
    dest_location = fields.Many2one(
            comodel_name='stock.location',
            string='Destination Location',
            compute='_get_transfer_locations',
            store=True)

    @api.onchange('product_id')
    def product_id_change(self):
        self.uom_id = self.product_id.uom_id and self.product_id.uom_id.id or False

    @api.depends('request_id.source_warehouse_id', 'request_id.dest_warehouse_id' ,'request_id.request_type_id')
    def _get_transfer_locations(self):
        dest_location = False
        for rec in self:

            if rec.request_id.source_warehouse_id.delivery_steps == 'ship_only':
                rec.source_location= rec.request_id.location_id.id
            elif rec.request_id.source_warehouse_id.delivery_steps in ('pick_ship', 'pick_pack_ship'):
                rec.source_location= rec.request_id.source_warehouse_id.wh_output_stock_loc_id.id


            dest_location = rec.request_id.request_type_id.stock_location_id.id


            # # transit_locations = self.env['stock.location'].search([('usage', '=', 'transit')])
            # # for location in transit_locations:
            # #     if location.warehouse_id.id == rec.request_id.dest_warehouse.id:
            # #         dest_location = location.id
            # # if not dest_location:
            # #     rec.dest_location = rec.request_id.dest_warehouse_id.transit_location.id
            # # else:
            # #    rec.dest_location = rec.request_id.dest_warehouse.transit_location.id
            rec.dest_location  = dest_location


    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.name = self.product_id.display_name
            self.uom_id = self.product_id.uom_id
            self.unit_price = self.product_id.lst_price

    @api.depends('quantity', 'unit_price')
    def _compute_amount(self):
        for line in self:
            line.amount_subtotal = line.quantity * line.unit_price


    def get_move_vals(self, picking, group):
        self.ensure_one()
        if self.request_id.source_warehouse_id.delivery_steps == 'ship_only':
            return {
                'name' : self.product_id and self.product_id.name or 'Stock Request',
                'product_id' : self.product_id.id,
                'product_uom' : self.uom_id.id,
                'product_uom_qty' : self.quantity,
                'location_id' : self.source_location.id,
                'location_dest_id' : self.dest_location.id,
                'picking_id' : picking.id,
                'group_id': group.id,
                # 'note': self.note,
            }
        else:
            return {
                'name' : self.product_id and self.product_id.name or 'Stock Request',
                'product_id' : self.product_id.id,
                'product_uom' : self.uom_id.id,
                'product_uom_qty' : self.quantity,
                'location_id' : self.source_location.id,
                'location_dest_id' : self.dest_location.id,
                'picking_id' : picking.id,
                'group_id': group.id,
                # 'note': self.note,
                # 'note': self.note,
                'procure_method': 'make_to_order',
        }


    def _create_stock_moves(self, picking ,group):
        values = []
        for line in self:
            for val in line._prepare_stock_moves(picking ,group):
                values.append(val)

        return self.env['stock.move'].create(values)


    def _prepare_stock_moves(self, picking ,group):
        self.ensure_one()
        res = []
        if self.product_id.type not in ['product', 'consu']:
            return res

        price_unit = self.unit_price
        product_uom_qty = self.quantity
        product_uom = self.uom_id
    
        res.append(self._prepare_stock_move_vals(picking, price_unit, product_uom_qty, product_uom ,group))

        return res



    def _prepare_stock_move_vals(self, picking, price_unit, product_uom_qty, product_uom ,group):
        self.ensure_one()
        date_planned = self.request_id.date_schedule
        request_type_id = self.request_id.request_type_id
        return {

            'name': (self.product_id.display_name or '')[:2000],
            'product_id': self.product_id.id,
            'date': date_planned,
            'date_deadline': date_planned,
            'location_id': request_type_id.stock_location_src_id.id,
            'location_dest_id': request_type_id.stock_location_id.id,
            'picking_id': picking.id,
            'partner_id': self.request_id.partner_id and self.request_id.partner_id.id or False,
            'state': 'draft',
            'company_id': self.request_id.company_id.id,
            'price_unit': price_unit,
            'picking_type_id': request_type_id.picking_type_id.id,
            'group_id': group.id,
            'origin': self.request_id.name,
            'description_picking': self.request_id.name,
            'warehouse_id': request_type_id.picking_type_id.warehouse_id.id,
            'product_uom_qty': product_uom_qty,
            'product_uom': product_uom.id,
            'sequence': self.sequence,
        }

    # # def get_move_vals2(self, picking, group):
    # #     self.ensure_one()
    # #     return {
    # #         'name' : self.product_id and self.product_id.name or 'Warehouse Transfer',
    # #         'product_id' : self.product_id.id,
    # #         'product_uom' : self.product_uom_id.id,
    # #         'product_uom_qty' : self.product_qty,
    # #         'location_id' : self.request_id.dest_warehouse.transit_location.id,
    # #         'location_dest_id' : self.request_id.dest_warehouse.lot_stock_id.id,
    # #         'picking_id' : picking.id,
    # #         'group_id': group.id,
    # #         # 'note': self.note,
    # #         'company_id': self.request_id.dest_warehouse.company_id.id,
    # #     }
