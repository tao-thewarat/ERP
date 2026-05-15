import xlsxwriter
import base64
from odoo import api, fields, models, _
from io import BytesIO
from datetime import datetime
from pytz import timezone
import pytz
from odoo.exceptions import UserError, ValidationError

class ApcReportPnd01(models.TransientModel):
    _name = "apc.report.pnd.01"
    _description = "apc Report Pnd 01 .xlsx"
    
    @api.model
    def get_default_date_model(self):
        return pytz.UTC.localize(datetime.now()).astimezone(timezone(self.env.user.tz or 'UTC'))
    
    def _default_company_id(self):
        return self.env.user.company_id.id
        
    datas = fields.Binary('File', readonly=True)
    # datas_fname = fields.Char('Filename', readonly=True)
    # product_ids = fields.Many2many('product.product', 'ms_report_stock_product_rel', 'ms_report_stock_id',
        # 'product_id', 'Products')
    # categ_ids = fields.Many2many('product.category', 'ms_report_stock_categ_rel', 'ms_report_stock_id',
        # 'categ_id', 'Categories')
    # location_ids = fields.Many2many('stock.location', 'ms_report_stock_location_rel', 'ms_report_stock_id',
        # 'location_id', 'Locations')
    
    as_of_sdate = fields.Date('As of sDate',required=False)
    as_of_edate = fields.Date('As of eDate',required=True)
    type_tax_use = fields.Selection([
        ('purchase', 'INPUT'),
        ('sale','OUTPUT')
        ], string='Type Tax', default='purchase', required=True)
    wht_type = fields.Selection([
        ('pnd3', 'PND3'),
        ('pnd53','PND53')
        ], string='WHT TYPE', default='pnd53', required=True)
    date_report = fields.Selection([
        ('sended', 'sended'),
        ('waiting','waiting')
        ], string='DATE REPORT', required=False)
    state = fields.Selection([
        ('open', 'open'),
        ('draft','draft'),
        ('canceled','canceled')
        ], string='Status', required=False)
   
    def print_excel_report(self):
        data = self.read()[0]
        # as_of_date = data['as_of_date']
        as_of_sdate = data['as_of_sdate']
        as_of_edate = data['as_of_edate']
        type_tax_use = data['type_tax_use']
        wht_type = data['wht_type']
        date_report = data['date_report']
        state = data['state']
        
        where_edate = ''
        where_sdate = ''
        where_type = ''
        where_report = ''
        where_wht_type = ''
        where_state = ''
        
        where_edate = f"""  and DATE(atl.date) <= '{as_of_edate}' """
        if as_of_sdate:
            where_sdate = f"""  and DATE(atl.date) >= '{as_of_sdate}' """
        
        if type_tax_use:
            where_type = f""" and  atx.type_tax_use = '{type_tax_use}' """
        
        if state:
            where_state = f""" and  atl.state = '{state}' """
        
        if wht_type:
            if wht_type == 'pnd53':
                where_wht_type = f""" and atx.tax_group = 'PND53'  """
            if wht_type == 'pnd3':
                where_wht_type = f""" and atx.tax_group = 'PND3'  """
                
        where_report = f""" and atl.date_report is null  """
        if date_report == 'sended':
            where_report = f""" and atl.date_report is not null  """
            
        # datetime_string = self.get_default_date_model().strftime("%Y-%m-%d %H:%M:%S")
        # date_string = self.get_default_date_model().strftime("%Y-%m-%d")
        report_name = 'apc_'+wht_type
        filename = '%s'%(report_name)
        
        
        columns = [
            ('ลำดับที่', 10, 'no', 'no'),
            ('เลขประจำตัวผู้เสียภาษี', 20, 'char', 'char'),
            ('คำหน้าที่', 10, 'char', 'char'),
            ('ชื่อ', 20, 'char', 'char'),
            ('นามสกุล', 20, 'char', 'char'),
            ('ประเภทเงินได้', 20, 'char', 'char'),
            ('อัตราภาษี', 20, 'float', 'float'),
            ('เงินได้ตามาตรา', 10, 'float', 'float'),
            ('วันเดือนปีที่จ่าย', 10, 'char', 'char'),
            ('จำนวนเงินได้', 10, 'float', 'float'),
            ('ภาษีหัก ณ ที่จ่าย', 10, 'float', 'float'),
            ('เงื่อนไข', 5, 'number', 'number'),
        ]
         
        
        query = f""" select 
                        (select rp.vat from res_partner as rp where rp.id = atl.partner_id) as tin
                        ,'' as little_name
                        ,(select rp.name from res_partner as rp where rp.id = atl.partner_id) as first_name
                        ,'' as last_name
                        ,atl.name as type_price
                        ,atx.amount as tax_rate
                        ,'' as date_price
                        , to_char(atl.date,'DD/MM/YYYY') as move_date
                        ,atl.base as total_price 
                        ,case when atl.amount < 0 then  round((atl.amount * -1  ) ,2)
							else round(atl.amount,2) end as total_tax
                        ,1 as q1
                        from account_tax_line as atl
                        left join account_tax as atx on atx.id = atl.tax_id
                        
                        where 1=1 {where_sdate} {where_edate} {where_type} {where_wht_type} {where_state}
                        order by move_date, tin
                    """

                    #  where 1=1 {where_sdate} {where_edate} {where_type} {where_report} {where_wht_type}
        
        
        self._cr.execute(query)
        result = self._cr.fetchall()
        
        
        
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        # wbf, workbook = self.add_workbook_format(workbook)

        worksheet = workbook.add_worksheet(report_name)
        
        row = 1

        col = 0
        for column in columns :
            column_name = column[0]
            column_width = column[1]
            column_type = column[2]
            worksheet.set_column(col,col,column_width)
            worksheet.write(row-1, col, column_name)

            col += 1
        
        row += 1
        row1 = row
        no = 1

        column_float_number = {}
        for res in result :
            col = 0
            for column in columns:
                column_name = column[0]
                column_width = column[1]
                column_type = column[2]
                if col == 0 :
                    col_value = no
                else:
                    col_value = res[col-1] if res[col-1] else ''
                wbf_value = ''
                
                worksheet.write(row-1, col, col_value)

                col+=1
            
            row+=1
            no+=1
        
        workbook.close()
        out=base64.encodestring(fp.getvalue())
        self.write({'datas':out})
        fp.close()
        filename += '%2Exlsx'
        # filename += '%2Ecsv'
        
        return {
            'type': 'ir.actions.act_url',
            'target': 'new',
            'url': 'web/content/?model='+self._name+'&id='+str(self.id)+'&field=datas&download=true&filename='+filename,
        }
