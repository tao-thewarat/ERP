from odoo import models, fields, api
from odoo.exceptions import ValidationError

class AccountInfoForBilling(models.Model):
    _name = 'account.info.for.billing'
    _description = 'Info for Billing'

    name = fields.Char(string='Name', required=True, size=50)
    details = fields.Char(string='Details', required=True, size=480)
    active = fields.Boolean(string='Active', default=True)
    company_id = fields.Many2one('res.company', 'Company', index=True, default=lambda self: self.env.company.id, domain=lambda self: [('id', 'in', self.env.companies.ids)])

    @api.constrains('details')
    def _check_max_lines_constrains(self):
        for record in self:
            lst_record_details_splited = str(record.details).split('\n')
            if len(lst_record_details_splited) > 6:
                raise ValidationError('The field "Details" can only add up to 6 lines.')


    @api.onchange('details')
    def _check_max_lines_on_change(self):
        for record in self:
            lst_record_details_splited = str(record.details).split('\n')
            if len(lst_record_details_splited) > 6:
                record.details = ("\n").join(lst_record_details_splited[:5])
                raise ValidationError('The field "Details" can only add up to 6 lines.')