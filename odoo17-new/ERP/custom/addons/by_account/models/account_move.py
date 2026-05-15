import logging
from datetime import datetime ,date
from dateutil.relativedelta import relativedelta
from contextlib import contextmanager  # ต้องมีตัวนี้
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from dateutil.relativedelta import relativedelta # แนะนำให้ใช้ตัวนี้แทน timedelta สำหรับการบวกเดือน
import calendar
_logger = logging.getLogger(__name__)


class AccountMove(models.Model):
    _inherit = 'account.move'


    BILLS = ('bills', 'Bills')
    DEBIT_NOTES = ('debit_notes', 'Debit Notes')
    AP_DOWN_PAYMENT_INVOICE = ('ap_down_payment_invoice', 'A/P Down Payment Invoice')
    AP_CREDIT_NOTE = ('ap_credit_note', 'A/P Credit Note')
    INVOICE = ('invoice', 'Invoice')
    CREDIT_NOTE= ('credit_note','Credit Note')
    CHOICE_INVOICE_TYPE_AVAILABLE = {
        "in_invoice": [BILLS, DEBIT_NOTES, AP_DOWN_PAYMENT_INVOICE],
        "in_refund": [AP_CREDIT_NOTE],
        "out_invoice": [INVOICE],
        "out_refund": [CREDIT_NOTE],
    }
    CHOICE_INVOICE_TYPE = [
        BILLS, DEBIT_NOTES, AP_DOWN_PAYMENT_INVOICE, AP_CREDIT_NOTE, INVOICE,CREDIT_NOTE
    ]

    bill_no = fields.Char(string='Bill No.', size=64 ,default='/')
    oversea_no = fields.Char(string='Invoice Oversea No.', size=64 ,default='/')


    invoice_type = fields.Selection(selection=CHOICE_INVOICE_TYPE, string='Invoice Type', required=True, default=BILLS[0])
    is_hide_invoice_type = fields.Boolean(compute='_compute_show_invoice_type', store=False)

    invoice_type_in_invoice = fields.Selection(
        selection=CHOICE_INVOICE_TYPE_AVAILABLE['in_invoice'], 
        default=lambda self: self._get_default_invoice_type_by_action('in_invoice'),
        required=True,
        store=False)
    invoice_type_in_refund = fields.Selection(
        selection=CHOICE_INVOICE_TYPE_AVAILABLE['in_refund'],
        default=lambda self: self._get_default_invoice_type_by_action('in_refund'),
        required=True,
        store=False)
    invoice_type_out_invoice = fields.Selection(
        selection=CHOICE_INVOICE_TYPE_AVAILABLE['out_invoice'],
        default=lambda self: self._get_default_invoice_type_by_action('out_invoice'),
        required=True,
        store=False)
    invoice_type_out_refund = fields.Selection(
        selection=CHOICE_INVOICE_TYPE_AVAILABLE['out_refund'], 
        default=lambda self: self._get_default_invoice_type_by_action('out_refund'), 
        required=True,
        store=False)

    je_remark = fields.Char(string='JE Remark', size=256)
    refund_bill_date_ref = fields.Date(string='Bill Date Ref.')
    refund_bill_amount_ref = fields.Monetary(string='Bill Amount Ref.')
    refund_remark_reason = fields.Char(string='Remark Reason')
    total_wht_amount = fields.Monetary(string='WHT Amount', compute='_compute_totals', store=False, readonly=True)

    # JIRA: HE-1207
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

    journal_type = fields.Char(string='Temp journal type for calculation', compute='_compute_journal_type')
    info_for_billing = fields.Many2one(
        comodel_name="account.info.for.billing",
        string="Info for Billing"
    )

    manual_reversed = fields.Boolean(string="Manual Reversed", readonly=True, default=False, copy=False)
    reversed_uid = fields.Many2one('res.users', string='Reversed User ID', copy=False, help="User who commanded the reversal on this record.")
    auto_reverse = fields.Boolean(string='Auto Reverse', default=False, copy=False)
    has_been_auto_reversed = fields.Boolean(readonly=True, default=False, copy=False)
    reverse_journal_id = fields.Many2one('account.journal', string='Journal', copy=False)
    reversal_date = fields.Date(string='Reversal Date', copy=False)
    reference_payment_ids = fields.Many2many(
        string='Reference Payments',
        comodel_name='account.payment',
        relation='account_move_payment_reference_rel',
        column1='account_move_id',
        column2='payment_id',
        copy=False,
    )
    reference_payment_count = fields.Integer(
        string="# Reference Payments", compute='_compute_reference_payment_count'
    )

    date = fields.Date(string='Accounting Date')


    # # # # # Internal 
    contact_person = fields.Char( string='Contact name')
    contact_phone = fields.Char( string='Phone')
    contact_email = fields.Char( string='Email')

    delivery_condition_id = fields.Many2one(
        "delivery.term",
        string="Delivery Terms",
        help="Specify delivery terms or conditions for this order"
    )
    delivery_freight_id = fields.Many2one(
        "delivery.freight",
        string="Freight Terms",
        help="Specify delivery terms or conditions for this order"
    )
    # delivery_condition = fields.Text(
    #     string="Delivery Condition",
    #     help="Specify delivery terms or conditions for this order"
    # )


    total = fields.Monetary(
        string='Base total',
        compute='_compute_amount', store=True, readonly=True,
        tracking=True,
    )

    discount_amount = fields.Monetary(
        string='Discount',
        compute='_compute_amount', store=True, readonly=True,
        tracking=True,
    )



    actual_paid_amount = fields.Monetary(
        string='Actual Paid (Confirmed)',
        compute='_compute_actual_outstanding',
        currency_field='company_currency_id',
        store=True,
        help="ยอดเงินที่จ่ายชำระแล้วจริงจากหน้า Payment (รวม Deductions)"
    )
    
    actual_residual_amount = fields.Monetary(
        string='Actual Residual',
        compute='_compute_actual_outstanding',
        currency_field='company_currency_id',
        store=True,
        help="ยอดหนี้คงเหลือที่แท้จริงหลังจากหักการจ่ายชำระ"
    )

    ###############################################################################################################

    @api.onchange('invoice_date', 'partner_id')
    def _onchange_billing_schedule_due_date(self):
        """ คำนวณวัน Due Date ตามตาราง Billing Schedule ที่ปรับปรุงใหม่ """
        for move in self:
            # ตรวจสอบเงื่อนไขเบื้องต้น: เป็น Vendor Bill, มี Partner, มี Billing Schedule และมี Invoice Date
            if move.move_type == 'in_invoice' and move.partner_id.billing_schedule_id and move.invoice_date:
                
                # 1. ดึงเดือนของ Invoice (1-12)
                inv_month = str(move.invoice_date.month)
                
                # 2. ค้นหา Rule จากตาราง Billing Schedule Line ที่ตรงกับเดือนของบิล
                rule = move.partner_id.billing_schedule_id.line_ids.filtered(lambda l: l.invoice_month == inv_month)[:1]
                
                if rule:
                    # 3. คำนวณเดือนเป้าหมาย (Target Month) โดยใช้ Offset
                    # เช่น บิล ม.ค. (Month 1) + Offset 1 = ก.พ. (Month 2)
                    target_date = move.invoice_date + relativedelta(months=rule.submit_month_offset or 1)
                    year = target_date.year
                    month = target_date.month
                    
                    # 4. กำหนดวันนัดชำระ (Due Date) ตามเงื่อนไขในตาราง
                    if rule.is_last_day:
                        # หาวันสุดท้ายของเดือนเป้าหมาย (รองรับ ก.พ. 28/29 วันอัตโนมัติ)
                        last_day = calendar.monthrange(year, month)[1]
                        move.invoice_date_due = date(year, month, last_day)
                        move.je_remark = str(date(year, month, last_day))
                    elif rule.payment_day:
                        # ตรวจสอบกรณีระบุวันที่เกินจำนวนวันในเดือนนั้นๆ
                        max_day = calendar.monthrange(year, month)[1]
                        actual_day = min(rule.payment_day, max_day)
                        move.invoice_date_due = date(year, month, actual_day)
                        move.je_remark = str(date(year, month, actual_day))
    ################################################################################################################

    @api.depends('state','reference_payment_ids', 'reference_payment_ids.state')
    def _compute_actual_outstanding(self):
        for move in self:
            # ค้นหา payment_line_ids ที่อ้างอิงถึง account.move ใบนี้
            # และตรวจสอบว่า payment หลักต้องสถานะ 'posted' เท่านั้น
            payment_lines = self.env['account.payment.line'].search([
                ('move_id', '=', move.id),
                ('payment_id.state', '=', 'posted')
            ])
            
            # รวมยอด amount_to_pay จากทุก Payment ที่เกี่ยวข้อง
            # ยอดนี้จะรวม Deductions ที่เราคำนวณไว้ใน amount ของ payment แล้ว
            move.actual_paid_amount = sum(payment_lines.mapped('amount_to_pay'))
            
            # คำนวณยอดคงเหลือ (Residual) แบบ Real-time
            move.actual_residual_amount = move.amount_total - move.actual_paid_amount




    @api.depends('line_ids.discount_total')
    def _compute_amount(self):
        super(AccountMove, self)._compute_amount()
        for move in self:
            move.discount_amount = sum(line.discount_total for line in move.line_ids)

            total = sum(line.price_unit * line.quantity for line in move.line_ids)
            move.total = total


    



    def _get_starting_sequence(self):
        # EXTENDS account sequence.mixin
        self.ensure_one()
        if self.journal_id.type in ['sale', 'bank', 'cash']:
            # # starting_sequence = "%s%04d%02d000" % (self.journal_id.code, self.date.year)
            starting_sequence = "%s%04d%02d000" % (self.journal_id.code, self.date.year, self.date.month)
        else:
            starting_sequence = "%s%04d%02d000" % (self.journal_id.code, self.date.year, self.date.month)
        if self.journal_id.refund_sequence and self.move_type in ('out_refund', 'in_refund'):
            starting_sequence = "R" + starting_sequence
        if self.journal_id.payment_sequence and self.payment_id:
            starting_sequence = "P" + starting_sequence
        return starting_sequence




    # # # # # @api.constrains('partner_id', 'bill_no')
    # # # # # def _check_bill_no(self):
    # # # # #     for record in self:
    # # # # #         if record.journal_type == 'purchase' and record.bill_no:
    # # # # #             found_move_with_bill_no = self.search([
    # # # # #                 ('partner_id', '=', record.partner_id.id),
    # # # # #                 ('bill_no', '=', record.bill_no),
    # # # # #                 ('journal_id', '=', record.journal_id.id),
    # # # # #                 ('state', '!=', 'cancel'),
    # # # # #                 ('id', '!=', record.id)
    # # # # #             ], limit=1)
    # # # # #             if found_move_with_bill_no:
    # # # # #                 raise ValidationError(_('Bill No. must be unique within the same vendor and journal. (Bill No: %s)', record.bill_no))

    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if res.get('move_type') and res.get('move_type') in ['out_invoice', 'out_refund']:
            res['invoice_date'] = fields.Date.context_today(self)
        return res
    
    ########################Debit notw #######################################################
    # เพิ่มฟิลด์สำหรับอ้างอิงใบกำกับเดิม (สำหรับรายงานภาษีไทย)
    original_invoice_id = fields.Many2one(
        'account.move', 
        string='Original Invoice', 
        readonly=True, 
        copy=False
    )
    is_debit_note = fields.Boolean(string='Debit note', store=True)
    is_deposit = fields.Boolean()


    # # # @api.depends('original_invoice_id', 'move_type')
    # # # def _compute_is_debit_note(self):
    # # #     for move in self:
    # # #         move.is_debit_note = bool(move.original_invoice_id) and move.move_type == 'out_invoice'
            
    def action_create_debit_note(self):
        self.ensure_one()
        # เตรียมข้อมูลสำหรับใบเพิ่มหนี้
        default_values = {
            'move_type': 'out_invoice',
            'state': 'draft',
            'is_debit_note': True,
            'original_invoice_id': self.id,
            'ref': f"Debit Note for {self.name}",
            # คัดลอก Partner และรายการสินค้า
            'partner_id': self.partner_id.id,
            'invoice_line_ids': [(0, 0, {
                'product_id': line.product_id.id,
                'quantity': 0, # ให้ User ไปเติมจำนวนที่เพิ่มเอง
                'price_unit': line.price_unit,
                'tax_ids': [(6, 0, line.tax_ids.ids)],
                'account_id': line.account_id.id,
            }) for line in self.invoice_line_ids],
        }
        
        new_move = self.copy(default=default_values)
        
        return {
            'name': _('Debit Note'),
            'view_mode': 'form',
            'res_model': 'account.move',
            'res_id': new_move.id,
            'type': 'ir.actions.act_window',
            'target': 'current',
            # --- เพิ่มส่วนนี้เพื่อส่ง Context ---
            'context': {
                **self.env.context, # เก็บ context เดิมไว้
                'default_is_debit_note': True,
                'default_move_type': 'out_invoice',
            }
        }
    



    def _prepare_tax_line_vals(self, tax_vals):
        vals = super()._prepare_tax_line_vals(tax_vals)

        tax = self.env["account.tax"].browse(vals.get("tax_line_id"))
        if tax.amount == 0:
            # force balance = tiny amount กันโดน skip
            vals["debit"] = vals.get("debit", 0.0) or 0.0
            vals["credit"] = vals.get("credit", 0.0) or 0.0

            if not vals.get("account_id"):
                rep = tax.invoice_repartition_line_ids.filtered(
                    lambda x: x.account_id
                )
                if rep:
                    vals["account_id"] = rep[0].account_id.id

        return vals




    ########################Debit notw #######################################################


    def _compute_show_reset_to_draft_button(self):
        super()._compute_show_reset_to_draft_button()
        for move in self:
            if move.state == 'posted' and self._context.get('debug'):
                move.show_reset_to_draft_button = False

    @api.onchange('bank_name')
    def _onchange_bank_id(self):
        for rec in self:
            if rec.bank_name:
                partner_bank = self.env['res.partner.bank'].search([('bank_id', '=', rec.bank_name.id), ('partner_id', '=', rec.vendor_id.id)], limit=1)
                rec.bank_code = rec.bank_name.bank_code
                rec.branch_code = rec.bank_name.bic
                rec.branch_name = rec.bank_name.bank_branch_name
                rec.bank_account_number = partner_bank.acc_number if partner_bank else ''

    @api.depends('reference_payment_ids')
    def _compute_reference_payment_count(self):
        for rec in self:
            rec.reference_payment_count = len(rec.reference_payment_ids)

    @api.onchange('journal_id')
    def _compute_journal_type(self):
        self.journal_type = self.journal_id.type

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        if self.partner_id:
            self.vendor_id = self.partner_id
        else:
            self.vendor_id = False

    @api.onchange('vendor_id')
    def _onchange_vendor_id(self):
        # Check if a vendor is selected before populating payment information
        if self.vendor_id:
            self.insert_payment_information(self.vendor_id)

    @api.onchange('reversed_entry_id')
    def onchange_reversed_entry_id(self):
        for record in self:
            if record.reversed_entry_id:
                record.refund_bill_date_ref = record.reversed_entry_id.invoice_date
                record.refund_bill_amount_ref = record.reversed_entry_id.amount_untaxed

    @api.depends('invoice_line_ids')
    def _compute_totals(self):
        for move in self:
            total_wht_amount = 0.0
            for line in move.invoice_line_ids:
                if move.is_invoice(True):
                    wht_tax = line.wht_tax_id.amount / 100
                    wht_amount = wht_tax * line.price_subtotal
                    total_wht_amount += wht_amount

            move.total_wht_amount = total_wht_amount
            # # if isinstance(move.tax_totals, dict):
            # #     move.total_amount_payment = move.tax_totals['amount_total'] - abs(total_wht_amount)
            # # else:
            # #     move.total_amount_payment = 0




    # # # # def _post(self, soft=True):
    # # # #     """ Override _post เพื่อสร้างบรรทัด COGS เมื่อกด Confirm Invoice """
    # # # #     for move in self:
    # # # #         # ทำเฉพาะที่เป็น Customer Invoice และยังไม่มีบรรทัด COGS เดิมอยู่
    # # # #         if move.move_type == 'out_invoice' and move.state == 'draft':
    # # # #             move._create_cogs_move_lines()
        
    # # # #     return super(AccountMove, self)._post(soft=soft)
    #############################################################################################################################################################


    def action_post(self):
        # 1. ให้ระบบ Post Invoice (SJ) ตามปกติก่อน
        
        res = super(AccountMove, self).action_post()
        
        for move in self:

            if move.journal_id.type == 'general':
                # ตรวจสอบว่ามี line ไหนที่ name (Label) เป็นค่าว่าง หรือมีแต่ช่องว่างหรือไม่
                # เราจะเช็คเฉพาะ line ที่ไม่ใช่บรรทัดภาษีหรือบรรทัดที่ระบบสร้างอัตโนมัติ (ถ้าจำเป็น)
                invalid_lines = move.line_ids.filtered(lambda l: not l.name or l.name.strip() == "")
                
                if invalid_lines:
                    raise UserError(_(
                        "ในสมุดรายวันทั่วไป (General Journal) ทุกรายการบรรทัดต้องระบุ 'Label' (ชื่อรายการ)\n"
                        "พบรายการว่างในเลขที่เอกสาร: %s"
                    ) % move.name)

            # ทำเฉพาะ Customer Invoice
            if move.move_type == 'out_invoice':
                move._create_stj_valuation_entry()
        return res
    
    def create_stj_valuation_entry(self):
        self._create_stj_valuation_entry()

    def _create_stj_valuation_entry(self):
        self.ensure_one()
        stj_lines = []
        
        # ดึงสมุดรายวัน Stock Journal จาก Product Category (ตามภาพ image_9a837f)
        # หรือกำหนด ID สมุดรายวัน STJ โดยตรง
        stock_journal = self.env['account.journal'].search([('code', '=', 'STJ')], limit=1)

        for line in self.invoice_line_ids:
            if not line.product_id or line.product_id.valuation != 'real_time':
                # raise ValidationError(_('Please ______________________.'))
                continue
            # raise ValidationError(_('Please ________xxx______________.'))
            # ดึงต้นทุนจาก Valuation Layer (ยอดจากภาพ STJ ที่คุณเคยส่งมา)
            sale_line = line.sale_line_ids[:1]
            
            if not sale_line: continue
            
            done_moves = sale_line.move_ids.filtered(lambda m: m.state == 'done')
            cost = abs(sum(done_moves.stock_valuation_layer_ids.mapped('value')))

            
            
            if cost <= 0: continue

            # ดึงผังบัญชีจาก Category (image_9add32)
            categ = line.product_id.categ_id
            acc_valuation = categ.property_stock_account_production_cost_id # 1140-00 สินค้าคงเหลือ
            acc_output = categ.property_stock_account_output_categ_id # 1140-06 สินค้าระหว่างส่ง

            if acc_valuation and acc_output:
                # บรรทัด Debit: ต้นทุนสินค้าขาย (5110-01)
                stj_lines.append((0, 0, {
                    'name': _('COGS Delivery: %s') % line.product_id.name,
                    'account_id': acc_valuation.id,
                    'debit': cost,
                    'credit': 0.0,
                    'product_id': line.product_id.id,
                }))
                # บรรทัด Credit: สินค้าระหว่างส่ง (1140-06)
                stj_lines.append((0, 0, {
                    'name': _('Stock Output: %s') % line.product_id.name,
                    'account_id': acc_output.id,
                    'debit': 0.0,
                    'credit': cost,
                    'product_id': line.product_id.id,
                }))

        if stj_lines:
            # สร้าง Journal Entry ใหม่ในสมุดรายวัน STJ
            new_move = self.env['account.move'].create({
                'move_type': 'entry', # เป็น Journal Entry ปกติ
                'journal_id': stock_journal.id if stock_journal else self.journal_id.id,
                'date': self.date,
                'ref': self.name, # อ้างอิงเลขที่ Invoice
                'line_ids': stj_lines,
            })
            new_move.action_post() # สั่ง Post ทันที












    @api.depends('invoice_type', 'journal_type')
    def _compute_show_invoice_type(self):
        for record in self:
            record.is_hide_invoice_type = self.env.context.get('default_move_type') in ['in_invoice', 'in_refund', 'out_invoice', 'out_refund'] or record.journal_type in ['general', 'bank', 'cash']

    def copy_data(self, default=None):
        data_list = super().copy_data(default)
        for move, data in zip(self, data_list):
            if move.move_type == 'out_invoice':
                data.update({
                    'invoice_date': move.invoice_date,
                    'date': fields.Date.context_today(self)
                    })
            if data.get('bill_no'):
                move_count = self.search_count([('reversed_entry_id', '=', move.id)])
                new_bill_no = '-%s %s' % (move_count+1, data.get('bill_no'))
                data.update({'bill_no': new_bill_no})
        return data_list 

    def button_open_ref_payments(self):
        self.ensure_one()

        action = {
            'name': _("Reference Payments"),
            'type': 'ir.actions.act_window',
            'res_model': 'account.payment',
            'context': {'create': False},
        }
        if len(self.reference_payment_ids) == 1:
            action.update({
                'view_mode': 'form',
                'res_id': self.reference_payment_ids.id,
            })
        else:
            action.update({
                'view_mode': 'list,form',
                'domain': [('id', 'in', self.reference_payment_ids.ids)],
            })
        return action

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

    # def _check_zero_sum_total(self, vals):
    #     for record in self:
    #         if (
    #             'invoice_line_ids' in vals and 
    #             record.move_type in [
    #                 'in_invoice', 
    #                 'in_refund', 
    #                 'out_invoice', 
    #                 'out_refund',
    #             ]
    #             and record.total_amount_payment == 0
    #         ):
    #             raise ValidationError("The record cannot be saved if the total amount is zero.")

    @api.model
    def create(self, vals):
        modified_invoice_type_vals = self._overwrite_invoice_type_choice(vals)
        self._check_valid_period(vals)
        record = super().create(modified_invoice_type_vals)
        # self._check_zero_sum_total(vals)
        return record

    def write(self, vals):
        modified_invoice_type_vals = self._overwrite_invoice_type_choice(vals)
        self._check_valid_period(vals)
        res = super().write(modified_invoice_type_vals)
        # self._check_zero_sum_total(vals)
        return res

    def _overwrite_invoice_type_choice(self,vals):
        default_move_type = self.env.context.get('default_move_type') or vals.get('move_type')
        mapper_key = {
            'in_invoice': 'invoice_type_in_invoice',
            'in_refund': 'invoice_type_in_refund',
            'out_invoice': 'invoice_type_out_invoice',
            'out_refund': 'invoice_type_out_refund'
        }
        try:
            vals['invoice_type'] = vals[mapper_key.get(default_move_type, 'invoice_type')] 
        except:
            pass 

        return vals 

    def _get_default_invoice_type_by_action(self, action):
        default_invoice_type = {
            "in_invoice": self.BILLS[0],
            "in_refund": self.AP_CREDIT_NOTE[0],
            "out_invoice": self.INVOICE[0],
            "out_refund": self.CREDIT_NOTE[0],
        }
        default_move_type = self.env.context.get('default_move_type')
        lst_available_choice = [choice[0] for choice in self.CHOICE_INVOICE_TYPE_AVAILABLE.get(default_move_type, [])]

        if action == default_move_type and self.invoice_type in lst_available_choice:
            result = self.invoice_type
        else:
            result = default_invoice_type[action]

        return result

    def insert_payment_information(self, partner):
        # Populate payment and bank information based on the partner. """
        if not partner:
            return

        # Build the address string efficiently
        address_parts = filter(None, [
            partner.street,
            partner.street2,
            partner.city,
            partner.state_id.name if partner.state_id else None,
            partner.zip
        ])
        # # address_parts = filter(None, [
        # #     partner.street2 or None
        # # ])
        # # township = partner.township_id
        # # if township:
        # #     address_parts = filter(None, [
        # #         partner.street,
        # #         township.name,
        # #         township.district_id and township.district_id.name or None,
        # #         township.province_id and township.province_id.name or None,
        # #         partner.zip
        # #     ])
        address = " ".join(address_parts)

        # Set the payment and contact information
        self.update({
            'payment_to': partner.name,
            'address': address,
            'tax_id': partner.vat,
            'tax_branch': partner.branch,
            'email': partner.email,
        })

        # Set the bank information if available
        if partner.bank_ids:
            bank = partner.bank_ids[0]
            self.update({
                'bank_name': bank.bank_id.id,
                'bank_code': bank.bank_id.bank_code,
                'branch_name': bank.bank_id.bank_branch_name,
                'branch_code': bank.bank_id.bank_branch_code,
                'bank_account_number': bank.acc_number,
            })

    def _reverse_moves(self, default_values_list=None, cancel=False):
        # This action effect on the old records not a new one

        is_auto_reverse = self.env.context.get('auto_reverse', False)

        # If we did manual reverse, we will force the cancel flag to False,
        # thus it will not auto post the reversed JE!
        if not is_auto_reverse:
            cancel = False

        reverse_moves = super(AccountMove, self)._reverse_moves(default_values_list, cancel)

        if not is_auto_reverse:
            reverse_moves.manual_reversed = True

        for move in self:
            if not move.reversed_uid:
                move.reversed_uid = self.env.user.id

        return reverse_moves

    @api.model
    def auto_reverse_moves(self):
        moves_to_reverse = self.search([
            ('auto_reverse', '=', True),
            ('has_been_auto_reversed', '!=', True),
            ('reversal_date', '<=', datetime.now()),
            ('state', '=', 'posted')
        ])

        for move in moves_to_reverse:
            try:
                reversal_wizard = (
                    self.env['account.move.reversal']
                    .with_context(
                        active_model='account.move',
                        active_ids=[move.id],
                        auto_reverse=True,
                    )
                    .create(
                        {
                            'date': move.reversal_date or fields.Date.today(),
                            'journal_id': move.reverse_journal_id.id,
                        }
                    )
                )
                reversal_wizard.is_auto_reversed = True 
                reversal_wizard.reverse_moves()

                move.write({
                    'has_been_auto_reversed': True, 
                    'manual_reversed': False
                })
                _logger.info(f"Auto reverse move {move.id} Successful!")
            except Exception as e:
                _logger.error(f"Failed to reverse move {move.id}: {e}")

    @api.constrains('auto_reverse', 'reverse_journal_id', 'reversal_date')
    def _check_auto_reverse_requirements(self):
        for record in self:
            if record.auto_reverse and (not record.reverse_journal_id or not record.reversal_date):
                raise ValidationError("When 'Auto Reverse' is TRUE, both 'Journal' and 'Reversal Date' are required.")

    @api.onchange('auto_reverse')
    def _onchange_auto_reverse_get_reversed_uid(self):
        self.reversed_uid = self.env.user.id
        if not self.auto_reverse:
            self.reversed_uid = None 
            self.reverse_journal_id = None
            self.reversal_date = None

    def _compute_display_name(self):
        for move in self:
            move.display_name = move._get_move_display_name()

    def action_send_and_print(self):
        """
        In Odoo standard, when send email of Journal Entry, it will not use the
        report id set in the email template and it will use a special email composer
        wizard for sending (save the attachment for the next time sending, stamp sent,
        and etc.) But we just want a general mail composer which we can change
        the email template and we have no need to flag and store the attachment in this document.

        So we completely override the default behavior of `action_send_and_print` and not call to its super()!
        """
        template = self.env.ref(self._get_mail_template(), raise_if_not_found=False)
        self.ensure_one()
        ir_model_data = self.env['ir.model.data']
        try:
            compose_form_id = ir_model_data._xmlid_lookup('mail.email_compose_message_wizard_form')[1]
        except ValueError:
            compose_form_id = False
        ctx = dict(self.env.context or {})
        ctx.update({
            'default_model': 'account.move',
            'default_res_ids': self.ids,
            'default_template_id': template.id,
            'default_composition_mode': 'comment',
            'default_email_layout_xmlid': "mail.mail_notification_layout_with_responsible_signature",
            'force_email': True,
            'mark_rfq_as_sent': True,
        })

        # In the case of a Journal Entry, we want the "View..." button in line with the state of the
        # object. Therefore, we pass the model description in the context, in the language in which
        # the template is rendered.
        lang = self.env.context.get('lang')
        if {'default_template_id', 'default_model', 'default_res_id'} <= ctx.keys():
            template = self.env['mail.template'].browse(ctx['default_template_id'])
            if template and template.lang:
                lang = template._render_lang([ctx['default_res_id']])[ctx['default_res_id']]

        self = self.with_context(lang=lang)
        if self.state in ['draft', 'sent']:
            ctx['model_description'] = _('Request for Quotation')
        else:
            ctx['model_description'] = _('Purchase Order')

        return {
            'name': _('Compose Email'),
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'mail.compose.message',
            'views': [(compose_form_id, 'form')],
            'view_id': compose_form_id,
            'target': 'new',
            'context': ctx,
        }


    def action_pdf_journal_voucher(self):
        report_id = self.env.ref('by_account.jasper_report_account_move_journal_voucher_form')
        run_report = self.env['jasper.report'].browse(report_id.id).run_report(self.ids)
        return  run_report