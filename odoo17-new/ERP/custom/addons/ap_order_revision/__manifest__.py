# Copyright 2013 Agile Business Group sagl (<http://www.agilebg.com>)
# Copyright 2016 Serpent Consulting Services Pvt. Ltd.
# Copyright 2018 Dreambits Technologies Pvt. Ltd. (<http://dreambits.in>)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

{
    "name": "APC order revisions",
    "version": "13.0.1",
    "category": "CRM",
    "author": "APPLICAD",
    "website": "https://applicadthai.com",
    "license": "AGPL-3",
    "depends": [
        "sale",
        "sale_management",
        "ap_order_type",
        # "ap_base_bundle"
    ],
    "data": [
        "view/sale_order.xml",
    ],
    "installable": True,
    # "post_init_hook": "populate_unrevisioned_name",
}
