from odoo import _, api, fields, models


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'
    _order = "move_id,sequence ,  id"

    display_analytic_account_ids = fields.Char(
        'Analytic Account',
        compute='_compute_display_analytic_account_ids',
    )

    # To check that bill_no and je_remark was related from account_move
    # run this SQL and see the result:
    #
    # select am.id, am.bill_no, am.je_remark, aml.bill_no, aml.je_remark
    # from account_move am
    # left join account_move_line aml on aml.move_id = am.id
    # where am.bill_no is not null or am.je_remark is not null;
    sequence = fields.Integer(compute='_compute_sequence', store=True, readonly=False, precompute=True)
    # ฟิลด์สำหรับมาร์คว่าบรรทัดนี้คือบรรทัดต้นทุนที่ระบบสร้างอัตโนมัติ
    is_cogs_line = fields.Boolean(
        string="Is COGS Line", 
        default=False,
        help="Technical field to identify automatically generated COGS lines."
    )


    po_reference = fields.Char(string='PO Reference')
    bill_no = fields.Char(
        string='Bill No.',
        size=64,
        related='move_id.bill_no',
        store=True,
    )

    je_remark = fields.Char(
        string='JE Remark',
        size=256,
        related='move_id.je_remark',
        store=True,
    )

    # From bank.payment.export::name
    batch_id = fields.Char(string='Batch ID')

    # From customer.payment
    cheque_number = fields.Char(string='Cheque Number', size=64)
    discount_total = fields.Float(string='Total Discount', compute='_compute_totals', store=True)
    
    @api.depends('quantity', 'discount', 'price_unit', 'tax_ids', 'currency_id')
    def _compute_totals(self):
        super(AccountMoveLine, self)._compute_totals()  # Call the original method
        
        for line in self:
            if line.display_type != 'product':
                line.discount_total = 0.0  # No discount for non-product lines
                continue
            
            # Calculate the total discount
            line.discount_total = (line.price_unit * line.quantity * (line.discount / 100.0))



    @api.depends('analytic_account_ids')
    def _compute_display_analytic_account_ids(self):
        for rec in self:
            display_analytic_account_ids = ""
            if rec.analytic_account_ids:
                display = set()
                for analytic_account_id in rec.analytic_account_ids:
                    display.add(analytic_account_id.name)
                display_analytic_account_ids = ', '.join(display)
            rec.display_analytic_account_ids = display_analytic_account_ids




    @api.depends('debit', 'credit', 'account_id')
    def _compute_sequence(self):
        for line in self:
            if line.debit > 0:
                # รายการเดบิต ให้ลำดับความสำคัญสูงกว่า (เลขน้อยกว่า)
                line.sequence = 10
            elif line.credit > 0:
                # รายการเครดิต ให้ลำดับความสำคัญต่ำกว่า (เลขมากกว่า)
                line.sequence = 20
            else:
                # กรณีอื่นๆ เช่น รายการยอดเป็น 0
                line.sequence = 30







    # @api.onchange('product_id')
    # def _onchange_product_id(self):
        # for rec in self:
            # if rec.product_id.asset_profile_id:
                # rec.asset_profile_id = rec.product_id.asset_profile_id.id or False

    def _get_computed_taxes(self):
        self.ensure_one()
        if self.move_id.partner_id.is_non_vat:
            return False
        return super()._get_computed_taxes()

    def write(self, vals):
        res = super(AccountMoveLine, self).write(vals)
        self._check_analytic()
        return res

    @api.model_create_multi
    def create(self, vals_list):
        records = super(AccountMoveLine, self).create(vals_list)
        for record in records:
            record._compute_sequence()
        return records

    def _check_analytic(self):
        # In base Odoo: addons/account/models/account_move_line.py
        # They check line must have a product before validation.
        # But with HE-2815, we want to ignore it!
        # 
        # for record in self.filtered(lambda line: bool(line.product_id)):
        for record in self:
            record.with_context({'validate_analytic': True})._validate_distribution(**{
                        # 'product': record.product_id.id,
                        'account': record.account_id.id,
                        'business_domain': record.move_id.move_type in ['out_invoice', 'out_refund', 'out_receipt'] and 'invoice'
                                           or record.move_id.move_type in ['in_invoice', 'in_refund', 'in_receipt'] and 'bill'
                                           or 'general',
                        'company_id': record.company_id.id,
            })