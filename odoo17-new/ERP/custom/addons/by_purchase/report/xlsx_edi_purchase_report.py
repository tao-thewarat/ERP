from odoo import models


class XlsxEdiPurchaseReport(models.AbstractModel):
    _name = 'report.by_purchase.report_xlsx_edi_purchase_order'
    _description = 'XLSX EDI Purchase Order Report'
    _inherit = 'report.report_xlsx.abstract'

    def generate_xlsx_report(self, workbook, data, purchase_orders):
        date_format = '%d/%m/%Y'
        for po in purchase_orders:
            sheet = workbook.add_worksheet(po.name)
            line_data = []
            line_number = 1
            edi_information = self.env['res.partner.edi.information'].search([('partner_id', '=', po.partner_id.id), ('company_id', '=', po.company_id.id)], limit=1)
            for pol in po.order_line:
                product = pol.product_id.sudo() if pol.product_id else None
                # warehouse = pol.warehouse_id if pol.product_category and pol.product_category.warehouse_id else None

                po_date_approve = po.date_approve.strftime(date_format) if po.date_approve else ''
                header_comment = po.remark if po.remark else ''
                vendor_code = po.partner_id.vendor_code if po.partner_id.vendor_code else ''
                item_code = pol.product_id.default_code if pol.product_id.default_code else ''
                hp_code = edi_information.edi_company_customer_code if edi_information.edi_company_customer_code else ''
                

                line_data.append({
                    'PO_nbr': po.name,
                    'PO_date': po_date_approve,
                    'HP_code': hp_code,
                    'HP_name': po.company_id.name,
                    'Vendor_code': vendor_code,
                    'Vendor_name': po.partner_id.name,
                    'Line_nbr': line_number,
                    'Item_id': item_code,
                    'Item_descr': product.name if product else '',
                    'PUR_UOM': pol.product_uom.uom_code or '',
                    'UOM_descr': pol.product_uom.name,
                    'Quantity': pol.product_qty,
                    'Price_po': pol.price_unit,
                    'Shipto_code': pol.warehouse_id.code if pol.warehouse_id else '',
                    'name': pol.warehouse_id.name if pol.warehouse_id else '',
                    'Comment': pol.comments or '',
                    'Header Comment': header_comment or '',
                    'PO Line Amount (Ex. VAT)': pol.price_subtotal,
                    'VAT': pol.price_tax,
                    'PO Line Amount (In. VAT)': pol.price_total,
                })
                line_number += 1

            headers = ['PO_nbr', 'PO_date', 'HP_code', 'HP_name', 'Vendor_code', 'Vendor_name', 'Line_nbr', 
                    'Item_id', 'Item_descr', 'PUR_UOM', 'UOM_descr', 'Quantity', 'Price_po', 'Shipto_code', 
                    'name', 'Comment', 'Header Comment', 'PO Line Amount (Ex. VAT)', 'VAT', 'PO Line Amount (In. VAT)']

            for col_num, header in enumerate(headers):
                sheet.write(0, col_num, header)

            for row_num, row_data in enumerate(line_data, start=1):
                for col_num, header in enumerate(headers):
                    sheet.write(row_num, col_num, row_data.get(header, ''))
