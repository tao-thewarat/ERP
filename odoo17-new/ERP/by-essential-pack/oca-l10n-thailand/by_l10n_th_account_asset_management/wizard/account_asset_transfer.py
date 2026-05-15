# Copyright 2020 Ecosoft Co., Ltd. (http://ecosoft.co.th)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import  _, api, fields, models


class AccountAssetTransferLine(models.TransientModel):
    _inherit = "account.asset.transfer.line"

    quantity = fields.Float(
        required=True,
        default=1.0,
    )