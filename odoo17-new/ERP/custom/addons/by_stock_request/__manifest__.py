# Copyright 2017-2021 ForgeFlow, S.L.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

{
    "name": "by Stock Request",
    "summary": "Internal request for stock",
    "version": "17.0.1.1.6",
    "license": "LGPL-3",
    "website": "https://github.com/OCA/stock-logistics-request",
    "author": "Kitcle, Odoo Community Association (OCA)",
    "maintainers": ["LoisRForgeFlow", "etobella"],
    "category": "Warehouse Management",
    "depends": [
        'stock',
        'branch',
        'oi_jasper_report',
        ],
    "data": [
        "security/ir.model.access.csv",
        "data/jasperreports.xml",
        "views/stock_request_type_views.xml",
        "views/stock_request_views.xml",
        "views/stock_request_menu.xml",
    ],
    "installable": True,
}
