# Copyright 2019 Ecosoft Co., Ltd (https://ecosoft.co.th/)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html)

from odoo.exceptions import UserError
from odoo.tools import float_round

from odoo import _, api, fields, models

INCOME_TAX_FORM = [
    ("pnd1", "PND1"),
    ("pnd2", "PND2"),
    ("pnd3", "PND3"),
    ("pnd3a", "PND3a"),
    ("pnd53", "PND53"),
]


WHT_CERT_INCOME_TYPE = [
    ("1", "1. เงินเดือน ค่าจ้าง ฯลฯ 40(1)"),
    ("2", "2. ค่าธรรมเนียม ค่านายหน้า ฯลฯ 40(2)"),
    ("3", "3. ค่าแห่งลิขสิทธิ์ ฯลฯ 40(3)"),
    ("4A", "4. ดอกเบี้ย ฯลฯ 40(4)ก"),
    (
        "4B11",
        "4. เงินปันผล เงินส่วนแบ่งกำไร ฯลฯ 40(4)ข (1.1) "
        "กิจการที่ต้องเสียภาษีเงินได้นิติบุคคลร้อยละ 30 ของกำไรสุทธิ",
    ),
    (
        "4B12",
        "4. เงินปันผล เงินส่วนแบ่งกำไร ฯลฯ 40(4)ข (1.2) "
        "กิจการที่ต้องเสียภาษีเงินได้นิติบุคคลร้อยละ 25 ของกำไรสุทธิ",
    ),
    (
        "4B13",
        "4. เงินปันผล เงินส่วนแบ่งกำไร ฯลฯ 40(4)ข (1.3) "
        "กิจการที่ต้องเสียภาษีเงินได้นิติบุคคลร้อยละ 20 ของกำไรสุทธิ",
    ),
    (
        "4B14",
        "4. เงินปันผล เงินส่วนแบ่งกำไร ฯลฯ 40(4)ข (1.4) "
        "กิจการที่ต้องเสียภาษีเงินได้นิติบุคคลร้อยละ อื่นๆ (ระบุ) ของกำไรสุทธิ",
    ),
    (
        "4B21",
        "4. เงินปันผล เงินส่วนแบ่งกำไร ฯลฯ 40(4)ข (2.1) "
        "กำไรสุทธิกิจการที่ได้รับยกเว้นภาษีเงินได้นิติบุคคล",
    ),
    (
        "4B22",
        "4. เงินปันผล เงินส่วนแบ่งกำไร ฯลฯ 40(4)ข (2.2) "
        "ได้รับยกเว้นไม่ต้องนำมารวมคำนวณเป็นรายได้",
    ),
    (
        "4B23",
        "4. เงินปันผล เงินส่วนแบ่งกำไร ฯลฯ 40(4)ข (2.3) "
        "กำไรสุทธิส่วนที่หักผลขาดทุนสุทธิยกมาไม่เกิน 5 ปี",
    ),
    (
        "4B24",
        "4. เงินปันผล เงินส่วนแบ่งกำไร ฯลฯ 40(4)ข (2.4) "
        "กำไรที่รับรู้ทางบัญชีโดยวิธีส่วนได้เสีย",
    ),
    ("4B25", "4. เงินปันผล เงินส่วนแบ่งกำไร ฯลฯ 40(4)ข (2.5) อื่นๆ (ระบุ)"),
    ("5", "5. ค่าจ้างทำของ ค่าบริการ ค่าเช่า ค่าขนส่ง ฯลฯ 3 เตรส"),
    ("6", "6. อื่นๆ (ระบุ)"),
]


TAX_PAYER = [
    ("withholding", "(1) หัก ณ ที่จ่าย"),
    ("paid_continue", "(2) ออกให้ตลอดไป"),
    ("paid_one_time", "(3) ออกให้ครั้งเดียว"),
]


class WithholdingTaxCert(models.Model):
    _name = "withholding.tax.cert"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Withholding Tax Certificate"

    # name = fields.Char(
    #     string="Number",
    #     compute="_compute_name",
    #     readonly=False,
    #     store=True,
    #     tracking=True,
    # )
    name = fields.Char(string='Name', required=True, copy=False, readonly=True,
                       default=lambda self: _('New'))


    date = fields.Date(
        required=True,
        compute="_compute_date",
        readonly=False,
        store=True,
        tracking=True,
    )
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("done", "Done"),
            ("cancel", "Cancelled"),
        ],
        string="Status",
        default="draft",
        copy=False,
        tracking=True,
    )
    ref_wht_cert_id = fields.Many2one(
        string="Ref WHT Cert.",
        comodel_name="withholding.tax.cert",
        tracking=True,
        help="This field related from Old WHT Cert.",
    )
    payment_id = fields.Many2one(
        comodel_name="account.payment",
        string="Payment",
        copy=False,
        domain="[('partner_id', '=', partner_id)]",
        ondelete="restrict",
        tracking=True,
    )
    move_id = fields.Many2one(
        comodel_name="account.move",
        string="Move",
        copy=False,
        domain="[('journal_id.type', '=', 'general'),"
        "('state', '=', 'posted')]",
        ondelete="restrict",
        tracking=True,
    )
    company_partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Company",
        readonly=True,
        copy=False,
        default=lambda self: self.env.company.partner_id,
        ondelete="restrict",
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Vendor",
        required=True,
        tracking=True,
        ondelete="restrict",
    )
    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Main Company",
        required=True,
        readonly=True,
        default=lambda self: self.env.company,
    )
    currency_id = fields.Many2one(
        comodel_name="res.currency",
        related="company_id.currency_id",
        store=True,
        string="Currency",
        readonly=True,
    )
    company_vat = fields.Char(
        related="company_partner_id.vat",
        string="Company Tax ID",
        readonly=True,
    )
    partner_vat = fields.Char(
        related="partner_id.vat", string="Vendor Tax ID", readonly=True
    )
    income_tax_form = fields.Selection(
        selection=INCOME_TAX_FORM,
        required=False,
        copy=False,
        tracking=True,
    )
    wht_line = fields.One2many(
        comodel_name="withholding.tax.cert.line",
        inverse_name="cert_id",
        string="Withholding Line",
        copy=False,
    )
    tax_payer = fields.Selection(
        selection=TAX_PAYER,
        default="withholding",
        required=True,
        copy=False,
        tracking=True,
    )

    user_id = fields.Many2one(
        'res.users', string='Payer name', index=True, tracking=True,
        default=lambda self: self.env.user, check_company=True)
    
    employee_id = fields.Many2one('hr.employee', string='Payer name', required=True)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        
        # Odoo 17 จะดึง employee ที่ match กับ user และ company ปัจจุบันให้ทันที
        employee = self.env.user.employee_id
        
        if employee:
            res['employee_id'] = employee.id
            
        return res


    @api.depends("payment_id.name", "move_id.name")
    def _compute_name(self):
        for rec in self:
            rec.name = rec.payment_id.name or rec.move_id.name or ""

    @api.depends("payment_id.date", "move_id.date")
    def _compute_date(self):
        for rec in self:
            rec.date = rec.payment_id.date or rec.move_id.date or rec.date

    def action_draft(self):
        return self.write({"state": "draft"})

    def action_done(self):
        for rec in self:
            if rec.ref_wht_cert_id:
                rec.ref_wht_cert_id.write({"state": "cancel"})
                rec.ref_wht_cert_id.message_post(
                    body=_("This document was substituted by %s.") % rec.name
                )
        self.write({"state": "done"})
        return True

    def action_cancel(self):
        self.write({"state": "cancel"})
        return True

    @api.onchange("income_tax_form")
    def _onchange_income_tax_form(self):
        self.wht_line.write({"wht_cert_income_code": False})


    def _compute_display_name(self):
        for wht in self:
            # ตรวจสอบว่ามีข้อมูลครบไหมเพื่อป้องกัน Error กรณีข้อมูลว่าง
            payment_name = wht.payment_id.name or ''
            wht_name = wht.name or ''
            
            # กำหนดค่าให้กับฟิลด์ display_name โดยตรง
            wht.display_name = f"{payment_name} [{wht_name}]"

    @api.model
    def create(self, vals):
        if vals.get('name', _('New')) == _('New'):
            # เรียก sequence code ที่คุณตั้งไว้ใน ir.sequence
            vals['name'] = self.env['ir.sequence'].next_by_code('wht.cert.seq') or _('New')
        return super(WithholdingTaxCert, self).create(vals)



class WithholdingTaxCertLine(models.Model):
    _name = "withholding.tax.cert.line"
    _description = "Withholding Tax Cert Lines"

    cert_id = fields.Many2one(
        comodel_name="withholding.tax.cert", string="WHT Cert", index=True
    )
    wht_cert_income_type = fields.Selection(
        selection=WHT_CERT_INCOME_TYPE, string="Type of Income", required=True
    )
    wht_cert_income_code = fields.Many2one(
        comodel_name="withholding.tax.code.income",
        string="Income Code",
        index=True,
        help="For Text File income code",
    )
    wht_cert_bank_account = fields.Many2one(
        comodel_name="res.partner.bank",
        compute="_compute_wht_bank_account",
        store=True,
        readonly=False,
        string="Bank Account",
        help="PND2 type 4A need bank account",
    )
    wht_cert_income_desc = fields.Char(
        string="Income Description", size=500, required=False
    )
    base = fields.Float(string="Base Amount", readonly=False)
    wht_tax_id = fields.Many2one(
        comodel_name="account.withholding.tax",
        string="Tax",
        readonly=False,
        ondelete="restrict",
    )
    wht_percent = fields.Float(
        string="% Tax",
        compute="_compute_wht_percent",
    )
    wht_income_tax_form = fields.Selection(
        related="cert_id.income_tax_form",
        index=True,
    )
    amount = fields.Float(string="Tax Amount", readonly=False)
    company_id = fields.Many2one(
        comodel_name="res.company", related="cert_id.company_id"
    )

    @api.depends("wht_tax_id", "amount", "base")
    def _compute_wht_percent(self):
        for rec in self:
            rec.wht_percent = (
                rec.wht_tax_id.amount
                or rec.base
                and float_round(
                    (rec.amount / rec.base) * 100,
                    precision_rounding=rec.company_id.currency_id.rounding,
                )
            )

    @api.depends("cert_id", "wht_cert_income_type")
    def _compute_wht_bank_account(self):
        for rec in self:
            rec.wht_cert_bank_account = False
            if rec.cert_id.payment_id:
                rec.wht_cert_bank_account = (
                    rec.cert_id.payment_id.partner_bank_id.id
                )

    @api.onchange("wht_cert_income_type")
    def _onchange_wht_cert_income_type(self):
        WHT_CODE_INCOME = self.env["withholding.tax.code.income"]
        self.wht_cert_income_desc = False
        self.wht_cert_income_code = False
        if self.wht_cert_income_type:
            select_dict = dict(WHT_CERT_INCOME_TYPE)
            self.wht_cert_income_desc = select_dict[self.wht_cert_income_type]
            income_code = WHT_CODE_INCOME.search(
                [
                    ("wht_cert_income_type", "=", self.wht_cert_income_type),
                    ("income_tax_form", "=", self.cert_id.income_tax_form),
                    ("is_default", "=", True),
                ]
            )
            self.wht_cert_income_code = income_code or False



class WithholdingTaxCodeIncome(models.Model):
    _name = "withholding.tax.code.income"
    _description = "Withholding Tax Code of Income"

    name = fields.Char(required=True)
    code = fields.Char()
    income_tax_form = fields.Selection(
        selection=INCOME_TAX_FORM,
        required=True,
        index=True,
    )
    wht_cert_income_type = fields.Selection(
        selection=WHT_CERT_INCOME_TYPE, string="Type of Income", required=True
    )
    is_default = fields.Boolean(string="Default")

    @api.constrains("is_default")
    def check_is_default(self):
        field_default_duplicate = self.env[
            "withholding.tax.code.income"
        ].search(
            [
                ("income_tax_form", "=", self.income_tax_form),
                ("wht_cert_income_type", "=", self.wht_cert_income_type),
                ("is_default", "=", True),
            ]
        )
        if len(field_default_duplicate) > 1:
            dict_wht_income_type = dict(WHT_CERT_INCOME_TYPE)
            dict_income_tax_form = dict(INCOME_TAX_FORM)
            raise UserError(
                _(
                    "You can not default field '%(income)s - %(wht_income_type)s' more than 1."
                )
                % {
                    "income": dict_income_tax_form[self.income_tax_form],
                    "wht_income_type": dict_wht_income_type[
                        self.wht_cert_income_type
                    ],
                }
            )
