# -*- coding: utf-8 -*-

from odoo import api, fields, models, _

class AccountTaxGroup(models.Model):
    _inherit = "account.tax.group"

    # Fields
    tax_type = fields.Selection([
        ('vat', 'VAT'), 
        ('wht', 'WHT'),
        ('PND1', 'PND1'),
        ('PND2', 'PND2'),
        ('PND3', 'PND3'),
        ('PND53', 'PND53'), 
        ('other', 'Other')], string='Tax Type', required=True, default="vat")
