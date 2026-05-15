# -*- coding: utf-8 -*-
import json
import time
from datetime import time ,datetime
from odoo import api, fields, models, _
from odoo.tools import safe_eval
from odoo.tools.misc import formatLang, format_date
from odoo.exceptions import RedirectWarning, UserError, ValidationError
from odoo.addons.ap_account_thai.models.num2word import num2word
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT
from odoo.tools.safe_eval import safe_eval

class AccountMove(models.Model):
    _inherit = "account.move"
    _CONTROL_STATE={"draft":[("readonly",False)]}
    

    # fiscal_year_id = fields.Many2one('account.fiscal.year')

    # # doc_type = fields.Selection(related='partner_id.source_type', string="Doc Type", store=True, readonly=True)

    fiscal_year = fields.Many2one(
        'account.fiscal.year', string="Fiscal Year", store=True)
    # # @api.returns('self')
    # # def _default_department(self):
        # # emp = self.env['hr.employee'].sudo().search([('user_id', '=', self.env.uid),('company_id', '=', self.env.company.id)], limit=1)
        # # return emp.department_id if emp and emp.department_id else False

    # @api.depends('employee_id')
    # def _get_info(self):
        # for obj in self:
            # obj.branch_id = obj.department_id = False
            # if obj.employee_id:
                # user = obj.employee_id.user_id
                # if user and user.branch_ids:

                    # branch_ids = user.branch_ids.filtered(lambda a: a.company_id == self.company_id)
                    # obj.branch_id = branch_ids[0].id if branch_ids else False
                # if obj.employee_id.companies and obj.employee_id.department_ids :
                    # department_ids = obj.employee_id.department_ids 
                    # obj.department_id = self.env['hr.department'].search([('id', 'in', department_ids.ids), ('company_id', '=', self.env.company.id)], limit=1)

    employee_id = fields.Many2one('hr.employee', 'Employee', index=True, default=lambda self: self.env.user.employee_id,track_visibility='onchange' )
    # branch_id = fields.Many2one('res.branch',string="Branch", readonly=True , compute= '_get_info' ,store=True,tracking=5)
    # department_id = fields.Many2one('hr.department',string="Department", readonly=True , compute= '_get_info' ,store=True,tracking=5)
    
    branch_id = fields.Many2one('res.branch',string="Branch" ,store=True,tracking=5)
    department_id = fields.Many2one('hr.department',string="Department",store=True,tracking=5)



    currency_rate_date = fields.Date("Exchange Rate Date", readonly=True, states={'draft': [('readonly', False)]}, index=True,)

    period_id = fields.Many2one("account.fixed.asset.period", "Period", index=True)


#######################################################################################################################################################################################
    @api.model
    def _get_currency_rate(self):

        currency_rate = 1.0
        if self.company_id.currency_id != self.currency_id:
            date_order = datetime.combine(self.invoice_date or datetime.today(), datetime.min.time())
            type = 'sell'
            if self.partner_type == 'supplier':
                type = 'buy'
            currency_rate = self.env['res.currency']._get_conversion_custom_rate(self.company_id.currency_id, self.currency_id, self.company_id, date_order,type) or 1
        return currency_rate   

    @api.model
    def _get_currency_rate_invert(self):
        currency_rate = 1.0
        if self.company_id.currency_id != self.currency_id:
            date_order = datetime.combine(self.invoice_date or datetime.today(), datetime.min.time())
            type = 'sell'
            if self.partner_type == 'supplier':
                type = 'buy'
            currency_rate = self.env['res.currency']._get_conversion_custom_rate(self.company_currency_id, self.currency_id, self.company_id, date_order,type) or 1
        return round(1/(currency_rate or 1 ),2)


    company_currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True,help='Utility field to express amount currency')
    post_user_id = fields.Many2one(
        'res.users', string='User Post', index=True, tracking=2, default=lambda self: self.env.user )


    # @api.onchange('invoice_date')
    # def onchange_invoice_date(self):
        # self.date_due_bill_issue = self.invoice_date

    # # # @api.onchange('invoice_line_ids')
    # # # def _onchange_invoice_line_ids(self):
    # # #     current_invoice_lines = self.line_ids.filtered(lambda line: not line.exclude_from_invoice_tab)
    # # #     zero_invoice_lines = self.line_ids.filtered(lambda line: line.balance == 0)

    # # #     others_lines = self.line_ids - current_invoice_lines - zero_invoice_lines
    # # #     if others_lines and current_invoice_lines - self.invoice_line_ids:
    # # #         others_lines[0].recompute_tax_line = True
    # # #     self.line_ids = others_lines + self.invoice_line_ids
    # # #     self._onchange_recompute_dynamic_lines()


    # # # # @api.onchange('currency_id','company_id','invoice_date')
    # # # # def onchange_currency_id(self):
    # # # #     for order in self:
    # # # #         if not order.currency_id:
    # # # #             return
    # # # #         company_currency_id = order.company_id.currency_id
    # # # #         currency_rate = 1.0
    # # # #         if company_currency_id != order.currency_id:
    # # # #             date_order = datetime.combine(order.invoice_date or datetime.today(), datetime.min.time())
    # # # #             type = 'sell'
    # # # #             if order.partner_type == 'supplier':
    # # # #                 type = 'buy'
    # # # #             currency_rate = order.env['res.currency']._get_conversion_custom_rate(company_currency_id, order.currency_id, order.company_id, date_order,type) or 1
    # # # #         order.currency_rate = currency_rate
    # # # #         order.currency_rate_invert = round(1/currency_rate,2)
            



#######################################################################################################################################################################################

    # @api.onchange('fiscal_position_id')
    # def _onchange_fiscal_position_id(self):


        # if not self.fiscal_position_id:
            # return
        # if self.is_sale_document(include_receipts=True) and self.partner_id:
            # self.invoice_payment_term_id = self.partner_id.property_payment_term_id or self.invoice_payment_term_id
            # new_term_account = self.partner_id.commercial_partner_id.property_account_receivable_id
            # self.narration = self.company_id.with_context(lang=self.partner_id.lang).invoice_terms
        # elif self.is_purchase_document(include_receipts=True) and self.partner_id:
            # self.invoice_payment_term_id = self.partner_id.property_supplier_payment_term_id or self.invoice_payment_term_id
            # new_term_account = self.partner_id.commercial_partner_id.property_account_payable_id
        # else:
            # new_term_account = None


        # for line in self.line_ids:
            # if new_term_account and line.account_id.user_type_id.type in ('receivable', 'payable'):
                # line.account_id = self.fiscal_position_id.map_account(new_term_account)
            # elif line.account_id.user_type_id.type not in ('receivable', 'payable'):
    
                # line.account_id = self.fiscal_position_id.map_account(line.account_id)


    # # @api.onchange('date', 'currency_id','currency_rate_invert')
    # # def _onchange_currency(self):
    # #     currency = self.currency_id or self.company_id.currency_id

    # #     if self.is_invoice(include_receipts=True):
    # #         for line in self._get_lines_onchange_currency():
    # #             line.currency_id = currency
    # #             line._onchange_currency()
    # #     else:
    # #         for line in self.line_ids:
    # #             line._onchange_currency()

    # #     self._recompute_dynamic_lines(recompute_tax_base_amount=False)



    def cmd_remove_move_reconcile(self):
        partner = False
        for move in self:
            move.mapped('line_ids').remove_move_reconcile()


    @api.depends("wht_lines")
    def _assembly_type_other(self):
        partner = False
        for obj in self:
            base_40_1 = base_40_2 = base_40_3 = base_40_4a = base_40_4b_1_1 = base_40_4b_1_2 = base_40_4b_1_3 = base_40_4b_1_4 = base_40_4b_2_1 = base_40_4b_2_2 = base_40_4b_2_3 = base_40_4b_2_4 = base_40_4b_2_5 = base_section_3 = base_other = 0.0
            amount_40_1 = amount_40_2 = amount_40_3 = amount_40_4a = amount_40_4b_1_1 = amount_40_4b_1_2 = amount_40_4b_1_3 = amount_40_4b_1_4 = amount_40_4b_2_1 = amount_40_4b_2_2 = amount_40_4b_2_3 = amount_40_4b_2_4 = amount_40_4b_2_5 = amount_section_3 = amount_other = 0.0
            data_40_1 = data_40_1 = data_40_2 = data_40_3 = data_40_4a = data_40_4b_1_1 = data_40_4b_1_2 = data_40_4b_1_3 = data_40_4b_1_4 = data_40_4b_2_1 = data_40_4b_2_2 = data_40_4b_2_3 = data_40_4b_2_4 = data_40_4b_2_5 = data_section_3 = data_other = ''

            for wht in obj.wht_lines:
                partner = wht.partner_id and wht.partner_id.id or False
                if wht.assessable_type == '40_1':
                    base_40_1 += wht.base
                    amount_40_1 += wht.amount
                    data_40_1 = str(wht.date)+','+str(base_40_1)+','+str(amount_40_1)
                elif wht.assessable_type == '40_2':
                    base_40_2 += wht.base
                    amount_40_2 += wht.amount
                    data_40_2 = str(wht.date)+','+str(base_40_2)+','+str(amount_40_2)
                elif wht.assessable_type == '40_3':
                    base_40_3 += wht.base
                    amount_40_3 += wht.amount
                    data_40_3 = str(wht.date)+','+str(base_40_3)+','+str(amount_40_3)
                elif wht.assessable_type == '40_4a':
                    base_40_4a += wht.base
                    amount_40_4a += wht.amount
                    data_40_4a = str(wht.date)+','+str(base_40_4a)+','+str(amount_40_4a)
                elif wht.assessable_type == '40_4b_1.1':
                    base_40_4b_1_1 += wht.base
                    amount_40_4b_1_1 += wht.amount
                    data_40_4b_1_1 = str(wht.date)+','+str(base_40_4b_1_1)+','+str(amount_40_4b_1_1)
                elif wht.assessable_type == '40_4b_1.2':
                    base_40_4b_1_2 += wht.base
                    amount_40_4b_1_2 += wht.amount
                    data_40_4b_1_2 = str(wht.date)+','+str(base_40_4b_1_2)+','+str(amount_40_4b_1_2)
                elif wht.assessable_type == '40_4b_1.3':
                    base_40_4b_1_3 += wht.base
                    amount_40_4b_1_3 += wht.amount
                    data_40_4b_1_3 = str(wht.date)+','+str(base_40_4b_1_3)+','+str(amount_40_4b_1_3)
                elif wht.assessable_type == '40_4b_1.4':
                    base_40_4b_1_4 += wht.base
                    amount_40_4b_1_4 += wht.amount
                    data_40_4b_1_4 = str(wht.date)+','+str(base_40_4b_1_4)+','+str(amount_40_4b_1_4)
                elif wht.assessable_type == '40_4b_2.1':
                    base_40_4b_2_1 += wht.base
                    amount_40_4b_2_1 += wht.amount
                    data_40_4b_2_1 = str(wht.date)+','+str(base_40_4b_2_1)+','+str(amount_40_4b_2_1)
                elif wht.assessable_type == '40_4b_2.2':
                    base_40_4b_2_2 += wht.base
                    amount_40_4b_2_2 += wht.amount
                    data_40_4b_2_2 = str(wht.date)+','+str(base_40_4b_2_2)+','+str(amount_40_4b_2_2)
                elif wht.assessable_type == '40_4b_2.3':
                    base_40_4b_2_3 += wht.base
                    amount_40_4b_2_3 += wht.amount
                    data_40_4b_2_3 = str(wht.date)+','+str(base_40_4b_2_3)+','+str(amount_40_4b_2_3)
                elif wht.assessable_type == '40_4b_2.4':
                    base_40_4b_2_4 += wht.base
                    amount_40_4b_2_4 += wht.amount
                    data_40_4b_2_4 = str(wht.date)+','+str(base_40_4b_2_4)+','+str(amount_40_4b_2_4)
                elif wht.assessable_type == '40_4b_2.5':
                    base_40_4b_2_5 += wht.base
                    amount_40_4b_2_5 += wht.amount
                    data_40_4b_2_5 = str(wht.date)+','+str(base_40_4b_2_5)+','+str(amount_40_4b_2_5)
                elif wht.assessable_type == 'section_3':
                    base_section_3 += wht.base
                    amount_section_3 += wht.amount
                    data_section_3 += str(wht.date)+','+str(base_section_3)+','+str(amount_section_3)
                elif wht.assessable_type == 'other':
                    base_other += wht.base
                    amount_other += wht.amount
                    data_other = str(wht.date)+','+str(base_other)+','+str(amount_other)+','+str(wht.name)
            obj.assembly_type_other = data_other
            obj.assembly_type_40_1 = data_40_1
            obj.assembly_type_40_2 = data_40_2
            obj.assembly_type_40_3 = data_40_3
            obj.assembly_type_40_4a = data_40_4a
            obj.assembly_type_40_4b_1_1 = data_40_4b_1_1
            obj.assembly_type_40_4b_1_2 = data_40_4b_1_2
            obj.assembly_type_40_4b_1_3 = data_40_4b_1_3
            obj.assembly_type_40_4b_1_4 = data_40_4b_1_4
            obj.assembly_type_40_4b_2_1 = data_40_4b_2_1
            obj.assembly_type_40_4b_2_2 = data_40_4b_2_2
            obj.assembly_type_40_4b_2_3 = data_40_4b_2_3
            obj.assembly_type_40_4b_2_4 = data_40_4b_2_4
            obj.assembly_type_40_4b_2_5 = data_40_4b_2_5
            obj.assembly_type_section_3 = data_section_3
            obj.partner_wht_id = partner

    def _get_amount_word_wht(self):
        amount = 0.0
        for obj in self:
            for wht in obj.wht_lines:
                amount += wht.amount
            obj.amount_word_wht = num2word(amount,l='th_TH')


    @api.depends("wht_lines")
    def _amount_base_wht(self):
        amount_base_wht=0.0
        amount_wht=0.0
        for obj in self:
            for wht in obj.wht_lines:
                amount_wht += wht.type_tax_use=="purchase" and wht.amount or 0.0
                amount_base_wht += wht.type_tax_use=="purchase" and wht.base or 0.0
            obj.amount_base_wht = amount_base_wht
            obj.amount_wht = amount_wht



    # Fields
    invoice_name = fields.Char(string='Invoice Number', required=True, readonly=False, copy=False, default='/')
    vat_lines = fields.One2many('account.tax.line', 'invoice_id', string='VAT Lines', domain=[('tax_id.tax_group_id.tax_type', '=', 'vat')], readonly=1, states=_CONTROL_STATE ,copy =False)
    wht_lines = fields.One2many('account.tax.line', 'invoice_id', string='WHT Lines', domain=[('tax_id.tax_group_id.tax_type', '=', 'wht')], readonly=1, states=_CONTROL_STATE ,copy =False)
    # # deposit_line = fields.One2many('account.deposit.line', 'invoice_id', string='Invoice Lines',readonly=True, states={'draft': [('readonly', False)]}, copy=True)

    manual_vat = fields.Boolean("Manual VAT", states={'draft': [('readonly', False)]}, copy=False)
    manual_wht = fields.Boolean("Manual WHT", states={'draft': [('readonly', False)]}, copy=False)
    is_amount_deposit_remain = fields.Boolean("Is Amount Deposit Remain",default=True)



    cheques = fields.One2many('account.cheque', 'move_id', string='Cheques',)


    revert_id = fields.Many2one('account.move', string='Revert Entry',
        readonly=True, index=True, copy=False,
        help="Link to the Reverse Entries.")

    ref = fields.Char(string='Reference', copy=False, readonly=False)
    origin = fields.Char(string="Source Document")
    aref = fields.Reference([('account.invoice', 'Invoice'),('account.voucher','Voucher'),('account.payment', 'Payment'),('account.petty.payment', 'Petty Cash Payment'),('account.petty.received', 'Petty Cash Received'),('account.advance', 'Advance'),('account.advance.clear', 'Advance Clear'),('account.bank.move','Bank Transaction'),('account.bank.transfer','Bank Transfer'),('account.cheque.move','Cheque Transaction'),('account.cheque.transfer','Cheque Transfer'),('account.credit.card.move','Credit Card Transaction'),('hr.expense.sheet','Expense Sheet')],string ='Relate To',index=True)

    amount_wht = fields.Monetary(string='WHT', readonly=True, compute='_amount_base_wht')
    assembly_type_40_1 = fields.Char("40_1", compute="_assembly_type_other", readonly=True)
    assembly_type_40_2 = fields.Char("40_2", compute="_assembly_type_other", readonly=True)
    assembly_type_40_3 = fields.Char("40_3", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4a = fields.Char("40_4a", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_1_1 = fields.Char("40_4b_1_1", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_1_2 = fields.Char("40_4b_1_2", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_1_3 = fields.Char("40_4b_1_3", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_1_4 = fields.Char("40_4b_1_4", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_1 = fields.Char("40_4b_2_1", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_2 = fields.Char("40_4b_2_2", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_3 = fields.Char("40_4b_2_3", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_4 = fields.Char("40_4b_2_4", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_5 = fields.Char("40_4b_2_5", compute="_assembly_type_other", readonly=True)
    assembly_type_section_3 = fields.Char("40_4b_section_3", compute="_assembly_type_other", readonly=True)
    assembly_type_other = fields.Char("40_4b_other", compute="_assembly_type_other", readonly=True)
    amount_base_wht = fields.Monetary(string='WHT Base', readonly=True, compute='_amount_base_wht')
    amount_word_wht =  fields.Char(string="Amount Word Wht", readonly=True , compute= '_get_amount_word_wht')
    partner_wht_id = fields.Many2one("res.partner", "Partner" , compute="_assembly_type_other", readonly=True)

    ###########################################################################################################################
    check_vat = fields.Boolean("Check Vat",compute= '_get_check_vat',default=False)
    check_doc_no = fields.Char(string="Doc No.",compute= '_get_doc_no')
    taxinvoice_no = fields.Char(string='Tax Invoice No.', default='', compute= '_check_doc_type')
    check_doc_type = fields.Char(string='Document Type', default='', compute= '_check_doc_type')
    tax_invoice_id = fields.Char(string='Tax Invoice No')
    tax_invoice_date = fields.Date(string='Tax Invoice Date')
    date_posted = fields.Date(string='Posted Date',readonly=True, states={'draft': [('readonly', False)]}, default=fields.Date.context_today, index=True)
    date_due_bill_issue = fields.Date(string='Due Date Bill Issue',
            readonly=True, states={'draft': [('readonly', False)]}, index=True)

    amount_deposit_remain = fields.Monetary("Remain. Desposit", compute="get_deposit", default=0)
    amount_deposit = fields.Monetary("Deposit Amount", compute="get_deposit", default=0)
    amount_deposit_txt = fields.Char(string="Deposit Amount",compute= 'get_deposit' ,readonly=False)
    ###########################################################################################################################
    project_id = fields.Many2one('project.project', 'Project', track_visibility='always')

    # ==== Display purpose fields ====
    partner_type = fields.Selection([('customer', 'Customer'), ('supplier', 'Vendor')], compute='_compute_invoice_filter_type_domain', store=True,index=True,)
    invoice_filter_type_domain = fields.Char(compute='_compute_invoice_filter_type_domain',
        help="Technical field used to have a dynamic domain on journal / taxes in the form view.")

    type = fields.Selection(selection=[
            ('entry', 'Journal Entry'),
            ('out_invoice', 'Customer Invoice'),
            ('out_refund', 'Customer Credit Note'),
            ('in_invoice', 'Vendor Bill'),
            ('in_refund', 'Vendor Credit Note'),
            ('out_receipt', 'Sales Receipt'),
            ('in_receipt', 'Purchase Receipt'),
            # deposit
            ('out_deposit','Receipt Deposit'),
            ('in_deposit','Payment Deposit'),
            # cash
            ('out_cash','Cash Sale'),
            ('in_cash','Cash Vendor'),

        ], string='Type', required=True, store=True, index=True, readonly=True, tracking=True,
        default="entry", change_default=True)


    # ||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||
    # ||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||
    # # # @api.onchange('currency_id','invoice_date','currency_rate_invert')
    # # # def onchange_currency_id(self):
    # # #     currency_id = self.currency_id.id

    # # #     currency = self.env["res.currency"].browse(currency_id)
    # # #     if currency:
    # # #         if self.type in ('out_invoice','out_refund','out_charge','out_deposit','received'):
    # # #             self.currency_rate = currency.sell_rate
    # # #             self.currency_rate_date = currency.date
    # # #         else:
    # # #             self.currency_rate = currency.rate
    # # #             self.currency_rate_date = currency.date
    # # #         if self.currency_rate_invert > 0:
    # # #             self.currency_rate = 1/self.currency_rate_invert
    # # #             self.currency_rate_date = currency.date     





    def _get_check_vat(self):
        check_vat = False
        for obj in self:
            for vat in obj.vat_lines:
                if not vat.tax_id.amortized_tax_id:
                    check_vat = True
            obj.check_vat = check_vat

    def _get_doc_no(self):
        check_doc_no = ""
        for obj in self:
            for vat in obj.vat_lines:
                check_doc_no = vat.ref
            obj.check_doc_no = check_doc_no

    @api.depends('vat_lines')
    def _check_doc_type(self):
        for obj in self:
            taxinvoice_no = ""
            doc_type = "rec"
            if obj.vat_lines:
                doc_type = "tax"
                for line in obj.vat_lines:
                    if line.tax_id.type_tax_use == 'sale' and not line.tax_id.amortized_tax_id:
                        taxinvoice_no = line.ref if taxinvoice_no == "" else taxinvoice_no

            obj.taxinvoice_no = taxinvoice_no
            obj.check_doc_type = doc_type

    def _get_tax_invioce(self):
        for obj in self:
            check = []
            for line in obj.vat_lines:
                if not check:
                    obj.tax_invoice_id = line.ref
                    obj.tax_invoice_date = line.date


    def compute_taxes(self,asset=None):
        """Function used in other module to compute the taxes on a fresh invoice created (onchanges did not applied)"""
        if asset:
            asset = self.env['account.asset.asset'].search([('number', '=',self.origin)])
        if self.state !='draft':
            return

        account_tax_line = self.env['account.tax.line']
        ctx = dict(self._context)
        for invoice in self:
            if invoice.manual_vat:
                return
            # Delete non-manual tax lines
            self._cr.execute("DELETE FROM account_tax_line WHERE invoice_id=%s", (invoice.id,))

            # self.invalidate_cache()
            self.env.invalidate_all()

            # Generate one tax line per tax, however many invoice lines it's applied to
            tax_grouped = invoice.get_taxes_values(asset)

            # Create new tax lines
            reff = invoice.ref or False
            if invoice.type in ['out_invoice', 'out_refund']:
                
                if invoice.sale_type_id and invoice.sale_type_id.tax_type == 'due':
                    reff = invoice.invoice_name


            for tax in tax_grouped.values():

                tax.update({
                    "partner_id": invoice.partner_id and invoice.partner_id.id or False,
                    "tax_id_no": invoice.partner_id and invoice.partner_id.vat or False,
                    "partner_name": invoice.partner_id and invoice.partner_id.name ,
                    "date": invoice.invoice_date or invoice.date_posted and invoice.date_posted or time.strftime(DEFAULT_SERVER_DATETIME_FORMAT),

                    "ref": reff or False,
                    "type_tax_use": 'purchase' if invoice.type in ['in_invoice', 'in_refund'] else 'sale',
                    "base_ref": reff,


                })
                account_tax_line.create(tax)

     
        return   

    def button_cancel(self):
        self.mapped('line_ids').remove_move_reconcile()
        self.mapped('vat_lines').unlink()
        self.mapped('wht_lines').unlink()
        self.write({'name': '/' , 'state': 'cancel'})


    def cmd_cancel(self):
        self.mapped('line_ids').remove_move_reconcile()
        self.mapped('vat_lines').unlink()
        self.mapped('wht_lines').unlink()
        self.write({'state': 'cancel'})



    def button_draft(self):
        AccountMoveLine = self.env['account.move.line']
        excluded_move_ids = []

        if self._context.get('suspense_moves_mode'):
            excluded_move_ids = AccountMoveLine.search(AccountMoveLine._get_suspense_moves_domain() + [('move_id', 'in', self.ids)]).mapped('move_id').ids

        for move in self:

            if move in move.line_ids.mapped('full_reconcile_id.exchange_move_id'):
                raise UserError(_('You cannot reset to draft an exchange difference journal entry.'))
            if move.tax_cash_basis_rec_id:
                raise UserError(_('You cannot reset to draft a tax cash basis journal entry.'))
            if move.restrict_mode_hash_table and move.state == 'posted' and move.id not in excluded_move_ids:
                raise UserError(_('You cannot modify a posted entry of this journal because it is in strict mode.'))
            # We remove all the analytics entries for this journal
            move.mapped('line_ids.analytic_line_ids').unlink()

        self.mapped('line_ids').remove_move_reconcile()

        self.write({'state': 'draft'})


    def get_taxes_values(self,asset=None):
        res = {}
        sign = self.type in ['in_refund', 'out_refund'] and -1 or 1
        taxes = False
        for line in self.invoice_line_ids:
            #kitcle4113
            
            # commend for odoo15
            # amount = line.after_global_discount and line.after_global_discount  or line.price_subtotal
            # commend for odoo15
            
            # commend for odoo15 
            amount = line.price_subtotal
            

            if asset:
                if line.tax_ids:

                    taxes = asset.tax_id.compute_all(amount * sign, self.currency_id, 1, line.product_id, self.partner_id)['taxes']

            else:
                if line.tax_ids:
    
                    taxes = line.tax_ids.compute_all(amount * sign, self.currency_id, 1, line.product_id, self.partner_id)['taxes']
            if taxes:
                for tax in taxes:
                    val = self._prepare_tax_line_vals(line, tax)
                    key = self.env['account.tax'].browse(tax['id']).get_grouping_key(val)

                    if key not in res:
                        res[key] = val
                    else:
                        res[key]['amount'] += val['amount'] 
                        res[key]['base'] += val['base']

        tax_grouped = {}
        for line in self.line_ids:

            price = line.price_unit - (line.price_unit * (line.discount / 100))
            price -= (line.fix_discount / (line.quantity if line.quantity != 0 else 1))
            # commend for odoo15
            # price -= (line.global_discount_total / (line.quantity if line.quantity != 0 else 1))
            # commend for odoo15

            currency_id = self.currency_id   
            if currency_id != self.company_id.currency_id:   
                if self.currency_rate_invert not in (0,1):

                    price = currency_id._convert(price, self.company_id.currency_id, self.company_id, self.date,self.currency_rate_invert, round=True)


            if line.tax_ids:

                taxes = line.tax_ids.compute_all(price * sign, self.currency_id, line.quantity, line.product_id or None, self.partner_id or None)['taxes']
                if taxes:
                    for tax in taxes:
                        val = self._prepare_tax_line_vals(line, tax)

                        key = self.env['account.tax'].browse(tax['id']).get_grouping_key(val)

                        if key not in tax_grouped:
                            tax_grouped[key] = val
                        else:
                            tax_grouped[key]['amount'] += val['amount']
                            tax_grouped[key]['base'] += val['base']
        return tax_grouped





    def _prepare_tax_line_vals(self, line, tax):
    
        tax_id = self.env['account.tax'].browse(tax['id'])

        account_id  = tax_id.mapped('invoice_repartition_line_ids.account_id')

        vals = {
            'invoice_id': self.id,
            'name': tax['name'],
            'tax_id': tax['id'],
            'amount': tax['amount'],
            'base': tax['base'],
            'manual': False,
            'sequence': tax['sequence'],
            'analytic_account_id': tax['analytic'] and line.analytic_account_id.id or False,

            'account_id': account_id.id or line.account_id.id or False,
            'branch_id': self.branch_id and self.branch_id.id or False,
            'department_id': self.department_id and self.department_id.id or False,
        }
        # # # if not vals.get('analytic_account_id') and line.analytic_account_id and vals['account_id'] == line.account_id.id:
        # # #     vals['analytic_account_id'] = line.analytic_account_id.id

        return vals






    @api.depends('type')
    def _compute_invoice_filter_type_domain(self):
        for move in self:
            if move.is_sale_document(include_receipts=True):
                move.invoice_filter_type_domain = 'sale'
                move.partner_type = 'customer'
            elif move.is_purchase_document(include_receipts=True):
                move.invoice_filter_type_domain = 'purchase'
                move.partner_type = 'supplier'
            else:
                move.invoice_filter_type_domain = False
                move.partner_type = False


    def _set_sequence(self):
        if not self:
           return
        invoice_type = self.move_type
        # invoice_type = self.type
        journal_type = self.journal_id.type



        TYPE2SEQ = {
            # invoice
            "out_invoice":  "customer.invoices",
            "in_invoice":   "vendor.bill",
            # credit note
            "out_refund":   "customer.credit.note",
            "in_refund":    "vendor.credit.note",
            # debit note
            "out_charge":   "customer.debit.note",
            "in_charge":    "vendor.debit.note",
            # deposit
            "out_deposit":  "customer.deposit",
            "in_deposit":   "vendor.deposit",
            # cash
            "out_cash":  "cash.sales",
            "in_cash":   "cash.vendor",
            "entry":   "vendor.payment",
        }
        seq = TYPE2SEQ[invoice_type] or ""
        branch = self.branch_id or False
        if not seq:
            raise UserError(_('Sequence not founded : %s'%(invoice_type)))
        if not self.company_id:
            raise UserError(_('Error! You cannot create Not Sequence Code Company Not Null.'))
        if not self.branch_id:
            branch = self.env['res.branch'].search([('company_id','=',self.company_id.id)], limit=1)
            if not branch:
                raise UserError(_('Error! You cannot create Not Sequence Code Branch Not Null.'))
            else:
                self.branch_id = branch.id

        # sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id),('branch_id','=',branch.id)],limit=1)
        sequence_id = self.env['ir.sequence'].search([('code','=',seq)],limit=1)

        sequence_id = sequence_id or False
        if invoice_type in ('out_invoice','out_refund','out_charge') and self.sale_type_id and self.sale_type_id.invoice_code:

            # if self.sale_type_id.invoice_code and self.branch_id:
            if self.sale_type_id.invoice_code:
                # sequence_id = self.env['ir.sequence'].search([('code','=',self.sale_type_id.invoice_code),('branch_id','=',branch.id)],limit=1)
                sequence_id = self.env['ir.sequence'].search([('code','=',self.sale_type_id.invoice_code)],limit=1)
                if sequence_id:
                    date = self.invoice_date or self.create_date
                    res = sequence_id.with_context(ir_sequence_date=date).next_by_id()
                    return res
                else:
                    raise UserError(_('Error! You cannot create Not Sequence Code Or Branch is null.'))



        elif invoice_type in ('in_invoice','in_refund','in_charge') and self.purchase_type_id and self.purchase_type_id.invoice_code:

            # if self.purchase_type_id.invoice_code and branch:
            if self.purchase_type_id.invoice_code:

                
                # sequence_id = self.env['ir.sequence'].search([('code','=',self.purchase_type_id.invoice_code),('branch_id','=',branch.id)],limit=1)
                sequence_id = self.env['ir.sequence'].search([('code','=',self.purchase_type_id.invoice_code)],limit=1)
                if sequence_id:
                    date = self.invoice_date or self.create_date
                    res = sequence_id.with_context(ir_sequence_date=date).next_by_id()
                    return res
                else:
                    raise UserError(_('Error! You cannot create Not Sequence Code Or Branch.'))




        elif sequence_id:

            res = sequence_id.next_by_id()
            return res


        else:
            raise UserError(_('Please set %s sequence (Sequence Code : %s   %s)'%(seq.replace("."," "),seq,invoice_type)))
        return res



    def get_deposit(self):
        for obj in self:
            model_deposit_line = self.env["account.deposit.line"]
            deposit_ids = model_deposit_line.search([('deposit_id','=',obj.id)])
            remain = sum(i.amount for i in model_deposit_line.browse(deposit_ids.ids))
            amount_deposit_line_total = sum((d.amount or 0.00) for d in obj.deposit_line)
            amount_deposit_remain = obj.amount_untaxed - remain if obj.type in ["in_deposit","out_deposit"] else 0
            amount_deposit = amount_deposit_line_total
            obj.amount_deposit_remain = amount_deposit_remain
            obj.amount_deposit = amount_deposit
            obj.amount_deposit_txt = '(%s)%s'%(obj.amount_deposit,obj.currency_id.symbol)
            obj.write({"is_amount_deposit_remain":bool(amount_deposit_remain)})
            for i in obj.deposit_line:
                if i.deposit_remain == i.amount:
                    check = False
                else:
                    check = True
                i.deposit_id.write({'is_amount_deposit_remain':check})
    # ||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||
    # ||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||

    def open_payments(self):
        self.ensure_one()

        invoice_payments_widget = json.loads(self.invoice_payments_widget)
        payment_ids = []

        if invoice_payments_widget:

            for item in invoice_payments_widget["content"]:
                payment_ids.append(item["account_payment_id"])
        else:
            return

        if self.type == "out_invoice":
            action_ref = "account.action_account_payments_payable"
        else:
            action_ref = "account.action_account_payments"
        [action] = self.env.ref(action_ref).read()
        action["context"] = dict(safe_eval(action.get("context")))

        if len(payment_ids) > 1:
            action["domain"] = [("id", "in", payment_ids)]
        elif payment_ids:
            action["views"] = [(self.env.ref("account.view_account_payment_form").id, "form")]
            action["res_id"] = payment_ids[0]
        return action

    @api.depends("date_due_bill_issue")
    def get_is_bill(self):
        for obj in self:
            obj.is_bill = obj.date_due_bill_issue


    @api.onchange('invoice_date')
    def onchange_invoice_date(self):
        if self.invoice_date:
            self.date_posted = self.invoice_date
            self.date_due_bill_issue = self.invoice_date

    # 2565
    def action_post(self):
        result = super(AccountMove, self).action_post()

        if self.move_type == 'entry':
            return result

        
        if self.invoice_name == "/":
            self.invoice_name = self._set_sequence()


            #self.name = self.env['ir.sequence'].next_by_code(self.journal_id.sequence_id.code)
            self.name = self.invoice_name
        
        for inv in self:

            if inv.type in ['out_invoice', 'out_refund']:
                if inv.sale_type_id and inv.sale_type_id.tax_type == 'due':
                    reff = inv.invoice_name
                    if inv.vat_lines:

                        inv.vat_lines.update({'ref' : reff,'date' : inv.invoice_date,'state':'open','branch_id':inv.branch_id.id,'department_id':inv.department_id.id})


            else:
                reff = inv.invoice_name
                if inv.vat_lines:
                    inv.vat_lines.update({'ref' : reff ,'date' : inv.invoice_date,'state':'open','branch_id':inv.branch_id.id,'department_id':inv.department_id.id})      





        return result
    




    
    def XXXpost(self):
        ctx = dict(self._context, disable_message_subscribe=True)
        super(AccountMove, self.with_context(ctx)).post()

        xtype = self.env.context.get('order_type') 
        if xtype == 'pos':

            # # self.with_context(check_move_validity=False)._onchange_currency()
            self.write({"invoice_name":self.name})
            return


        
        for obj in self:
            company_currency = obj.company_id.currency_id
            if obj.currency_id != company_currency and obj.currency_rate_invert in [0,1] and obj.type != 'entry':
                msg = 'เนื่องจากเป็นธุรกรรมสกุลเงินต่างประเทศ \n โปรดระบุอัตราแลกเปลี่ยน ก่อนดำเนินการ'
                raise ValidationError(_(msg))


            if obj.invoice_name == '/' and obj.type != 'entry':
                number = obj._set_sequence()
                obj.write({"invoice_name":number})

            obj.write({"post_user_id":self.env.user})


            ref_name = False
            type_tax_use = 'none'
            for line in obj.wht_lines:
                if line.tax_id.type_tax_use=='purchase' :
                    if line.base_ref == '/':
                        if line.tax_id.tax_group:
                            ref_name = self._set_sequence_wht(line.tax_id.tax_group)
                        else:
                            raise UserError(_('Please set sequence (Sequence Code : %s)'%('Please Check Tax Group code 1')))  
                    type_tax_use = "purchase"
                elif line.tax_id.type_tax_use=='sale' :
                    type_tax_use = "sale"
  
                line.update({'move_id': obj.id,'ref': ref_name,'base_ref': ref_name,'type_tax_use':type_tax_use,'state': 'open'})
            for  vat in obj.vat_lines:
                if vat.base_ref == '/':
                    if vat.tax_id.tax_group:
                        ref_name = self._set_sequence_wht(vat.tax_id.tax_group)
                    else:
                        raise UserError(_('Please set sequence (Sequence Code : %s)'%('Please Check Tax Group code 2')))  

                vat.update({
                    'move_id': obj.id,
                    'ref': obj.invoice_name,
                    'date': obj.invoice_date,
                    'base_ref': ref_name,
                    'type_tax_use':vat.tax_id.type_tax_use,
                    'state': 'open'
                    
                    })
            


    def _set_sequence_wht(self,tax_group):

        sequence_id = self.env['ir.sequence'].search([('code','=',tax_group),('company_id','=',self.company_id.id)])
        sequence_id = sequence_id and sequence_id[0] or False
        if sequence_id:
            res = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
            return res
        else:
            raise UserError(_('Please set sequence (Sequence Code : %s)'%('Please Check Tax Group code 3')))        



    
    def reverse_moves(self, date=None):  #รองรับระบบ payment เรียกใช้
        date = date or fields.Date.today()
        
        reversed_moves = self.env['account.move']
        for move in self:

            if move.revert_id:
                raise UserError(_('This entry already revert %d , %d ' % (move.id,move.revert_id) ))


            if move.date > (move.company_id.period_lock_date or date.min):
                reversed_move = move._reverse_moves([{'ref': _('Reversal of %s') % move.name}], cancel=False)
            else:
                reversed_move = move._reverse_moves([{'date': fields.Date.today(), 'ref': _('Reversal of %s') % move.name}], cancel=False)

            reversed_moves |= reversed_move
        if reversed_moves:

            self.write({"revert_id": reversed_moves.id})
            return [x.id for x in reversed_moves]
        return []

    def _reverse_moves(self, default_values_list=None, cancel=False):
        ''' Reverse a recordset of account.move.
        If cancel parameter is true, the reconcilable or liquidity lines
        of each original move will be reconciled with its reverse's.

        :param default_values_list: A list of default values to consider per move.
                                    ('type' & 'reversed_entry_id' are computed in the method).
        :return:                    An account.move recordset, reverse of the current self.
        '''
        # raise UserError(_('22222'))
        if not default_values_list:
            default_values_list = [{} for move in self]

        if cancel:
            lines = self.mapped('line_ids')
            # Avoid maximum recursion depth.
            if lines:

                self.env['account.move.line'].browse(lines.ids).remove_move_reconcile()


        reverse_type_map = {
            'entry': 'entry',
            'out_invoice': 'out_refund',
            'out_refund': 'entry',
            'in_invoice': 'in_refund',
            'in_refund': 'entry',
            'out_receipt': 'entry',
            'in_receipt': 'entry',
        }

        move_vals_list = []
        for move, default_values in zip(self, default_values_list):
            accounting_date = self.env.context.get('accounting_date') or move.date

            bill_date = self._context.get('bill_date')

            if move.partner_type  == 'customer':
                if move.sale_type_id.tax_type == 'undue':
                    type = self.env['sale.order.type'].search([('name','=','INVCANCEL')])

                else:
                    type = self.env['sale.order.type'].search([('name','=','INTCANCEL')])


                default_values.update({
                    'type': reverse_type_map[move.type],
                    'reversed_entry_id': move.id,
                    'sale_type_id': type.id,
                    'invoice_date': bill_date,
                    'date': accounting_date,
                })
            else:
                

                if move.purchase_type_id.tax_type == 'undue':
                    type = self.env['purchase.order.type'].search([('name','=','INVCANCEL')])

                else:
                    type = self.env['purchase.order.type'].search([('name','=','INTCANCEL')])

                
                default_values.update({
                    'type': reverse_type_map[move.type],
                    'reversed_entry_id': move.id,
                    'purchase_type_id': type.id,
                    'invoice_date': bill_date,
                    'date': accounting_date,

                })

            move_vals_list.append(move.with_context(move_reverse_cancel=cancel)._reverse_move_vals(default_values, cancel=cancel))
            
            # raise UserError(_('22222 %s 222222222' % (str(move_vals_list[0]['move_type']),)))
        
        # raise UserError(_('22222 %s 222222222' % (str(move_vals_list),)))
        
        reverse_moves = self.env['account.move'].create(move_vals_list)
        
        # new 
        if self.move_type == 'out_invoice':
            reverse_moves.update({'move_type': 'out_refund'})
        elif self.move_type == 'in_invoice':
            reverse_moves.update({'move_type': 'in_refund'})
        
        reverse_moves.update({'sale_type_id': self.sale_type_id.id})
        reverse_moves.update({'invoice_date': self.invoice_date})
        
        for x in reverse_moves.invoice_line_ids:
            x.update({'price_unit': abs(x.price_unit)}) 
        # new 
        
        for move, reverse_move in zip(self, reverse_moves.with_context(check_move_validity=False)):
            #kitcle
            move.write({"revert_id": reverse_move.id})


            # # # if move.date != reverse_move.date:
                # # # for line in reverse_move.line_ids:
                    # # # # if line.currency_id:
                    # # # #     line._onchange_currency()
            reverse_move._recompute_dynamic_lines(recompute_all_taxes=False)

        reverse_moves._check_balanced()

        # Reconcile moves together to cancel the previous one.
        
        if cancel:
            reverse_moves.with_context(move_reverse_cancel=cancel).post()
            # commend for odoo15
            # reverse_moves.update({'invoice_date': bill_date,'date': accounting_date})

            for move, reverse_move in zip(self, reverse_moves):
                accounts = move.mapped('line_ids.account_id') \
                    .filtered(lambda account: account.reconcile or account.internal_type == 'liquidity')
                for account in accounts:
                    (move.line_ids + reverse_move.line_ids)\
                        .filtered(lambda line: line.account_id == account and line.balance)\
                        .reconcile()



        return reverse_moves


    #2565 เอาออก เพราะ มัน auto post :parameter between  (cancel entry , credit note)


    def register_payment(self, payment_line, writeoff_acc_id=False, writeoff_journal_id=False):
        """ Reconcile payable/receivable lines from the invoice with payment_line """
        line_to_reconcile = self.env['account.move.line'].with_context(check_move_validity=False)
        for inv in self:
            line_to_reconcile += inv.line_ids.filtered(lambda r: not r.reconciled and r.account_id.internal_type in ('payable', 'receivable'))  
        return (line_to_reconcile + payment_line).reconcile(writeoff_acc_id, writeoff_journal_id)


    @api.model_create_multi
    def create(self, vals_list):

        moves = super(AccountMove, self).create(vals_list)



        #OVERRIDE : check vat & wht lines for compute taxes
        if any(line.tax_ids for line in moves.invoice_line_ids) and (not moves.vat_lines or not moves.wht_lines):
            moves.compute_taxes()


        return moves


    def write(self, vals):
    
        if 'deposit_line' in vals: #update is check deposit remain
            for d in vals.get("deposit_line"):
                if d[0] == 2:
                    adl = d[1]
                    account_deposit = self.env["account.deposit.line"].browse(adl)
                    account_deposit.deposit_id.write({"is_amount_deposit_remain":True})


        if 'vat_lines' in vals:
            editable = False
            if 'manual_vat' in vals:
                editable = vals['manual_vat']
            else:
                r = self.read(['manual_vat'])[0]
                editable = r['manual_vat']
            if not editable and vals['vat_lines']:
                raise UserError(_('You cannot edit VAT exept you are select "Manual VAT'))

        if 'wht_lines' in vals:
            editable = False
            if 'manual_wht' in vals:
                editable = vals['manual_wht']
            else:
                r = self.read(['manual_wht'])[0]
                editable = r['manual_wht']
            if not editable and vals['wht_lines']:
                raise UserError(_('You cannot edit VAT exept you are select "Manual WHT'))



        res = super(AccountMove, self).write(vals)




        for inv in self:
            if not inv.invoice_line_ids:
                for vat in inv.vat_lines:
                    vat.unlink()
                for wht in inv.wht_lines:
                    wht.unlink()
        for line in self.line_ids:
            if not line.currency_id:
                line.currency_id = self.currency_id.id
        return res



    def draft_unlink(self):

        for move in self:

            move.line_ids.unlink()

    


    def unlink(self):
        for move in self:
            if move.name != '/' and not self._context.get('force_delete'):
                raise UserError(_("You cannot delete an entry which has been posted once."))
            move.line_ids.unlink()
        return super(AccountMove, self).unlink()

    

    def action_view_asset(self):
        xml_id = "ac_account_thai.action_account_asset_asset_form_ac_thai"
        if xml_id:
            result = self.env.ref(xml_id).read()[0]
            asset_domain = safe_eval(result['domain'])
            asset_domain.append(('move_id', '=',self.id ))
            result['domain'] = asset_domain
            return result
        return True

    @api.onchange('department_id')
    def _onchange_department_id_inv(self):
        for line in self.line_ids:
            line.write({'department_id': self.department_id.id})
            
        for line in self.vat_lines:
            line.write({'department_id': self.department_id.id})




class AccountMoveLine(models.Model):
    _inherit = "account.move.line"
    
    fiscal_year = fields.Many2one(
        'account.fiscal.year', string="Fiscal Year", store=True)
    
    voucher_id = fields.Many2one('account.voucher', string='Voucher', ondeleted='cascade')
    advance_id = fields.Many2one('account.advance', string='Advance', ondeleted='cascade')
    advance_clear_id = fields.Many2one('account.advance.clear', string='Advance Clear', ondeleted='cascade')
    asset_id = fields.Many2one("account.asset.asset", "Asset", readonly=True,copy=False, index=True)

    payment_line_id = fields.Many2one("account.payment.line", "Payment lines", readonly=True,copy=False, index=True)

    fix_discount = fields.Float(string='Discount (Fix)', digits='Discount', default=0.0)

    desc1 = fields.Char(string='Description1')
    desc2 = fields.Char(string='Description2')
    note1 = fields.Char(string='note1')
    note2 = fields.Char(string='note2')


    invoice_ref = fields.Char(string='invoice ref')
    cq_ref = fields.Char(string='Cheque ref')
    bank_ref = fields.Char(string='bank ref')




    @api.model
    def _get_default_line_name(self, document, amount, currency, date, partner=None):
        ''' Helper to construct a default label to set on journal items.

        E.g. Vendor Reimbursement $ 1,555.00 - Azure Interior - 05/14/2020.

        :param document:    A string representing the type of the document.
        :param amount:      The document's amount.
        :param currency:    The document's currency.
        :param date:        The document's date.
        :param partner:     The optional partner.
        :return:            A string.
        '''
        values = ['%s %s' % (document, formatLang(self.env, amount, currency_obj=currency))]
        if partner:
            values.append(partner.display_name)
        values.append(format_date(self.env, fields.Date.to_string(date)))
        return ' - '.join(values)
    

