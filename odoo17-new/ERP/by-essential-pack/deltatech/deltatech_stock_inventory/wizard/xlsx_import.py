# Copyright 2020 Ecosoft Co., Ltd (https://ecosoft.co.th/)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html)
from odoo import models, fields, api
import base64
import xlrd
import io
import openpyxl
from odoo.exceptions import UserError, ValidationError

class ImportProductsWizard(models.TransientModel):
    _name = 'import.products.wizard.inventory'
    _description = 'Import Products Wizard'
    data_file = fields.Binary("Excel File", required=True)
    file_name = fields.Char("File Name")
    is_dilute  = fields.Boolean("Dilute")
    skipped  = fields.Boolean("Err Skipped" ,default = False)


    def check_data_files(self):
        product_obj = self.env['product.product']
        uom_obj = self.env['uom.uom']
        file_data = False
        missing_barcodes = []  # List to collect missing barcodes
        missing_unit = [] 
        missing_unit_err = [] 
        missing_loc = []
        
        if not self.data_file:
            raise ValidationError("โปรดนำเข้าไฟล์")

        # # file_datas = base64.decodebytes(self.data_file)
        # # workbook = xlrd.open_workbook(file_contents=file_datas)
        # # sheet = workbook.sheet_by_index(0)
        # # result = []
        # # data = [[sheet.cell_value(r, c) for c in range(sheet.ncols)] for r in range(sheet.nrows)]
        # # data.pop(0)
        # # file_data = data


        file_content = base64.b64decode(self.data_file)
        workbook = openpyxl.load_workbook(io.BytesIO(file_content), data_only=True)
        sheet = workbook.active

        for row in sheet.iter_rows(min_row=2,values_only=True):
            if isinstance(row[1], (int, float)) or (isinstance(row[1], str) and row[1].isdigit()):
                barcode_suffix = str(int(row[1]))  # Convert to string
            else:
                barcode_suffix = str(row[1])
            barcode_suffix = barcode_suffix.strip()
            product = product_obj.search([('default_code', '=', barcode_suffix)], limit=1)

            # # if not product:
            # #     if isinstance(row[2], (int, float)) or (isinstance(row[2], str) and row[2].isdigit()):
            # #         barcode_suffix = str(int(row[2]))  # Convert to string
            # #     else:
            # #         barcode_suffix = str(row[2])
            # #     barcode_suffix = barcode_suffix.strip()
            # #     product = product_obj.search([('default_code', '=', barcode_suffix)], limit=1)

            locations = self.env['stock.location'].search([('complete_name', '=', row[6])], limit=1)
            if not locations:
                missing_loc.append(str(row[6]))


            if not product:
                missing_barcodes.append(barcode_suffix)

            product_uom = uom_obj.search([('name', '=', str(row[3]).strip())],limit=1)
            if not product_uom:
                missing_unit.append(str(row[3]))
            else:
                if product.uom_id.id != product_uom.id:
                    unit_err = "Product: %s, UoM: %s, master UoM: %s" % (product.default_code, product_uom.name, product.uom_id.name)
                    if self.skipped:
                        continue
                    missing_unit_err.append(unit_err)
                    # # product.write({
                    # #     'uom_id' : product_uom.id ,
                    # #     'uom_po_id' : product_uom.id
                    # #     })
        if missing_barcodes:
            result_string = '\n'.join(missing_barcodes)
            raise ValidationError("Product x  not found \n %s "%result_string)

        if missing_loc:
            result_string = '\n'.join(missing_loc)
            raise ValidationError("Location x  not found \n %s "%result_string)



        # # if missing_unit:
        # #     result_string = '\n'.join(missing_unit)
        # #     raise ValidationError("Unit x  not found \n %s "%result_string)
        
        if missing_unit_err:
            result_string = '\n'.join(missing_unit_err)
            # # raise ValidationError("หน่วยไม่ตรงกันกับ มาสเตอร์ \n %s "%result_string)

    def import_products(self):
        self.ensure_one()
        self.check_data_files()

        product_obj = self.env['product.product']
        uom_obj = self.env['uom.uom']
        picking_obj = self.env['stock.inventory'].browse(self._context.get('active_id'))
        picking_obj_fileds = picking_obj.fields_get()
        picking_default_value = picking_obj.default_get(picking_obj_fileds)

        file_data = location_id = False
        my_list = []

        product_ids_list = []


        if not self.data_file:
            raise ValidationError("โปรดนำเข้าไฟล์")


        file_content = base64.b64decode(self.data_file)
        workbook = openpyxl.load_workbook(io.BytesIO(file_content), data_only=True)
        sheet = workbook.active

        for row in sheet.iter_rows(min_row=2,values_only=True):

            x = str(row[0])
            if picking_obj.location_ids:
                location_id = picking_obj.location_ids[0].id

            company = self.env.company
            lot1 = False

            if isinstance(row[1], (int, float)) or (isinstance(row[1], str) and row[1].isdigit()):
                barcode_suffix = str(int(row[1]))  # Convert to string
            else:
                barcode_suffix = str(row[1])
            barcode_suffix = barcode_suffix.strip()


            product = product_obj.search([('default_code', '=', barcode_suffix)], limit=1)
            # # product_uom = uom_obj.search([('name', '=', str(row[4]).strip())],limit=1)


            # # # if not product:
            # # #     if isinstance(row[2], (int, float)) or (isinstance(row[2], str) and row[2].isdigit()):
            # # #         barcode_suffix = str(int(row[2]))  # Convert to string
            # # #     else:
            # # #         barcode_suffix = str(row[2])
            # # #     barcode_suffix = barcode_suffix.strip()
            # # #     product = product_obj.search([('default_code', '=', barcode_suffix)], limit=1)

            # # # if product_uom:
            # # #     if product.uom_id.id != product_uom.id:
            # # #         unit_err = "Product: %s, UoM: %s, master UoM: %s" % (product.default_code, product_uom.name, product.uom_id.name)
            # # #         if self.skipped:
            # # #             continue
            # |LOT|CODE1|CODE2|

            if product.tracking == 'lot':
                if not row[0] :
                    lotx = self.env['stock.lot'].search([('product_id','=',product.id)])

                    if lotx :
                        
                        lot1= lotx[0]
                    else:


                        sequence_number = self.env["ir.sequence"].next_by_code("stock.lot.serial")
                        lot_name = str(sequence_number).zfill(9)  
                        lot1 = self.env['stock.lot'].create({
                            'name': lot_name,
                            'ref': picking_obj.name,
                            'product_id': product.id,
                            'company_id': self.env.company.id,
                        })
                else:  
                    if isinstance(row[0], (int, float)) or (isinstance(row[0], str) and row[0].isdigit()):
                        barcode = str(int(row[0]))  
                    else:
                        barcode = str(row[0])

                    barcode = f'{barcode:0>9}'

                    lotx = self.env['stock.lot'].search([('name','=', barcode) , ('product_id','=',product.id)])

                    if not lotx :
                        lot1 = self.env['stock.lot'].create({
                            'name': barcode,
                            'ref': picking_obj.name,
                            'product_id': product.id,
                            'company_id': self.env.company.id,
        
                        })
                    else:
                        lot1= lotx[0]



            
            # # # # # # # # # vals = {'available_in_pos' : True}
            # # # # # # # # # if product.non_vat:
            # # # # # # # # #     vals = {'available_in_pos' : True , 'taxes_id' : [(5, 0, 0)]}
            # # # # # # # # # product.write(vals)


            move_vals = {
                'product_id': product.id,
                'prod_lot_id': lot1 and lot1.id or False,
                'location_id':location_id,
                'product_qty':  float(row[4]),

            }

            my_list.append((0,0,move_vals))

            product_ids_list.append((4, product.id))   # add product to many2many
            

        # picking_obj.write({'line_ids':my_list})
        picking_obj.write({
            # 'line_ids': my_list,
            'product_ids': product_ids_list,
        })

        return {'type': 'ir.actions.act_window_close'}
    





    def my_import_products(self):

        self.ensure_one()
        self.check_data_files()

        product_obj = self.env['product.product']
        picking_obj = self.env['stock.inventory'].browse(self._context.get('active_id'))

        if not self.data_file:
            raise ValidationError("โปรดนำเข้าไฟล์")

        file_content = base64.b64decode(self.data_file)
        workbook = openpyxl.load_workbook(io.BytesIO(file_content), data_only=True)
        sheet = workbook.active

        totals = {}   # dict สำหรับรวม qty ตาม key (product_id, lot_id)

        for row in sheet.iter_rows(min_row=2, values_only=True):
            location_id = False
            if row[6]:
                # หา location_id จากชื่อ location
                location = self.env['stock.location'].search([('complete_name', '=', row[6])], limit=1)
                if location:
                    location_id = location.id

            # หา product ตาม default_code
            if isinstance(row[1], (int, float)) or (isinstance(row[1], str) and row[1].isdigit()):
                barcode_suffix = str(int(row[1]))
            else:
                barcode_suffix = str(row[1])
            barcode_suffix = barcode_suffix.strip()

            product = product_obj.search([('default_code', '=', barcode_suffix)], limit=1)
            lot1 = False

            # ถ้า product tracking = lot → หา/สร้าง lot
            if product and product.tracking == 'lot':
                if not row[0]:
                    lotx = self.env['stock.lot'].search([('product_id', '=', product.id)], limit=1)
                    lot1 = lotx or self.env['stock.lot'].create({
                        'name': self.env["ir.sequence"].next_by_code("stock.lot.serial"),
                        'ref': picking_obj.name,
                        'product_id': product.id,
                        'company_id': self.env.company.id,
                    })
                else:
                    barcode = str(row[0])
                    if isinstance(row[0], (int, float)) or barcode.isdigit():
                        barcode = str(int(row[0]))
                    barcode = f'{barcode:0>9}'
                    lotx = self.env['stock.lot'].search([('name', '=', barcode), ('product_id', '=', product.id)], limit=1)
                    lot1 = lotx or self.env['stock.lot'].create({
                        'name': barcode,
                        'ref': picking_obj.name,
                        'product_id': product.id,
                        'company_id': self.env.company.id,
                    })

            qty = float(row[4]) if row[4] else 0.0
            key = (product.id, lot1 and lot1.id or False, location_id)

            totals[key] = totals.get(key, 0) + qty

        # แปลง totals → my_list
        my_list = []
        for (product_id, lot_id, location_id), qty in totals.items():
            move_vals = {
                'product_id': product_id,
                'prod_lot_id': lot_id,
                'location_id': location_id,
                'product_qty': qty,
            }
            my_list.append((0, 0, move_vals))

        # เขียนกลับไปที่ inventory
        picking_obj.write({'line_ids': my_list})

        return {'type': 'ir.actions.act_window_close'}