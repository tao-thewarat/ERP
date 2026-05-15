from odoo import fields, models, api


class AccountWithholdingTax(models.Model):
    _name = 'account.withholding.tax'
    _inherit = ['account.withholding.tax', 'mail.thread']

    TAX_TYPES = [('purchase', 'Purchases'), ('sale', 'Sales')]

    description = fields.Char(string='Description')
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        readonly=True,
        default=lambda self: self.env.company,
        domain=lambda self: [('id', 'in', self.env.companies.ids)],
    )
    active = fields.Boolean(string='Active', default=True, tracking=True)
    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date')
    tax_type = fields.Selection(TAX_TYPES, string='Tax Type', required=True)

    _sql_constraints = [
        (
            "name_company_id_unique",
            "UNIQUE(name, company_id)",
            "Name and company must be unique!",
        ),
    ]

    @api.onchange('start_date')
    def _onchange_start_date(self):
        if (
            self.start_date
            and self.end_date
            and self.start_date > self.end_date
        ):
            self.end_date = self.start_date

    @api.onchange('end_date')
    def _onchange_end_date(self):
        if (
            self.start_date
            and self.end_date
            and self.end_date < self.start_date
        ):
            self.start_date = self.end_date
