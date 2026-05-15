from odoo import models, fields, api

class ResBranch(models.Model):
    _inherit = 'res.branch'

    sequence_id = fields.Many2one(
        'ir.sequence', 
        string='SR Sequence', 
        help="Sequence used for document numbering in this branch.",
        domain="[('company_id', '=', company_id)]", # บังคับเลือก Sequence ตามบริษัท
        copy=False
    )

class StockRequestType(models.Model):
    _name = 'stock.request.type'
    _description = 'Stock Request Type'
    _order = 'sequence'

    name = fields.Char(string='Name Type', required=True, translate=True)
    sequence_id = fields.Many2one('ir.sequence', string='Sequence no.')
    branch_id = fields.Many2one('res.branch', string='Branch/สาขา')
    sequence = fields.Integer(string='Seq', default=10)
    
    # Relation Fields
    default_partner_id = fields.Many2one('res.partner', string='Default Partner')
    picking_type_id = fields.Many2one('stock.picking.type', string='Picking Type')
    company_id = fields.Many2one(
        'res.company', 
        string='Company', 
        default=lambda self: self.env.company
    )

    # Destination Location ที่จะเปลี่ยนตาม Picking Type
    stock_location_src_id = fields.Many2one(
        'stock.location', 
        string='Location ต้นทาง',
        required=True,
        check_company=True
    )


    # Destination Location ที่จะเปลี่ยนตาม Picking Type
    stock_location_id = fields.Many2one(
        'stock.location', 
        string='Location ปลายทาง',
        required=True,
        check_company=True
    )


    # List / Multi-select Fields
    acc_ids = fields.Many2many('account.account', string='Acc List')
    user_approve_ids = fields.Many2many('res.users', string='Approver')
    
    # Configuration Flags
    is_asset_create = fields.Boolean(string='Create Asset', help="Tick if this request creates a fixed asset.")
    is_depart_acc = fields.Boolean(string='Department Account Set')
    is_production = fields.Boolean(string='MRP Production')
    is_approve = fields.Boolean(string='Request Approve', default=True)
    is_rm = fields.Boolean(string='Request Raw Material')



    @api.onchange('picking_type_id')
    def _onchange_picking_type_id(self):
        """
        เมื่อเลือก Picking Type:
        1. ตั้งค่า stock_location_id เป็นค่าเริ่มต้นจาก Picking Type
        2. กรอง Domain ให้เลือกได้เฉพาะ Location ที่เกี่ยวข้องกับคลังสินค้านั้น
        """
        if self.picking_type_id:
            # กำหนดค่าเริ่มต้น (Default Value)
            # ส่วนใหญ่ Stock Request จะเน้นไปที่การขอของเข้า Location ปลายทาง
            if self.picking_type_id.default_location_dest_id:
                self.stock_location_id = self.picking_type_id.default_location_dest_id
            
            # การคืนค่า Domain เพื่อจำกัดตัวเลือกในหน้าจอ UI
            res = {}
            res['domain'] = {
                'stock_location_id': [
                    ('id', 'child_of', self.picking_type_id.warehouse_id.view_location_id.id),
                    ('usage', '=', 'internal')
                ]
            }
            return res
        else:
            self.stock_location_id = False