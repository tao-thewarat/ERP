# Copyright 2016 LasLabs Inc.
# Copyright 2017 Kaushal Prajapati <kbprajapati@live.com>.
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl.html).

from odoo import api, fields, models
from odoo.exceptions import UserError

class ResCompany(models.Model):
    _inherit = "res.company"

    password_expiration = fields.Integer(
        "Days",
        default=0,
        help="How many days until passwords expire",
    )
    password_lower = fields.Integer(
        "Lowercase",
        default=1,
        help="Require number of lowercase letters",
    )
    password_upper = fields.Integer(
        "Uppercase",
        default=1,
        help="Require number of uppercase letters",
    )
    password_numeric = fields.Integer(
        "Numeric",
        default=1,
        help="Require number of numeric digits",
    )
    password_special = fields.Integer(
        "Special",
        default=1,
        help="Require number of unique special characters",
    )
    password_history = fields.Integer(
        "History",
        default=0,
        help="Disallow reuse of this many previous passwords - use negative "
        "number for infinite, or 0 to disable",
    )
    password_minimum = fields.Integer(
        "Minimum Hours",
        default=0,
        help="Amount of hours until a user may change password again",
    )

    @api.constrains('password_expiration')
    def _check_password_expiration(self):
        if self.password_expiration < 0:
            raise UserError('`Password expiration` must be greater than or equals to zero.')

    @api.constrains('password_minimum')
    def _check_password_minumum(self):
        if self.password_minimum < 0:
            raise UserError('`User can change password in ... hours` must be greater than or equals to zero.')

    @api.constrains('password_lower')
    def _check_password_lower(self):
        if self.password_lower < 0:
            raise UserError('`Minimum number of lowercase characters` must be greater than or equals to zero.')
        
    @api.constrains('password_upper')
    def _check_password_upper(self):
        if self.password_upper < 0:
            raise UserError('`Minimum number of uppercase characters` must be greater than or equals to zero.')
        
    @api.constrains('password_numeric')
    def _check_password_numeric(self):
        if self.password_numeric < 0:
            raise UserError('`Minimum number of numeric characters` must be greater than or equals to zero.')
        
    @api.constrains('password_special')
    def _check_password_special(self):
        if self.password_special < 0:
            raise UserError('`Minimum number of special characters` must be greater than or equals to zero.')