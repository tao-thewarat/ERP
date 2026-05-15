# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError
import odoo.addons.decimal_precision as dp
import time
from datetime import datetime
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DF

TYPE_TAXES = [
        ('vat', 'VAT'), 
        ('wht', 'WHT'),
        ('PND1', 'PND1'),
        ('PND3', 'PND3'),
        ('PND53', 'PND53'), 
        ('other', 'Other')]

INCOME_TAX_FORM = [
    ("pnd1", "PND1"),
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


TAX_PAYER = [("withholding", "Withholding"), ("paid_one_time", "Paid One Time")]

class AccountTaxLine(models.Model):
    _name = 'account.tax.line'
    _description = 'Tax Lines'
    _order = 'date desc, id desc'

    
    @api.depends('partner_id')
    def _get_partner_detail(self):
        partner = self.partner_id
        if not self.partner_id:
            return

        wht_type = partner.wht_type
        partner_name = partner.name
        tax_id_no = partner.vat

        # self.wht_type = wht_type
        self.partner_name = partner_name or '/'
        self.tax_id_no = tax_id_no

    
    @api.depends('invoice_id','move_id')
    def _get_branch(self):
        if self.move_id and self.move_id.branch_id:
            self.branch_id =  self.move_id.branch_id 
        elif self.invoice_id and self.invoice_id.branch_id:
            self.branch_id =  self.invoice_id.branch_id
        else:
            self.branch_id =  self.env.user.branch_id


    # # # @api.depends('employee_id')
    # # # def _get_info(self):
    # # #     for obj in self:
    # # #         obj.branch_id = obj.department_id = False
    # # #         if obj.employee_id:
    # # #             user = obj.employee_id.user_id
    # # #             if user and user.branch_ids:

    # # #                 branch_ids = user.branch_ids.filtered(lambda a: a.company_id == self.company_id)
    # # #                 obj.branch_id = branch_ids[0].id if branch_ids else False
    # # #             if obj.employee_id.companies and obj.employee_id.department_ids :
    # # #                 department_ids = obj.employee_id.department_ids 
    # # #                 obj.department_id = self.env['hr.department'].search([('id', 'in', department_ids.ids), ('company_id', '=', self.env.company.id)], limit=1)

    # # # employee_id = fields.Many2one('hr.employee', 'Employee', index=True, default=lambda self: self.env.user.employee_id,track_visibility='onchange' )
    # # # branch_id = fields.Many2one('res.branch',string="Branch", readonly=True , compute= '_get_info' ,store=True,tracking=5)
    # # # department_id = fields.Many2one('hr.department',string="Department", readonly=True , compute= '_get_info' ,store=True,tracking=5)







    @api.returns('self')
    def _default_department(self):
        emp = self.env['hr.employee'].sudo().search([('user_id', '=', self.env.uid),('company_id', '=', self.env.company.id)], limit=1)
        return emp.department_id if emp and emp.department_id else False
        # # department_id = self.tax_id.department_id.id
        # # if department_id:
        # #     return self.tax_id.department_id
        # # else:
        # #     emp = self.env['hr.employee'].sudo().search([('user_id', '=', self.env.uid),('company_id', '=', self.env.company.id)], limit=1)
        # #     return emp.department_id if emp and emp.department_id else False

    wht_account_type = fields.Selection([('sale', 'Sale'), ('purchase', 'Purchase')], string='ประเภท')
    wht_kind = fields.Selection([('pp1', '(1) PP1'),
                                  ('pp2', '(2) PP1'),
                                  ('pp3', '(3) PP2'),
                                  ('pp4', '(4) PP3'),
                                  ('pp5', '(5) PP2'),
                                  ('pp6', '(6) PP2'),
                                  ('pp7', '(7) PP53'),
                                  ], string='ภงด.', default='pp7')
    wht_payment = fields.Selection([('pm1', '(1) With holding tax'),
                                     ('pm2', '(2) Forever'),
                                     ('pm3', '(3) Once'),
                                     ('pm4', '(4) Other'),
                                     ], string='การชำระ', default='pm1')


    invoice_id = fields.Many2one('account.move', string='Invoice', readonly=True, index=True)
    # voucher_id = fields.Many2one('account.voucher', string='Voucher', readonly=True, ondelete='cascade', index=True)
    cheque_move_id = fields.Many2one('account.cheque.move', string='Cheque Transaction', readonly=True, ondeleted='cascade', index=True)
    payment_id = fields.Many2one('account.payment', string='Payment', readonly=True, ondelete='cascade', index=True)
    credit_card_move_id = fields.Many2one('account.credit.card.move', string='Credit Card Transaction', ondeleted='cascade', index=True)
    bank_transfer_id = fields.Many2one('account.bank.transfer', string='Bank Transfer Transaction', ondeleted='cascade', index=True)
    bank_move_id = fields.Many2one('account.bank.move', string='Bank Move Transaction', ondeleted='cascade', index=True)
    move_id = fields.Many2one('account.move', string='Journal Entry', readonly=True,index=True)
    gov_move_id = fields.Many2one('account.move', string='Goverment Entry', readonly=True,index=True)
    # gov_date = fields.Date(string='Tax Gov. Date', required=True,index=True)
    gov_date = fields.Char(string='Tax Gov. Dat', size=6)

    sequence = fields.Integer("Sequence")



    move_state = fields.Selection(related='move_id.state', string='Status', readonly=True)
    manual = fields.Boolean(string="Manual",default=False)

    
    branch_id = fields.Many2one('res.branch',string="Branch")
    department_id = fields.Many2one('hr.department', 'Department', index=True, default= _default_department)
    project_id = fields.Many2one('project.project', 'Project')


    # # # # # # hr_expense_sheet_id = fields.Many2one('hr.expense.sheet', string='Expense Reports To Pay', ondeleted='cascade', index=True)
    
    tax_id = fields.Many2one('account.tax', string='Tax',required=True,index=True)
    tax_group = fields.Selection(related='tax_id.tax_group', string='Tax Group', selection=TYPE_TAXES, readonly=True, store=True,index=True)
    amortized_tax_id = fields.Many2one(related='tax_id.amortized_tax_id', string='Amortized Tax', index=True)
    name = fields.Char(string='Description', size=64)
    base = fields.Float(string='Base Amount', required=True, digits=dp.get_precision('Product Price'))
    amount = fields.Float(string='Tax Amount', required=True, digits=dp.get_precision('Product Price'))
    ref = fields.Char(string='Reference', size=64)
    date = fields.Date(string='Tax Invoice Date', required=False,index=True, default=fields.Date.context_today)
    date_report  = fields.Date(string='Report Date',index=True)
    partner_id = fields.Many2one('res.partner', string='Partner',index=True)
    partner_name = fields.Char(string='Partner Name')
    tax_id_no = fields.Char(size=100, string='Tax ID No')
    # partner_name = fields.Char(string='Partner Name', compute='_get_partner_detail')
    # tax_id_no = fields.Char(size=13, string='Tax ID No', compute='_get_partner_detail') 
    wht_type = fields.Selection([('pnd53','Company'), ('pnd3', 'Personal'),('pnd2', 'PND 2')], string='WHT Type',index=True)
    wht_payee = fields.Selection(
        [ ('once','Pay tax once')
        , ('always', 'Pay tax always')
        , ('wht', 'Withholding Tax')
        , ('other', 'Other')
        ], string='Payee',index=True)
    wht_payee_other = fields.Char(string='Payee Other', size=64)
    wht_filing_type  = fields.Selection(
        [ ('ord','Ordinary Filing')
        , ('add','Additional Filing')
        ], string='Filing Type',index=True)
    wht_filing_times = fields.Integer("Filing Times")
    account_id = fields.Many2one('account.account', string='Account',domain=[('deprecated', '=', False)], required=True)
    analytic_account_id = fields.Many2one('account.analytic.account', string='Analytic Account', index=True)

    assessable_type = fields.Selection(
        [ ('40_1','Section 40(1)(Salary, wages, allowances, bonuses, etc.)')
        , ('40_2','Section 40(2)(Fees, commission, etc.)')
        , ('40_3','Section 40(3)(Royalties, etc.)')
        , ('40_4a','Section 40(4)(a)(Interest, etc.)')
        , ('40_4b_1.1','Section 40(4)(b_1.1)(Dividend, money, profit sharing, etc., 30% of net profit)')
        , ('40_4b_1.2','Section 40(4)(b_1.2)(Dividend, money, profit sharing, etc., 25% of net profit)')
        , ('40_4b_1.3','Section 40(4)(b_1.3)(Dividend, money, profit sharing, etc., 20% of net profit)')
        , ('40_4b_1.4','Section 40(4)(b_1.4)(Dividend, money, profit sharing, etc. Other rates (specify ............ Of net profit))')
        , ('40_4b_2.1','Section 40(4)(b_2.1)(Net profit of corporate income tax exemption)')
        , ('40_4b_2.2','Section 40(4)(b_2.2)(Dividends or dividends of exempted income are not included as income for corporate income tax purposes)')
        , ('40_4b_2.3','Section 40(4)(b_2.3)(Net income minus net loss carried forward not exceeding 5 years prior to the current accounting period)')
        , ('40_4b_2.4','Section 40(4)(b_2.4)(Profit recognized as equity method)')
        , ('40_4b_2.5','Section 40(4)(b_2.5)(Other (specify) .....................)')
        , ('50_1','Section 50(1) Wages for advertising, rental, transportation, insurance premium, etc.)')
        , ('section_3','Section 3 Quattuordecim (Payable at the withholding tax under the order of the Department of Revenue issued under Section 3 Tres.Discount or any benefit due to the promotion. Awards in contest sweepstakes Display fees for public performers, wages for advertising, rental, transportation, insurance premium, etc.)')
        , ('other','Other(Note)(Other (specify)) .....................')
        ], string='Assessable Type')
    

    wht_cert_income_type = fields.Selection(
        selection=WHT_CERT_INCOME_TYPE, string="Type of Income", required=False
    )
    wht_cert_income_desc = fields.Char(
        string="Income Description", size=500, required=False
    )


    type_tax_use = fields.Selection(
        [ ('sale','Sale')
        , ('purchase','Purchase')
        ], string='Tax Application', required=True,)
    company_id = fields.Many2one('res.company', string='Company')

    state = fields.Selection(
        [ ('draft','Unposted'),('hold','Hold'),('open','Open')
        , ('canceled','Canceled'), ('obsolete','Obsolete')
        , ('done','Done')
        ], string='State', required=True,index=True,default='draft')


    tax_type = fields.Selection(
        [ ('due','Due')
        , ('undue','Undue')
        ], string='Due/Undue')

    base_ref = fields.Char(string='Doc Reference', required=False, copy=False, readonly=False, index=True, default=lambda self: _('/'))
    advance_clear_id =fields.Many2one('account.advance.clear', string='advance clear', readonly=True,index=True)
    petty_id=fields.Many2one('account.petty.payment', string='Petty Payment', readonly=True,index=True)
    tax_total = fields.Float("Actual Tax Amount")
    base_total = fields.Float("Actual Base Amount")

    # @api.model
    # def _get_journalDate(self):
    #     res = False
    #     if self.move_id :
    #         res = self.move_id.date or False
    #     return res
        
    move_date = fields.Date(related='move_id.date', string='Move Date', index=True, store=True, copy=False)  # related is required



    @api.onchange("wht_cert_income_type")
    def _onchange_wht_cert_income_type(self):
        if self.wht_cert_income_type:
            select_dict = dict(WHT_CERT_INCOME_TYPE)
            self.wht_cert_income_desc = select_dict[self.wht_cert_income_type]
            # # income_code = WHT_CODE_INCOME.search(
            # #     [
            # #         ("wht_cert_income_type", "=", self.wht_cert_income_type),
            # #         ("income_tax_form", "=", self.cert_id.income_tax_form),
            # #         ("is_default", "=", True),
            # #     ]
            # # )
            # # self.wht_cert_income_code = income_code or False
        else:
            self.wht_cert_income_desc = False
            # # self.wht_cert_income_code = False


    def set_draft(self):
        for tax in self:
            tax.write({'state' : 'draft'})
    
    def set_cancel(self):
        for tax in self:
            tax.write({'state' : 'canceled'})
    
    
    def _set_sequence(self):
        if not self:
           return
        if not self.tax_group:
            raise UserError(_('Account.Tax:Tax Type Null.'))
        tax_group = self.tax_group
        seq = tax_group
        # if tax_group=='vat':
        #     seq= tax_group
        # elif tax_group=='wht':
        #     seq='wht5'

        sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
        sequence_id = sequence_id and sequence_id[0] or False
        if sequence_id:
            res = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
            return res
        else:
            raise UserError(_('Please set sequence (Sequence Code : %s)'%('Please Check Tax Group code 6')))        



    def _set_sequence_wht(self,tax_group):

        sequence_id = self.env['ir.sequence'].search([('code','=',tax_group),('company_id','=',self.company_id.id)])
        sequence_id = sequence_id and sequence_id[0] or False
        if sequence_id:
            res = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
            return res
        else:
            raise UserError(_('Please set sequence (Sequence Code : %s)'%('Please Check Tax Group code 5')))        



    @api.model
    def default_get(self, fields):
        rec = super(AccountTaxLine, self).default_get(fields)
        # # # # if 'invoice_id' in fields:
        # # # #     rec["department_id"] = self.env.company.id
        if 'company_id' in fields:
            rec["company_id"] = self.env.company.id
        if 'date' in fields:
            rec["date"] = self._context.get('date', False)
        if 'partner_id' in fields:
            rec["partner_id"] = self._context.get('partner_id', False)
        if 'type_tax_use' in fields:
            rec['type_tax_use'] = self._context.get('type_tax_use','sale')
        if 'state' in fields:
            rec['state'] = "draft"
        if 'wht_payee' in fields:
            rec['wht_payee'] = "wht"
        if 'wht_filing_type' in fields:
            rec['wht_filing_type'] = "ord"
        if 'assessable_type' in fields:
            rec['assessable_type'] = "other"
        return rec

    @api.onchange('base', 'tax_id')
    def _onchange_base_amount(self):
        if self.tax_id:
            tax = self.tax_id
            base = self.base
            res = tax._compute_amount(base_amount=base, price_unit=base)
            if res:
                self.amount = res

    @api.onchange('tax_id', 'base')
    def _onchange_tax(self):
        if self.tax_id:
            tax = self.tax_id
            res = tax.compute_all(self.base)
            account_id  = self.tax_id.mapped('invoice_repartition_line_ids.account_id')
            # self.account_id = res['taxes'][0]['account_id']
            self.account_id = account_id.id or False
            self.type_tax_use = self.tax_id and self.tax_id.type_tax_use  or 'none'
            self.name = self.tax_id.name_get()[0][1]

    @api.onchange('partner_id')
    def _onchange_partner(self):
        for line in self:

            if line.partner_id:
                partner = line.partner_id

                wht_type = partner.wht_type
                partner_name = partner.name
                tax_id_no = partner.vat
                line.update({
                    'wht_type':wht_type,
                    'partner_name':partner_name or '/',
                    'tax_id_no':tax_id_no,
                })

                # self.wht_type = wht_type
                # self.partner_name = partner_name or '/'
                # self.tax_id_no = tax_id_no

    
    def group_partner(self,lines,cur,context=None):
        # update list of base_ref
        groups = {}
        for line in lines:
            key = (line.get('tax_group',False),line.get('partner_id',False))
            if key:
                groups.setdefault(key,[]).append(line['base_ref'])

        if groups:
            for line in lines:
                key = line['tax_group']
                # key = (line.get('tax_group',False),line.get('partner_id',False))
                # # # # if key and groups[key]:
                # # # #     base_refs = ','.join(groups[key])
                # # # #     line['base_ref'] = base_refs or False

        tax_grouped={}
        for val in lines:
            #wht group , VAT group by invoice_id
            optional_group_key = ()

            if val.get('group_key',False):
                optional_group_key = (val['group_key'])

            key = (val['tax_id'],val['partner_id'],optional_group_key)

            if not key in tax_grouped:
                tax_grouped[key] = val
            else:
                tax_grouped[key]['base'] += val['base']
                tax_grouped[key]['amount'] += val['amount']

        tax_grouped = self._finalize(tax_grouped, context)
        return tax_grouped

    
    def group_lines(self,lines,cur,context=None):
        # update list of base_ref
        groups = {}
        for line in lines:
            key = line.get('tax_group',False)
            if key:
                groups.setdefault(key,[]).append(line['id'])

        if groups:
            for line in lines:
                #key = line['tax_group']
                key = line.get('tax_group',False)
                if key and groups[key]:
                    base_refs = ','.join(groups[key])
                    line['base_ref'] = base_refs or False

        tax_grouped={}
        for val in lines:
            #wht group , VAT group by invoice_id
            optional_group_key = ()

            if val.get('group_key',False):
                optional_group_key = (val['group_key'])

            key = (val['tax_id'],optional_group_key)

            if not key in tax_grouped:
                tax_grouped[key] = val
            else:
                tax_grouped[key]['base'] += val['base']
                tax_grouped[key]['amount'] += val['amount']

        tax_grouped = self._finalize(tax_grouped, context)
        return tax_grouped

    def _finalize(self, tax_grouped, context=None):
        res = []
        for k,v in tax_grouped.items():
            if v['amount']+v['base'] == 0:
                del tax_grouped[k]
            res.append(v)

        return res

    
    def button_cancel(self):
        if not self:
           return
        if not self.move_id and self.type_tax_use=='purchase' and self.tax_group=='wht':
            self.write({'ref':False})
        self._cr.execute(""" update account_tax_line set state='canceled' where id = %s """%(self.id))
        return True

    #
    #def unlink(self):
        #raise UserError(_('You cannot delete. You must cancel only.'))




    
    def action_open_tax_edit(self):
        self.ensure_one()
        if self.tax_group == 'vat':
            return {
                'name': _('VAT'),
                'view_type': 'form',
                'view_mode': 'form',
                'res_model': 'account.tax.line',
                'view_id': self.env.ref('ap_account_thai.view_tax_line_form_edit').id,
                'type': 'ir.actions.act_window',
                'res_id': self.id,
                'target': 'new',
                'tag': 'reload',
            }
        elif self.tax_group == 'wht':

            return {
                'name': _('WHT'),
                'view_type': 'form',
                'view_mode': 'form',
                'res_model': 'account.tax.line',
                'view_id': self.env.ref('ap_account_thai.view_default_wht_line_form_edit').id,
                'type': 'ir.actions.act_window',
                'res_id': self.id,
                'target': 'new',
                'tag': 'reload',
            }



    
    def posted(self):

        account_name=False

        # if not self:
        #    return
        journal = self.env['account.journal'].search([('type', '=', 'general'),('code', '=', 'TAXES'),('company_id', '=', self.company_id.id)], limit=1)
        end_month_date = datetime.today().date() 
        if not account_name:
            end_month_date = end_month_date.strftime(DF)
            sequence_id = journal.sequence_id
            if sequence_id:
                name = sequence_id.with_context(ir_sequence_date=end_month_date).next_by_id()
            else:
                raise UserError(_('Please set sequence (Sequence Code : %s)'%('misc journal')))
            account_name = name


        currency = self.company_id.currency_id


        #add fields Referent by model and id
        aref = 'account.tax.line,%s'%(self.id)
        for obj in self:
            vals={
                "name": account_name,
                "ref": obj.name,
                # 'partner_id': partner.id,
                "journal_id": journal.id,
                "date": end_month_date,
                'currency_id': currency.id,
                'company_id':obj.company_id.id,
                'state':'draft',
                "origin": obj.name,
                "aref":aref,
                "ref":obj.ref,
                "department_id":obj.department_id and obj.department_id.id or False,
                "branch_id":obj.branch_id and obj.branch_id.id or False,
                'line_ids': [],
            }

            # credit
            if obj.amount > 0:
                amount =obj.amount
                lines_vals={
                    "account_id": obj.account_id.id,
                    "amount_currency":obj.amount,
                    "currency_id": currency.id,

                    "debit": amount>0.0 and amount or 0.0,
                    "credit": amount<0.0 and -amount or 0.0,
                    
                    "name": obj.name,
                    "date": end_month_date,
                }
                vals['line_ids'].append((0, 0, lines_vals))

                lines_vals={
                    "account_id": obj.account_id.id,
                    "amount_currency":obj.amount*-1,
                    "currency_id": currency.id,
                    "debit": amount<0.0 and -amount or 0.0,
                    "credit": amount>0.0 and amount or 0.0,
                    "name": obj.name,
                    "date": end_month_date,
                }
                vals['line_ids'].append((0, 0, lines_vals))



            #debit
            if obj.amount < 0:
                amount =obj.amount

                # amount = self._convert_amount(obj.amount_diff)
                lines_vals={
                    "account_id": obj.account_id.id,
                    "amount_currency":obj.amount * -1,
                    "currency_id": currency.id,
                    "debit": amount<0.0 and -amount or 0.0,
                    "credit": amount>0.0 and amount or 0.0,
                    "name": obj.name,
                    "date": end_month_date,
                }
                vals['line_ids'].append((0, 0, lines_vals))


                lines_vals={
                    "account_id": obj.account_id.id,
                    "amount_currency":obj.amount * -1,
                    "currency_id": currency.id,
                    "debit": amount>0.0 and amount or 0.0,
                    "credit": amount<0.0 and -amount or 0.0,
                    "name": obj.name,
                    "date": end_month_date,
                }
                vals['line_ids'].append((0, 0, lines_vals))

            if not obj.move_id and obj.manual:
                doc_no = False
                ref_name = False
                if obj.base_ref == '/':
                    if obj.tax_group:
                        doc_no = self._set_sequence_wht(obj.tax_group)
                    else:
                        raise UserError(_('Please set sequence (Sequence Code : %s)'%('Please Check Tax Group code 4')))  
                else:
                    doc_no = obj.base_ref

                move = self.env["account.move"].create(vals)
                move.post()
                


                if obj.tax_group == 'vat' and obj.invoice_id:
                    ref_name = obj.invoice_id.invoice_name

                else:
                    ref_name = doc_no

                datas = {
                        'state':'open',
                        'move_id': move.id,
                        'ref': ref_name,
                        'base_ref': doc_no,
                        'type_tax_use' : obj.tax_id.type_tax_use or 'none'
                    }

                if obj.invoice_id and obj.invoice_id.invoice_date:
                    datas.update({'date' : obj.invoice_id.invoice_date})
                if obj.payment_id:
                    datas.update({'date' : obj.payment_id.date})



                obj.write(datas)

                

            # if obj.move_id and obj.manual:
            #     obj.move_id.write(vals)


        return True




    # @api.model
    # def create(self, vals):
    #     res = super(AccountTaxLine, self).create(vals)
    #     res.date_report = res.date
    #     res.type_tax_use = res.tax_id.type_tax_use

    #     if 'manual' in vals:
    #         if vals['manual']:
    #             res.action_move_tax_create()

    #     return res



    # 
    # def write(self, vals):
    #     rec = super(AccountTaxLine, self).write(vals)
    #     if 'manual' in vals:
    #         if vals['manual']:
    #             rec.action_move_tax_create()

    #     return rec

    
    def print_report_pdf(self):
        # alias_domain = self.env['ir.config_parameter'].sudo().get_param('web.report.url')
        company = self.env.company
        alias_domain = company.social_github
        context = dict(self._context or {})
        active_ids = context.get('active_ids', []) or []
        parm = ','.join(map(str, active_ids)) 
        if active_ids == []:
            # active_id = context.get('active_id', []) or []
            # parm = ','.join(map(str, active_id)) 
            parm= str(self.id)

        if not alias_domain:
            raise ValidationError(_('alias_domain'))
        client_action = {'type': 'ir.actions.act_url',
                         'name': 'รายการภาษี',
                         'target': 'current',
                         'url': alias_domain + '/htc/tax_line&IDS=%7B' + parm + '%7D&output=pdf',
                         }
        return client_action

    
    def print_report_pdf_all(self):
        alias_domain = self.env['ir.config_parameter'].sudo().get_param('web.report.url')
        company = self.env.company
        alias_domain = company.social_github
        context = dict(self._context or {})
        active_ids = context.get('active_ids', []) or []
        parm = ','.join(map(str, active_ids)) 
        if active_ids == []:
            # active_id = context.get('active_id', []) or []
            # parm = ','.join(map(str, active_id)) 
            parm= str(self.id)

        if not alias_domain:
            raise ValidationError(_('alias_domain'))
        client_action = {'type': 'ir.actions.act_url',
                         'name': 'รายการภาษี',
                         'target': 'current',
                         'url': alias_domain + '/htc/tax_line_all&IDS=%7B' + parm + '%7D&output=xls',
                         }
        return client_action