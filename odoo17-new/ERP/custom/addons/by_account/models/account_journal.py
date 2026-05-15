from odoo import fields, models, api



class AccountJournal(models.Model):

    _inherit = 'account.journal.group'

    code = fields.Char(string="Code" ,size = 10)



class AccountJournal(models.Model):

    _inherit = 'account.journal'


    # เพิ่มฟิลด์ Many2many เพื่อเลือกบัญชีธนาคารได้หลายบัญชี
    allowed_bank_account_ids = fields.Many2many(
        'res.partner.bank',
        'journal_res_partner_bank_rel',
        'journal_id',
        'bank_id',
        string="Allowed Bank Accounts",
        check_company=True,
        help="บัญชีธนาคารของบริษัทที่อนุญาตให้ใช้รับเงินในสมุดรายวันนี้"
    )


    type = fields.Selection(
        selection_add=[
            ('payment', 'Payment'),
            ('receipt', 'Receipt'),
        ],
        ondelete={
            'payment': 'cascade',
            'receipt': 'cascade',
        }
    )
    # # type = fields.Selection([
    # #         ('sale', 'Sales'),
    # #         ('purchase', 'Purchase'),
    # #         ('cash', 'Cash'),
    # #         ('bank', 'Bank'),
    # #         ('general', 'Miscellaneous'),
    # #     ], required=True,
    # #     help="Select 'Sale' for customer invoices journals.\n"\
    # #     "Select 'Purchase' for vendor bills journals.\n"\
    # #     "Select 'Cash' or 'Bank' for journals that are used in customer or vendor payments.\n"\
    # #     "Select 'General' for miscellaneous operations journals.")


    default_discount_line_account_id = fields.Many2one(
        'account.account',
        string='Default Discount Line Account',
        help='This field is used to store the default discount line account',
        required=False,
    )

    default_account_id = fields.Many2one(
        comodel_name='account.account', check_company=True, copy=False, ondelete='restrict',
        string='Default Account',
        domain=lambda self: """[
        ('deprecated', '=', False),
        ('account_type', 'in', ('asset_cash', 'liability_credit_card') if type == 'bank'
                            else ('asset_cash',) if type == 'cash'
                            else ('income', 'income_other', 'asset_receivable', 'asset_cash', 'asset_current', 'asset_non_current', 'asset_prepayments', 'asset_fixed') if type == 'sale'
                            else ('expense', 'expense_depreciation', 'expense_direct_cost') if type == 'purchase'
                            else ('asset_receivable', 'asset_cash', 'asset_current', 'asset_non_current',
                                    'asset_prepayments', 'asset_fixed', 'liability_payable',
                                    'liability_credit_card', 'liability_current', 'liability_non_current',
                                    'equity', 'equity_unaffected', 'income', 'income_other', 'expense',
                                    'expense_depreciation', 'expense_direct_cost', 'off_balance'))
        ]""")

