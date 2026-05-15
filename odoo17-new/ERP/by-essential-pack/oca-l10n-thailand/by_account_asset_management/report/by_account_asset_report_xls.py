# Copyright 2009-2019 Noviat
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import logging

from odoo import _, models
from odoo.exceptions import UserError

from odoo.addons.report_xlsx_helper.report.report_xlsx_format import (
    FORMATS,
    XLS_HEADERS,
)

_logger = logging.getLogger(__name__)


IR_TRANSLATION_NAME = "account.asset.report"


class AssetReportXlsx(models.AbstractModel):
    _name = "report.by_account_asset_management.asset_report_xls"
    _description = "Dynamic XLS asset report generator"
    _inherit = "report.report_xlsx.abstract"

    def _get_analytic_distribution(self, analytic_distribution):
        """Converts the JSON analytic_distribution into a formatted string"""
        if not analytic_distribution or not isinstance(analytic_distribution, dict):
            return ""

        try:
            distribution_parts = []

            for account_id, percent in analytic_distribution.items():
                if not isinstance(percent, (int, float)):
                    continue  # Skip invalid percentages

                for id_part in account_id.split(","):
                    id_part = id_part.strip()
                    if id_part.isdigit():
                        account_name = (
                            self.env["account.analytic.account"]
                            .browse(int(id_part))
                            .name
                        )
                        if account_name:
                            distribution_parts.append(f"{account_name}: {percent}%")

            distribution_str = ", ".join(distribution_parts)
        except Exception as e:
            distribution_str = _("Invalid data")

        return distribution_str

    def _get_ws_params(self, wb, data, wiz):
        self._get_assets(wiz, data)
        s1 = self._get_acquisition_ws_params(wb, data, wiz)
        s2 = self._get_active_ws_params(wb, data, wiz)
        s3 = self._get_removal_ws_params(wb, data, wiz)
        return [s1, s2, s3]

    def _get_asset_template(self):
        asset_template = {
            # Note - column is not defined in the worksheet column specifications ----------------------------------------------
            "number": {
                "header": {"type": "string", "value": _("Number")},
                "asset": {
                    "type": "string",
                    "value": self._render("asset.number or ''"),
                },
                "width": 15,
            },
            "profile": {
                "header": {"type": "string", "value": _("Asset Profile")},
                "asset": {
                    "type": "string",
                    "value": self._render("asset.profile_id.name or ''"),
                },
                "width": 20,
            },
            "depreciation_rate": {
                "header": {"type": "string", "value": _("Depreciation Rate")},
                "asset": {
                    "type": "number",
                    "value": self._render("asset.depreciation_rate or 0"),
                },
                "width": 20,
            },
            # End column is not defined in the worksheet column specifications ----------------------------------------------
            # [HE-1405] ----------------------------------------------
            "company": {
                "header": {"type": "string", "value": _("Company")},
                "asset": {
                    "type": "string",
                    "value": self._render("asset.company_id.name or ''"),
                },
                "totals": {"type": "string", "value": _("Totals")},
                "width": 20,
            },
            "analytic_distribution": {
                "header": {"type": "string", "value": _("Analytic Distribution")},
                "asset": {
                    "type": "string",
                    "value": self._render('asset_entry["analytic_distribution"]'),
                },
                "width": 20,
            },
            "partner": {
                "header": {"type": "string", "value": _("Partner")},
                "asset": {
                    "type": "string",
                    "value": self._render("asset.partner_id.name or ''"),
                },
                "width": 20,
            },
            "parent_name": {
                "header": {"type": "string", "value": _("Parent Name")},
                "asset": {
                    "type": "string",
                    "value": self._render("asset.parent_id.name or ''"),
                },
                "width": 20,
            },
            "tag_number": {
                "header": {"type": "string", "value": _("Tag Number")},
                "asset": {
                    "type": "string",
                    "value": self._render("asset.tag_number or ''"),
                },
                "width": 20,
            },
            "engineering_code": {
                "header": {"type": "string", "value": _("Engineering Code")},
                "asset": {
                    "type": "string",
                    "value": self._render("asset.engineering_code or ''"),
                },
                "width": 20,
            },
            "serial_number": {
                "header": {"type": "string", "value": _("Serial Number")},
                "asset": {
                    "type": "string",
                    "value": self._render("asset.serial_number or ''"),
                },
                "width": 20,
            },
            "acquisition_date": {
                "header": {"type": "string", "value": _("Acquisition Date")},
                "asset": {
                    "value": self._render("asset.acquisition_date  or ''"),
                    "format": FORMATS["format_tcell_date_left"],
                },
                "width": 20,
            },
            "accounting_date": {
                "header": {"type": "string", "value": _("Accounting Date")},
                "asset": {
                    "value": self._render("asset.accounting_date or ''"),
                    "format": FORMATS["format_tcell_date_left"],
                },
                "width": 20,
            },
            "method_ex": {
                "header": {"type": "string", "value": _("Computation Method")},
                "asset": {
                    "type": "string",
                    "value": self._render('asset_entry["computation_method"]'),
                },
                "width": 20,
            },
            "method_number_ex": {
                "header": {"type": "string", "value": _("Useful Life (Month)")},
                "asset": {
                    "type": "number",
                    "value": self._render("asset.method_number * 12"),
                    "format": FORMATS["format_tcell_integer_center"],
                },
                "width": 20,
            },
            "sub_status": {
                "header": {"type": "string", "value": _("Sub-Status")},
                "asset": {
                    "type": "string",
                    "value": self._render("asset.asset_sub_state_id.name or ''"),
                },
                "width": 20,
            },
            "note": {
                "header": {"type": "string", "value": _("Notes")},
                "asset": {
                    "type": "string",
                    "value": self._render("asset.note or ''"),
                },
                "width": 20,
            },
            "last_depre_date": {
                "header": {
                    "type": "string",
                    "value": _("Last Depreciation Date"),
                    "format": FORMATS["format_theader_yellow_right"],
                },
                "asset": {
                    "value": self._render('asset_entry["last_depre_date"]'),
                    "format": FORMATS["format_tcell_date_left"],
                },
                "width": 20,
            },
            # [HE-1405] ----------------------------------------------
            "account": {
                "header": {"type": "string", "value": _("Account")},
                "asset": {
                    "type": "string",
                    "value": self._render(
                        "asset.profile_id.account_asset_id.code or ''"
                    ),
                },
                "width": 20,
            },
            "name": {
                "header": {"type": "string", "value": _("Name")},
                "asset_group": {
                    "type": "string",
                    "value": self._render("group.name or ''"),
                },
                "asset": {"type": "string", "value": self._render("asset.name")},
                "width": 40,
            },
            "code": {
                "header": {"type": "string", "value": _("Reference")},
                "asset_group": {
                    "type": "string",
                    "value": self._render("group.code or ''"),
                },
                "asset": {"type": "string", "value": self._render("asset.code or ''")},
                "width": 20,
            },
            "date_start": {
                "header": {"type": "string", "value": _("Asset Start Date")},
                "asset": {
                    "value": self._render("asset.date_start or ''"),
                    "format": FORMATS["format_tcell_date_left"],
                },
                "width": 20,
            },
            "date_remove": {
                "header": {"type": "string", "value": _("Asset Removal Date")},
                "asset": {
                    "value": self._render("asset.date_remove or ''"),
                    "format": FORMATS["format_tcell_date_left"],
                },
                "width": 20,
            },
            "depreciation_base": {
                "header": {
                    "type": "string",
                    "value": _("Depreciation Base"),
                    "format": FORMATS["format_theader_yellow_right"],
                },
                "asset_group": {
                    "type": "number",
                    "value": self._render('group_entry["_depreciation_base"]'),
                    "format": FORMATS["format_theader_blue_amount_right"],
                },
                "asset": {
                    "type": "number",
                    "value": self._render("asset.depreciation_base"),
                    "format": FORMATS["format_tcell_amount_right"],
                },
                "totals": {
                    "type": "formula",
                    "value": self._render("asset_total_formula"),
                    "format": FORMATS["format_theader_yellow_amount_right"],
                },
                "width": 18,
            },
            "salvage_value": {
                "header": {
                    "type": "string",
                    "value": _("Salvage Value"),
                    "format": FORMATS["format_theader_yellow_right"],
                },
                "asset_group": {
                    "type": "number",
                    "value": self._render('group_entry["_salvage_value"]'),
                    "format": FORMATS["format_theader_blue_amount_right"],
                },
                "asset": {
                    "type": "number",
                    "value": self._render("asset.salvage_value"),
                    "format": FORMATS["format_tcell_amount_right"],
                },
                "totals": {
                    "type": "formula",
                    "value": self._render("salvage_total_formula"),
                    "format": FORMATS["format_theader_yellow_amount_right"],
                },
                "width": 18,
            },
            "purchase_value": {
                "header": {
                    "type": "string",
                    "value": _("Purchase Value"),
                    "format": FORMATS["format_theader_yellow_right"],
                },
                "asset_group": {
                    "type": "number",
                    "value": self._render('group_entry["_purchase_value"]'),
                    "format": FORMATS["format_theader_blue_amount_right"],
                },
                "asset": {
                    "type": "number",
                    "value": self._render("asset.purchase_value"),
                    "format": FORMATS["format_tcell_amount_right"],
                },
                "totals": {
                    "type": "formula",
                    "value": self._render("purchase_total_formula"),
                    "format": FORMATS["format_theader_yellow_amount_right"],
                },
                "width": 18,
            },
            "period_start_value": {
                "header": {
                    "type": "string",
                    "value": _("Period Start Value"),
                    "format": FORMATS["format_theader_yellow_right"],
                },
                "asset_group": {
                    "type": "number",
                    "value": self._render('group_entry["_period_start_value"]'),
                    "format": FORMATS["format_theader_blue_amount_right"],
                },
                "asset": {
                    "type": "number",
                    "value": self._render('asset_entry["_period_start_value"]'),
                    "format": FORMATS["format_tcell_amount_right"],
                },
                "totals": {
                    "type": "formula",
                    "value": self._render("period_start_total_formula"),
                    "format": FORMATS["format_theader_yellow_amount_right"],
                },
                "width": 18,
            },
            "period_depr": {
                "header": {
                    "type": "string",
                    "value": _("Period Depreciation"),
                    "format": FORMATS["format_theader_yellow_right"],
                },
                "asset_group": {
                    "type": "formula",
                    "value": self._render("period_diff_formula"),
                    "format": FORMATS["format_theader_blue_amount_right"],
                },
                "asset": {
                    "type": "formula",
                    "value": self._render("period_diff_formula"),
                    "format": FORMATS["format_tcell_amount_right"],
                },
                "totals": {
                    "type": "formula",
                    "value": self._render("period_diff_formula"),
                    "format": FORMATS["format_theader_yellow_amount_right"],
                },
                "width": 18,
            },
            "period_end_value": {
                "header": {
                    "type": "string",
                    "value": _("Period End Value"),
                    "format": FORMATS["format_theader_yellow_right"],
                },
                "asset_group": {
                    "type": "number",
                    "value": self._render('group_entry["_period_end_value"]'),
                    "format": FORMATS["format_theader_blue_amount_right"],
                },
                "asset": {
                    "type": "number",
                    "value": self._render('asset_entry["_period_end_value"]'),
                    "format": FORMATS["format_tcell_amount_right"],
                },
                "totals": {
                    "type": "formula",
                    "value": self._render("period_end_total_formula"),
                    "format": FORMATS["format_theader_yellow_amount_right"],
                },
                "width": 18,
            },
            "period_end_depr": {
                "header": {
                    "type": "string",
                    "value": _("Tot. Depreciation"),
                    "format": FORMATS["format_theader_yellow_right"],
                },
                "asset_group": {
                    "type": "formula",
                    "value": self._render("total_depr_formula"),
                    "format": FORMATS["format_theader_blue_amount_right"],
                },
                "asset": {
                    "type": "formula",
                    "value": self._render("total_depr_formula"),
                    "format": FORMATS["format_tcell_amount_right"],
                },
                "totals": {
                    "type": "formula",
                    "value": self._render("total_depr_formula"),
                    "format": FORMATS["format_theader_yellow_amount_right"],
                },
                "width": 18,
            },
            "method": {
                "header": {
                    "type": "string",
                    "value": _("Comput. Method"),
                    "format": FORMATS["format_theader_yellow_center"],
                },
                "asset": {
                    "type": "string",
                    "value": self._render("asset.method or ''"),
                    "format": FORMATS["format_tcell_center"],
                },
                "width": 20,
            },
            "method_number": {
                "header": {
                    "type": "string",
                    "value": _("Number of Years"),
                    "format": FORMATS["format_theader_yellow_center"],
                },
                "asset": {
                    "type": "number",
                    "value": self._render("asset.method_number"),
                    "format": FORMATS["format_tcell_integer_center"],
                },
                "width": 20,
            },
            "prorata": {
                "header": {
                    "type": "string",
                    "value": _("Prorata Temporis"),
                    "format": FORMATS["format_theader_yellow_center"],
                },
                "asset": {
                    "type": "boolean",
                    "value": self._render("asset.prorata"),
                    "format": FORMATS["format_tcell_center"],
                },
                "width": 20,
            },
            "state": {
                "header": {
                    "type": "string",
                    "value": _("Status"),
                    "format": FORMATS["format_theader_yellow_center"],
                },
                "asset": {
                    "type": "string",
                    "value": self._render("asset.state"),
                    "format": FORMATS["format_tcell_center"],
                },
                "width": 8,
            },
        }
        asset_template.update(self.env["account.asset"]._xls_asset_template())

        return asset_template

    def _get_acquisition_ws_params(self, wb, data, wiz):
        acquisition_template = self._get_asset_template()
        acquisition_template.update(
            self.env["account.asset"]._xls_acquisition_template()
        )
        # wl_acq = self.env["account.asset"]._xls_acquisition_fields()
        wl_acq = self.env["account.asset"]._xls_fields_extensions()
        title = self._get_title(wiz, "acquisition", frmt="normal")
        title_short = self._get_title(wiz, "acquisition", frmt="short")
        sheet_name = title_short[:31].replace("/", "-")

        return {
            "ws_name": sheet_name,
            "generate_ws_method": "_asset_report",
            "title": title,
            "wanted_list": wl_acq,
            "col_specs": acquisition_template,
            "report_type": "acquisition",
        }

    def _get_active_ws_params(self, wb, data, wiz):
        active_template = self._get_asset_template()
        active_template.update(self.env["account.asset"]._xls_active_template())
        # wl_act = self.env["account.asset"]._xls_active_fields()
        wl_act = self.env["account.asset"]._xls_fields_extensions()

        title = self._get_title(wiz, "active", frmt="normal")
        title_short = self._get_title(wiz, "active", frmt="short")
        sheet_name = title_short[:31].replace("/", "-")

        return {
            "ws_name": sheet_name,
            "generate_ws_method": "_asset_report",
            "title": title,
            "wanted_list": wl_act,
            "col_specs": active_template,
            "report_type": "active",
        }

    def _get_removal_ws_params(self, wb, data, wiz):
        removal_template = self._get_asset_template()
        removal_template.update(self.env["account.asset"]._xls_removal_template())
        # wl_dsp = self.env["account.asset"]._xls_removal_fields()
        wl_dsp = self.env["account.asset"]._xls_fields_extensions()

        title = self._get_title(wiz, "removal", frmt="normal")
        title_short = self._get_title(wiz, "removal", frmt="short")
        sheet_name = title_short[:31].replace("/", "-")

        return {
            "ws_name": sheet_name,
            "generate_ws_method": "_asset_report",
            "title": title,
            "wanted_list": wl_dsp,
            "col_specs": removal_template,
            "report_type": "removal",
        }

    def _get_title(self, wiz, report, frmt="normal"):
        prefix = f"{wiz.date_from} - {wiz.date_to}"
        if report == "acquisition":
            if frmt == "normal":
                title = prefix + " : " + _("New Acquisitions")
            else:
                title = "ACQ"
        elif report == "active":
            if frmt == "normal":
                title = prefix + " : " + _("Active Assets")
            else:
                title = "ACT"
        else:
            if frmt == "normal":
                title = prefix + " : " + _("Removed Assets")
            else:
                title = "DSP"
        return title

    def _report_title(self, ws, row_pos, ws_params, data, wiz):
        return self._write_ws_title(ws, row_pos, ws_params)

    def _empty_report(self, ws, row_pos, ws_params, data, wiz):
        report = ws_params["report_type"]
        if report == "acquisition":
            suffix = _("New Acquisitions")
        elif report == "active":
            suffix = _("Active Assets")
        else:
            suffix = _("Removed Assets")
        no_entries = _("No") + " " + suffix
        ws.write_string(row_pos, 0, no_entries, FORMATS["format_left_bold"])

    def _get_assets(self, wiz, data):
        """Add the selected assets, both grouped and ungrouped, to `data`"""
        dom = [
            ("date_start", "<=", wiz.date_to),
            "|",
            ("date_remove", "=", False),
            ("date_remove", ">=", wiz.date_from),
        ]

        parent_group = wiz.asset_group_id
        if parent_group:

            def _child_get(parent):
                groups = [parent]
                children = parent.child_ids
                children = children.sorted(lambda r: r.code or r.name)
                for child in children:
                    if child in groups:
                        raise UserError(
                            _(
                                "Inconsistent reporting structure."
                                "\nPlease correct Asset Group '{group}' (id {id})"
                            ).format(group=child.name, id=child.id)
                        )
                    groups.extend(_child_get(child))
                return groups

            groups = _child_get(parent_group)
            dom.append(("group_ids", "in", [x.id for x in groups]))

        # Add filtering for asset profile if selected
        if wiz.profile_id:
            dom.append(("profile_id", "=", wiz.profile_id.id))

        if not wiz.draft:
            dom.append(("state", "!=", "draft"))
        assets = self.env["account.asset"].search(dom)
        grouped_assets = {}
        self._group_assets(assets, parent_group, grouped_assets)
        data.update(
            {
                "assets": assets,
                "grouped_assets": grouped_assets,
            }
        )

    @staticmethod
    def acquisition_filter(wiz, asset):
        return asset.date_start >= wiz.date_from

    @staticmethod
    def active_filter(wiz, asset):
        return True

    @staticmethod
    def removal_filter(wiz, asset):
        return (
            asset.date_remove
            and asset.date_remove >= wiz.date_from
            and asset.date_remove <= wiz.date_to
        )

    def _group_assets(self, assets, group, grouped_assets):
        if group:
            group_assets = assets.filtered(lambda r: group in r.group_ids)
        else:
            group_assets = assets
        group_assets = group_assets.sorted(
            lambda r: (r.date_start or "", r.code or "", r.name)
        )
        grouped_assets[group] = {"assets": group_assets}
        for child in group.child_ids:
            self._group_assets(assets, child, grouped_assets[group])

    def _create_report_entries(
        self, ws_params, wiz, entries, group, group_val, error_dict
    ):
        report = ws_params["report_type"]

        def asset_filter(asset):
            filt = getattr(self, f"{report}_filter")
            return filt(wiz, asset)

        def _has_assets(group, group_val):
            assets = group_val.get("assets")
            assets = assets.filtered(asset_filter)
            if assets:
                return True
            for child in group.child_ids:
                if _has_assets(child, group_val[child]):
                    return True
            return False

        assets = group_val.get("assets")
        assets = assets.filtered(asset_filter)

        # remove empty entries
        if not _has_assets(group, group_val):
            return

        asset_entries = []
        group_entry = {
            "_purchase_value": 0.0,
            "_depreciation_base": 0.0,
            "_salvage_value": 0.0,
            "_period_start_value": 0.0,
            "_period_end_value": 0.0,
            "group": group,
        }
        
        # Get the field definitions for the 'method' field
        field_definitions = self.env['account.asset'].fields_get(['method'])
        method_selection = field_definitions['method']['selection']
        
        for asset in assets:
            
            method_value = asset.method
            method_label = dict(method_selection).get(method_value)
            
            asset_entry = {"asset": asset}
            group_entry["_purchase_value"] += asset.purchase_value
            group_entry["_depreciation_base"] += asset.depreciation_base
            group_entry["_salvage_value"] += asset.salvage_value
            dls_all = asset.depreciation_line_ids.filtered(
                lambda r: r.type == "depreciate"
            )
            dls_all = dls_all.sorted(key=lambda r: r.line_date)
            if not dls_all:
                error_dict["no_table"] += asset

            # ---- computation method ----
            if method_label:
                asset_entry["computation_method"] = method_label
            else:
                asset_entry["computation_method"] = None

            # ---- analytic_distribution ----
            if asset.analytic_distribution:
                asset_entry["analytic_distribution"] = self._get_analytic_distribution(
                    asset.analytic_distribution
                )

            # ---- last depre date ----
            if dls_all:
                # Filter records where 'move_check' is True
                depre_dt = dls_all.filtered(lambda r: r.move_check)
                if depre_dt:
                    # Get the last record based on the sorted 'line_date'
                    last_depre = depre_dt.sorted('line_date')[-1]
                    asset_entry["last_depre_date"] = last_depre.line_date
                else:
                    asset_entry["last_depre_date"] = None
            else:
                asset_entry["last_depre_date"] = None
            # period_start_value
            dls = dls_all.filtered(lambda r: r.line_date <= wiz.date_from)
            if dls:
                value_depreciated = dls[-1].depreciated_value + dls[-1].amount
            else:
                value_depreciated = 0.0
            asset_entry["_period_start_value"] = (
                asset.depreciation_base - value_depreciated
            )
            group_entry["_period_start_value"] += asset_entry["_period_start_value"]
            # period_end_value
            dls = dls_all.filtered(lambda r: r.line_date <= wiz.date_to)
            if dls:
                value_depreciated = dls[-1].depreciated_value + dls[-1].amount
            else:
                value_depreciated = 0.0
            asset_entry["_period_end_value"] = (
                asset.depreciation_base - value_depreciated
            )
            group_entry["_period_end_value"] += asset_entry["_period_end_value"]

            asset_entries.append(asset_entry)

        todos = []
        for g in group.child_ids:
            if _has_assets(g, group_val[g]):
                todos.append(g)

        entries.append(group_entry)
        entries.extend(asset_entries)
        for todo in todos:
            self._create_report_entries(
                ws_params, wiz, entries, todo, group_val[todo], error_dict
            )

    def _asset_report(self, workbook, ws, ws_params, data, wiz):
        report = ws_params["report_type"]

        ws.set_portrait()
        ws.fit_to_pages(1, 0)
        ws.set_header(XLS_HEADERS["xls_headers"]["standard"])
        ws.set_footer(XLS_HEADERS["xls_footers"]["standard"])

        wl = ws_params["wanted_list"]
        if "account" not in wl:
            raise UserError(
                _(
                    "The 'account' field is a mandatory entry of the "
                    "'_xls_%s_fields' list !"
                )
                % report
            )

        self._set_column_width(ws, ws_params)

        row_pos = 0
        row_pos = self._report_title(ws, row_pos, ws_params, data, wiz)

        def asset_filter(asset):
            filt = getattr(self, f"{report}_filter")
            return filt(wiz, asset)

        assets = data["assets"].filtered(asset_filter)

        if not assets:
            return self._empty_report(ws, row_pos, ws_params, data, wiz)

        row_pos = self._write_line(
            ws,
            row_pos,
            ws_params,
            col_specs_section="header",
            default_format=FORMATS["format_theader_yellow_left"],
        )

        ws.freeze_panes(row_pos, 0)

        row_pos_start = row_pos
        purchase_value_pos = "purchase_value" in wl and wl.index("purchase_value")
        depreciation_base_pos = "depreciation_base" in wl and wl.index(
            "depreciation_base"
        )
        salvage_value_pos = "salvage_value" in wl and wl.index("salvage_value")
        period_start_value_pos = "period_start_value" in wl and wl.index(
            "period_start_value"
        )
        period_end_value_pos = "period_end_value" in wl and wl.index("period_end_value")

        entries = []
        root = wiz.asset_group_id
        root_val = data["grouped_assets"][root]
        error_dict = {
            "no_table": self.env["account.asset"],
            "dups": self.env["account.asset"],
        }

        self._create_report_entries(ws_params, wiz, entries, root, root_val, error_dict)

        # traverse entries in reverse order to calc totals
        for i, entry in enumerate(reversed(entries)):
            if "group" in entry:
                parent = entry["group"].parent_id
                for parent_entry in reversed(entries[: -i - 1]):
                    if "group" in parent_entry and parent_entry["group"] == parent:
                        parent_entry["_purchase_value"] += entry["_purchase_value"]
                        parent_entry["_depreciation_base"] += entry[
                            "_depreciation_base"
                        ]
                        parent_entry["_salvage_value"] += entry["_salvage_value"]
                        parent_entry["_period_start_value"] += entry[
                            "_period_start_value"
                        ]
                        parent_entry["_period_end_value"] += entry["_period_end_value"]
                        parent_entry["_last_depre_date"] += entry["last_depre_date"]
                        parent_entry["_analytic_distribution"] += entry[
                            "analytic_distribution"
                        ]

                        continue

        processed = []
        for entry in entries:
            period_start_value_cell = period_start_value_pos and self._rowcol_to_cell(
                row_pos, period_start_value_pos
            )
            period_end_value_cell = period_end_value_pos and self._rowcol_to_cell(
                row_pos, period_end_value_pos
            )
            depreciation_base_cell = depreciation_base_pos and self._rowcol_to_cell(
                row_pos, depreciation_base_pos
            )
            period_diff_formula = period_end_value_cell and (
                period_start_value_cell + "-" + period_end_value_cell
            )
            total_depr_formula = period_end_value_cell and (
                depreciation_base_cell + "-" + period_end_value_cell
            )

            if "group" in entry:
                row_pos = self._write_line(
                    ws,
                    row_pos,
                    ws_params,
                    col_specs_section="asset_group",
                    render_space={
                        "group": entry["group"],
                        "group_entry": entry,
                        "period_diff_formula": period_diff_formula,
                        "total_depr_formula": total_depr_formula,
                    },
                    default_format=FORMATS["format_theader_blue_left"],
                )

            else:
                asset = entry["asset"]
                if asset in processed:
                    error_dict["dups"] += asset
                    continue
                else:
                    processed.append(asset)
                row_pos = self._write_line(
                    ws,
                    row_pos,
                    ws_params,
                    col_specs_section="asset",
                    render_space={
                        "asset": entry["asset"],
                        "asset_entry": entry,
                        "period_diff_formula": period_diff_formula,
                        "total_depr_formula": total_depr_formula,
                    },
                    default_format=FORMATS["format_tcell_left"],
                )

        purchase_total_formula = purchase_value_pos and self._rowcol_to_cell(
            row_pos_start, purchase_value_pos
        )
        asset_total_formula = depreciation_base_pos and self._rowcol_to_cell(
            row_pos_start, depreciation_base_pos
        )
        salvage_total_formula = salvage_value_pos and self._rowcol_to_cell(
            row_pos_start, salvage_value_pos
        )
        period_start_total_formula = period_start_value_pos and self._rowcol_to_cell(
            row_pos_start, period_start_value_pos
        )
        period_end_total_formula = period_end_value_pos and self._rowcol_to_cell(
            row_pos_start, period_end_value_pos
        )
        period_start_value_cell = period_start_value_pos and self._rowcol_to_cell(
            row_pos, period_start_value_pos
        )
        period_end_value_cell = period_end_value_pos and self._rowcol_to_cell(
            row_pos, period_end_value_pos
        )
        depreciation_base_cell = depreciation_base_pos and self._rowcol_to_cell(
            row_pos, depreciation_base_pos
        )
        period_diff_formula = period_end_value_cell and (
            period_start_value_cell + "-" + period_end_value_cell
        )
        total_depr_formula = period_end_value_cell and (
            depreciation_base_cell + "-" + period_end_value_cell
        )

        row_pos = self._write_line(
            ws,
            row_pos,
            ws_params,
            col_specs_section="totals",
            render_space={
                "purchase_total_formula": purchase_total_formula,
                "asset_total_formula": asset_total_formula,
                "salvage_total_formula": salvage_total_formula,
                "period_start_total_formula": period_start_total_formula,
                "period_end_total_formula": period_end_total_formula,
                "period_diff_formula": period_diff_formula,
                "total_depr_formula": total_depr_formula,
            },
            default_format=FORMATS["format_theader_yellow_left"],
        )

        for k in error_dict:
            if error_dict[k]:
                if k == "no_table":
                    reason = _("Missing depreciation table")
                elif k == "dups":
                    reason = _("Duplicate reporting entries")
                else:
                    reason = _("Undetermined error")
                row_pos += 1
                err_msg = _("Assets to be corrected") + ": "
                err_msg += "%s" % [
                    # This line from the original code is commented out because it is not working
                    # and causes an error. I keep it here for reference.
                    #
                    # x[1] for x in [(error_dict[k].id, error_dict[k].display_name)]
                    str(asset.id) + ":" + asset.display_name
                    for asset in error_dict[k]
                ]
                err_msg += " - " + _("Reason") + ": " + reason
                ws.write_string(row_pos, 0, err_msg, FORMATS["format_left_bold"])
