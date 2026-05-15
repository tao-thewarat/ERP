from odoo import models, fields, api, _, Command
from odoo.exceptions import UserError, ValidationError


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    account_move_line_ids = fields.One2many('account.move.line', string="Journal Items",
        compute='_compute_get_account_move_line_ids')
    selected_move_id = fields.Many2one('account.move', string='Selected Invoices')
    vendor_id = fields.Many2one('res.partner', string='Choose Payment To')
    payment_to = fields.Char(string='Payment To')
    address = fields.Char(string='Address')
    tax_id = fields.Char(string='Tax ID')
    tax_branch = fields.Char(string='Tax Branch')
    email = fields.Char(string='E-mail')
    bank_name = fields.Many2one('res.bank', string='Bank Name')
    bank_code = fields.Char(string='Bank Code')
    branch_name = fields.Char(string='Branch Name')
    branch_code = fields.Char(string='Branch Code')
    bank_account_number = fields.Char(string='Bank Account Number')
    partner_bank_name = fields.Char(string='Recipient Bank Account Name', related='partner_bank_id.bank_id.name')
    partner_bank_branch = fields.Char(string='Recipient Bank Account Branch', related='partner_bank_id.bank_id.bank_branch_name')
    partner_bank_acc_number = fields.Char(string='Recipient Bank Account Number', related='partner_bank_id.acc_number')

    accounting_date = fields.Date(string='Accounting Date')
    je_remark = fields.Char(string='JE Remark', size=256)
    approved_by = fields.Many2one('res.users', string='Approved By')
    approved_date = fields.Datetime(string='Approved Date')
    payment_description = fields.Char('Payment Description')
    payment_date = fields.Date(string='Payment Date')

    cheque_number = fields.Char(string='Cheque no')
    
    reference_invoice_ids = fields.Many2many(
        string='Reference Invoices',
        comodel_name='account.move',
        relation='account_move_payment_reference_rel',
        column1='payment_id',
        column2='account_move_id',
        copy=False,
    )
    reference_invoice_count = fields.Integer(
        string="# Reference Invoices", compute='_compute_reference_invoices'
    )
    reference_invoices_type = fields.Selection(
        [('credit_note', 'Credit Note'), ('invoice', 'Invoice'), ('refund', 'Refund'), ('bill', 'Bill')],
        compute='_compute_reference_invoices')
    




    # เปลี่ยนมาใช้ One2many เพื่อให้คีย์ Manual เพิ่มเองได้
    payment_line_ids = fields.One2many(
        'account.payment.line', 
        'payment_id', 
        string='Payment Lines'
    )


    # เปลี่ยนมาใช้ One2many multi deduction liquidityและ ค่าธรรมเนียม  WHT  เพื่อให้คีย์ Manual เพิ่มเองได้
    counterpart_line_ids = fields.One2many(
        'account.payment.counterpart', 
        'payment_id', 
        string='Payment Counterpart'
    )



    is_foreign_currency = fields.Boolean(
        string='Is Foreign Currency',
        compute='_compute_is_foreign_currency',
        store=True,
        help="Technical field to check if the payment is in a foreign currency."
    )

    @api.depends('currency_id', 'company_currency_id')
    def _compute_is_foreign_currency(self):
        for line in self:
            # ตรวจสอบว่า ID ของสกุลเงินที่เลือก ไม่เท่ากับ ID ของสกุลเงินบริษัท
            line.is_foreign_currency = line.currency_id != line.company_currency_id

    amount = fields.Monetary(
            currency_field='currency_id', 
            compute='_compute_amount', 
            store=True, 
            readonly=False,
            string='Amount'
        )

    @api.depends('payment_line_ids.amount_to_pay', 'counterpart_line_ids.amount', 'payment_type')
    def _compute_amount(self):
        for pay in self:
            # 1. ยอดรวมจากรายการ Invoice
            invoice_total = sum(line.amount_to_pay for line in pay.payment_line_ids)
            
            # 2. ยอดรวมจากรายการ Manual (ค่าธรรมเนียม/WHT)
            manual_total = sum(line.amount for line in pay.counterpart_line_ids)
            
            if pay.payment_type == 'inbound':
                # รับเงิน: ยอด Invoice - รายการหัก (WHT/Fee เป็นบวก)
                pay.amount = invoice_total - manual_total
            else:
                # จ่ายเงิน: ยอด Invoice + รายการจ่ายเพิ่ม (Fee เป็นบวก)
                pay.amount = invoice_total + manual_total
            pay.amount = invoice_total




    @api.depends('move_id.line_ids.amount_currency', 'move_id.line_ids.debit', 'move_id.line_ids.credit')
    def _compute_amount_company_currency_signed(self):
        for payment in self:
            # 1. ค้นหาบรรทัดที่เป็นบัญชีเงินฝาก (Liquidity Line) ใน Journal Entry ที่เราสร้างใหม่
            liquidity_line = payment.move_id.line_ids.filtered(
                lambda l: l.account_id == payment.journal_id.default_account_id
            )
            
            if liquidity_line:
                # 2. ใช้ยอดสุทธิ (Net) ที่หัก Deductions แล้วมาแสดง
                # โดยใช้ค่า balance (debit - credit) เพื่อให้ได้เครื่องหมาย +/- ที่ถูกต้องตามประเภท Payment
                payment.amount_company_currency_signed = liquidity_line[0].balance
            else:
                # กรณีที่ยังไม่มี move_id (Draft) ให้ใช้ Logic มาตรฐานสำรองไว้
                super(AccountPayment, payment)._compute_amount_company_currency_signed()

    def action_post(self):
        for pay in self:
            # 1. เช็คว่ามีการใช้ Logic พิเศษของเราหรือไม่
            if not pay.payment_line_ids and not pay.counterpart_line_ids:
                return super(AccountPayment, pay).action_post()

            # เปลี่ยนจาก List เป็น Dict เพื่อการจัดกลุ่ม: { account_id: {vals} }
            grouped_data = {}

            # --- 2. รวบรวมยอดจาก Invoice (จัดกลุ่มตาม Account) ---
            for line in pay.payment_line_ids:
                inv_line = line.move_id.line_ids.filtered(
                    lambda l: l.account_id.account_type in ('asset_receivable', 'liability_payable')
                )
                
                account = inv_line[0].account_id if inv_line else (
                    pay.partner_id.property_account_receivable_id 
                    if pay.payment_type == 'inbound' else pay.partner_id.property_account_payable_id
                )
                acc_id = account.id
                seq = inv_line[0].sequence if inv_line else 100

                if acc_id not in grouped_data:
                    grouped_data[acc_id] = {
                        'sequence': seq,
                        'account_id': acc_id,
                        'name': f"{pay.name}: Grouped Invoices", # ชื่อบรรทัดกรณีรวมกลุ่ม
                        'debit': 0.0,
                        'credit': 0.0,
                        'amount_curr': 0.0,
                    }
                
                # รวมยอด (Inbound: Credit | Outbound: Debit)
                if pay.payment_type == 'inbound':
                    grouped_data[acc_id]['credit'] += line.total_company_currency
                else:
                    grouped_data[acc_id]['debit'] += line.total_company_currency
                
                grouped_data[acc_id]['amount_curr'] += line.amount_to_pay

            # --- 3. รวบรวมยอด Deduct/Manual (จัดกลุ่มตาม Account) ---
            for manual in pay.counterpart_line_ids:
                acc_id = manual.account_id.id
                if acc_id not in grouped_data:
                    grouped_data[acc_id] = {
                        'sequence': 500, # Sequence พื้นฐานสำหรับ Deduct
                        'account_id': acc_id,
                        'name': manual.name,
                        'debit': 0.0,
                        'credit': 0.0,
                        'amount_curr': 0.0,
                        'analytic_distribution': manual.analytic_distribution,
                        # --- เพิ่มตรงนี้ ---
                        'wht_tax_id': manual.wht_tax_id.id if manual.wht_tax_id else False,
                        'tax_base_amount': manual.tax_base_amount if hasattr(manual, 'tax_base_amount') else 0.0,
                    }
                
                amt_thb = abs(manual.amount)
                amt_fcy = abs(manual.amount_currency or manual.amount)

                if pay.payment_type == 'outbound':
                    grouped_data[acc_id]['debit'] += 0.0
                    grouped_data[acc_id]['credit'] += amt_thb
                else:
                    grouped_data[acc_id]['debit'] += amt_thb
                    grouped_data[acc_id]['credit'] += 0.0
                
                grouped_data[acc_id]['amount_curr'] += amt_fcy

            # --- 4. แปลงจาก Dictionary กลับเป็น List และทำการ Sorting ---
            final_line_list = list(grouped_data.values())
            if pay.payment_type == 'inbound':
                final_line_list.sort(key=lambda x: (x['sequence'], -x['debit']))
            else:
                final_line_list.sort(key=lambda x: (x['sequence'], -x['credit']))

            # --- 5. ฟังก์ชันช่วยเตรียมข้อมูล Move Line (เหมือนเดิม) ---
            def _prepare_vals(acc_id, name, deb, cre, fcy_amt, sequence=0, analytic=False, wht_tax_id=False, tax_base=0.0):
                corrected_fcy = 0.0
                if fcy_amt != 0:
                    if deb > 0: corrected_fcy = abs(fcy_amt)
                    elif cre > 0: corrected_fcy = -abs(fcy_amt)
                
                if pay.currency_id == pay.company_id.currency_id:
                    corrected_fcy = deb - cre

                return (0, 0, {
                    'sequence': sequence,
                    'name': name,
                    'account_id': acc_id,
                    'partner_id': pay.partner_id.id,
                    'debit': deb,
                    'credit': cre,
                    'amount_currency': corrected_fcy,
                    'currency_id': pay.currency_id.id,
                    'analytic_distribution': analytic,
                    # --- เพิ่มฟิลด์ภาษีตรงนี้ ---
                    'wht_tax_id': wht_tax_id,
                    'tax_base_amount': tax_base,
                })

            # --- 6. สร้างรายการธนาคาร (Liquidity Line) ---
            new_move_lines = []
            total_fwd_thb = sum(line.total_company_fwd_currency for line in pay.payment_line_ids)
            manual_net = sum(m.amount for m in pay.counterpart_line_ids)
            bank_thb = total_fwd_thb - manual_net if pay.payment_type == 'inbound' else total_fwd_thb - manual_net
            
            new_move_lines.append(_prepare_vals(
                pay.journal_id.default_account_id.id, pay.name, 
                bank_thb if pay.payment_type == 'inbound' else 0.0,
                0.0 if pay.payment_type == 'inbound' else bank_thb,
                pay.amount, sequence=0
            ))

            # เพิ่มรายการที่จัดกลุ่มและเรียงแล้ว
            for vals in final_line_list:
                new_move_lines.append(_prepare_vals(
                    vals['account_id'], vals['name'], 
                    vals['debit'], vals['credit'], vals['amount_curr'], 
                    sequence=vals['sequence'],
                    analytic=vals.get('analytic_distribution'),
                    # --- ส่งค่าภาษีที่ดึงมาจาก grouped_data ---
                    wht_tax_id=vals.get('wht_tax_id'),
                    tax_base=vals.get('tax_base_amount', 0.0)
                ))

            # --- 7. Gain/Loss (Sequence 999) ---
            total_gl = sum(line.exchange_gain_loss for line in pay.payment_line_ids)
            if not pay.company_id.currency_id.is_zero(total_gl):
                gl_acc = pay.company_id.income_currency_exchange_account_id if total_gl > 0 else pay.company_id.expense_currency_exchange_account_id
                gl_deb = abs(total_gl) if (pay.payment_type == 'inbound' and total_gl < 0) or (pay.payment_type == 'outbound' and total_gl > 0) else 0.0
                gl_cre = abs(total_gl) if (pay.payment_type == 'inbound' and total_gl > 0) or (pay.payment_type == 'outbound' and total_gl < 0) else 0.0
                new_move_lines.append(_prepare_vals(gl_acc.id, _('Exchange Difference'), gl_deb, gl_cre, 0.0, sequence=999))

            # --- 8. Rounding ---
            total_debit = sum(l[2]['debit'] for l in new_move_lines)
            total_credit = sum(l[2]['credit'] for l in new_move_lines)
            diff = total_debit - total_credit
            if not pay.company_id.currency_id.is_zero(diff):
                if diff > 0: new_move_lines[0][2]['credit'] += abs(diff)
                else: new_move_lines[0][2]['debit'] += abs(diff)

            # --- 9. บันทึก ---
            pay.move_id.line_ids.unlink()
            pay.move_id.write({'line_ids': new_move_lines})

            if not (pay.ref and pay.name in pay.ref):
                pay.ref = f"{pay.ref} [{pay.name}]" if pay.ref else pay.name
            
            # 10. Post มาตรฐาน
            super(AccountPayment, pay).action_post()
            
            # --- 11. Reconcile ---
            # หมายเหตุ: เมื่อมีการจัดกลุ่ม (Group) บรรทัดจ่ายเงินจะเหลือบรรทัดเดียวต่อ 1 บัญชี
            # ระบบจะ Reconcile บรรทัดนั้นเข้ากับทุุก Invoice ที่ใช้บัญชีเดียวกันนี้
            for acc_id in grouped_data.keys():
                invoice_lines = pay.payment_line_ids.mapped('move_id.line_ids').filtered(
                    lambda l: l.account_id.id == acc_id and l.account_id.reconcile and not l.reconciled
                )
                payment_line = pay.move_id.line_ids.filtered(
                    lambda l: l.account_id.id == acc_id and not l.reconciled
                )
                if invoice_lines and payment_line:
                    (invoice_lines + payment_line).reconcile()

        return True


    #Thai Localize
    cash_moves = fields.One2many('account.cash.move', 'payment_id', string='Cash',)
    
    @api.onchange('bank_name')
    def _onchange_bank_id(self):
        for rec in self:
            if rec.bank_name:
                partner_bank = self.env['res.partner.bank'].search([('bank_id', '=', rec.bank_name.id), ('partner_id', '=', rec.vendor_id.id)], limit=1)
                rec.bank_code = rec.bank_name.bank_code
                rec.branch_code = rec.bank_name.bank_code
                rec.branch_name = rec.bank_name.bank_branch_name
                rec.bank_account_number = partner_bank.acc_number if partner_bank else ''


    @api.depends('journal_id', 'partner_id', 'company_id', 'payment_type')
    def _compute_available_partner_bank_ids(self):
        # 1. เรียก super() เพื่อให้ Odoo ทำงานตามมาตรฐานก่อน (พวก Outbound หรือ Transfer)
        super()._compute_available_partner_bank_ids()

        for pay in self:
            # 2. ตรวจสอบเงื่อนไข: เป็นการรับเงิน (Inbound) และเลือก Journal ไว้แล้ว
            if pay.payment_type == 'inbound' and pay.journal_id:
                # 3. ตรวจสอบว่าใน Journal มีการระบุบัญชีที่อนุญาตไว้หรือไม่
                if pay.journal_id.allowed_bank_account_ids:
                    # ใช้บัญชีที่กำหนดไว้ใน Many2many ของ Journal
                    pay.available_partner_bank_ids = pay.journal_id.allowed_bank_account_ids
                elif pay.journal_id.bank_account_id:
                    # Fallback: ถ้า Many2many ว่าง แต่มี Many2one (bank_account_id) ให้ใช้ค่านั้น
                    pay.available_partner_bank_ids = pay.journal_id.bank_account_id




    @api.onchange('partner_bank_id', 'journal_id', 'payment_type')
    def _onchange_partner_bank_id_switch_account(self):
        """
        เมื่อมีการเปลี่ยนบัญชีธนาคาร ให้ไปดึง GL Account ที่ผูกไว้มาใช้งาน
        """
        for pay in self:
            # ตรวจสอบว่ามีบัญชีธนาคารที่เลือก และมีการผูกผังบัญชีไว้หรือไม่
            if pay.partner_bank_id and pay.partner_bank_id.linked_account_id:
                # สลับบัญชีที่ใช้บันทึกรายการ (Destination Account)
                pay.destination_account_id = pay.partner_bank_id.linked_account_id
            else:
                # หากไม่มีการผูกไว้ ให้กลับไปใช้ค่า Default ตามมาตรฐาน Odoo
                # โดยปกติ Odoo จะคำนวณจาก Journal หรือ Partner
                if pay.partner_id:
                    pay._compute_destination_account_id()

    def _get_shared_move_line_vals(self, debit, credit, amount_currency, move_id):
        """
        Override เพื่อให้มั่นใจว่าตอนสร้าง Journal Entry (Account Move Line) 
        จะใช้บัญชีที่ถูกต้องจาก partner_bank_id
        """
        res = super()._get_shared_move_line_vals(debit, credit, amount_currency, move_id)
        
        # หากมีการระบุผังบัญชีที่ตัวธนาคาร ให้ใช้ค่านั้นแทนค่าเริ่มต้น
        if self.partner_bank_id and self.partner_bank_id.linked_account_id:
            res['account_id'] = self.partner_bank_id.linked_account_id.id
            
        return res











    @api.depends('reference_invoice_ids')
    def _compute_reference_invoices(self):
        for rec in self:
            rec.reference_invoice_count = len(rec.reference_invoice_ids)
            if rec.reference_invoice_count == 1:
                move_type = rec.reference_invoice_ids.move_type
                rec.reference_invoices_type = (
                    'credit_note' if move_type == 'out_refund' else
                    'refund' if move_type == 'in_refund' else
                    'bill' if move_type == 'in_invoice' else
                    'invoice'
                )
            else:
                rec.reference_invoices_type = 'invoice'

    def button_open_invoices(self):
        action = super().button_open_invoices()
        action.update({
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.reconciled_invoice_ids.ids)],
        })
        return action

    def button_open_bills(self):
        action = super().button_open_bills()
        action.update({
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.reconciled_bill_ids.ids)],
        })
        return action

    def button_open_ref_invoices(self):
        self.ensure_one()

        action = {
            'name': _("Reference Invoices"),
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'context': {'create': False},
        }

        if len(self.reference_invoice_ids) == 1:
            action.update({
                'view_mode': 'list,form',
                'res_id': self.reference_invoice_ids.id,
                'domain': [('id', 'in', self.reference_invoice_ids.ids)],
            })
        else:
            action.update({
                'view_mode': 'list,form',
                'domain': [('id', 'in', self.reference_invoice_ids.ids)],
            })

        return action

    @api.depends('move_id')
    def _compute_get_account_move_line_ids(self):
        for rec in self:
            rec.account_move_line_ids = rec.move_id.line_ids
            rec.account_move_line_ids.write({'cheque_number': rec.cheque_number})

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        if self.partner_id:
            self.vendor_id = self.partner_id
        else:
            self.vendor_id = False
    
    @api.onchange('vendor_id')
    def _onchange_vendor_id(self):
        vendor = self.vendor_id
        if vendor:
            address = ''
            if vendor.street:
                address = f"{address} {vendor.street}"
            if vendor.street2:
                address = f"{address} {vendor.street2}"
            if vendor.city:
                address = f"{address} {vendor.city}"
            if vendor.state_id:
                address = f"{address} {vendor.state_id.name}"
            if vendor.zip:
                address = f"{address} {vendor.zip}"
                
            self.payment_to = vendor.name
            self.address = address
            self.tax_id = vendor.vat
            self.tax_branch = vendor.branch
            self.email = vendor.email
            
            if vendor.bank_ids:
                bank = vendor.bank_ids[0]
                self.bank_name = bank.bank_id.id
                self.bank_code = bank.bank_id.bank_code
                self.branch_name = bank.bank_id.bank_branch_name
                self.branch_code = bank.bank_id.bank_code
                self.bank_account_number = bank.acc_number

    @api.model
    def _get_trigger_fields_to_synchronize(self):
        return (
            *super()._get_trigger_fields_to_synchronize(),
            'je_remark',
            'payment_method_line_id',
            'payment_account_id',
        )
    

    # # def _synchronize_to_moves(self, changed_fields):
    # #     if self._context.get('skip_account_move_synchronization'):
    # #         return

    # #     # กำหนดฟิลด์ที่เราต้องการให้เกิดการ Sync
    # #     if not any(field in changed_fields for field in ['amount', 'payment_type', 'journal_id', 'custom_outstanding_account_id']):
    # #         return super()._synchronize_to_moves(changed_fields)

    # #     for pay in self:
    # #         if pay.move_id:
    # #             # ดึงค่าพื้นฐานที่ Odoo คำนวณมาให้ (ซึ่งมักจะมีปัญหาตรง account_id)
    # #             line_vals_list = pay._prepare_move_line_default_vals()
    # #             custom_outstanding_account_id = False
    # #             if pay.partner_bank_id:
    # #                 custom_outstanding_account_id= pay.partner_bank_id.linked_account_id
    # #             # แก้ไข account_id ในทุกๆ line ที่ Odoo เตรียมจะสร้าง/อัปเดต
    # #             # หากมีการกำหนด custom_outstanding_account_id ไว้
    # #             if custom_outstanding_account_id:
    # #                 for line_vals in line_vals_list:
    # #                     # ตรวจสอบว่าเป็นบรรทัดฝั่งเงินสด/เงินโอน (ไม่ใช่ฝั่งลูกหนี้/เจ้าหนี้)
    # #                     # โดยเช็คจากบัญชีเดิมที่ Odoo เลือกมาให้ (outstanding_account_id)
    # #                     if line_vals.get('account_id') == pay.outstanding_account_id.id:
    # #                         line_vals['account_id'] = custom_outstanding_account_id.id

    # #             # เตรียม Command สำหรับการ Update move_id.line_ids
    # #             line_command = []
    # #             liquidity_lines = pay.move_id.line_ids.filtered(lambda l: l.account_id == pay.outstanding_account_id)
                
    # #             # ปัญหาอยู่ที่ตรงนี้: ถ้ามีหลายบรรทัด ต้องจัดการให้ครบ
    # #             # วิธีที่ปลอดภัยที่สุดคือการลบแล้วสร้างใหม่ใน Move (หรือ Update ทีละ ID)
                
    # #             # ตัวอย่างการ Update แบบทีละบรรทัดเพื่อเลี่ยง Singleton Error
    # #             idx = 0
    # #             for line in liquidity_lines:
    # #                 if idx < len(line_vals_list):
    # #                     line_command.append(Command.update(line.id, line_vals_list[idx]))
    # #                 idx += 1
                    
    # #             # ถ้ามีค่าที่เหลือใน line_vals_list แต่ไม่มี line ให้ update ก็ให้สร้างใหม่
    # #             while idx < len(line_vals_list):
    # #                 line_command.append(Command.create(line_vals_list[idx]))
    # #                 idx += 1

    # #             # สั่ง Write ลงไปที่ Move ทีเดียว
    # #             pay.move_id.with_context(skip_account_move_synchronization=True).write({
    # #                 'line_ids': line_command
    # #             })
            
    # #     return super()._synchronize_to_moves(changed_fields)

    # # # # def _synchronize_to_moves(self, changed_fields):
    # # # #     super()._synchronize_to_moves(changed_fields)
    # # # #     if self._context.get('skip_account_move_synchronization'):
    # # # #         return
        
    # # # #     if any(field_name == 'je_remark' for field_name in changed_fields):
    # # # #         for pay in self.with_context(skip_account_move_synchronization=True):
    # # # #             pay.move_id\
    # # # #                 .with_context(skip_invoice_sync=True)\
    # # # #                 .write({
    # # # #                     'je_remark': pay.je_remark
    # # # #                 })


    def _check_fund_balance_after_payment(self, fund):
        """
        ตรวจสอบยอดเงินคงเหลือในกองทุนเงินสดย่อยและแจ้งเตือนเมื่อเงินต่ำกว่าเกณฑ์
        :param fund: recordset ของ account.petty.fund
        """
        # 1. ดึงยอดคงเหลือปัจจุบัน (แนะนำให้ใช้ Method ที่คำนวณยอดสุทธิในโมเดล Fund)
        # หากยังไม่มีเมธอดนี้ ควรสร้างไว้เพื่อให้เรียกใช้ซ้ำได้ง่าย
        current_balance = fund.balance  # สมมติว่าเป็น Computed field หรือเมธอดใน Fund

        # 2. ตรวจสอบว่าเงินต่ำกว่าเกณฑ์ขั้นต่ำ (Minimum Amount) หรือไม่
        if current_balance < fund.min_amount:
            
            # 3. สร้างข้อความแจ้งเตือน (Notification Message)
            message_body = _(
                "<strong>Warning: Low Petty Cash Fund Balance!</strong><br/>"
                "The fund <b>%s</b> is now below its minimum requirement.<br/>"
                "<ul>"
                "<li>Current Balance: %s %s</li>"
                "<li>Minimum Required: %s %s</li>"
                "</ul>"
                "Please consider replenishing the fund."
            ) % (
                fund.name,
                "{:,.2f}".format(current_balance), fund.currency_id.symbol,
                "{:,.2f}".format(fund.min_amount), fund.currency_id.symbol
            )

            # 4. ส่งข้อความลงใน Chatter ของกองทุน (Traceability)
            fund.message_post(
                body=message_body,
                subtype_xmlid='mail.mt_note',
                message_type='notification'
            )

            # 5. สร้าง Activity (To-do) ให้กับ Custodian หรือผู้ดูแลกองทุน (Proactive Task)
            # เพื่อให้มั่นใจว่าจะมีคนมาจัดการเติมเงินแน่นอน
            if fund.employee_id: # สมมติว่ามีฟิลด์เก็บชื่อผู้ดูแล
                fund.activity_schedule(
                    'mail.mail_activity_data_todo',
                    user_id=fund.employee_id.id,
                    summary=_("Replenish Petty Cash Fund: %s") % fund.name,
                    note=_("The fund balance is low (%s). Please process replenishment.") % "{:,.2f}".format(current_balance)
                )


    def _handle_partial_payment(self, acc_payment_register):
        paid_ar = []
        partial_ar = []
        
        # Get the ID of the last payment in the register
        deduction_payment_id = acc_payment_register[-1].id

        for payment_line in acc_payment_register.line_ids.sorted(key=lambda d: d.id, reverse=True):
            found_match = False

            i = len(payment_line.move_id.line_ids) - 1
            debit_move_id = payment_line.move_id.line_ids[i].id

            # Filter deduction data based on the last payment ID
            deductions_data = acc_payment_register.deduction_ids.filtered_domain([('payment_id','=',deduction_payment_id)])

            # Process deductions in reverse order
            for deduction in deductions_data.sorted(key=lambda d: d.ids, reverse=True):

                if deduction.selected_move_id == payment_line.move_id:
                    amount_vals = max(
                        0,
                        abs(payment_line.move_id.line_ids[i].balance) - deduction.amount,
                    )
                    partial_ar.append(
                        (payment_line.move_id, amount_vals, debit_move_id)
                    )
                    found_match = True
                    break

            if not found_match:
                amount_vals = abs(payment_line.move_id.line_ids[i].balance)
                paid_ar.append((payment_line.move_id, amount_vals, debit_move_id))        
        
        if paid_ar:
            unique_partial_ids = set()
            vals_list = []

            for move_id, _, credit_id in paid_ar:
                unique_partial_ids.add(credit_id)

            for move_id, _, _ in paid_ar:
                vals = {
                    "exchange_move_id": None,
                    "partial_reconcile_ids": [(4, id) for id in unique_partial_ids],
                    "reconciled_line_ids": [
                        (4, move_id.id)
                    ],  # add the move_id to reconciled line ids
                }
                vals_list.append(vals)

            # Create full reconciliations
            self.env["account.full.reconcile"].create(
                vals_list
            )

        domain = [
            ('parent_state', '=', 'posted'),
            ('account_type', 'in', self._get_valid_payment_account_types()),
            ('reconciled', '=', False),
        ]

        # Process accounts receivable for paid amounts
        for line in paid_ar:
            move_line_id = self.reference_invoice_ids.browse(line[0].id).line_ids.filtered_domain(domain)
            
            payment_lines = self.line_ids.filtered_domain(domain)
            
            # Combine payment lines with the move line and reconcile them
            (
                payment_lines + move_line_id
            ).filtered_domain([
                ('account_id', 'in', self.line_ids.account_id.ids),
                ('reconciled', '=', False)
            ]).reconcile()

        # Process accounts receivable for partial payments
        for line in partial_ar:
            move_line_id = self.reference_invoice_ids.browse(line[0].id).line_ids.filtered_domain(domain)
            
            payment_lines = self.line_ids.filtered_domain(domain)

            # Determine the amount based on partner type
            amount = -line[1] if self.partner_type == 'customer' else line[1]

            # Update amount_residual for multiple partial payments
            if len(partial_ar) > 1:
                for payment_line in payment_lines:
                    payment_line.amount_residual = amount
                    payment_line.amount_residual_currency = amount

            # Concatenate payment_lines with move_line_id and filter again for reconciliation
            lines_to_reconcile = (payment_lines + move_line_id).filtered_domain([
                ('account_id', 'in', self.line_ids.account_id.ids),
                ('reconciled', '=', False)
            ])

            if lines_to_reconcile:
                lines_to_reconcile.reconcile()

    def _synchronize_from_moves(self, changed_fields):
        ''' Update the account.payment regarding its related account.move.
        Also, check both models are still consistent.
        :param changed_fields: A set containing all modified fields on account.move.
        '''
        if self._context.get('skip_account_move_synchronization'):
            return

        for pay in self.with_context(skip_account_move_synchronization=True):

            # After the migration to 14.0, the journal entry could be shared between the account.payment and the
            # account.bank.statement.line. In that case, the synchronization will only be made with the statement line.
            if pay.move_id.statement_line_id:
                continue

            move = pay.move_id
            move_vals_to_write = {}
            payment_vals_to_write = {}

            if 'journal_id' in changed_fields:
                if pay.journal_id.type not in ('bank', 'cash'):
                    raise UserError(_("A payment must always belongs to a bank or cash journal."))
            # เพราะต้องการรับเงิน/หน้าตรงได้ (คู่บัญชีไม่มี AR/AP)
            if 'line_ids' in changed_fields and pay.journal_id.type not in ('bank', 'cash'):
                all_lines = move.line_ids
                liquidity_lines, counterpart_lines, writeoff_lines = pay._seek_for_lines()

                if len(liquidity_lines) != 1:
                    raise UserError(_(
                        "Journal Entry %s is not valid. In order to proceed, the journal items must "
                        "include one and only one outstanding payments/receipts account.",
                        move.display_name,
                    ))

                if len(counterpart_lines) != 1:
                    raise UserError(_(
                        "Journal Entry %s is not valid. In order to proceed, the journal items must "
                        "include one and only one receivable/payable account (with an exception of "
                        "internal transfers).",
                        move.display_name,
                    ))

                if any(line.currency_id != all_lines[0].currency_id for line in all_lines):
                    raise UserError(_(
                        "Journal Entry %s is not valid. In order to proceed, the journal items must "
                        "share the same currency.",
                        move.display_name,
                    ))

                if any(line.partner_id != all_lines[0].partner_id for line in all_lines):
                    raise UserError(_(
                        "Journal Entry %s is not valid. In order to proceed, the journal items must "
                        "share the same partner.",
                        move.display_name,
                    ))

                if counterpart_lines.account_id.account_type == 'asset_receivable':
                    partner_type = 'customer'
                else:
                    partner_type = 'supplier'

                liquidity_amount = liquidity_lines.amount_currency

                move_vals_to_write.update({
                    'currency_id': liquidity_lines.currency_id.id,
                    'partner_id': liquidity_lines.partner_id.id,
                })
                payment_vals_to_write.update({
                    'amount': abs(liquidity_amount),
                    'partner_type': partner_type,
                    'currency_id': liquidity_lines.currency_id.id,
                    'destination_account_id': counterpart_lines.account_id.id,
                    'partner_id': liquidity_lines.partner_id.id,
                })
                if liquidity_amount > 0.0:
                    payment_vals_to_write.update({'payment_type': 'inbound'})
                elif liquidity_amount < 0.0:
                    payment_vals_to_write.update({'payment_type': 'outbound'})

            move.write(move._cleanup_write_orm_values(move, move_vals_to_write))
            pay.write(move._cleanup_write_orm_values(pay, payment_vals_to_write))
    
    def _check_valid_period(self, vals):
        if 'date' in vals:
            company_id = vals['company_id'] if 'company_id' in vals else self.company_id.id or self.env.company.id
            period = (
                self.env['sh.account.period']
                .search(
                    [
                        ('date_start', '<=', vals['date']),
                        ('date_end', '>=', vals['date']),
                        ('company_id', '=', company_id),
                        ('special', '=', False)
                    ],
                    limit=1,
                )
            )

            if not period:
                raise ValidationError(_('Please establish a new fiscal year and period promptly.'))

    
    def create(self, vals):
        self._check_valid_period(vals)
        return super().create(vals)
    
    def write(self, vals):
        self._check_valid_period(vals)
        return super().write(vals)

    def _get_analytic_distribution(self):
        for rec in self:
            analytic_distribution = {}

            origin_moves = (
                rec.reconciled_invoice_ids
                if rec.payment_type == 'inbound'
                else rec.reconciled_bill_ids
            ) or rec.reference_invoice_ids

            for move_line in origin_moves.line_ids:
                if move_line.analytic_distribution:
                    for (
                        analytic_key,
                        analytic_value,
                    ) in move_line.analytic_distribution.items():
                        analytic_distribution[analytic_key] = (
                            analytic_distribution.get(analytic_key, 0.0)
                            + analytic_value
                        )

            return analytic_distribution



    def _prepare_move_line_default_vals(self, write_off_line_vals=None, **kwargs):
        # Your custom logic here
        res = super()._prepare_move_line_default_vals(write_off_line_vals=write_off_line_vals, **kwargs)
        
        # แก้ไขปัญหา ValueError: Expected singleton
        # โดยการตรวจสอบว่าบรรทัดไหนที่เป็น write-off และดึงค่าให้ถูกต้อง
        writeoff_lines = self.move_id.line_ids.filtered(
            lambda line: line.account_id not in (self.journal_id.default_account_id, self.destination_account_id)
        )
        
        # หากมีหลายบรรทัด ให้วนลูปจัดการแต่ละรายการแทนการเรียกตรงๆ
        for line_vals in res:
            # ค้นหาคู่ของ move_line ที่ตรงกับข้อมูลที่กำลังเตรียม
            # ใน Odoo 17 เราต้องมั่นใจว่าเราส่ง analytic_distribution ไปในทุกบรรทัดที่เหมาะสม
            if line_vals.get('account_id') and line_vals['account_id'] not in (self.journal_id.default_account_id.id, self.destination_account_id.id):
                # พยายามหา analytic จาก counterpart_line_ids ที่เรามี
                matching_deduct = self.counterpart_line_ids.filtered(lambda m: m.account_id.id == line_vals['account_id'])
                if matching_deduct:
                    # ใช้ค่าจากบรรทัดแรกที่เจอ หรือวนลูปตาม index หากจำเป็น
                    line_vals['analytic_distribution'] = matching_deduct[0].analytic_distribution
        
        return res
    # #     return lines

    @api.onchange('payment_method_line_id')
    def _onchange_payment_method_line_id(self):
        for rec in self:
            rec.outstanding_account_id = rec.payment_method_line_id.payment_account_id
