from odoo import models, fields, api


class ResPartnerBank(models.Model):
    _inherit = 'res.partner.bank'

    company_id = fields.Many2one(
        'res.company',
        'Company',
        compute='_compute_company',
        store=True,
        readonly=False,
        # Reset the related='partner_id.company_id'
        # in odoo/addons/base/models/res_bank.py by setting related to None
        related=None,
    )
    has_partner_company = fields.Boolean(
        compute='_compute_has_partner_company'
    )

    @api.depends('partner_id')
    def _compute_company(self):
        for record in self:
            if record.partner_id.company_id:
                record.company_id = record.partner_id.company_id.id

    @api.depends('partner_id')
    def _compute_has_partner_company(self):
        for record in self:
            if record.partner_id.company_id:
                record.has_partner_company = True
            else:
                record.has_partner_company = False
