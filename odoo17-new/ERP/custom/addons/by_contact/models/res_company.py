from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = 'res.company'

    code = fields.Char(string='Company Code', size=15, index=True)
    name = fields.Char(related='partner_id.name', string='Company Name', required=True, store=True, readonly=False)
    short_name = fields.Char(string='Company Short Name', size=15, index=True)

    company_group_id = fields.Many2one(
        comodel_name="res.company.group", string="Company Group"
    )

    small_company_logo = fields.Binary(
        "Small Logo", attachment=True, help="Small logo for the company"
    )

    branch = fields.Char(
        related="partner_id.branch",
        string="Tax Branch",
        readonly=False,
        store=True,
        index=True,
    )
    ship_to_address = fields.One2many(
        comodel_name='ship.to.address', 
        inverse_name='company_id', 
        string='Ship To Address', 
        tracking=True
    )
    state_name = fields.Char(related="state_id.name")
    country_name = fields.Char(related="country_id.name")

    jasperserv = fields.Char()
    logo_web1 = fields.Binary(store=True, attachment=False)
    logo_web2 = fields.Binary(store=True, attachment=False)
    # We must override the existing constraint too!
    _sql_constraints = [
        (
            'name_uniq',
            'unique (name, branch)',
            'The company name together with branch must be unique!',
        ),
    ]

    # # # # # # # In some case, the postgres will ignore checking on a null value,
    # # # # # # # so we need to add a Python constraint to check it.
    # # # # # # @api.constrains('name', 'branch')
    # # # # # # def _check_uniq_name_with_branch(self):
    # # # # # #     for company in self:
    # # # # # #         domain = [
    # # # # # #             ('name', '=', company.name),
    # # # # # #             ('branch', '=', company.branch),
    # # # # # #             ("active", "in", (True, False)),
    # # # # # #         ]
    # # # # # #         company_ids = self.search(domain)
    # # # # # #         if len(company_ids) > 1:
    # # # # # #             raise ValidationError(
    # # # # # #                 'The company name and its branch must be unique!'
    # # # # # #             )

    # # # # # # def _compute_display_name(self):
    # # # # # #     for company in self:
    # # # # # #         company.display_name = f'[{company.short_name or ""}:{company.code or ""}] {company.name}{(f" ({company.branch})" if company.branch else "")}'

    # # # # # # @api.model
    # # # # # # def _name_search(
    # # # # # #     self, name, domain=None, operator='ilike', limit=None, order=None
    # # # # # # ):
    # # # # # #     domain = (domain or []) + [
    # # # # # #         '|',
    # # # # # #         '|',
    # # # # # #         ('name', operator, name),
    # # # # # #         ('code', operator, name),
    # # # # # #         ('short_name', operator, name),
    # # # # # #     ]
    # # # # # #     return self._search(domain, limit=limit, order=order)
