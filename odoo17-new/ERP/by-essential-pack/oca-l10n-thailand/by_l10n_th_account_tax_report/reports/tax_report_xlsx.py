from odoo import models

from odoo.addons.report_xlsx_helper.report.report_xlsx_format import (
    FORMATS,
    XLS_HEADERS,
)

class ReportThaiTaxXlsx(models.TransientModel):
    _inherit = "report.l10n_th_account_tax_report.report_thai_tax_xlsx"

    def _get_tax_template_allocation(self):
        return {
            "1_index": {
                "header": {"value": "#"},
                "data": {"value": self._render("index")},
                "width": 3,
            },
            "2_tax_date": {
                "header": {"value": "Date"},
                "data": {
                    "value": self._render("tax_date"),
                    "format": FORMATS["format_date_dmy_right"],
                },
                "width": 12,
            },
            "3_tax_invoice": {
                "header": {"value": "Number"},
                "data": {"value": self._render("tax_invoice_number")},
                "width": 18,
            },
            "4_partner_name": {
                "header": {"value": "Cust./Sup."},
                "data": {"value": self._render("print_partner_display_name")},
                "width": 30,
            },
            "5_partner_vat": {
                "header": {"value": "Tax ID"},
                "data": {"value": self._render("print_partner_vat_code")},
                "width": 15,
            },
            "6_partner_branch": {
                "header": {"value": "Branch ID"},
                "data": {"value": self._render("print_partner_tax_branch")},
                "width": 12,
            },
            "7_tax_base_amount": {
                "header": {"value": "Base Amount"},
                "data": {
                    "value": self._render("tax_base_amount"),
                    "format": FORMATS["format_tcell_amount_right"],
                },
                "width": 21,
            },
            "8_tax_amount": {
                "header": {"value": "Tax Amount"},
                "data": {
                    "value": self._render("tax_amount_vat"),
                    "format": FORMATS["format_tcell_amount_right"],
                },
                "width": 21,
            },
            "9_doc_ref": {
                "header": {"value": "Doc Ref."},
                "data": {"value": self._render("doc_ref")},
                "width": 18,
            },
            "91_claim_value": {
                "header": {"value": "Claim Amount"},
                "data": {
                    "value": self._render("claim_value"),
                    "format": FORMATS["format_tcell_amount_right"],
                },
                "width": 21,
            },
            "92_claim_vat_value": {
                "header": {"value": "Claim VAT Amount"},
                "data": {
                    "value": self._render("claim_vat_value"),
                    "format": FORMATS["format_tcell_amount_right"],
                },
                "width": 21,
            },
            "93_non_claim_value": {
                "header": {"value": "Non Claim Amount"},
                "data": {
                    "value": self._render("non_claim_value"),
                    "format": FORMATS["format_tcell_amount_right"],
                },
                "width": 21,
            },
            "94_non_claim_vat_value": {
                "header": {"value": "Non Claim VAT Amount"},
                "data": {
                    "value": self._render("non_claim_vat_value"),
                    "format": FORMATS["format_tcell_amount_right"],
                },
                "width": 21,
            },
            "95_total_tax_base_value": {
                "header": {"value": "Total Tax Base Amount"},
                "data": {
                    "value": self._render("total_tax_base_value"),
                    "format": FORMATS["format_tcell_amount_right"],
                },
                "width": 21,
            },        
        }

    def _get_tax_template_not_allocation(self):
        return {
            "1_index": {
                "header": {"value": "#"},
                "data": {"value": self._render("index")},
                "width": 3,
            },
            "2_tax_date": {
                "header": {"value": "Date"},
                "data": {
                    "value": self._render("tax_date"),
                    "format": FORMATS["format_date_dmy_right"],
                },
                "width": 12,
            },
            "3_tax_invoice": {
                "header": {"value": "Number"},
                "data": {"value": self._render("tax_invoice_number")},
                "width": 18,
            },
            "4_partner_name": {
                "header": {"value": "Cust./Sup."},
                "data": {"value": self._render("print_partner_display_name")},
                "width": 30,
            },
            "5_partner_vat": {
                "header": {"value": "Tax ID"},
                "data": {"value": self._render("print_partner_vat_code")},
                "width": 15,
            },
            "6_partner_branch": {
                "header": {"value": "Branch ID"},
                "data": {"value": self._render("print_partner_tax_branch")},
                "width": 12,
            },
            "7_tax_base_amount": {
                "header": {"value": "Base Amount"},
                "data": {
                    "value": self._render("tax_base_amount"),
                    "format": FORMATS["format_tcell_amount_right"],
                },
                "width": 21,
            },
            "8_tax_amount": {
                "header": {"value": "Tax Amount"},
                "data": {
                    "value": self._render("tax_amount"),
                    "format": FORMATS["format_tcell_amount_right"],
                },
                "width": 21,
            },
            "9_doc_ref": {
                "header": {"value": "Doc Ref."},
                "data": {"value": self._render("doc_ref")},
                "width": 18,
            },
        }

    def _get_ws_params(self, wb, data, objects):
        if objects.allocation_of_input_tax:
            tax_template = self._get_tax_template_allocation()
        else:
            tax_template = self._get_tax_template_not_allocation()

        ws_params = {
            "ws_name": "TAX Report",
            "generate_ws_method": "_vat_report",
            "title": "TAX Report",
            "wanted_list": [k for k in sorted(tax_template.keys())],
            "col_specs": tax_template,
        }
        if objects.tax_id.type_tax_use == "sale":
            ws_params["ws_name"] = "Sale TAX Report"
            ws_params["title"] = "Sale TAX Report"
        elif objects.tax_id.type_tax_use == "purchase":
            ws_params["ws_name"] = "Purchase TAX Report"
            ws_params["title"] = "Purchase TAX Report"

        return [ws_params]

    def _get_render_space(self, index, line):
        return {
            "index": index,
            "tax_date": line.tax_date or "",
            "tax_invoice_number": line.tax_invoice_number or "",
            "partner_name": line.partner_id.display_name or "",
            "partner_vat": line.partner_id.vat or "",
            "partner_branch": line.partner_id.branch or "",
            "tax_base_amount": line.tax_base_amount or 0.00,
            "tax_amount": line.tax_amount  or 0.00,
            "tax_amount_vat": line.vat_summary or 0.00,
            "doc_ref": line.name_ref or "",
            "claim_value": line.claim_value or 0.00,
            "claim_vat_value": line.claim_vat_value or 0.00,
            "non_claim_value": line.non_claim_value or 0.00,
            "non_claim_vat_value": line.non_claim_vat_value or 0.00,
            "total_tax_base_value": line.total_tax_base_value or 0.00,        
            "print_partner_display_name": line.print_partner_display_name or "",
            "print_partner_vat_code": line.print_partner_vat_code or "",
            "print_partner_tax_branch": self._tax_branch_display(line.print_partner_tax_branch) or "",
        }

    def _tax_branch_display(self, var):
        if var == '00000':
            return 'สำนักงานใหญ่'
        return var

    def _write_ws_lines(self, row_pos, ws, ws_params, objects):
        row_pos = self._write_line(
            ws,
            row_pos,
            ws_params,
            col_specs_section="header",
            default_format=FORMATS["format_theader_blue_left"],
        )
        ws.freeze_panes(row_pos, 0)
        index = 1
        for line in objects.results:
            row_pos = self._write_line(
                ws,
                row_pos,
                ws_params,
                col_specs_section="data",
                render_space=self._get_render_space(index, line),
                default_format=FORMATS["format_tcell_left"],
            )
            index += 1
        return row_pos

    def _write_ws_footer(self, row_pos, ws, ws_params, objects):
        results = objects.results
        col_end = ws_params["wanted_list"].index("7_tax_base_amount")
        ws.merge_range(row_pos, 0, row_pos, col_end - 1, "")
        ws.write_row(
            row_pos, 0, ["Total Balance"], FORMATS["format_theader_blue_right"]
        )

        # Prepare the common data to write
        if objects.allocation_of_input_tax:
            common_data = [
                sum(results.mapped("tax_base_amount")),
                sum(results.mapped("vat_summary")),
            ]
        else:
            common_data = [
                sum(results.mapped("tax_base_amount")),
                sum(results.mapped("tax_amount")),
            ]

        # Conditional data based on allocation_of_input_tax
        if objects.allocation_of_input_tax:
            additional_data = [
                sum(results.mapped("claim_value")),
                sum(results.mapped("claim_vat_value")),
                sum(results.mapped("non_claim_value")),
                sum(results.mapped("non_claim_vat_value")),
                sum(results.mapped("total_tax_base_value")),
                "",
            ]
            common_data.extend(additional_data)
        else:
            additional_data = [""]  # Adding a blank cell for alignment
            common_data.extend(additional_data)

        # Write the row with the accumulated data
        ws.write_row(row_pos, col_end, common_data, FORMATS["format_theader_blue_amount_right"])

        return row_pos
