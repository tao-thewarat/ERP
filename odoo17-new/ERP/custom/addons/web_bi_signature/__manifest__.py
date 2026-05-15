# Copyright 2023 Ecosoft Co., Ltd. (http://ecosoft.co.th)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

{
    "name": "Signature by",
    "version": "17.0.1.0.0",
    "category": "Extra Tools",
    "summary": "Allows to manual currency of Accounting",
    "author": "CDS ,Ecosoft, Odoo Community Association (OCA)",
    "website": "https://github.com/OCA/account-invoicing",
    "license": "AGPL-3",
    "depends": ["base","sale_management"],
    "data": [
        'views/inherit_sale_order.xml',
        'views/users_view.xml'
        ],
    "installable": True,
    "maintainer": ["Kitcle"],
}
