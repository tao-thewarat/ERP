# -*- coding: utf-8 -*-

from odoo import api, fields, models, _

class Partner(models.Model):
    _inherit="res.partner"

    # def create(self):
        
        # res = super(Partner, self).create(self)
        # self.display_name = "["+self.ref+"] "+ self.name
        # return res

    @api.model
    def _default_partner_type(self):
        types = 'pnd53'
        if self.company_type:
            types = 'pnd53' if self.company_type == 'company' else 'pnd53'
        return types

    wht_type = fields.Selection(
        [('pnd53', 'Company'),
         ('pnd3', 'Personal'),], string='WHT Type',default= _default_partner_type )
    # tin = fields.Char(string='Taxpayer Identification No.', size=13)
    branch_ref = fields.Char(string='Branch No.', size=5,default= '00000' )
    fax = fields.Char()

    # street_en = fields.Char()
    # street2_en = fields.Char()
    # zip = fields.Char(change_default=True)
    # city_en = fields.Char()
    # state_id = fields.Many2one("res.country.state", string='State', ondelete='restrict')
    # country_id = fields.Many2one('res.country', string='Country', ondelete='restrict')


    # street = fields.Text(string='Address')
    # full_address = fields.Text(string='Full Address')
    # number = fields.Char(string='House No.')
    # building = fields.Char(string='Building')
    # floor = fields.Char(string='Floor')
    # room = fields.Char(string='Room')
    # village = fields.Char(string='Village')
    # moo_no = fields.Char(string='Moo No.')
    # road = fields.Char(string='Street')
    # lane = fields.Char(string='Lane')
    # subdistrict = fields.Char(string='Sub-district')
    # district = fields.Char(string='District')
    # province = fields.Char(string='Province')
    # country = fields.Char(string='Country')
    # province = fields.Char(related='state_id.name_en', readonly=True)
    # country = fields.Char(related='country_id.name_en', readonly=True)


    # fax = fields.Char(string='Fax')

class Country(models.Model):
    _inherit = 'res.country'



    name_en = fields.Char(string='EN')



    @api.depends('name','name_en')
    def name_get(self):
        res = []
        context = dict(self._context or {})
        for g in self:
            name_en = g.name_en
            name_th = g.name
            if 'lang' in context:
                if context['lang'] == 'en_US':
                    if name_en:
                        name = '%s' % (name_en)
                    else:
                        name = '%s' % (name_th)
                elif context['lang'] == 'th_TH':
                    name = '%s' % (name_th)
                else:
                    name = '%s / %s' % (name_th, name_en)
            else:
                name = '%s' % (name_th)
            res.append((g.id, name))
        return res


class States(models.Model):
    _inherit = 'res.country.state'

    name_en = fields.Char(string='EN')



    @api.depends('name','name_en')
    def name_get(self):
        res = []
        context = dict(self._context or {})
        for g in self:
            name_en = g.name_en
            name_th = g.name
            if 'lang' in context:
                if context['lang'] == 'en_US':
                    if name_en:
                        name = '%s' % (name_en)
                    else:
                        name = '%s' % (name_th)
                elif context['lang'] == 'th_TH':
                    name = '%s' % (name_th)
                else:
                    name = '%s / %s' % (name_th, name_en)
            else:
                name = '%s' % (name_th)
            res.append((g.id, name))
        return res





