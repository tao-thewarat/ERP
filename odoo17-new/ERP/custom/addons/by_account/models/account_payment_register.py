from odoo import api, fields, models


class AccountRegisterPayments(models.TransientModel):
    _inherit = 'account.payment.register'


    accounting_date = fields.Date(string='Accounting Date')
    je_remark = fields.Char(string='JE Remark', size=256)
    payment_description = fields.Char('Payment Description')
    init_default_amount = fields.Boolean(compute='_is_default_amount')

    def _is_default_amount(self):
        self.init_default_amount = False

    def _get_line_batch_key(self, line):
        batch_key = super()._get_line_batch_key(line)
        batch_key['payment_to'] = line.move_id.payment_to
        return batch_key

    def _create_payment_vals_from_wizard(self, batch_result):
        payment_vals = super()._create_payment_vals_from_wizard(batch_result)
        payment_vals['vendor_id'] = self.line_ids[0].move_id.vendor_id.id
        payment_vals['payment_to'] = self.line_ids[0].move_id.payment_to
        payment_vals['address'] = self.line_ids[0].move_id.address
        payment_vals['tax_id'] = self.line_ids[0].move_id.tax_id
        payment_vals['tax_branch'] = self.line_ids[0].move_id.tax_branch
        payment_vals['email'] = self.line_ids[0].move_id.email
        payment_vals['bank_name'] = self.line_ids[0].move_id.bank_name.id
        payment_vals['bank_code'] = self.line_ids[0].move_id.bank_code
        payment_vals['branch_name'] = self.line_ids[0].move_id.branch_name
        payment_vals['branch_code'] = self.line_ids[0].move_id.branch_code
        payment_vals['bank_account_number'] = self.line_ids[0].move_id.bank_account_number
        payment_vals['date'] = self.accounting_date
        payment_vals['je_remark'] = self.je_remark
        payment_vals['payment_description'] = self.payment_description
        payment_vals['payment_date'] = self.payment_date
        payment_vals['reference_invoice_ids'] = self.line_ids.move_id.ids


        # ถ้ามีการจัดการ Write-off (เช่น ภาษีหัก ณ ที่จ่าย)
        if self.payment_difference_handling == "reconcile":
            # ดึงข้อมูลจาก _prepare_writeoff_move_line ที่คุณเขียนไว้
            writeoff_vals_list = self._prepare_writeoff_move_line()
            
            # สร้าง List ของ Counterpart Lines (ใช้คำสั่ง (0, 0, vals) สำหรับ One2many)
            counterpart_list = []
            for line in writeoff_vals_list:
                amount = abs(line.get('amount_currency'))
                counterpart_list.append((0, 0, {
                    'name': line.get('name'),
                    'wht_tax_id': line.get('wht_tax_id'),
                    'tax_base_amount': line.get('tax_base_amount'),
                    'account_id': line.get('account_id'),
                    'partner_id': line.get('partner_id'),
                    'amount': amount, # หรือ balance ตาม logic ของคุณ
                    'amount_currency': amount,
                    'currency_id': line.get('currency_id'),

         
                }))
            
            # ส่งค่าไปใน key ชื่อ 'counterpart_line_ids' (ต้องไปสร้าง field นี้ใน account.payment ด้วย)
            payment_vals['counterpart_line_ids'] = counterpart_list

        return payment_vals

    def _create_payment_vals_from_batch(self, batch_result):
        payment_vals = super()._create_payment_vals_from_batch(batch_result)
        payment_vals['vendor_id'] = batch_result['lines'][0].move_id.vendor_id.id
        payment_vals['payment_to'] = batch_result['lines'][0].move_id.payment_to
        payment_vals['address'] = batch_result['lines'][0].move_id.address
        payment_vals['tax_id'] = batch_result['lines'][0].move_id.tax_id
        payment_vals['tax_branch'] = batch_result['lines'][0].move_id.tax_branch
        payment_vals['email'] = batch_result['lines'][0].move_id.email
        payment_vals['bank_name'] = batch_result['lines'][0].move_id.bank_name.id
        payment_vals['bank_code'] = batch_result['lines'][0].move_id.bank_code
        payment_vals['branch_name'] = batch_result['lines'][0].move_id.branch_name
        payment_vals['branch_code'] = batch_result['lines'][0].move_id.branch_code
        payment_vals['bank_account_number'] = batch_result['lines'][0].move_id.bank_account_number
        payment_vals['date'] = self.accounting_date
        payment_vals['je_remark'] = self.je_remark
        payment_vals['payment_description'] = self.payment_description
        payment_vals['payment_date'] = self.payment_date
        payment_vals['reference_invoice_ids'] = batch_result['lines'].move_id.ids


        # 2. ตรวจสอบเงื่อนไขการสร้าง Counterpart (เช่น เป็นเคส WHT)
        if self.payment_difference_handling == "reconcile" and self.wht_tax_id:
            # ดึงข้อมูลที่คำนวณไว้จาก _prepare_writeoff_move_line
            writeoff_vals_list = self._prepare_writeoff_move_line()
            
            counterpart_list = []
            for line in writeoff_vals_list:
                amount = abs(line.get('amount_currency'))
                counterpart_list.append((0, 0, {
                    'name': line.get('name') or self.writeoff_label,
                    'wht_tax_id': line.get('wht_tax_id'),
                    'tax_base_amount': line.get('tax_base_amount'),
                    'account_id': line.get('account_id') or self.writeoff_account_id.id,
                    'partner_id': line.get('partner_id') or self.partner_id.id,
                    'amount': amount, # ค่าที่จะไปโชว์ให้ User เห็นในหน้า Payment
                    'amount_currency': amount,
                    'currency_id': line.get('currency_id') or self.currency_id.id,
                }))
            
            # ใส่ค่าลงใน Key ที่จะส่งไปยัง account.payment
            payment_vals['counterpart_line_ids'] = counterpart_list

        return payment_vals
    
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        res['init_default_amount'] = True
        if res.get('payment_date'):
            res['accounting_date'] = res['payment_date']
        return res

    def _create_payments(self): #_create_payments แบบปันส่วน
        # 1. เรียกใช้งาน Standard เพื่อสร้าง Payment record
        payments = super(AccountRegisterPayments, self)._create_payments()
        
        # ยอดเงินรวมที่กรอกใน Wizard (เงินต้นทางที่ต้องการปันส่วน)
        total_amount_to_distribute = self.amount
        
        for payment in payments:
            # 2. ดึง Invoice Lines (Standard field: line_ids ใน Register Payment Wizard)
            # ต้องกรองเอาเฉพาะบรรทัดที่เป็น Receivable/Payable เพื่อหา Invoice ที่แท้จริง
            active_lines = self.line_ids.filtered(lambda l: l.account_id.account_type in ('asset_receivable', 'liability_payable'))
            invoices = active_lines.mapped('move_id')
            
            if invoices and total_amount_to_distribute > 0:
                # คำนวณหายอดคงเหลือรวมของทุก Invoice ที่เลือกมา (ใช้เป็นตัวหาร)
                total_residual = sum(active_lines.mapped('amount_residual'))
                
                payment_lines = []
                remaining_amount = total_amount_to_distribute # ตัวแปรช่วยเช็คเศษจากการปัด
                
                # วน Loop เพื่อปันส่วน
                for i, inv in enumerate(invoices):
                    if not inv.exists():
                        continue
                        
                    # ดึงยอดคงเหลือของบรรทัดที่เกี่ยวข้องกับ Invoice นี้
                    line_residual = sum(active_lines.filtered(lambda l: l.move_id == inv).mapped('amount_residual'))
                    
                    # ตรวจสอบว่ารวมยอดคงเหลือไม่ใช่ 0 เพื่อป้องกัน Division by Zero
                    if total_residual > 0:
                        # สูตร: (ยอดค้างใบนี้ / ยอดค้างรวม) * ยอดเงินที่จะจ่ายทั้งหมด
                        allocated_amount = (line_residual / total_residual) * total_amount_to_distribute
                    else:
                        allocated_amount = 0.0

                    # ปรับจูนบรรทัดสุดท้าย (Last Line adjustment) เพื่อให้ยอดรวมไม่ขาดไม่เกินจากเศษทศนิยม
                    if i == len(invoices) - 1:
                        weight_allocate_amount = remaining_amount
                    else:
                        weight_allocate_amount = allocated_amount
                        remaining_amount -= weight_allocate_amount

                    payment_lines.append((0, 0, {
                        'move_id': inv.id,
                        'name': inv.name,
                        'description': inv.name,
                        'amount_original': inv.amount_total,
                        'amount_residual': inv.amount_residual,
                        # 'amount_to_pay': weight_allocate_amount, # ยอดที่ปันส่วนแล้ว
                        'amount_to_pay': inv.actual_residual_amount, # ยอดที่ปันส่วนแล้ว
                    }))
                
                # 3. บันทึกข้อมูลลงใน payment_line_ids
                if payment.exists() and payment_lines:
                    payment.write({'payment_line_ids': payment_lines})
                
        return payments




    @api.model
    def _get_batch_available_partner_banks(self, batch_result, journal):
        """ Override เพื่อรองรับการเลือกบัญชีธนาคารจาก Many2many ที่เราสร้างขึ้น """
        payment_values = batch_result['payment_values']

        # กรณีรับเงิน (Inbound)
        if payment_values['payment_type'] == 'inbound':
            # หากมีการระบุบัญชีธนาคารใน Many2many ของ Journal ให้ใช้รายการนั้น
            if journal.allowed_bank_account_ids:
                return journal.allowed_bank_account_ids
            
            # Fallback: หากไม่ได้ตั้งค่า Many2many ไว้ ให้ใช้ bank_account_id เดิม (Many2one)
            return journal.bank_account_id

        # กรณีจ่ายเงิน (Outbound) - คงมาตรฐานเดิมของ Odoo ไว้
        company = min(batch_result['lines'].company_id, key=lambda c: len(c.sudo().parent_ids))
        return batch_result['lines'].partner_id.bank_ids.filtered(
            lambda x: x.company_id.id in (False, company.id)
        )._origin

    @api.depends('payment_type', 'currency_id', 'company_id')
    def _compute_journal_id(self):
        # เรียกใช้งาน super เพื่อรัน logic มาตรฐานของ Odoo ก่อน
        super()._compute_journal_id()
        
        for wizard in self:
            # ตรวจสอบเงื่อนไขประเภทการชำระเงิน
            if wizard.payment_type == 'inbound':
                # กรณีรับชำระเงิน (Customer Invoice) -> ค้นหา Journal Code 'RV'
                journal_rv = self.env['account.journal'].search([
                    ('code', '=', 'RV'),
                    ('company_id', '=', wizard.company_id.id)
                ], limit=1)


                journal_rv = self.env['account.journal'].search([
                    *self.env['account.journal']._check_company_domain(wizard.company_id),
                    ('type', 'in', ('bank', 'cash')),
                    ('code', '=', 'RV'),
                    ('id', 'in', self.available_journal_ids.ids)
                ], limit=1)

                if journal_rv:
                    wizard.journal_id = journal_rv

            elif wizard.payment_type == 'outbound':
                journal_rv = self.env['account.journal'].search([
                    *self.env['account.journal']._check_company_domain(wizard.company_id),
                    ('type', 'in', ('bank', 'cash')),
                    ('code', '=', 'PV'),
                    ('id', 'in', self.available_journal_ids.ids)
                ], limit=1)

                journal_pv = self.env['account.journal'].search([
                    ('code', '=', 'PV'),
                    ('company_id', '=', wizard.company_id.id)
                ], limit=1)
                if journal_pv:
                    wizard.journal_id = journal_pv





    @api.depends('payment_type', 'company_id', 'can_edit_wizard')
    def _compute_available_journal_ids(self):
        # 1. รันฟังก์ชันมาตรฐานของ Odoo ก่อนเพื่อให้ได้พื้นฐาน (เช่น กรอง Bank/Cash)
        super()._compute_available_journal_ids()

        for wizard in self:
            # 2. กำหนดเงื่อนไขรหัสตามประเภทการจ่าย
            code_filter = False
            if wizard.payment_type == 'inbound':
                code_filter = 'RV%'
            elif wizard.payment_type == 'outbound':
                code_filter = 'PV%'

            if code_filter:
                # 3. นำ IDs ที่ Odoo หามาได้แล้ว (จาก super) มากรองด้วย code อีกรอบ
                journals = self.env['account.journal'].search([
                    ('id', 'in', wizard.available_journal_ids.ids),
                    ('code', '=ilike', code_filter)
                ])
                # 4. เขียนทับค่ากลับไป
                wizard.available_journal_ids = journals




    @api.depends('can_edit_wizard', 'source_amount', 'source_amount_currency', 'source_currency_id', 'company_id', 'currency_id', 'payment_date')
    def _compute_amount(self):
        super()._compute_amount()
        for wizard in self:
            # ดึงข้อมูล Invoice(s) ที่กำลังถูกจ่าย
            active_moves = wizard.line_ids.mapped('move_id')
            
            # ตรวจสอบว่ามี Invoice ใบเดียวและมีค่า actual_residual_amount หรือไม่
            if len(active_moves) == 1 and active_moves.actual_residual_amount > 0:
                # กรณีจ่ายใบเดียว ให้ดึงยอดคงเหลือจริงที่เราคำนวณไว้มาใส่ทันที
                wizard.amount = active_moves.actual_residual_amount
            
            elif len(active_moves) > 1:
                # กรณีเลือกจ่ายหลายใบพร้อมกัน (Batch Payment) ให้รวมยอด actual_residual_amount ของทุกใบ
                total_actual_residual = sum(active_moves.mapped('actual_residual_amount'))
                if total_actual_residual > 0:
                    wizard.amount = total_actual_residual


    @api.depends('can_edit_wizard', 'amount', 'payment_date')
    def _compute_payment_difference(self):
        # เรียก super() เพื่อให้ Logic พื้นฐานทำงานก่อน (เผื่อมีการทำ Discount หรืออื่นๆ)
        super()._compute_payment_difference()
        
        for wizard in self:
            if wizard.can_edit_wizard and wizard.payment_date:
                # 1. ดึงยอดคงเหลือจริง (Actual Residual) จาก Invoice ที่เกี่ยวข้อง
                active_moves = wizard.line_ids.mapped('move_id')
                total_actual_residual = sum(active_moves.mapped('actual_residual_amount'))
                
                # 2. คำนวณส่วนต่างใหม่: ยอดคงเหลือจริง - ยอดที่ระบุในหน้า Wizard
                # หากจ่ายเท่ากับยอดคงเหลือจริง ผลลัพธ์จะเป็น 0.0 พอดี
                wizard.payment_difference = total_actual_residual - wizard.amount
            else:
                wizard.payment_difference = 0.0