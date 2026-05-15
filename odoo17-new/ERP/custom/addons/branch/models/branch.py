# Part of BrowseInfo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _
from odoo.osv import expression

class ResBranch(models.Model):
    _name = 'res.branch'
    _description = 'Branch'

    name = fields.Char(required=True)
    code = fields.Char(required=True)
    company_id = fields.Many2one('res.company', required=True)
    telephone = fields.Char(string='Telephone No')
    address = fields.Text('Address')

    @api.model
    def _name_search(self, name, domain=None, operator='ilike', limit=None, order=None):
        domain = domain or []
        if name:
            name_domain = [('name', operator, name)]
            if operator in expression.NEGATIVE_TERM_OPERATORS:
                name_domain = ['&', '!'] + name_domain[1:]
            domain = domain + name_domain
        return self._search(domain, limit=limit, order=order)
    
    # # # @api.model
    # # # def _name_search(self, name='', args=None, operator='ilike', limit=100, name_get_uid=None):
    # # #     args = args or []
    # # #     domain =  []

    # # #     if self._context.get('allowed_company_ids'):
    # # #         selected_company_ids = self.env['res.company'].browse(self._context.get('allowed_company_ids'))
    # # #         if selected_company_ids:
    # # #             branches_ids = self.env['res.branch'].search([('company_id','in',selected_company_ids.ids)])
    # # #             args = [('id', 'in', branches_ids.ids)]
    # # #             return super(ResBranch, self)._name_search(name=name, args=args, operator=operator, limit=limit,
    # # #             name_get_uid=name_get_uid)
    # # #         return super(ResBranch, self)._name_search(name=name, args=args, operator=operator, limit=limit,name_get_uid=name_get_uid)