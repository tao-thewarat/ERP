# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _

class POSSessionInherit(models.Model):
    _inherit = 'pos.session'
    _description = 'Backend POS Session'

    def backend_create_order(self):
        """ Method สำหรับสร้าง Order ใหม่จากหน้า Backend """
        self.ensure_one()
        
        # ค้นหา View ID จาก Module ของคุณ (ตรวจสอบว่าชื่อ module 'backend_pos_by_fas' ถูกต้อง)
        view_id = self.env.ref('backend_pos_by_fas.view_pos_pos_form_backend').id
        
        return {
            'name': _('Create New Order'),
            'type': 'ir.actions.act_window',
            'res_model': 'pos.order',
            'view_mode': 'form',
            'view_id': view_id,  # ใช้ view_id โดยตรงแทนการส่งลิสต์ในกรณีที่เป็น Single View
            'target': 'current',
            'context': {
                'edit': True, # บังคับเข้าโหมดแก้ไขทันที
                'default_company_id': self.company_id.id,
                'default_session_id': self.id,
                'default_pricelist_id': self.config_id.pricelist_id.id,
            },
        }

    def action_view_order_backend(self):
        """ Method สำหรับเปิดดูรายการ Order ทั้งหมดใน Session นี้ """
        self.ensure_one()
        
        # ดึง View IDs ที่ต้องการแสดงผล
        tree_view = self.env.ref('point_of_sale.view_pos_order_tree_no_session_id').id
        form_view = self.env.ref('backend_pos_by_fas.view_pos_pos_form_backend').id
        
        return {
            'name': _('Orders'),
            'type': 'ir.actions.act_window',
            'res_model': 'pos.order',
            'view_mode': 'tree,form',
            'views': [
                (tree_view, 'tree'),
                (form_view, 'form'),
            ],
            'domain': [('session_id', '=', self.id)],
            'context': {
                'default_session_id': self.id,
            }
        }