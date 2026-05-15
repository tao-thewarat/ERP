# -*- encoding: utf-8 -*-
from datetime import datetime
from odoo.exceptions import UserError
from odoo import models, fields, api, _
import time
from dateutil.relativedelta import relativedelta

class wizard_crm_jasper_report(models.TransientModel):
    _name = 'wizard.crm.jasper.report'

    def _get_date_start(self):
        date_start = datetime.now() + relativedelta(day=1)
        date_end = datetime.now() + relativedelta(months=+1,day=1,days=-1)
        return date_start


    def _get_date_end(self):
        date_start = datetime.now() + relativedelta(day=1)
        date_end = datetime.now() + relativedelta(months=+1,day=1,days=-1)
        return date_end

    company_id = fields.Many2one('res.company', 'Company', required=True, default=lambda self: self.env['res.company']._company_default_get())
    branch_id = fields.Many2one('res.company', string='Branch')
    # # product_ids = fields.Many2many('product.product', 'wizard_report_product_rel', 'report_id',
    # #     'product_id', 'Products')

    user_ids = fields.Many2many('res.users', 'wizard_report_user_rel', 'report_id',
        'user_id', 'เอกสารโดย')

    date_from = fields.Date('Star Date', required=True, default=_get_date_start)
    date_to = fields.Date('End Date', required=True, default=_get_date_end)




class wizard_crm_report(models.TransientModel):
    _name = 'wizard.crm.report'

    def _get_date_start(self):
        date_start = datetime.now() + relativedelta(day=1)
        date_end = datetime.now() + relativedelta(months=+1,day=1,days=-1)
        return date_start


    def _get_date_end(self):
        date_start = datetime.now() + relativedelta(day=1)
        date_end = datetime.now() + relativedelta(months=+1,day=1,days=-1)
        return date_end

    company_id = fields.Many2one('res.company', 'Company', required=True, default=lambda self: self.env['res.company']._company_default_get())
    branch_id = fields.Many2one('res.company', string='Branch')
    # # product_ids = fields.Many2many('product.product', 'wizard_report_product_rel', 'report_id',
    # #     'product_id', 'Products')

    user_ids = fields.Many2many('res.users', 'wizard_report_user_rel', 'report_id',
        'user_id', 'เอกสารโดย')

    date_from = fields.Date('Star Date', required=True, default=_get_date_start)
    date_to = fields.Date('End Date', required=True, default=_get_date_end)

    # print_type = fields.Selection([('att', 'Attach'),('cov', 'Cover'),('text', 'Text')], string='Print Type', default='cov', required=True)



    # tax_type = fields.Selection([('sale', 'ภาษีขาย'),('purchase', 'ภาษีซื้อ')], string='Tax Type')

    # file_type = fields.Selection([('xls', 'XLS'),('pdf', 'PDF'),('txt', 'TEXT')], string='File Type',default='pdf')

    print_format = fields.Selection([
        ('xls', 'Excel'),
        ('pdf', 'PDF'),
        ('txt', 'Text')
        ], string='Format', default='xls', required=True)

    target_move = fields.Selection([
        ('by_lead', '1. รายงานการติดตามลูกค้า'),
        ('by_emp', '2.รายชื่อลูกค้าตามพนักงานCRM'),
        ('by_newbie', '3.รายงานลูกค้าบิลแรก'),
        ('by_due', '4. รายงานใบงานตามกำหนด'),
        ('by_topic', '5. รายงานตามประเภทเรื่อง'),
        ('by_subject', '6. รายงานเรื่องร้องเรียน'),
        ('by_reminder', '7. ตัวเตือน (Reminder)')


        ], string='ชื่อรายงาน', default='by_lead', required=True)
    

    report_type = fields.Selection([
        ('by_lead', '1. รายงานการติดตามลูกค้า'),
        ('by_emp', '2.รายชื่อลูกค้าตามพนักงานCRM'),
        ('by_newbie', '3.รายงานลูกค้าบิลแรก'),
        ('by_due', '4. รายงานใบงานตามกำหนด'),
        ('by_topic', '5. รายงานตามประเภทเรื่อง'),
        ('by_subject', '6. รายงานเรื่องร้องเรียน'),
        ('by_reminder', '7. ตัวเตือน (Reminder)')


        ], string='ชื่อรายงาน', default='by_lead', required=True)

    state = fields.Selection([
        ('draft', 'เสนอราคา'),
        ('release', 'ใบสั่งขาย รออนุมัติ'),
        ('sale', 'ใบสั่งขาย อนุมัติ'),
        ('done', 'ปิดการขาย'),
        ('cancel', 'ยกเลิก'),
        ], string='Status', default='draft')

    data = fields.Binary('File')
    filename = fields.Char('File Name', default='pnd3.txt')

    product_domain = fields.Char()


    topic_id = fields.Many2one('res.topic', string='ประเภทเรื่อง')



    @api.onchange('date_from')
    def _onchange_start_date(self):
        if self.date_from and self.date_to and self.date_to < self.date_from:
            self.date_to = self.date_from
        if self.date_from:
            start = datetime.strptime(str(self.date_from),'%Y-%m-%d')
            cq_date_from = start + relativedelta(months=+1,day=1,days=-1)
            cq_date_from = cq_date_from.strftime('%Y-%m-%d')
            self.date_to = cq_date_from


    @api.onchange('date_to')
    def _onchange_end_date(self):
        if self.date_to and self.date_from and self.date_to < self.date_from:
            self.date_from = self.date_to














    # customer_status = fields.Many2one('res.customer.status', string='Customer Status')
    # # # # date_from = fields.Date(default=lambda *a: time.strftime('%Y-%m-01'))
    # # # # date_to = fields.Date(default=lambda *a: str(datetime.now() + relativedelta(months=+1, day=1, days=-1))[:10])
    assign_ids = fields.Many2many(comodel_name='res.users',string='Filter Responsible Persons')
    state = fields.Selection([('on', 'On Going'), ('no', 'No')],  string='สถานะลูกค้า')
    report = fields.Selection([('A', 'ลูกค้าที่ต้องติดตาม'), ('B', 'ลูกค้า Booking')],  string='Report')

    # # # # # users = fields.Boolean('Sales Person',default=False)
    stage = fields.Selection([('done', 'ส่งมอบแล้ว'), ('process', 'ยังไม่ส่งมอบ')],  string='สถานะเอกสาร')



    # # def _get_product_domain(self):
    # #     domain = literal_eval(self.product_domain) if self.product_domain else []
    # #     return domain

    
    def print_bi_1_xls(self):
        alias_domain = self.env['ir.config_parameter'].sudo().get_param('web.report.url')
        default_report = self._context.get('default_report')

        if not alias_domain:
            raise UserError(_('alias_domain'))
        client_action = {'type': 'ir.actions.act_url',
                         'name': default_report,
                         'target': 'current',
                         'url': alias_domain + '/liv/form1&IDS=' + str(self.id) + '&output=xls',
                         }
        return client_action

    
    def print_bi_1_xls_all(self):
        alias_domain = self.env['ir.config_parameter'].sudo().get_param('web.report.url')
        default_report = self._context.get('default_report')

        if not alias_domain:
            raise UserError(_('alias_domain'))
        client_action = {'type': 'ir.actions.act_url',
                         'name': default_report,
                         'target': 'current',
                         'url': alias_domain + '/liv/form2&IDS=' + str(self.id) + '&output=xls',
                         }
        return client_action

    
    def print_bi_1_pdf(self):
        alias_domain = self.env['ir.config_parameter'].sudo().get_param('web.report.url')
        default_report = self._context.get('default_report')

        # files = self.file_type

        if not alias_domain:
            raise UserError(_('alias_domain'))
        client_action = {'type': 'ir.actions.act_url',
                         'name': default_report,
                         'target': 'current',
                         'url': alias_domain + '/liv/form1&IDS=' + str(self.id) + '&output=pdf',
                         }
        return client_action
		
    def generate_report(self):
        return

    def XXgenerate_report(self):
        company = self.env.user.company_id
        alias_domain = company.jasperserv
        context = dict(self._context or {})
        active_ids = context.get('active_ids', []) or []

        active_model = context.get('active_model', []) or []

        # parm = ','.join(map(str, active_ids)) 
        # if active_ids == []:
        #     parm= str(self.id)

        parm= str(self.id)  # jasper  จะ where  โดยใช้ wz.id


        if not alias_domain:
            raise UserError(_('alias_domain'))
        url = alias_domain + '/prod/crm/crm_by_lead&IDS=%7B' + parm + '%7D&output=' + self.print_format
        if self.report_type == 'by_lead':
            # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
            url = alias_domain + '/prod/crm/crm_by_lead&IDS=%7B' + parm + '%7D&output=' + self.print_format

        elif self.report_type == 'by_emp':
            # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
            url = alias_domain + '/prod/sale/crm_by_emp&IDS=%7B' + parm + '%7D&output=' + self.print_format

        elif self.report_type == 'by_newbie':
            # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
            url = alias_domain + '/prod/crm/crm_by_first_order&IDS=%7B' + parm + '%7D&output=' + self.print_format

        elif self.report_type == 'by_due':
            # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
            url = alias_domain + '/prod/crm/crm_by_due&IDS=%7B' + parm + '%7D&output=' + self.print_format

        elif self.report_type == 'by_topic':
            # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
            url = alias_domain + '/prod/crm/crm_by_topic&IDS=%7B' + parm + '%7D&output=' + self.print_format

        elif self.report_type == 'by_subject':
            # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
            url = alias_domain + '/prod/crm/crm_by_subject&IDS=%7B' + parm + '%7D&output=' + self.print_format

        elif self.report_type == 'by_reminder':
            # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
            url = alias_domain + '/prod/crm/crm_reminder&IDS=%7B' + parm + '%7D&output=' + self.print_format

        elif self.report_type == 'by_write_date':
            # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
            url = alias_domain + '/prod/sale/crm_by_prod&IDS=%7B' + parm + '%7D&output=' + self.print_format

        elif self.report_type == 'by_cancel_date':
            # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
            url = alias_domain + '/prod/sale/crm_by_prod&IDS=%7B' + parm + '%7D&output=' + self.print_format
        else:
            url = alias_domain + '/prod/crm/crm_at_date&IDS=%7B' + parm + '%7D&output=' + self.print_format




        context = dict(self._context or {})
        active_ids = context.get('active_ids', []) or []
        parm = ','.join(map(str, active_ids)) 
        if active_ids == []:
            parm= '[%d]' % self.id
        report_id = False
        if self.target_move == 'by_1':
            report_id = self.env.ref('oi_account_report.report_pos_1')
        elif self.target_move == 'by_2':
            report_id = self.env.ref('oi_account_report.report_pos_2')
        elif self.target_move == 'by_3':
            report_id = self.env.ref('oi_account_report.report_pos_3')
        if self.target_move == 'by_4':
            report_id = self.env.ref('oi_account_report.report_pos_4')
        elif self.target_move == 'by_5':
            report_id = self.env.ref('oi_account_report.report_pos_5')
        elif self.target_move == 'by_6':
            report_id = self.env.ref('oi_account_report.report_pos_6')
        # else:
        #     report_id = self.env.ref('oi_account_report.report_pos_0')

        if not report_id:
            raise UserError(_('Report ID is null'))
        
        self.report_id = report_id.id
        
        action=self.env['jasper.report'].browse(report_id.id).run_report([self.id])


        return action








    def button_dummy(self):
        # user_domain = safe_eval(self.product_domain)
        # user_domain = safe_eval(self.product_domain)
        # domain = literal_eval(self.product_domain) if self.product_domain else []
        # product = self.env['product.product'].search(domain)

        # raise UserError(_('alias_domain  %s    %s') % (product, domain))
        return {'type': 'ir.actions.do_nothing'}


