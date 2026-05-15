# Copyright 2022 Ecosoft Co., Ltd (http://ecosoft.co.th/)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import logging

from odoo import SUPERUSER_ID
from odoo.api import Environment

_logger = logging.getLogger(__name__)


# # # def post_init_hook(env):
# # #     """Update partner company field name_company is equal name"""
# # #     partner_company = env["res.partner"].search([("name_company", "=", False)])
# # #     for partner in partner_company.filtered(lambda l: l.company_type == "company"):
# # #         partner.name_company = partner.name
# # #     _logger.info("partners updated installing module.")

# # #     thailand = env.ref('base.th')
# # #     thailand.sudo().write({
# # #         'address_format': "%(street)s\n%(street2)s\n%(district_name)s "
# # #         "%(township_name)s\n%(province_name)s %(zip)s"
# # #     })
# # #     env.cr.execute("""
# # #         update ir_model_data
# # #         set noupdate = true
# # #         where model in ('res.country.province',
# # #                         'res.country.district',
# # #                         'res.country.township')
# # #         and module = 'l10n_th_address'
# # #         and noupdate = false
# # #     """)


