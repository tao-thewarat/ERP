# Copyright 2020 Ecosoft Co., Ltd (http://ecosoft.co.th/)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html)

from odoo import Command, models, fields, api, _
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = 'account.move'
    
    @api.model_create_multi
    def create(self, vals):
        move = super(AccountMove, self).create(vals)
        if any(line.wht_tax_id for line in move.line_ids):
            self._generate_wht_moves(move)
        return move
    
    def write(self, val):
        move = super(AccountMove, self).write(val)
        # # # if not self.wht_move_ids:
        # # #     wht_id = []
        # # #     have_wht_move = any(line.wht_tax_id for line in self.line_ids)
        # # #     have_wht_move_val = any(line[2].get('wht_tax_id') if len(line) >= 3 else False for line in val.get('line_ids', []))
        # # #     have_line_in_val = 'line_ids' in val
        # # #     if (have_line_in_val and have_wht_move) or have_wht_move_val:
        # # #         self._generate_wht_moves(self)
        return move
    
    def _generate_wht_moves(self, acc_move):
        for move in acc_move:
            move_types = ['out_invoice', 'out_refund', 'in_invoice', 'in_refund', 'out_receipt']
            if move.move_type not in move_types:
                # Normal case, create withholding.move only when withholding
                wht_moves = move.line_ids.filtered("account_id.wht_account")
                withholding_moves = [
                    Command.create(self._prepare_withholding_move(wht_move))
                    for wht_move in wht_moves
                ]
                move.write({"wht_move_ids": [Command.clear()] + withholding_moves})
                # On payment JE, keep track of move when PIT not withheld, use data from vendor bill
                if move.payment_id and not move.payment_id.wht_move_ids.mapped(
                    "is_pit"
                ):
                    if self.env.context.get("active_model") == "account.move":
                        bills = self.env["account.move"].browse(
                            self.env.context.get("active_ids", [])
                        )
                        bill_wht_lines = bills.mapped("line_ids").filtered(
                            "wht_tax_id.is_pit"
                        )
                        bill_wht_moves = [
                            Command.create(
                                self._prepare_withholding_move(bill_wht_move)
                            )
                            for bill_wht_move in bill_wht_lines
                        ]
                        move.write({"wht_move_ids": bill_wht_moves})

    def _prepare_withholding_move(self, wht_move):
        """Prepare dict data for account.withholding.move on WHT Vendor Partner"""
        result = super(AccountMove, self)._prepare_withholding_move(wht_move)
        partner_vendor_address_street = wht_move.partner_id.street if wht_move.partner_id.street else ''
        partner_vendor_address_street2 = wht_move.partner_id.street2 if wht_move.partner_id.street2 else ''
        partner_vendor_address_zip = wht_move.partner_id.zip if wht_move.partner_id.zip else ''
        partner_vendor_address_city = wht_move.partner_id.city if wht_move.partner_id.city else ''
        partner_vendor_address_state_id = wht_move.partner_id.state_id.id if wht_move.partner_id.state_id else ''
        partner_vendor_address_country_id = wht_move.partner_id.country_id.id if wht_move.partner_id.country_id else ''
        # # partner_vendor_firstname = wht_move.partner_id.firstname if not wht_move.partner_id.is_company else ''
        # # partner_vendor_lastname = wht_move.partner_id.lastname if not wht_move.partner_id.is_company else ''
        partner_vendor_title = wht_move.partner_id.title.id if not wht_move.partner_id.is_company else ''
        partner_vendor_branch = wht_move.partner_id.branch
        # # partner_vendor_name_company = wht_move.partner_id.name_company if wht_move.partner_id.is_company else ''
        partner_vendor_vat = wht_move.partner_id.vat
        partner_vendor_is_company = wht_move.partner_id.is_company
        result.update(
            {
                "partner_vendor_title": partner_vendor_title,
                # # "partner_vendor_firstname": partner_vendor_firstname,
                # # "partner_vendor_lastname": partner_vendor_lastname,
                # # "partner_vendor_name_company": partner_vendor_name_company,
                "partner_vendor_vat": partner_vendor_vat,
                "partner_vendor_branch": partner_vendor_branch,
                "partner_vendor_address_street": partner_vendor_address_street,
                "partner_vendor_address_street2": partner_vendor_address_street2,
                "partner_vendor_address_zip": partner_vendor_address_zip,
                "partner_vendor_address_city": partner_vendor_address_city,
                "partner_vendor_address_state_id": partner_vendor_address_state_id,
                "partner_vendor_address_country_id": partner_vendor_address_country_id,
                "partner_vendor_is_company": partner_vendor_is_company,
            }
        )
        #set wht income to default value if income=0
        amount_income = result.get('amount_income')
        wht_tax_id = result.get('wht_tax_id')
        amount_wht = result.get('amount_wht')

        if amount_income == 0 and wht_tax_id and amount_wht:
            wht_rate = wht_move.wht_tax_id.amount
            if wht_rate:
                result['amount_income'] = amount_wht / (wht_rate / 100)

        return result

    def _preapare_wht_certs(self):
        """Add WHT data """
        cert_list = super(AccountMove, self)._preapare_wht_certs()
        wht_move_groups = self.env["account.withholding.move"].read_group(
            domain=[("move_id", "=", self.id)],
            fields=[
                "partner_id",
                "wht_cert_income_type",
                "wht_cert_income_desc",
                "wht_tax_id",
                "amount_income",
                "amount_wht",
                "partner_vendor_title",
                "partner_vendor_firstname",
                "partner_vendor_lastname",
                "partner_vendor_name_company",
                "partner_vendor_vat",
                "partner_vendor_branch",
                "partner_vendor_address_street",
                "partner_vendor_address_street2",
                "partner_vendor_address_zip",
                "partner_vendor_address_city",
                "partner_vendor_address_state_id",
                "partner_vendor_address_country_id",
                "partner_vendor_is_company",
            ],
            groupby=[
                "partner_id",
                "wht_cert_income_type",
                "wht_tax_id",
                "wht_cert_income_desc",
                "partner_vendor_title",
                "partner_vendor_firstname",
                "partner_vendor_lastname",
                "partner_vendor_name_company",
                "partner_vendor_vat",
                "partner_vendor_branch",
                "partner_vendor_address_street",
                "partner_vendor_address_street2",
                "partner_vendor_address_zip",
                "partner_vendor_address_city",
                "partner_vendor_address_state_id",
                "partner_vendor_address_country_id",
                "partner_vendor_is_company",
            ],
            lazy=False,
        )
        for cert_vals in cert_list:
            cert_line_vals = []
            wht_tax_set = set()
            wht_moves = list(
                filter(
                    lambda l: l["partner_id"][0] == cert_vals.get("partner_id"), wht_move_groups
                )
            )
            for wht_move in wht_moves:
                cert_line_vals.append(
                    Command.create(
                        {
                            "wht_cert_income_type": wht_move[
                                "wht_cert_income_type"
                            ],
                            "wht_cert_income_desc": wht_move[
                                "wht_cert_income_desc"
                            ],
                            "base": wht_move["amount_income"],
                            "amount": wht_move["amount_wht"],
                            "wht_tax_id": wht_move["wht_tax_id"][0],
                        }
                    )
                )
                wht_tax_set.add(wht_move["wht_tax_id"][0])
            wht_move_master = wht_moves[0]

            partner_vendor_is_company = wht_move_master.get("partner_vendor_is_company")
            partner_choose_vendor_id = wht_move_master.get("partner_id")[0]
            partner_vendor_title = wht_move_master.get("partner_vendor_title")[0] if not isinstance(wht_move_master.get("partner_vendor_title"), bool) and not wht_move_master.get("partner_vendor_is_company") else ''
            partner_vendor_firstname = wht_move_master.get("partner_vendor_firstname") if not wht_move_master.get("partner_vendor_is_company") else ''
            partner_vendor_lastname = wht_move_master.get("partner_vendor_lastname") if not wht_move_master.get("partner_vendor_is_company") else ''
            partner_vendor_name_company = wht_move_master.get("partner_vendor_name_company") if wht_move_master.get("partner_vendor_is_company") else ''
            partner_vendor_vat = wht_move_master.get("partner_vendor_vat")
            partner_vendor_branch = wht_move_master.get("partner_vendor_branch")
            partner_vendor_address_street = wht_move_master.get("partner_vendor_address_street") if wht_move_master.get("partner_vendor_address_street") else ''
            partner_vendor_address_street2 = wht_move_master.get("partner_vendor_address_street2") if wht_move_master.get("partner_vendor_address_street2") else ''
            partner_vendor_address_zip = wht_move_master.get("partner_vendor_address_zip") if wht_move_master.get("partner_vendor_address_zip") else ''
            partner_vendor_address_city = wht_move_master.get("partner_vendor_address_city") if wht_move_master.get("partner_vendor_address_city") else ''
            partner_vendor_address_state_id = wht_move_master.get("partner_vendor_address_state_id")[0] if wht_move_master.get("partner_vendor_address_state_id") else ''
            partner_vendor_address_country_id = wht_move_master.get("partner_vendor_address_country_id")[0] if wht_move_master.get("partner_vendor_address_country_id") else ''

            cert_vals.update({
                "wht_line": cert_line_vals,
                "partner_choose_vendor_id": partner_choose_vendor_id,
                "partner_vendor_title": partner_vendor_title,
                "partner_vendor_firstname": partner_vendor_firstname,
                "partner_vendor_lastname": partner_vendor_lastname,
                "partner_vendor_name_company": partner_vendor_name_company,
                "partner_vendor_vat": partner_vendor_vat,
                "partner_vendor_branch": partner_vendor_branch,
                "partner_vendor_address_street": partner_vendor_address_street,
                "partner_vendor_address_street2": partner_vendor_address_street2,
                "partner_vendor_address_zip": partner_vendor_address_zip,
                "partner_vendor_address_city": partner_vendor_address_city,
                "partner_vendor_address_state_id": partner_vendor_address_state_id,
                "partner_vendor_address_country_id": partner_vendor_address_country_id,
                "partner_vendor_is_company": partner_vendor_is_company,
            })
            AccountWithholdingTax = self.env["account.withholding.tax"]
            wht_tax = AccountWithholdingTax.browse(wht_tax_set)
            income_tax_form = wht_tax.mapped("income_tax_form")
            if len(income_tax_form) == 1:
                cert_vals.update({"income_tax_form": income_tax_form[0]})
        return cert_list
    
    def _reverse_moves(self, default_values_list=None, cancel=False):
        self = self.with_context(is_reverse=True)
        return super()._reverse_moves(
            default_values_list=default_values_list, cancel=cancel
        )

class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    @api.onchange("wht_tax_id")
    def _onchange_wht_tax_id(self):
        old_wht_tax_id = self._origin.wht_tax_id
        if self.wht_tax_id and self.move_type == "entry":
            self.env["account.withholding.move"].search(
                [
                    ("move_id", "=", self.move_id._origin.id),
                    ("wht_tax_id", "=", old_wht_tax_id.id if old_wht_tax_id else False),
                ], limit=1
            ).write({"wht_tax_id": self.wht_tax_id.id})
