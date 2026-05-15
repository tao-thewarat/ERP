# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _
from odoo.exceptions import UserError

class POSConfigInherit(models.Model):
    _inherit = 'pos.config'
    _description = 'Backend POS'

    # # def open_session_cb_backend(self, check_coa=True):
    # #     """ New session button: ปรับปรุงการสร้าง Session ให้ทันสมัยตาม Odoo 17 """
    # #     self.ensure_one()
        
    # #     # ตรวจสอบว่ามี session ที่เปิดค้างไว้อยู่แล้วหรือไม่
    # #     if not self.current_session_id:
    # #         # รวมกลุ่มการตรวจสอบพื้นฐาน (Validation)
    # #         # ใน Odoo 17 หลายฟังก์ชันเหล่านี้มีการเปลี่ยนแปลงภายใน
    # #         self._check_company_journal()
    # #         self._check_company_invoice_journal()
    # #         self._check_company_payment()
    # #         self._check_currencies()
    # #         self._check_profit_loss_cash_journal()
    # #         self._check_payment_method_ids()
    # #         self._check_payment_method_receivable_accounts()
            
    # #         # สร้าง session ใหม่
    # #         self.env['pos.session'].create({
    # #             'user_id': self.env.uid,
    # #             'config_id': self.id
    # #         })
            
    # #     return self.open_ui_backend()
    
    def open_session_cb_backend(self, check_coa=True):
        """ New session button: ปรับปรุงสำหรับ Odoo 17 """
        self.ensure_one()
        if not self.current_session_id:
            # ใน Odoo 17 ใช้ _validate_fields เพื่อเช็คเงื่อนไขทั้งหมด (Journal, Payment, Currencies ฯลฯ)
            # แทนการเรียก _check_company_journal() ทีละตัว
            self._validate_fields(set(self._fields)) 

            session = self.env['pos.session'].create({
                'user_id': self.env.uid,
                'config_id': self.id
            })
            session.write({'state' : 'opened'})
        return self.open_ui_backend()


    def open_ui_backend(self):
        """ เปิดฟอร์ม Session ที่กำลังทำงานอยู่ (Opened) """
        self.ensure_one()
        
        # ตรวจสอบ Constraints ของฟิลด์ (ยกเว้น cash_control ตาม logic เดิม)
        self._validate_fields(set(self._fields) - {"cash_control"})
        
        # ค้นหา Session ที่เปิดอยู่
        session = self.env['pos.session'].search([
            ('config_id', '=', self.id), 
            ('state', '=', 'opened')
        ], limit=1)
        
        if not session:
            raise UserError(_("No opened session found for this POS configuration."))

        # การเรียกใช้ View ID ควรใช้ External ID ที่ถูกต้อง
        # หมายเหตุ: 'backend_pos_by_fas' คือชื่อ module ของคุณ
        view_id = self.env.ref('backend_pos_by_fas.pos_session_form_view_backend').id
        
        return {
            'name': _('Session Opened'),
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'pos.session',
            'view_id': view_id,
            'res_id': session.id,
            'target': 'current',
            'context': {'edit': False},
        }

    def open_existing_session_cb_backend(self):
        """ ปุ่มสำหรับเข้าหน้าจัดการ Session ที่มีอยู่แล้ว (เช่น เพื่อไปปิด Session) """
        self.ensure_one()
        if not self.current_session_id:
            raise UserError(_("No session found to close."))
            
        return self._open_session_backend(self.current_session_id.id)

    def _open_session_backend(self, session_id):
        """ Helper function สำหรับเปิด Window Action ของ Session """
        view_id = self.env.ref('backend_pos_by_fas.pos_session_form_view_backend').id
        
        return {
            'name': _('Session'),
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'pos.session',
            'res_id': session_id,
            'view_id': view_id,
            'target': 'current',
        }