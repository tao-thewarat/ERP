# -*- coding: utf-8 -*-
from odoo.osv import expression
from odoo import api, fields, models, _
from operator import itemgetter
from odoo.exceptions import ValidationError, AccessError

# import cerberus


# class AccountChartTemplate(models.Model):
#     _inherit = "account.chart.template"

#     tax_template_ids = fields.One2many('account.tax.template', 'chart_template_id', string='Tax Template List',copy=True ,help='List of all xxx')

# class AccountAccountType(models.Model):
    # _inherit = "account.account.type"
    
    # type = fields.Selection(selection_add=[('view','View')])

class AccountAccount(models.Model):
    _inherit = "account.account"

    def _get_child_ids(self, field_name, arg, context=None):
        result = {}
        for record in self:
            if record.child_parent_ids:
                result[record.id] = record.child_parent_ids.ids
            else:
                result[record.id] = []

            if record.child_consol_ids:
                for acc in record.child_consol_ids:
                    if acc.id not in result[record.id]:
                        result[record.id].append(acc.id)

        return result

    # Fields
    type = fields.Selection([('other', 'Regular'),('view', 'View'),], string="Type", default="other")
    parent_id = fields.Many2one('account.account', string='Parent', ondelete='cascade', domain=[('type','=','view')])
    child_parent_ids = fields.One2many('account.account', 'parent_id', 'Children')
    child_consol_ids = fields.Many2many('account.account', 'account_account_consol_rel', 'child_id', 'parent_id', 'Consolidated Children')
    child_ids = fields.Many2many('account.account', string="Child Accounts", compute='_get_child_ids')


    @api.constrains('parent_id')
    def _check_parent_id(self):
        if not self._check_recursion():
            raise ValidationError(_('Error! You cannot create recursive accounts.'))


    @api.depends('name', 'company_registry','company_id')
    def name_get(self):
        result = []
        for account in self:
            name =  account.code + ' ' + account.name
            if account.company_id and account.company_id.company_registry:
                name = '%s %s[%s] ' % (account.code , account.name,account.company_id.company_registry)
            result.append((account.id, name))
        return result




    @api.model
    def _name_search(self, name, domain=None, operator='ilike', limit=None, order=None):
        domain = domain or []
        if name:
            name_domain = ['|', ('code', '=ilike', name + '%'), ('name', operator, name)]
            if operator in expression.NEGATIVE_TERM_OPERATORS:
                name_domain = ['&', '!'] + name_domain[1:]
            domain = domain + name_domain
        return self._search(domain, limit=limit, order=order)