# -*- coding: utf-8 -*-

{
    'name': 'Fax Field in Customer/Vendor/Company',
    'version': '17.0.0.0',
    'summary': """New field Fax in the Partner/Company Form""",
    'description': """New field Fax in the Partner/Company Form""",
    'category': 'Base',
    'author': 'bisolv',
    'website': "www.bisolv.com",
    'license': 'AGPL-3',

    'depends': ['base'],

    'data': [
        'views/res_partner.xml',
        'views/res_company.xml',

    ],
    'demo': [

    ],
    'images': ['static/description/banner.png'],
    'qweb': [],

    'installable': True,
    'auto_install': False,
    'application': False,
}
