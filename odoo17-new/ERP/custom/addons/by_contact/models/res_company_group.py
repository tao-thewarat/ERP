from odoo import models, fields, api
from odoo.exceptions import ValidationError

class ResCompanyGroup(models.Model):
    _name = 'res.company.group'
    _description = 'Company Group'

    name = fields.Char(string='Company Group Name', required=True, unique=True)


    _sql_constraints = [
        ('name_unique', 'UNIQUE(name)', 'The company group name must be unique.')
    ]

    @api.constrains('name')
    def _check_name_unique(self):
        for record in self:
            if self.search_count([('name', '=', record.name)]) > 1:
                raise ValidationError(f'The company group name "{record.name}" already exists, it must be unique.')
