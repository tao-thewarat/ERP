# Copyright (C) 2015 Camptocamp SA
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

import logging
from odoo import api, fields, models


_logger = logging.getLogger(__name__)

class StockOrderType(models.Model):
    _name = 'stock.order.type'
    _description = 'Type of Picking order'

    # @api.model
    # def next_by_code(self, op_code):

    #     force_company = self._context.get('force_company')
    #     if not force_company:
    #         force_company = self.env.company.id
    #     ids = self.search([('code', '=', op_code), ('company_id', 'in', [force_company, False])], order='company_id')
    #     if not ids:
    #         _logger.debug("No Operation Type has been found for code '%s'. Please make sure a Operation is set for current company." % op_code)
    #         return False
    #     type_id = ids[0]
    #     return type_id

    code = fields.Char(required=True)
    post_account = fields.Boolean(string="Account Post ?" ,default=False)

    name = fields.Char(required=True)
    sequence_id = fields.Many2one('ir.sequence', string='Picking Sequence', copy=False,required=False)
    picking_type_id = fields.Many2one('stock.picking.type', 'Operation Type', required=False)
    company_id = fields.Many2one('res.company', 'Company', required=True, index=True, default=lambda self: self.env.company)
    fiscal_position_id = fields.Many2one('account.fiscal.position', string='Fiscal Position',
        domain="[('company_id', '=', company_id)]",
        help="Fiscal positions are used to adapt taxes and accounts for particular customers or sales orders/invoices. "
             "The default value comes from the customer.")

    @api.depends('name', 'code')
    def name_get(self):
        result = []
        for type in self:
            name = '[%s] %s' % (type.code , type.name)
            result.append((type.id, name))
        return result