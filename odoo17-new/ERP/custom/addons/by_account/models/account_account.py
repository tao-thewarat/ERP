from odoo import fields, models, api

class AccountAccount(models.Model):
    _inherit = 'account.account'
    
    definition = fields.Char(string='Definition', tracking=True)
    name_en = fields.Char(string="EN Account", required=False, index='trigram', tracking=True)

    reference = fields.Char(string='Reference', tracking=True)
    remark = fields.Text(string='Remark')