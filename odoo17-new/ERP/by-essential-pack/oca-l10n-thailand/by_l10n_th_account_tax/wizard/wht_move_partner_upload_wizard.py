# import pandas as pd
import openpyxl
from io import BytesIO

from odoo import models, fields, api, _
import base64
from odoo.exceptions import UserError, ValidationError


class WhtMovePartnerUploadWizard(models.TransientModel):
    _name = 'wht.move.partner.upload.wizard'

    file_data = fields.Binary(string='File to Import', required=True)
    filename = fields.Char(string='Filename')

    def XXXimport_file(self):
        self.ensure_one()
        if self.file_data:
            try:
                file_content = base64.b64decode(self.file_data)

                # Use BytesIO to read the Excel file from bytes
                excel_file = BytesIO(file_content)

                # Read the Excel file into a DataFrame
                df = pd.read_excel(excel_file, sheet_name=0, dtype=str)
                df = df.fillna('')

                header = df.columns.tolist()  # Get the header from the DataFrame
                payment_id = self._context.get('payment_id')
                payment = self.env['account.payment'].browse(payment_id)
                len_existing_wht_move_ids = len(payment.wht_move_ids)

                for i in range(len(df)):
                    row = df.iloc[i].to_dict()  # Convert the row to a dictionary

                    wht_move_data = self._fill_wht_move_data(row)

                    if i < len_existing_wht_move_ids:
                        payment.wht_move_ids[i].update(wht_move_data)
                    else:
                        wht_move_data['move_id'] = payment.wht_move_ids[0].move_id.id
                        wht_move_data['partner_id'] = payment.wht_move_ids[0].partner_id.id
                        wht_move_data['wht_cert_income_type'] = payment.wht_move_ids[0].wht_cert_income_type
                        wht_move_data['wht_cert_income_desc'] = payment.wht_move_ids[0].wht_cert_income_desc
                        wht_move_data['amount_income'] = payment.wht_move_ids[0].amount_income
                        wht_move_data['amount_wht'] = payment.wht_move_ids[0].amount_wht

                        new_wht_move = self.env['account.withholding.move'].create(wht_move_data)
                        payment.wht_move_ids = (4, new_wht_move.id)

            except Exception as e:
                raise ValidationError(_("The file is not a valid Excel file. Error: {}".format(str(e))))

    # use  openpyxl   replace  pandas
    def import_file(self):
        self.ensure_one()
        if self.file_data:
            try:
                file_content = base64.b64decode(self.file_data)
                # Use BytesIO to read the Excel file from bytes
                excel_file = BytesIO(file_content)
                # Load the workbook
                workbook = openpyxl.load_workbook(excel_file, data_only=True)
                # Select the active sheet or a specific sheet by name
                sheet = workbook.active  # or workbook['SheetName']

                payment_id = self._context.get('payment_id')
                payment = self.env['account.payment'].browse(payment_id)
                len_existing_wht_move_ids = len(payment.wht_move_ids)

                for row in sheet.iter_rows(min_row=2, values_only=True):  # Skip header row
                    row_dict = {
                        'partner_vendor_name_company': row[0] or '',
                        'partner_vendor_title': row[1] or '',
                        'partner_vendor_firstname': row[2] or '',
                        'partner_vendor_lastname': row[3] or '',
                        'partner_vendor_vat': row[4] or '',
                        'partner_vendor_branch': row[5] or '',
                        'partner_vendor_address_street': row[6] or '',
                        'partner_vendor_address_street2': row[7] or '',
                        'partner_vendor_address_zip': row[8] or '',
                        'partner_vendor_address_city': row[9] or '',
                        'partner_vendor_address_state_id': row[10] or '',
                        'partner_vendor_address_country_id': row[11] or '',
                    }
                    
                    wht_move_data = self._fill_wht_move_data(row_dict)
                    if len(payment.wht_move_ids) > len_existing_wht_move_ids:
                        payment.wht_move_ids[len_existing_wht_move_ids].update(wht_move_data)
                    else:
                        wht_move_data['move_id'] = payment.wht_move_ids[0].move_id.id
                        wht_move_data['partner_id'] = payment.wht_move_ids[0].partner_id.id
                        wht_move_data['wht_cert_income_type'] = payment.wht_move_ids[0].wht_cert_income_type
                        wht_move_data['wht_cert_income_desc'] = payment.wht_move_ids[0].wht_cert_income_desc
                        wht_move_data['amount_income'] = payment.wht_move_ids[0].amount_income
                        wht_move_data['amount_wht'] = payment.wht_move_ids[0].amount_wht
                        new_wht_move = self.env['account.withholding.move'].create(wht_move_data)
                        payment.wht_move_ids = (4, new_wht_move.id)

            except Exception as e:
                raise ValidationError(_("The file is not a valid Excel file. Error: {}".format(str(e))))








    def _fill_wht_move_data(self, row):
        wht_move_data = {}

        wht_move_data['partner_vendor_title'] = ""
        wht_move_data['partner_vendor_firstname'] = ""
        wht_move_data['partner_vendor_lastname'] = ""
        wht_move_data['partner_vendor_name_company'] = ""
        wht_move_data['partner_vendor_is_company'] = ""

        if row['partner_vendor_name_company']:
            wht_move_data.update(self._fill_wht_move_data_company(row))
        elif (
            row['partner_vendor_title.id']
            or row['partner_vendor_title']
            or row['partner_vendor_firstname']
            or row['partner_vendor_lastname']
        ):
            wht_move_data.update(self._fill_wht_move_data_person(row))

        wht_move_data['partner_vendor_vat'] = row['partner_vendor_vat']
        wht_move_data['partner_vendor_branch'] = row['partner_vendor_branch']
        wht_move_data['partner_vendor_address_street'] = row['partner_vendor_address_street']
        wht_move_data['partner_vendor_address_street2'] = row['partner_vendor_address_street2']
        wht_move_data['partner_vendor_address_zip'] = row['partner_vendor_address_zip']
        wht_move_data['partner_vendor_address_city'] = row['partner_vendor_address_city']

        wht_move_data['partner_vendor_address_state_id'] = None
        if row['partner_vendor_address_state_id']:
            state = self.match_related_model_record(
                model = 'res.country.state', 
                field_values = {
                    'name':  row['partner_vendor_address_state_id'],
                },
                if_fail = "ignore",
            )
            if state:
                wht_move_data['partner_vendor_address_state_id'] = state.id
        elif row['partner_vendor_address_state_id.id']:
            try:
                wht_move_data['partner_vendor_address_state_id'] = int(row['partner_vendor_address_state_id.id'])
            except ValueError:
                pass

        wht_move_data['partner_vendor_address_country_id'] = None
        if row['partner_vendor_address_country_id']:
            country = self.match_related_model_record(
                model = 'res.country', 
                field_values = {
                    'name':  row['partner_vendor_address_country_id'],
                },
                if_fail = "ignore",
            )
            if country:
                wht_move_data['partner_vendor_address_country_id'] = country.id
        elif row['partner_vendor_address_country_id.id']:
            try:
                wht_move_data['partner_vendor_address_country_id'] = int(row['partner_vendor_address_country_id.id'])
            except ValueError:
                pass

        return wht_move_data

    def _fill_wht_move_data_company(self, row):
        wht_move_data = {}

        wht_move_data['partner_vendor_name_company'] = row['partner_vendor_name_company']

        wht_move_data['partner_vendor_title'] = ""
        wht_move_data['partner_vendor_firstname'] = ""
        wht_move_data['partner_vendor_lastname'] = ""
        wht_move_data['partner_vendor_is_company'] = ""

        wht_move_data['partner_vendor_is_company'] = True

        return wht_move_data

    def _fill_wht_move_data_person(self, row):
        wht_move_data = {}

        wht_move_data['partner_vendor_name_company'] = ""

        if row['partner_vendor_title']:
            partner = self.match_related_model_record(
                model = 'res.partner.title', 
                field_values = {
                    'name':  row['partner_vendor_title'],
                },
                if_fail = "ignore",
            )
            if partner:
                wht_move_data['partner_vendor_title'] = partner.id
        elif row['partner_vendor_title.id']:
            try:
                wht_move_data['partner_vendor_title'] = int(row['partner_vendor_title.id'])
            except ValueError:
                pass

        wht_move_data['partner_vendor_firstname'] = row['partner_vendor_firstname']
        wht_move_data['partner_vendor_lastname'] = row['partner_vendor_lastname']

        wht_move_data['partner_vendor_is_company'] = False

        return wht_move_data

    def match_related_model_record(self, model, field_values, if_fail = "raise"):
        domain = [(field, '=', value) for field, value in field_values.items()]

        match_record_id = self.env[model].search(domain)

        if match_record_id:
            return match_record_id[0]

        fields_str = ', '.join([f"{field}={value}" for field, value in field_values.items()])
        if if_fail == "raise":
            raise ValidationError(
                f'Unable to match `{model}` with fields: {fields_str}'
            )
        if if_fail == "ignore":
            return None
