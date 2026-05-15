# Copyright 2019 Ecosoft Co., Ltd (http://ecosoft.co.th/)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html)

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.osv import expression

class ResCountryProvince(models.Model):

    _name = 'res.country.province'
    _description = 'Provinces'

    name = fields.Char(
        string='Province', required=True,
    )
    country_id = fields.Many2one(
        'res.country',
        string='Country',
        required=True,
    )


class ResCountryDistrict(models.Model):

    _name = 'res.country.district'
    _description = 'Districts'

    name = fields.Char(
        string='District',
        required=True,
    )
    province_id = fields.Many2one(
        'res.country.province',
        string='Province',
        required=True,
    )


class ResCountryTownship(models.Model):

    _name = 'res.country.township'
    _description = 'Township'

    name = fields.Char(
        string='Township',
        required=True,
    )
    district_id = fields.Many2one(
        'res.country.district',
        string='District',
        required=True,
    )
    zip = fields.Char(
        string='Zip',
    )
    province_id = fields.Many2one(
        'res.country.province',
        related='district_id.province_id',
        string='Province',
        readonly=True,
        store=True,
    )
    country_id = fields.Many2one(
        'res.country',
        related='district_id.province_id.country_id',
        string='Country',
        readonly=True,
        store=True,
    )



    @api.depends('zip', 'district_id', 'province_id')
    def _compute_display_name(self):
        for rec in self:
            district_name = rec.district_id.name if rec.district_id else ''
            province_name = rec.province_id.name if rec.province_id else ''
            rec.display_name = f"{rec.zip} {rec.name} {district_name} {province_name}".strip()


    @api.model
    def _name_search(self, name, domain=None, operator='ilike', limit=None, order=None):
        domain = domain or []
        if operator != 'ilike' or (name or '').strip():
            criteria_operator = ['|'] if operator not in expression.NEGATIVE_TERM_OPERATORS else ['&', '!']
            name_domain = criteria_operator + [('zip', '=ilike', name + '%'), ('name', operator, name)]
            domain = expression.AND([name_domain, domain])
        return self._search(domain, limit=limit, order=order)