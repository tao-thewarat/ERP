# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
import time

class AccountCashMove(models.Model):
    _name = 'account.cash.move'
    _description = 'Cash Move'
    _order = 'date desc, id desc'
    _check_company_auto = True

    payment_id = fields.Many2one('account.payment', string='Payment',  ondelete='cascade', index=True)
    # แก้ไขสะกดผิดจาก ondeleted เป็น ondelete
    invoice_id = fields.Many2one('account.move', string='Invoice', ondelete='cascade', index=True)
    voucher_id = fields.Many2one('account.move', string='Voucher', ondelete='cascade', index=True)
    advance_id = fields.Many2one('account.advance', string='Advance', ondelete='cascade', index=True)
    advance_clear_id = fields.Many2one('account.advance.clear', string='Advance clear', ondelete='cascade', index=True)
    move_id = fields.Many2one('account.move', string='Journal Entry',  index=True)
    petty_id = fields.Many2one("account.petty.payment", "Petty Payment", index=True)
    fund_id = fields.Many2one("account.petty.fund", "Petty Cash Fund", index=True)
    
    name = fields.Char(
        string='Doc No.', 
        size=64, 
        index=True,
        default=lambda self: self._context.get('name', "/")
    )
    
    amount = fields.Monetary(
        string='Amount', 
        required=True, 
        currency_field='currency_id',
        default=lambda self: self._context.get('amount', 0.0)
    )
    
    type = fields.Selection([
        ('in', 'In'), 
        ('out', 'Out')
    ], string='Type', required=True, index=True, default=lambda self: self._context.get('type', False))
    
    note = fields.Text('Notes')
    

    
    date = fields.Date(
        string='Date', 
        required=True,
        default=fields.Date.context_today,
        index=True
    )
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('posted', 'Post'),
        ('canceled', 'Canceled')
    ], string='State', required=True, default='draft', index=True, copy=False)
    
    company_id = fields.Many2one(
        'res.company', 
        string='Company', 
        required=True, 
        index=True,
        default=lambda self: self.env.company
    )

    currency_id = fields.Many2one(
        "res.currency", 
        string="Currency", 
        related='company_id.currency_id', 
         
        store=True
    )



    account_id = fields.Many2one(
        'account.account', 
        string='Account', 
        required=False, 
        index=True,

        # ปรับ domain ให้เหลือเฉพาะเงื่อนไขทางธุรกิจ
        domain="[('deprecated', '=', False)]"

    )



    @api.onchange('fund_id')
    def onchange_petty_cash(self):
        if self.fund_id and self.fund_id.account_id:
            self.account_id = self.fund_id.account_id
        
    def button_cancel(self):
        """ ปรับปรุงให้ใช้ ORM แทน SQL เพื่อความปลอดภัยและ Trigger compute fields """
        for record in self:
            if record.state == 'posted':
                # ใส่ logic เพิ่มเติมหากต้องการตรวจสอบก่อนยกเลิก
                pass
            record.write({'state': 'canceled'})
        return True
    

    def action_post(self):
        """ ฟังก์ชันสำหรับยืนยันรายการ """
        for record in self:
            if record.state != 'draft':
                raise UserError(_("Only draft records can be posted."))
            
            # หากชื่อยังเป็น / ให้รันเลข sequence
            if record.name == '/':
                record.name = self.env['ir.sequence'].next_by_code('account.cash.move') or '/'
                
            record.write({'state': 'posted'})
        return True
