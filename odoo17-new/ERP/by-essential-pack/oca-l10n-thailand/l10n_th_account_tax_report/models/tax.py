from odoo import models, fields, api , _
from datetime import datetime, time
from pytz import timezone
from odoo.exceptions import UserError
import math

TYPE_TAX_USE = [
    ('sale', 'Sales'),
    ('purchase', 'Purchases'),
    ('none', 'None'),
]

class AccountMoveTaxInvoice(models.Model):
    _inherit = "account.move.tax.invoice"
    _description = "Tax Invoice Info"

    tax_master_id = fields.Many2one(
        comodel_name="tax.master", index=True, copy=False, ondelete="set null"
    )
    reference = fields.Char(
        string="Payments"
    )
    # # reference = fields.Char(
    # #     string="Payments", compute="_compute_payments", store=True
    # # )
    # # # @api.depends("move_id.reference_payment_ids")
    # # # def _compute_payments(self):
    # # #     for rec in self:
    # # #         move_id = rec.move_id
    # # #         if move_id.reference_payment_ids:
    # # #             # กรอง payments ที่ state != 'cancel'
    # # #             valid_payments = move_id.reference_payment_ids.filtered(lambda p: p.state != 'cancel')
    # # #             # ดึงชื่อ (name) ของ payments ทั้งหมด
    # # #             payment_names = valid_payments.mapped("name")
    # # #             # รวมเป็นข้อความเดียว เช่น "PAY001, PAY002"
    # # #             rec.reference = ", ".join(payment_names) if payment_names else False
    # # #         else:
    # # #             rec.reference = False

    def recompute_payments(self):
        """
        ดึง ids ของ account.move.tax.invoice แล้ว loop เรียก _compute_payments
        """
        # คิวรี ids ทั้งหมด (หรือจะใส่ domain filter ก็ได้)
        invoice_ids = self.search([('reference','=',False),('journal_id.type','in',['sale','purchase'])]).ids   

        # browse เพื่อให้ได้ recordset
        invoices = self.browse(invoice_ids)

        # loop แล้วเรียก compute
        for inv in invoices:
            inv._compute_payments()




class tax_master(models.Model):
    _name = 'tax.master'
    _description = 'Tax Master'


    def _sel_year(self):
        y = (datetime.now(timezone('UTC'))).strftime('%Y')
        m = (datetime.now(timezone('UTC'))).strftime('%m')
        if (int(float(m)) >= 10):
            y = int(float(y)) + 1
        data = []
        for x in range(-2, 2):
            data.append((str(int(y) + x ), str(int(y) + x )))
        return data


		
    def _sel_monthyear(self):
        months_choices = []
        x = datetime.now()
        for i in range(1,13):
            mmyyyy = '%s/%s' % (str(x.year),str(i).zfill(2))
            months_choices.append((str(i), mmyyyy))
			
        return months_choices



    name = fields.Char(string='Document No.', required=True, copy=False,  index=True, default=lambda self: _('/'))

    tax_group = fields.Selection([('vat', 'VAT'), ('wht', 'WHT'), ('other', 'Other')], string='Tax Group')
    type_tax_use = fields.Selection(TYPE_TAX_USE, string='Tax Type', required=True, default="sale")


    tax_ids = fields.Many2many(
        comodel_name="account.tax",
        string="Taxes",
        required=True,
        
        domain=[
            ("tax_exigibility", "=", "on_invoice"),
            ("type_tax_use", "in", ["sale", "purchase"]),
            ("include_base_amount", "=", False),
        ],
    )

    date_range_id = fields.Many2one(comodel_name='date.range', string='Period')
    date_from = fields.Date(required=True)
    date_to = fields.Date(required=True)

    manual_tax = fields.Boolean(required=False , default=False)





    # tax_line_ids = fields.Many2many('account.move.tax.invoice', 'tax_master_tax_invoice_rel','master_id', 'tax_invoice_id', string='Invoice Taxes')

    tax_line_ids = fields.Many2many(
        'account.move.tax.invoice',
        'tax_master_tax_invoice_rel',
        'master_id',
        'tax_invoice_id',
        string='Invoice Taxes',
        domain="[('state', 'in', ['draft', 'hold', 'open'])]"
    )   


    @api.onchange('type_tax_use')
    def _onchange_type_tax_use(self):
        if self.type_tax_use:
            tax_ids = self.env['account.tax'].search([
                ('type_tax_use', '=', self.type_tax_use),
                ('company_id', '=', self.env.company.id),
                ('amount', 'in', [7, 0]),
            ])
            self.tax_ids = [(6, 0, tax_ids.ids)]
        else:
            # ล้างค่า tax_ids
            self.tax_ids = [(5,)]



    # tax_line_purchase_ids = fields.Many2many('account.move.tax.invoice', 'tax_master_tax_line_purchase_rel','master_id', 'line_id', string='Purchases')




    state = fields.Selection(
        [ ('draft','Draft'),('hold','Hold'),('open','Open')
        , ('canceled','Canceled'), ('obsolete','Obsolete')
        , ('done','Done')
        ], string='State', required=True,index=True,default='draft')



    base = fields.Float(string='Base Amount', store=True, digits='Product Price', compute='_compute_amount')
    base0 = fields.Float(string='Base Amount', store=True, digits='Product Price', compute='_compute_amount')
    amount = fields.Float(string='Tax Amount', store=True, digits='Product Price', compute='_compute_amount')
    base_total = fields.Float(string='Net Total', store=True, digits='Product Price', compute='_compute_amount')


    diff_amount = fields.Float(string="Diff", digits=(16, 8),default=0.00)


    move_id = fields.Many2one('account.move', string='Journal Entry',
         index=True, ondelete='restrict', copy=False,
        help="Link to the automatically generated Journal Items.")



    journal_id = fields.Many2one('account.journal', string='Journal', required=False)
    account_date = fields.Date(
        string="Date",
        required=True,
        index=True,
        copy=False,
        default=fields.Date.today
    )

    partner_id = fields.Many2one('res.partner', string="Partner")

    purchase_amount = fields.Monetary("Purchase Amount")
    sale_amount = fields.Monetary("Sale Amount")
    


    company_id = fields.Many2one(
        comodel_name='res.company',
        default=lambda self: self.env.company,
        string='Company',
        required=True,
        ondelete='cascade',
    )
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', string="Currency",  store=True)
    branch_id = fields.Many2one(
        'res.branch',  # Replace with the correct model name for branches
        string='Branches',
        required=False,
    )




    narration = fields.Text('Notes')
    reference = fields.Char('Ref')



    @api.onchange('date_range_id')
    def onchange_date_range_id(self):
        """Handle date range change."""
        if self.date_range_id:
            self.date_from = self.date_range_id.date_start
            self.date_to = self.date_range_id.date_end


    def button_confirm(self, force=False):
        self.write({'state': 'open'})
        self.tax_line_ids.write({'state': 'open'})
        return
    
    def set_done(self):
        self.write({'state': 'done'})
        self.tax_line_ids.write({'state': 'done'})

        return



    def set_draft(self):
        self.write({'state': 'draft'})
        self.tax_line_ids.write({'state': 'draft'})

        return

    def action_open_tax_lines(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Invoice Taxes',
            'view_mode': 'list,form',
            'res_model': 'account.move.tax.invoice',
            'domain': [('id', 'in', self.tax_line_ids.ids)],
            'context': dict(self._context, group_by='branch_id'),
        }



    @api.depends('tax_line_ids','tax_line_ids.tax_base_amount', 'tax_line_ids.balance')
    def _compute_amount(self):
        round_curr = self.currency_id.round
        base = base0 = vat7 = 0.0
        for line in self.tax_line_ids:
            if line.balance != 0:
                base += round(line.tax_base_amount,2)
                # # vat7 += line.amount_tax
                vat7 += line.balance
            elif line.balance == 0:
                base0 += line.tax_base_amount

        self.base = base
        self.base0 = base0
        self.amount = vat7
        self.base_total = base + base0 + vat7

    def set_compute(self):
        self.ensure_one()
        self._compute_amount()

    @api.model
    def create(self, vals):
        if vals.get('name', _('/')) == _('/'):
            date = vals.get('accounting_date') or fields.Date.context_today(self)
            vals['name'] = self.env['ir.sequence'].with_context(ir_sequence_date=date).next_by_code('tax.report') or _('/')


        result = super(tax_master, self).create(vals)
        return result



    # # # @api.multi
    # # # @api.depends('crm_monthyear', 'name')
    # # # def name_get(self):
    # # #     res = []
    # # #     for g in self:
    # # #         key = g.crm_monthyear or ''
    # # #         name = '%s[%s]' % (g.name,key)
    # # #         res.append((g.id, name))
    # # #     return res

    # # # @api.model
    # # # def name_search(self, name, args=None, operator='ilike', limit=100):
    # # #     args = args or []
    # # #     domain = []
    # # #     if name:
    # # #         domain = ['|', ('crm_monthyear', '=ilike', name + '%'), ('name', operator, name)]
    # # #     header = self.search(domain + args, limit=limit)
    # # #     return header.name_get()


    # # # @api.onchange('tax_ids')
    # # # def _onchange_tax_ids(self):
    # # #     # tax_lines = self.tax_ids.filtered('manual')
    # # #     # for tax in taxes_grouped.values():
    # # #     #     tax_lines += tax_lines.new(tax)
    # # #     if self.tax_ids:
    # # #         self.default_account_id = self.tax_ids[0].account_id.id
    # # #     return




    def get_data(self):
        self.ensure_one()
        self._cr.execute(
            """
                SELECT DISTINCT 
                atl.id AS id
                FROM account_move_tax_invoice atl
                LEFT JOIN account_move am ON am.id = atl.move_id
                LEFT JOIN account_move rev ON rev.reversed_entry_id = atl.reversed_id AND rev.move_type = 'out_refund' AND rev.name <> '/' AND rev.state <> 'cancel' 
                LEFT JOIN account_move_line aml ON aml.id = atl.move_line_id
                LEFT JOIN res_company rc ON rc.id = atl.company_id
                LEFT JOIN res_partner rp ON rp.id = rc.partner_id
                LEFT JOIN res_branch rb ON rb.id = atl.branch_id
                LEFT JOIN res_partner rp2 ON rp2.id = COALESCE(atl.partner_id,35) --2025-09-09

                -- INNER JOIN tax_master wz ON atl.report_date <= wz.date_to

                -- ปรับเงื่อนไขการ JOIN ตามเงื่อนไขประเภทภาษีตรงนี้
                INNER JOIN tax_master wz ON (
                    CASE 
                        -- 1. ถ้าเป็นภาษีซื้อ (purchase) ค้นหาแบบ ย้อนหลังทั้งหมดจนถึงวันที่ date_to
                        WHEN wz.type_tax_use = 'purchase' THEN atl.report_date <= wz.date_to
                        
                        -- 2. ถ้าไม่ใช่ภาษีซื้อ (เช่น sale) เช็คว่าต้องอยู่ระหว่าง หรือเท่ากับ wz.date_to เป๊ะๆ
                        ELSE (atl.report_date <= wz.date_to AND atl.report_date >= wz.date_to) -- หรือใช้ atl.report_date = wz.date_to ได้เลย
                    END
                )


                LEFT JOIN account_journal jn ON am.journal_id = jn.id


                WHERE wz.id = %s
                AND am.state IN ('posted')
                AND atl.tax_invoice_number <> '/'
                AND atl.state in ('draft','hold','open')
                AND CASE WHEN EXISTS (SELECT 1 FROM account_tax_tax_master_rel WHERE tax_master_id = wz.id)
                THEN COALESCE(aml.tax_line_id, atl.tax_id) IN (SELECT account_tax_id FROM account_tax_tax_master_rel WHERE tax_master_id = wz.id)
                ELSE CAST(1 AS BOOLEAN) END

                AND CASE 	
                WHEN wz.type_tax_use = 'sale'  THEN  jn.type in ('sale','general')
								WHEN wz.type_tax_use = 'purchase' THEN jn.type = 'purchase'
								ELSE CAST(1 AS BOOL) END
            """, (self.id,)
        )
        # # # self._cr.execute(
        # # #     """
        # # #         SELECT DISTINCT 
        # # #         atl.id AS id
        # # #         FROM account_move_tax_invoice atl
        # # #         LEFT JOIN (
        # # #             SELECT
        # # #                 pos_order_id,
        # # #                 SUM(CASE WHEN tax_id = 6 THEN tax_base_amount ELSE 0 END) AS base_nonvat_amount,
        # # #                 SUM(CASE WHEN tax_id in (2,20)  THEN tax_base_amount ELSE 0 END) AS base, 
        # # #                 SUM(CASE WHEN tax_id in (2,20)  THEN balance ELSE 0 END) AS V7 
        # # #             FROM account_move_tax_invoice
        # # #             WHERE pos_order_id IS NOT NULL
        # # #             GROUP BY pos_order_id
        # # #         ) posv ON posv.pos_order_id = atl.pos_order_id

        # # #         LEFT JOIN account_move am ON am.id = atl.move_id

        # # #         LEFT JOIN account_move rev ON rev.reversed_entry_id = atl.reversed_id AND rev.move_type = 'out_refund' AND rev.name <> '/' AND rev.state <> 'cancel' 
        # # #         LEFT JOIN account_move_line aml ON aml.id = atl.move_line_id
        # # #         LEFT JOIN pos_order pos ON pos.id = atl.pos_order_id
        # # #         LEFT JOIN pos_session sess ON sess.id = pos.session_id
        # # #         LEFT JOIN pos_config conf ON conf.id = sess.config_id
        # # #         LEFT JOIN res_company rc ON rc.id = atl.company_id
        # # #         LEFT JOIN res_partner rp ON rp.id = rc.partner_id
        # # #         LEFT JOIN res_branch rb ON rb.id = atl.branch_id
        # # #         LEFT JOIN res_partner rp2 ON rp2.id = COALESCE(atl.partner_id,35) --2025-09-09

        # # #         INNER JOIN tax_master wz ON atl.tax_invoice_date <= wz.date_to
        # # #         LEFT JOIN res_branch pb ON pb.parent_id = wz.branch_id
        # # #         LEFT JOIN account_journal jn ON am.journal_id = jn.id
        # # #         LEFT JOIN res_branch rb2 ON rb2.id = atl.branch_id

        # # #         WHERE wz.id = %s
        # # #         AND am.state IN ('posted')
        # # #         AND atl.tax_invoice_number <> '/'
        # # #         AND right(atl.tax_invoice_number,6) not in ('REFUND','การคืนเงิน') --2025-09-09
        # # #         AND left(atl.tax_invoice_number,4) <> 'JPOS' --2025-09-09
        # # #         AND atl.state in ('draft','hold','open')
        # # #         AND CASE WHEN EXISTS (SELECT 1 FROM account_tax_tax_master_rel WHERE tax_master_id = wz.id)
        # # #         THEN COALESCE(aml.tax_line_id, atl.tax_id) IN (SELECT account_tax_id FROM account_tax_tax_master_rel WHERE tax_master_id = wz.id)
        # # #         ELSE CAST(1 AS BOOLEAN) END

        # # #         AND NOT (EXISTS ( SELECT 1 FROM pos_order_line ll
        # # #                         join pos_order_line l on l.id = ll.refunded_orderline_id
        # # #                         WHERE l.order_id = pos.id)
        # # #                 )
        # # #         AND CASE WHEN atl.pos_order_id is not null THEN pos.state IN ('done', 'paid') --2025-09-24
        # # #             ELSE CAST(1 AS BOOL) END
                        
        # # #         AND CASE WHEN EXISTS (SELECT 1 FROM res_branch_tax_master_rel WHERE tax_master_id = wz.id)
        # # #         THEN COALESCE(rb2.parent_id ,atl.branch_id) IN ( SELECT res_branch_id FROM res_branch_tax_master_rel WHERE tax_master_id = wz.id  )
        # # #         ELSE CAST(1 AS BOOL) END

        # # #         AND right(atl.tax_invoice_number,6) <> 'REFUND' --2025-09-09
        # # #         AND left(atl.tax_invoice_number,4) <> 'JPOS' --2025-09-09

        # # #         AND CASE 	
        # # #         WHEN wz.type_tax_use = 'sale'  THEN  jn.type in ('sale','general')
        # # #             WHEN wz.type_tax_use = 'purchase' THEN jn.type = 'purchase'
        # # #             ELSE CAST(1 AS BOOL) END
        # # #     """, (self.id,)
        # # # )
        tax_report_results = self._cr.dictfetchall()
        # Extract ids from the query result.
        tax_invoice_ids = [result['id'] for result in tax_report_results]

        # Set the many2many field with the matching records.
        self.tax_line_ids = self.env['account.move.tax.invoice'].browse(tax_invoice_ids)
        # # self._compute_tax_amount()
        self._compute_amount()


    # # def _compute_tax_amount(self):
    # #     amount_truncated = 0.0
    # #     for rec in self:
    # #         for record in rec.tax_line_ids:
    # #             record.account_tax_id =  (record.tax_line_id and  record.tax_line_id.id) or (record.tax_id and record.tax_id.id) or False
    # #             additional_amount_truncated = amount = 0.0

    # #             if record.account_tax_id and record.account_tax_id.price_include:
    # #                 include = (record.balance or 0.0) * 107 / 7
    # #                 amount = (record.tax_base_amount) * 7 /100
    # #                 exclude = include - (record.balance or 0.0)
    # #                 # # additional_amount_truncated = math.floor( amount * 10) / 10
    # #                 additional_amount_truncated = amount - math.floor( amount * 10) / 10
    # #                 amount_truncated += additional_amount_truncated
    # #             # # record.failed_taxes = additional_amount_truncated != 0.0
    # #             record.amount_tax = amount
    # #         rec.diff_amount = amount_truncated
        
    def execute_data(self):
        
        date_from = datetime.combine(self.date_from, time.min)
        date_to = datetime.combine(self.date_to, time.max)

        domain = [('date_order', '>=', date_from), ('date_order', '<=', date_to)]
        if self.branch_id:
            domain.append(('pos_branch_id', '=', self.branch_id.id))

        domain.append(('state', '=', 'done'))

        pos_ids = self.env['pos.order'].search(domain)

        # if self.name:
        #     domain.append(('product_name', 'like', self.name.strip()))
        # if self.default_code:
        #     domain.append(('default_code', '=', self.default_code.strip()))
        # domain1 = [('tax_invoice_date', '>=',self.date_from), ('date_order', '<=', self.date_to)]
        domain1 = []
        TaxInvoice = self.env["account.move.tax.invoice"]
        for rec in pos_ids:
            domain1.append(('pos_order_id', '=', rec.id))
     
            move_id = rec.session_move_id or False  
            sign = rec.amount_total < 0 and -1 or 1
            tax_invoice_data = {}
            for line in rec.lines:
                if not line.tax_ids:
                    line.write({'tax_ids' : [(6, 0, [6])]})                 
                    line.product_id.write(
                        {
                            'taxes_id' : [(6, 0, [6])] ,
                            'supplier_taxes_id' : [(6, 0, [5])] ,
                        }
                        )
                      
                for tax in line.tax_ids:
                    if not TaxInvoice and  tax.id not in tax_invoice_data:
                        tax_invoice_data[tax.id] = {
                            "move_id": move_id and move_id.id or False,
                            "move_line_id": False,
                            "partner_id": rec.partner_id and rec.partner_id.id or False,
                            "tax_invoice_number": rec.name or '/',  # Set accordingly
                            "tax_invoice_date": rec.date_order.date() ,
                            "tax_base_amount": 0.0,
                            "balance": 0.0,  # Initialize balance
                            "reversed_id":  False,
                            "tax_id":  False,
                            "branch_id":  False,
                        }
                    # Aggregate the tax base amount and balance
                    tax_invoice_data[tax.id]["tax_base_amount"] += line.price_subtotal  # Update base amount
                    tax_invoice_data[tax.id]["balance"] += line.sh_tax_amount  # Update balance


            for tax_id, data in tax_invoice_data.items():
                domain_check = [('pos_order_id', '=', rec.id), ('tax_id', '=', tax_id)]
                existing_tax_invoices = self.env["account.move.tax.invoice"].search(domain_check)
                if not existing_tax_invoices:
                    self.env["account.move.tax.invoice"].create({
                        "move_id": data["move_id"],
                        "move_line_id": data["move_line_id"],
                        "partner_id": data["partner_id"],
                        "tax_invoice_number": data["tax_invoice_number"],
                        "tax_invoice_date": data["tax_invoice_date"],
                        "tax_base_amount": data["tax_base_amount"] * sign,
                        "balance": data["balance"] * sign,
                        "reversed_id": data["reversed_id"],
                        "pos_order_id": rec.id,
                        "tax_id": tax_id,
                        # # "branch_id": move_id.branch_id.id if move_id and move_id.branch_id else False,
                    })


        return True



    # # def write(self, vals):
    # #     res = super(tax_master, self).write(vals)
    # #     invoice = False
    # #     for pm in self:
    # #         if 'vat_lines' in vals:
    # #             editable = False
    # #             if 'manual_vat' in vals:
    # #                 editable = vals['manual_vat']
    # #             else:
    # #                 r = self.read(['manual_vat'])[0]
    # #                 editable = r['manual_vat']
    # #             if not editable and vals['vat_lines'] and not invoice:
    # #                 raise UserError(_('You cannot edit VAT exept you are select "Manual VAT'))

    # #         pm._create_account_petty_received()
    # #         if 'lines' in vals:
    # #             pm.btn_compute_taxes()
    # #     return res
