from odoo import fields, models

class ResBank(models.Model):
    _inherit = 'res.bank'
    
    bank_branch_name = fields.Char(string='Bank Branch Name')
    bank_code = fields.Char(string='Bank Code')


class ResPartnerBank(models.Model):
    _inherit = 'res.partner.bank'

    # ผูกบัญชีแยกประเภท (GL Account)
    # ใช้ company_dependent=True เพื่อรองรับ Multi-company
    linked_account_id = fields.Many2one(
        'account.account', 
        string="GL Account",
        domain="[('deprecated', '=', False), ('account_type', '=', 'asset_cash')]",
        company_dependent=True,
        help="ผังบัญชีที่ใช้บันทึกรายการสำหรับบัญชีธนาคารนี้โดยเฉพาะ"
    )