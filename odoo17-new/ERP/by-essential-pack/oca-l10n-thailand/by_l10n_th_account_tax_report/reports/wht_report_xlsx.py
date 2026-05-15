from odoo import models

from odoo.addons.report_xlsx_helper.report.report_xlsx_format import (
    FORMATS,
    XLS_HEADERS,
)


class ReportWHTXlsx(models.AbstractModel):
    _inherit = 'report.l10n_th_account_tax_report.report_withholding_tax_xlsx'
    
    def _write_ws_lines(self, row_pos, ws, ws_params, obj):
        row_pos = self._write_line(
            ws,
            row_pos,
            ws_params,
            col_specs_section='header',
            default_format=FORMATS['format_theader_blue_center'],
        )
        ws.freeze_panes(row_pos, 0)
        index = 1
        for line in obj.results:
            cancel = line.cert_id.state == 'cancel'
            partner =  line.cert_id.partner_id
            address_fields = partner.country_id.get_address_fields() if partner.country_id else []
            if address_fields:
                address_parts = [
                    getattr(partner, field, '') 
                    for field in address_fields if getattr(partner, field, '')
                ]
                address = ' '.join(address_parts)
            else:
                address = ' '.join(
                [
                    line.cert_id.partner_vendor_address_street or '',
                    line.cert_id.partner_vendor_address_street2 or '',
                    line.cert_id.partner_vendor_address_city or '',
                    line.cert_id.partner_vendor_address_state_id and line.cert_id.partner_vendor_address_state_id.name or '',
                    line.cert_id.partner_vendor_address_zip or '',
                    line.cert_id.partner_vendor_address_country_id and line.cert_id.partner_vendor_address_country_id.name or '',
                ]
        )
            row_pos = self._write_line(
                ws,
                row_pos,
                ws_params,
                col_specs_section='data',
                render_space={
                    'sequence': index,
                    'vat': line.cert_id.partner_vendor_vat or '',
                    'display_name': not cancel
                    and line.cert_id.partner_vendor_display_name
                    or 'Cancelled',
                    'street': not cancel and address or '',
                    'date': line.cert_id.date,
                    'income_desc': line.wht_cert_income_desc or '',
                    'tax': line.wht_percent / 100 or 0.00,
                    'base_amount': not cancel and line.base or 0.00,
                    'tax_amount': not cancel and line.amount or 0.00,
                    'tax_payer': line.cert_id.tax_payer,
                    'payment_id': line.cert_id.name,
                },
                default_format=FORMATS['format_tcell_left'],
            )
            index += 1
        return row_pos
    
    def _get_ws_params(self, wb, data, obj):
        withholding_tax_template = {
            '01_sequence': {
                'header': {'value': 'No.'},
                'data': {
                    'value': self._render('sequence'),
                    'format': FORMATS['format_tcell_center'],
                },
                'width': 3,
            },
            '02_vat': {
                'header': {'value': 'Tax ID'},
                'data': {
                    'value': self._render('vat'),
                    'format': FORMATS['format_tcell_center'],
                },
                'width': 16,
            },
            '03_display_name': {
                'header': {'value': 'Cus./Sup.'},
                'data': {'value': self._render('display_name')},
                'width': 18,
            },
            '04_street': {
                'header': {'value': 'Address'},
                'data': {'value': self._render('street')},
                'width': 20,
            },
            '05_date': {
                'header': {'value': 'Date'},
                'data': {
                    'value': self._render('date'),
                    'type': 'datetime',
                    'format': FORMATS['format_date_dmy_right'],
                },
                'width': 10,
            },
            '06_income_desc': {
                'header': {'value': 'Income Description'},
                'data': {'value': self._render('income_desc')},
                'width': 18,
            },
            '07_tax': {
                'header': {'value': 'Tax'},
                'data': {
                    'value': self._render('tax'),
                    'type': 'number',
                    'format': FORMATS[
                        'format_tcell_percent_conditional_right'
                    ],
                },
                'width': 8,
            },
            '08_base_amount': {
                'header': {'value': 'Base Amount'},
                'data': {
                    'value': self._render('base_amount'),
                    'type': 'number',
                    'format': FORMATS['format_tcell_amount_right'],
                },
                'width': 13,
            },
            '09_tax_amount': {
                'header': {'value': 'Tax Amount'},
                'data': {
                    'value': self._render('tax_amount'),
                    'type': 'number',
                    'format': FORMATS['format_tcell_amount_right'],
                },
                'width': 13,
            },
            '10_tax_payer': {
                'header': {'value': 'Tax Payer'},
                'data': {
                    'value': self._render('tax_payer'),
                    'format': FORMATS['format_tcell_center'],
                },
                'width': 12,
            },
            '11_payment_id': {
                'header': {'value': 'Doc Ref.'},
                'data': {'value': self._render('payment_id')},
                'width': 19,
            },
        }

        ws_params = {
            'ws_name': 'Withholding Tax Report',
            'generate_ws_method': '_withholding_tax_report',
            'title': 'Withholding Tax Report - %s' % (obj.company_id.name),
            'wanted_list': [
                x for x in sorted(withholding_tax_template.keys())
            ],
            'col_specs': withholding_tax_template,
        }

        return [ws_params]
