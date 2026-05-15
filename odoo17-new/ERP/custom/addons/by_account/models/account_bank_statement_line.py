from odoo import models, fields, api

class AccountBankStatementLine(models.Model):
    _inherit = "account.bank.statement.line"
    # Odoo 17 มีการทำ _inherits account.move อยู่แล้วใน Standard

    # เพิ่มหรือแก้ไข account_id ให้ดึงค่าจาก Journal และเลือก Manual ได้
    custom_liquidity_account_id = fields.Many2one(
        'account.account',
        string="Liquidity Account",
        compute="_compute_custom_liquidity_account_id",
        store=True,
        readonly=False,
        precompute=True,
        domain="[('account_type', 'in', ('asset_cash', 'asset_current'))]",
    )

    @api.depends('journal_id')
    def _compute_custom_liquidity_account_id(self):
        for line in self:
            # ดึงค่า Default จาก Journal มาตั้งต้น
            if line.journal_id:
                line.custom_liquidity_account_id = line.journal_id.default_account_id
            else:
                line.custom_liquidity_account_id = False

    def _prepare_move_line_default_vals(self, counterpart_account_id=None):
        # เรียกใช้งาน super() เพื่อดึงโครงสร้าง dict มาตรฐานมาก่อน
        res = super()._prepare_move_line_default_vals(counterpart_account_id=counterpart_account_id)
        
        # res จะส่งกลับมาเป็น [liquidity_line_vals, counterpart_line_vals]
        if self.custom_liquidity_account_id:
            # แก้ไข account_id ใน liquidity_line_vals (index 0)
            # แทนที่จะใช้ journal_id.default_account_id.id ให้ใช้ตัวที่เราเลือก manual
            res[0]['account_id'] = self.custom_liquidity_account_id.id
            
        return res



    # 3. แก้ไขตัวช่วยหาบรรทัด Liquidity ให้รองรับ Custom Account
    def _seek_for_lines(self):
        """ 
        แก้ไขให้ระบบรู้จักว่าบรรทัดที่ใช้ custom_liquidity_account_id 
        คือ liquidity_lines เพื่อให้สถานะ Invoice เปลี่ยนเป็น Paid
        """
        liquidity_lines, suspense_lines, other_lines = super()._seek_for_lines()

        # ถ้า Standard หา liquidity_lines ไม่เจอ หรือบัญชีไม่ตรงกับที่เราเลือก
        # ให้ลองหาใหม่โดยเช็กจาก custom_liquidity_account_id
        if self.custom_liquidity_account_id:
            # ค้นหาในบรรทัดทั้งหมดของ move นี้
            custom_liquidity_lines = self.move_id.line_ids.filtered(
                lambda l: l.account_id == self.custom_liquidity_account_id
            )
            
            if custom_liquidity_lines:
                # ย้ายบรรทัดจาก other มาที่ liquidity ให้ถูกต้อง
                liquidity_lines += custom_liquidity_lines
                other_lines -= custom_liquidity_lines

        return liquidity_lines, suspense_lines, other_lines