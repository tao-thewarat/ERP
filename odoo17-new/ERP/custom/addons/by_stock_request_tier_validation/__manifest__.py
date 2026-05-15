# Copyright 2019-2020 ForgeFlow S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
{
    "name": "Stock Request Tier Validation",
    "summary": "Extends the functionality of Purchase Requests to "
    "support a tier validation process.",
    "version": "17.0.1.0.0",
    "category": "Stock",
    "website": "https://github.com/OCA/purchase-workflow",
    "author": "Kitcle, Odoo Community Association (OCA)",
    "license": "AGPL-3",
    "application": False,
    "installable": True,
    "depends": ["by_stock_request", "base_tier_validation"],
    "data": [
        # # "data/stock_request_tier_definition.xml",
        "views/stock_request_view.xml",
    ],
}
