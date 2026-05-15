# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

class AccountPettyReceived(models.Model):
    _name = "account.petty.received"
    _description = "Petty Cash Received"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = "date desc, id desc"

    name = fields.Char(string='Number', copy=False, default='/', readonly=True, index=True)
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today, tracking=True)
    
    fund_id = fields.Many2one('account.petty.fund', string='Petty Cash Fund', required=True, tracking=True)
    account_id = fields.Many2one('account.account', related='fund_id.account_id', store=True, readonly=True)
    
    # journal_id = fields.Many2one(
    #     'account.journal', string='Payment Method', required=True,
    #     default=lambda self: self.env.company.petty_cash_receipt_journal_id
    # )

    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('posted', 'Posted'),
        ('canceled', 'Canceled')
    ], string='Status', default='draft', index=True, tracking=True)

    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    move_id = fields.Many2one('account.move', string='Journal Entry', readonly=True, copy=False)





    # ฝั่งซ้าย
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    branch_id = fields.Many2one('res.branch', string='Branch') # กรณีมี multi-branch
    department_id = fields.Many2one('hr.department', string='Department', related='employee_id.department_id', store=True)
    
    # ฝั่งขวา
    journal_id = fields.Many2one('account.journal', string='Journal', required=True, domain=[('type', 'in', ('bank', 'cash'))])
    payment_account_id = fields.Many2one('account.account', string='Payment Account')
    
    # ส่วนล่างของ Header

    pc_type = fields.Selection([('in', 'In'), ('out', 'Out')], string='Type', default='in')
    reference = fields.Char(string='Reference')
    description = fields.Text(string='Description')
    
    # ข้อมูลการเงิน

    amount = fields.Monetary(string='Amount', required=True, currency_field='currency_id')
    currency_id = fields.Many2one('res.currency', string='Currency', default=lambda self: self.env.company.currency_id)





    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                vals['name'] = self.env['ir.sequence'].next_by_code('petty.cash.received') or '/'
        return super().create(vals_list)

    def xxxxaction_post(self):
        for record in self:
            if record.state != 'draft':
                continue
            
            # ตรวจสอบยอดเงินสูงสุดของวงเงินสดย่อย
            current_amount = record.fund_id.balance # สมมติว่ามี field นี้ใน fund
            if record.fund_id.max_amount < (current_amount + record.amount):
                raise UserError(_('Petty cash fund exceeding the maximum rate defined.'))

            # สร้าง Journal Entry (Simplified version for Odoo 17)
            move_vals = {
                'date': record.date,
                'journal_id': record.journal_id.id,
                'ref': record.name,
                'move_type': 'entry',
                'line_ids': [
                    (0, 0, {
                        'name': record.name,
                        'account_id': record.account_id.id,
                        'debit': record.amount,
                        'credit': 0.0,
                    }),
                    (0, 0, {
                        'name': record.name,
                        'account_id': record.payment_account_id.id,
                        'debit': 0.0,
                        'credit': record.amount,
                    }),
                ]
            }
            move = self.env['account.move'].create(move_vals)
            move.action_post()
            record.write({'state': 'posted', 'move_id': move.id})
        return True
    

    def action_post(self):
        """
        Action สำหรับการยืนยันรายการ Petty Cash Received และสร้าง Journal Entry ใน Odoo 17
        """
        for obj in self:
            # 1. Validation: ตรวจสอบความถูกต้องเบื้องต้น
            if obj.state != 'draft':
                continue
            if obj.amount <= 0.0:
                raise UserError(_('Amount must be greater than 0.0'))
            if not obj.journal_id:
                raise UserError(_('Please select a Journal.'))

            # 2. Sequence Handling: รันเลขที่เอกสารทางบัญชี (ถ้ายังไม่มี)
            # ใน Odoo 17 แนะนำให้ใช้ sequence_id จาก journal โดยตรง
            move_name = obj.name
            if not move_name or move_name == '/':
                seq = obj.journal_id.sequence_id
                if not seq:
                    raise UserError(_('Please set a sequence on Journal: %s') % obj.journal_id.name)
                move_name = seq.with_context(ir_sequence_date=obj.date).next_by_id()

            # 3. Fund Validation: ตรวจสอบเงินในกองทุนเงินสดย่อย
            self._check_fund_limit(obj)

            # 4. Prepare Journal Entry (account.move)
            # ใช้ Command.create (0, 0, vals) ตามมาตรฐาน Odoo 17
            line_ids = []
            diff_currency = obj.currency_id != obj.company_id.currency_id
            
            # แปลงสกุลเงิน (ใช้ฟังก์ชันมาตรฐานหรือเมธอดที่เขียนไว้)
            amount_in_company_currency = obj._convert_amount(obj.amount)
            amount_in_company_currency = obj.amount
            company_currency_id = obj.company_id.currency_id

            # Line 1: Credit (ฝั่งที่จ่ายออก/บัญชีพัก)
            line_ids.append((0, 0, {
                'name': obj.description or obj.name,
                'account_id': obj.payment_account_id.id, # หรือ payment_account_id
                'currency_id': obj.currency_id.id if diff_currency else company_currency_id.id,
                'amount_currency': -obj.amount ,
                'debit': 0.0,
                'credit': amount_in_company_currency,
                'date': obj.date,
            }))

            # Line 2: Debit (ฝั่งรับเงินเข้ากองทุน)
            line_ids.append((0, 0, {
                'name': obj.description or obj.name,
                'account_id': obj.account_id.id,
                'currency_id': obj.currency_id.id if diff_currency else company_currency_id.id,
                'amount_currency': obj.amount ,
                'debit': amount_in_company_currency,
                'credit': 0.0,
                'date': obj.date,
            }))

            # 5. Create account.move
            move_vals = {
                'name': move_name,
                'ref': obj.name,
                'date': obj.date,
                'journal_id': obj.journal_id.id,
                'move_type': 'entry',
                'company_id': obj.company_id.id,
                'line_ids': line_ids,
                # อ้างอิงกลับไปยัง Petty Cash Model (Arefer)
                # 'stock_move_id': False, # ปรับตามความจำเป็น
            }
            
            # เพิ่มข้อมูล Branch/Department ถ้ามี (Odoo 17 support)
            if hasattr(obj, 'branch_id'):
                move_vals['branch_id'] = obj.branch_id.id
            
            move_id = self.env['account.move'].create(move_vals)
            move_id.action_post() # บันทึกบัญชีทันที

            # 6. Create Cash Move (บันทึกความเคลื่อนไหวภายในกองทุน)
            self.env["account.cash.move"].create({
                "fund_id": obj.fund_id.id,
                "amount": amount_in_company_currency,
                "account_id": obj.fund_id.account_id.id,
                "type": obj.pc_type, # 'in'
                "date": obj.date,
                "name": obj.name,
                "note": obj.description,
                "state": "posted",
            })

            # 7. Update Status
            obj.write({
                'state': 'posted',
                'move_id': move_id.id,
                'name': move_name,
            })
            
        return True

    def _check_fund_limit(self, obj):
        """ แยก Logic การเช็ควงเงินออกมาเป็นฟังก์ชันย่อย """
        fund = obj.fund_id
        current_amt = fund.initial
        
        # ค้นหายอดสะสม (แนะนำให้ใช้ read_group หรือ search_read เพื่อ performance)
        cash_moves = self.env["account.cash.move"].search([
            ('fund_id', '=', fund.id),
            ('state', '=', 'posted')
        ])
        
        for move in cash_moves:
            if move.type == 'in':
                current_amt += move.amount
            else:
                current_amt -= move.amount
        
        # คำนวณยอดที่จะเข้าใหม่
        new_amount = obj._convert_amount(obj.amount)
        total_after = current_amt + new_amount
        
        if total_after > fund.max_amount:
            raise UserError(_('Amount exceeds maximum fund rate (%s).') % fund.max_amount)

    def _convert_amount(self, amount):
        '''
        ฟังก์ชันแปลงยอดเงินจากสกุลเงินในเอกสาร ให้เป็นสกุลเงินหลักของบริษัท (Company Currency)
        ใน Odoo 17 แนะนำให้ใช้เมธอด _convert()
        '''
        self.ensure_one() # ตรวจสอบว่าทำงานกับ record เดียว
        
        # ใช้เมธอด _convert ของ res.currency
        # พารามิเตอร์: (ยอดเงิน, สกุลเงินปลายทาง, บริษัท, วันที่เอกสาร)
        return self.currency_id._convert(
            amount, 
            self.company_id.currency_id, 
            self.company_id, 
            self.date or fields.Date.context_today(self)
        )


    def action_cancel(self):
        for record in self:
            if record.move_id:
                record.move_id.button_draft()
                record.move_id.button_cancel()
            record.write({'state': 'canceled'})

    def unlink(self):
        for record in self:
            if record.state != 'draft':
                raise UserError(_('You cannot delete a record which is not in draft state.'))
        return super().unlink()