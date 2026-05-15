# Copyright 2019 Ecosoft Co., Ltd (http://ecosoft.co.th/)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html)

from odoo import _, api, fields, models
import json
from collections import defaultdict



ADDRESS_FIELDS = ('street', 'street2', 'zip', 'city', 'state_id', 'country_id',
                  'province_id', 'district_id', 'township_id',)


class ResPartner(models.Model):

    _inherit = 'res.partner'

    @api.model
    def default_get(self, default_fields):

        values = super().default_get(default_fields)
        if 'lang' in default_fields:
            company = self.env.company
            values['lang'] = company.partner_id.lang or 'en_US'

        return values


    province_id = fields.Many2one(
        'res.country.province',
        domain="[('country_id','=',country_id)]",
        ondelete='restrict'
    )
    district_id = fields.Many2one(
        'res.country.district',
        domain="[('province_id','=',province_id)]",
        ondelete='restrict'
    )
    township_id = fields.Many2one(
        'res.country.township',
        ondelete='restrict'
    )
    # township_id = fields.Many2one(
    #     'res.country.township',
    #     domain="[('district_id','=',district_id)]",
    #     ondelete='restrict'
    # )




    @api.onchange('township_id','lang')
    def _onchange_township_id(self):
        township = self.township_id
        if township:
            self.zip = township.zip
            self.province_id = township.province_id and township.province_id.id
            self.district_id = township.district_id and township.district_id.id
            self.country_id = township.country_id and township.country_id.id
            self.street2 = self._display_address(True)

    @api.model
    def _address_fields(self):
        """Returns the list of address fields that are synced from the parent."""
        return list(ADDRESS_FIELDS)

    @api.model
    def _get_default_address_format(self):
        return "%(street)s\n%(street2)s\n%(city)s %(state_code)s %(zip)s\n%(country_name)s"
    

    @api.model
    def _formatting_address_fields(self):
        """Returns the list of address fields usable to format addresses."""
        return self._address_fields()


    ########Thai########################################################

    @api.model
    def _get_thai_address_format(self):
        return "%(street)s %(township_name)s, %(district_name)s, %(province_name)s %(zip)s, %(country_name)s"
    
    @api.model
    def _get_address_thai_format(self):
        return self._get_thai_address_format()
    
    @api.model
    def get_product_name(self, product_id, lang='th_TH'):
        # Set the language for the current session
        self.env.context = dict(self.env.context, lang=lang)

        # Search for the product by its ID
        product = self.env['res.template'].browse(product_id)
        
        if product:
            return product.name  # This will return the product name in the specified language
        return None

    def _get_country_name(self):
        if self.lang == 'th_TH':
            self.env.context = dict(self.env.context, lang='th_TH')
            thai_name = self.country_id.name

            return thai_name 
        return self.country_id.name or ''

    # _prepare_display_address
    def _prepare_display_thai_address(self, without_company=False):   

        address_format = self._get_address_thai_format()
        name = self.commercial_company_name
        if self.parent_id and self.type in ('invoice','delivery'):
            name = self.parent_id.commercial_company_name
        args = defaultdict(str, {
            'state_code': self.state_id.code or '',
            'state_name': self.state_id.name or '',
            'country_code': self.country_id.code or '',
            'country_name': self._get_country_name(),
            'company_name': name  or '',
            'district_name': self.district_id.name or '',
            'township_name': self.township_id.name or '',
            'province_name': self.province_id.name or '',

        })
        for field in self._formatting_address_fields():
            args[field] = self[field] or ''
        if without_company:
            args['company_name'] = ''
        elif self.commercial_company_name:
            address_format = '%(company_name)s\n' + address_format
        return address_format, args

    ########Thai########################################################
    #   
    @api.model
    def _get_address_format(self):
        return self.country_id.address_format or self._get_default_address_format()

    def _prepare_display_address(self, without_company=False):
        # get the information that will be injected into the display format
        # get the address format
        address_format = self._get_address_format()
        args = defaultdict(str, {
            'state_code': self.state_id.code or '',
            'state_name': self.state_id.name or '',
            'country_code': self.country_id.code or '',
            'country_name': self._get_country_name(),
            'company_name': self.commercial_company_name or '',
            'district_name': self.district_id.name or '',
            'township_name': self.township_id.name or '',
            'province_name': self.province_id.name or '',

        })
        for field in self._formatting_address_fields():
            args[field] = self[field] or ''
        if without_company:
            args['company_name'] = ''
        elif self.commercial_company_name:
            address_format = '%(company_name)s\n' + address_format
        return address_format, args




    def _display_address(self, without_company=False):

        address_format, args = self._prepare_display_thai_address(without_company)
        return address_format % args