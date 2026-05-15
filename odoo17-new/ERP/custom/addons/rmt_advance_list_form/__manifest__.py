# -*- coding: utf-8 -*-
{
    'name': "Advance Search, Split Views, Freeze Column",

    'summary': """
        SplitView, Advance Search, Freeze Column on ListView and Auto Save Form View. All in one module.
        """,

    'description': """
        Split Views
        New functionality List View:
        - Filter/search shown on each column header and on each column cell for better UX
        - Freeze any column from the left or right
        - Flexible sorting column and to reset sorting
        New functionality on Form View:
        - Adds utosave feature on certain time. default 30 seconds
        For developers:
        - Set column width of Tree/ListView in XML using `width` attribute ex: `<field name="name" width="100px" />`
        - Set column freeze of Tree/ListView in XML using `options` attribute ex: `<field name="name" options="{'freeze': 'left'}" />`available value : left, right
        - Set auto save Form view in XML. ex: `<form auto_save="true" auto_save_interval="30" />` auto save interval in seconds
    """,

    'author': "RMT Works",
    'website': "https://github.com/rmtworks",
    'license': 'OPL-1',

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/16.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'App/Customizations',
    'sequence': 1,
    "version": "17.2",

    # any module necessary for this one to work correctly
    'depends': ['base', 'web'],

    'images': [
        'static/description/icon.png',
        'static/description/banner.png',
        'static/description/theme_screenshot.png',
    ],
    'assets': {
        'web.assets_backend': [
            'rmt_advance_list_form/static/src/js/libs/*/*.js',
            'rmt_advance_list_form/static/src/js/libs/*/*.css',
            'rmt_advance_list_form/static/src/js/split_view/*.js',
            'rmt_advance_list_form/static/src/js/split_view/*.xml',
            'rmt_advance_list_form/static/src/js/split_view/*.scss',
            'rmt_advance_list_form/static/src/js/list_view/*.js',
            'rmt_advance_list_form/static/src/js/widgets/*.js',
            'rmt_advance_list_form/static/src/js/*.js',
            'rmt_advance_list_form/static/src/xml/*.xml',
            'rmt_advance_list_form/static/src/scss/*.scss',
        ],
    },
    "installable": True,
    "application": True,
    "auto_install": False,
    'price': 40.00,
    'currency': 'USD'
}
