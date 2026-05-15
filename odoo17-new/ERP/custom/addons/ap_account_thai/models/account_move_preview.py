# -*- coding: utf-8 -*-


from odoo import api, fields, models, _
from odoo.exceptions import RedirectWarning, UserError, ValidationError
from odoo.addons.ap_account_thai.models.num2word import num2word


class AccountMovePreview(models.Model):
    _name = "account.move.preview"
    _description = "Preview"


    def _get_id(self):
        return self._context.get('action_id')


    name = fields.Char(string='Number', required=True, copy=False, default='/', index=True)
    invoice_id = fields.Many2one('account.move',string="Invoice",index=True)
    # voucher_id = fields.Many2one('account.voucher',string="Voucher",index=True)
    payment_id = fields.Many2one('account.payment', string="Payment",index=True)
    advance_id = fields.Many2one('account.advance', string="Advance",index=True)
    advance_clear_id = fields.Many2one('account.advance.clear', string="Advance Clear",index=True)
    petty_payment_id = fields.Many2one('account.petty.payment', string="Petty Cash Payment",index=True)
    petty_received_id = fields.Many2one('account.petty.received',string="Petty Cash Received",index=True)
    cheque_move_id = fields.Many2one('account.cheque.move',string="Cheque Transaction",index=True)
    credit_Card_id = fields.Many2one('account.credit.card.move',string="Credit Card Transaction",index=True)
    bank_move_id = fields.Many2one('account.bank.move',string="Bank Transaction",index=True)
    bank_transfer_id = fields.Many2one('account.bank.transfer',string="Bank Transfer",index=True)

    branch_id = fields.Many2one('res.branch', string='Branch', default=lambda self: self.env.user.branch_id)
    department_id = fields.Many2one('hr.department',  string="Department")


    ref = fields.Char(string='Reference', copy=False)
    origin = fields.Char(string='Origin', copy=False)
    date = fields.Date(required=True, states={'posted': [('readonly', True)]}, index=True, default=fields.Date.context_today)
    journal_id = fields.Many2one('account.journal', string='Journal', required=True, states={'posted': [('readonly', True)]},index=True)
    currency_id = fields.Many2one('res.currency', string="Currency",index=True)
    state = fields.Selection([('draft', 'Unposted'), ('posted', 'Posted')], string='Status',index=True,
      required=True, readonly=True, copy=False, default='draft')
    line_ids = fields.One2many('account.move.preview.lines', 'move_id', string='Journal Item', copy=True)
    partner_id = fields.Many2one('res.partner', string="Partner", readonly=True, index=True)
    amount = fields.Monetary("Amount")
    narration = fields.Text(string='Internal Note')
    # for multi-company
    company_id = fields.Many2one('res.company', related='journal_id.company_id', string='Company', store=True, readonly=True,index=True,
        default=lambda self:  self.env.company)
    # company_id = fields.Many2one('res.company', related='journal_id.company_id', string='Company', store=True, readonly=True,index=True,
        # default=lambda self: self.env.user.company_id)
    matched_percentage = fields.Float('Percentage Matched', digits=0, store=True, readonly=True, help="Technical field used in cash basis method")
    # Dummy Account field to search on account.m:wove by account_id
    dummy_account_id = fields.Many2one('account.account', related='line_ids.account_id', string='Account', store=False, readonly=True,index=True)
    tax_cash_basis_rec_id = fields.Many2one(
        'account.partial.reconcile',
        string='Tax Cash Basis Entry of',
        help="Technical field used to keep track of the tax cash basis reconciliation. "
        "This is needed when cancelling the source: it will post the inverse journal entry to cancel that part too.")

    @api.model
    def create(self, vals):
        res = super(AccountMovePreview, self).create(vals)
        return res

class AccountMovePreviewLine(models.Model):
    _name = "account.move.preview.lines"
    _order = "date desc, move_id desc, debit desc, credit desc"

    def _get_id(self):
        return self._context.get('action_id')

    name = fields.Char(string="Label")
    ref = fields.Char(string='Reference', copy=False)
    origin = fields.Char(string='Origin', copy=False)


    product_uom_id = fields.Many2one('uom.uom', string='Unit of Measure')
    product_id = fields.Many2one('product.product', string='Product')
    debit = fields.Monetary(default=0.0, currency_field='company_currency_id')
    credit = fields.Monetary(default=0.0, currency_field='company_currency_id')
    balance = fields.Monetary("balance")
    amount_currency = fields.Monetary(default=0.0, help="The amount expressed in an optional other currency if it is a multi-currency entry.")
    company_currency_id = fields.Many2one('res.currency', related='company_id.currency_id', string="Company Currency", readonly=True,
        help='Utility field to express amount currency', store=True)
    currency_id = fields.Many2one('res.currency', string='Currency',
        help="The optional other currency if it is a multi-currency entry.")
    account_id = fields.Many2one('account.account', string='Account', required=True, index=True, default=lambda self: self._context.get('account_id', False))
    move_id = fields.Many2one('account.move.preview', string='Journal Entry', ondelete="cascade",
        help="The move of this entry line.", index=True, required=True, auto_join=True)
    journal_id = fields.Many2one('account.journal', related='move_id.journal_id', string='Journal',
        index=True, store=True, copy=False)  # related is required
    date = fields.Date(related='move_id.date', string='Date', index=True, store=True, copy=False)  # related is required
    analytic_account_id = fields.Many2one('account.analytic.account', string='Analytic Account')
    analytic_tag_ids = fields.Many2many('account.analytic.tag', string='Analytic tags')
    company_id = fields.Many2one('res.company', related='account_id.company_id', string='Company', store=True, readonly=True)

    invoice_id = fields.Many2one('account.move', oldname="invoice")
    # voucher_id = fields.Many2one('account.voucher',string="Voucher")
    payment_id = fields.Many2one('account.payment', string="Payment")
    advance_id = fields.Many2one('account.advance', string="Advance")
    advance_clear_id = fields.Many2one('account.advance.clear', string="Advance Clear")
    petty_payment_id = fields.Many2one('account.petty.payment', string="Petty Cash Payment")
    cheque_move_id = fields.Many2one('account.cheque.move',string="Cheque Transaction")
    credit_Card_id = fields.Many2one('account.credit.card.move',string="Credit Card Transaction")
    bank_move_id = fields.Many2one('account.bank.move',string="Bank Transaction")
    bank_transfer_id = fields.Many2one('account.bank.transfer',string="Bank Transfer")
    petty_received_id = fields.Many2one('account.petty.received',string="Petty Cash Received")
    partner_id = fields.Many2one('res.partner', string='Partner', ondelete='restrict')
    # # # user_type_id = fields.Many2one('account.account.type', related='account_id.user_type_id', index=True, store=True)
    user_type_id = fields.Selection(related='account_id.account_type', string="Account Type", readonly=True)
    code = fields.Char(string="Dr./Cr.")
    #taxt = fields.Char(string="")
    @api.model
    def create(self, vals):
        res = super(AccountMovePreviewLine, self).create(vals)
        for obj in res:
            if obj.credit == 0.0:
                res.update({'code':'Dr.'})
            elif obj.debit == 0.0:
                res.update({'code':'Cr.'})
        return res
