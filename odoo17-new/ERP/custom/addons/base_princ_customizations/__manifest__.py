# -*- coding: utf-8 -*-
{
    'name': 'Base PRINC Customizations',

    'summary': 'All customization modules for PRINC/PRINH depend on this base module.',

    'description': """
All customization modules for PRINC/PRINH depend on this base module. 
Use this module as a single point for upgrading all other customized modules.
    """,

    'author': 'Backyard',
    'website': 'https://www.backyard.in.th',

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/15.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Customizations',
    'version': '17.0.1.0.0',
    'license': 'OPL-1',
    'application': True,
    'installable': True,

    'depends': [
        'base',
    ],

    # always loaded
    'data': [],
    # only loaded in demonstration mode
    'demo': [],
}

