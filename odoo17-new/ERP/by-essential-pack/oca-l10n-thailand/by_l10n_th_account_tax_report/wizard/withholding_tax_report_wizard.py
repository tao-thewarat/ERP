from odoo import _, api, fields, models
from itertools import groupby

class WithHoldingTaxReportWizard(models.TransientModel):
    _inherit = "withholding.tax.report.wizard"

    def _compute_results(self):
        super()._compute_results()
        self.results = self.results.sorted(lambda m: (m.cert_id.name or '', m.cert_id.date))
    
    def format_base_amount(self, line, cancel):
        return '{:.2f}'.format(line.base) if not cancel else '0.00'

    def format_wht_amount(self, line, cancel):
        return '{:.2f}'.format(line.amount) if not cancel else '0.00'

    def format_tax_branch(self, cert_id, tax_form):
        return f"|{cert_id.partner_vendor_branch or '00000'}" if tax_form in ['pnd53', 'pnd3'] else ''

    def _create_text(self, docs):
        """Text File PND
        - PND1 :
            1. income code
            2. index
            3. vat
            4. title
            5. firstname
            6. lastname
            7. date
            8. type of income
            9. base amount
            10. wht amount
            11. tax payer

        - PND3 :
            1. index
            2. vat
            3. tax branch
            4. title
            5. firstname
            6. lastname
            7-11. Street, Street2, City, State ID, zip
            12. date
            13. type of income (description)
            14. wht percent
            15. base amount
            16. wht amount
            17. tax payer

        - PND53 :
            1. index
            2. vat
            3. tax branch
            4. name
            5-9. Street, Street2, City, State ID, zip
            10. date
            11. type of income (description)
            12. wht percent
            13. base amount
            14. wht amount
            15. tax payer
            16. tax branch
        """
        self.ensure_one()
        for obj in docs:
            text = ""
            grouped_results = groupby(obj.results, key=lambda m: m.cert_id.name)
            
            for idx, (ref_doc, group_result) in enumerate(grouped_results, start=1):
                result_list = list(group_result)

                for line_idx, line in enumerate(result_list):
                    cert_id = line.cert_id
                    cancel = cert_id.state == "cancel"
                    base_amount = self.format_base_amount(line, cancel)
                    wht_amount = self.format_wht_amount(line, cancel)
                    tax_payer = self._convert_tax_payer(cert_id.tax_payer)
                    date = self.format_wht_date_dmy(cert_id.date)
                    tax_branch = self.format_tax_branch(cert_id, line.wht_income_tax_form)
                    type_income_desc = (
                        f"{line.wht_cert_income_desc}|{int(line.wht_percent)}|" 
                        if line.wht_income_tax_form != "pnd1" 
                        else ""
                    )
                    
                    if line_idx == 0:
                        income_code = f"{line.wht_cert_income_code.code}|" if line.wht_cert_income_code else ""
                        vat = cert_id.partner_vendor_vat or ""
                        name = obj.find_vendor_information(cert_id, line)
                        address = obj.find_vendor_address(cert_id, line)
                        
                        text += (
                            f"{income_code}{idx}|{vat}{tax_branch}|{name}|"
                            f"{address and f'{address}|' or ''}{date}|{type_income_desc}{base_amount}|{wht_amount}|{tax_payer}"
                        )
                    else:
                        text += f"|{date}|{type_income_desc}{base_amount}|{wht_amount}|{tax_payer}"
                    
                    if line_idx == len(result_list) - 1:
                        text += "\n"
        return text
    
    def find_vendor_information(self, cert_id, line):
        # PND53
        if line.wht_income_tax_form == "pnd53":
            name = "{}".format(
                not cert_id.partner_vendor_is_company
                and (cert_id.partner_vendor_firstname or cert_id.partner_vendor_lastname)
                or cert_id.partner_vendor_name_company
            )
        # PND3, PND1, PND1A
        else:
            name = (
                not cert_id.partner_vendor_is_company
                and self._get_name_filter(
                    title=cert_id.partner_vendor_title.name,
                    firstname=cert_id.partner_vendor_firstname,
                    lastname=cert_id.partner_vendor_lastname,
                )
                or self._get_name_filter(firstname=cert_id.partner_vendor_name_company)
            )
        return name

    def find_vendor_address(self, cert_id, line):
        if line.wht_income_tax_form == "pnd1":
            return ""
        
        address_fields = cert_id.partner_id.country_id.get_address_fields() if cert_id.partner_id.country_id else []
        if address_fields:
            address_parts = [
                getattr(line.cert_id.partner_id, field, '') 
                for field in address_fields if getattr(line.cert_id.partner_id, field, '')
            ]
            return '|'.join(address_parts)
        return "|".join(
            [
                cert_id.partner_vendor_address_street or "",
                cert_id.partner_vendor_address_street2 or "",
                cert_id.partner_vendor_address_city or "",
                cert_id.partner_vendor_address_state_id and cert_id.partner_vendor_address_state_id.name or "",
                cert_id.partner_vendor_address_zip or "",
                cert_id.partner_vendor_address_country_id and cert_id.partner_vendor_address_country_id.name or "",
            ]
        )
    
    def _prepare_cert_data(self, line):
        line.ensure_one()
        wht_cert = line.cert_id
        partner = line.cert_id.partner_id
        # Partner Name
        firstname = wht_cert.partner_vendor_firstname
        lastname = wht_cert.partner_vendor_lastname or ""

        if wht_cert.partner_vendor_is_company:
            firstname = wht_cert.partner_vendor_name_company
            lastname = ""
        # Partner Address
        address_fields = partner.country_id.get_address_fields() if partner.country_id else []
        if address_fields:
            address_parts = [
                getattr(partner, field, '') 
                for field in address_fields if getattr(partner, field, '')
            ]
            address = ' '.join(address_parts)
        else:
            address = " ".join(
                [
                    x
                    for x in [
                        wht_cert.partner_vendor_address_street,
                        wht_cert.partner_vendor_address_street2,
                        wht_cert.partner_vendor_address_city,
                        wht_cert.partner_vendor_address_state_id and wht_cert.partner_vendor_address_state_id.name or False,
                        wht_cert.partner_vendor_address_zip,
                        wht_cert.partner_vendor_address_country_id and wht_cert.partner_vendor_address_country_id.name or False,
                    ]
                    if x
                ]
            )
        # Condition of Tax Payer
        # - Withholding Tax: 1
        # - Paid One Time
        #     - PND53: 2
        #     - Not PND53: 3
        # - Paid Continuously
        #     - PND53: 3
        #     - Not PND53: 2
        if line.cert_id.tax_payer == "withholding":
            tax_payer = 1
        elif line.cert_id.tax_payer == "paid_one_time":  # Paid One Time
            tax_payer = 2 if line.cert_id.income_tax_form == "pnd53" else 3
        else:  # Paid Continuously
            tax_payer = 3 if line.cert_id.income_tax_form == "pnd53" else 2

        return {
            "partner_vat": wht_cert.partner_vendor_vat or " " * 13,  # space when no vat
            "partner_branch": wht_cert.partner_vendor_branch,
            "partner_bank_account": line.wht_cert_bank_account.sanitized_acc_number
            if line.wht_cert_income_type == "4A"
            else "",
            "partner_firstname": firstname,
            "partner_lastname": lastname,
            "partner_address": address,
            "date": self.format_wht_date_dmy(
                line.cert_id.date, format_date="{day}/{month}/{year}"
            ),
            "tax_payer": tax_payer,
            "total_base": 0.0,
            "total_amount": 0.0,
            "wht_lines": [],
        }
    
    def _get_group_by_size(self, group, size):
        group_by_size = []
        for i in range(0, len(group), size):
            group_by_size.append(group[i:i + size])
        return group_by_size

    def _grouped_results(self, obj_results):
        grouped_results = []
        for cert_name, group_result in groupby(obj_results, key=lambda m: m.cert_id.name):
            group_by_size = self._get_group_by_size(list(group_result), 3)
            for group in group_by_size:
                grouped_results.append((cert_name, group))
        return grouped_results
