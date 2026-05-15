# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from datetime import datetime
from odoo.exceptions import ValidationError, AccessError

class AccountJournal(models.Model):
    _inherit = "account.journal"


    code = fields.Char(string='Short Code', size=10, required=True, help="Shorter name used for display. The journal entries of this journal will also be named using this prefix by default.")
    partner_id = fields.Many2one('res.partner', string="Partner", index=True)
    branch_id = fields.Many2one('res.branch', string='Branch', required=False, default=lambda self: self.env.user.branch_id)
    branch = fields.Char(string='Branch Bank Account')
    account_id = fields.Many2one('account.account', string="Account",domain=[('deprecated', '=', False)], index=True )
    postdate_payment_account_id = fields.Many2one('account.account', string="Cheque Postdate Account (Payment)",index=True)
    postdate_receipt_account_id = fields.Many2one('account.account', string="Cheque Postdate Account (Receipt)",index=True)
    creditcard_account_id = fields.Many2one('account.account', string="Credit Card Account", index=True )

    account_cheques = fields.One2many('account.cheque.number', 'bank_account_id', string='Cheques Register')
    cheque_batch_no = fields.Integer(string='Batch no')
    cheque_no_min = fields.Integer(string='Sequence From')
    cheque_no_max = fields.Integer(string='Sequence To')


    cheque_batch_number = fields.Char(string='Batch no',size=5)
    
    # NEW FILED
    sequence_id = fields.Many2one("ir.sequence", "Sequence", required=False, index=True,)
    default_credit_account_id = fields.Many2one('account.account', string='Default Credit Account',
        domain=[('deprecated', '=', False)], help="It acts as a default account for credit amount",
        ondelete='restrict')
    # NEW FILED


    # Fields
    type = fields.Selection([
            ('sale', 'Sale'),
            ('sale_refund','Sale Refund'),
            ('purchase', 'Purchase'),
            ('purchase_refund','Purchase Refund'),
            ('receipt', 'Receipt'),
            ('payment','Payment'),
            ('cash', 'Cash'),
            ('bank', 'Bank and Cheques'),
            ('general', 'General'),
            ('situation', 'Opening/Closing Situation')
        ], required=True,
        help="Select 'Sale' for Sale journal to be used at the time of making invoice."\
            " Select 'Purchase' for Purchase Journal to be used at the time of approving purchase order."\
            " Select 'Receipt' to be used at the time of making Receipt."\
            " Select 'Payment' to be used at the time of making payment."\
            " Select 'General' for miscellaneous operations."\
            " Select 'Opening/Closing Situation' to be used at the time of new fiscal year creation or end of year entries generation.")


    @api.model
    def create(self, vals):
    # commend for odoo15
        # vals['default_debit_account_id'] = vals.get('account_id',False) 
        # vals['default_credit_account_id'] = vals.get('account_id',False)

        journal = super(AccountJournal, self).create(vals)

        return journal








    def create_batch_cheque(self):
        fromx = self.cheque_no_min
        to = self.cheque_no_max
        # today = datetime.today().strftime('%Y-%m-%d')
        if not self.cheque_batch_number:
            raise ValidationError(_('The cheque_batch_number field Requied'))
        for i in range(fromx, to+1):
            batch={ "company_id": self.company_id.id,
                    "batch_txt_number" : str(self.cheque_batch_number),
                    "number" : '{:02}'.format(i),
                    "bank_account_id" : self.id,
                    # "account_id": self.company_id.cheque_postdate_out_account_id.id,
                    # "amount": 1
                }

            self.env['account.cheque.number'].create(batch)
        # self.write({'state':'confirmed'})
        return True



    @api.constrains('type', 'bank_account_id')
    def _check_bank_account(self):
        if self.type == 'bank' and self.bank_account_id:
            if self.bank_account_id.company_id != self.company_id:
                raise ValidationError(_('The bank account of a bank journal must belong to the same company (%s).') % self.company_id.name)
            # A bank account can belong to a customer/supplier, in which case their partner_id is the customer/supplier.
            # Or they are part of a bank journal and their partner_id must be the company's partner_id.
            # if self.bank_account_id.partner_id != self.company_id.partner_id:
            #     raise ValidationError(_('The holder of a journal\'s bank account must be the company (%s).') % self.company_id.name)