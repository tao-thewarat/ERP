# -*- coding: utf-8 -*-
from datetime import datetime, timedelta
from odoo import models, fields, api , _
from odoo.exceptions import  ValidationError
from urllib.parse import urlencode , unquote ,quote

class JasperSales(models.Model):
    _inherit = "sale.order"




    def xaction_preview_report_sale_order(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'target': 'self',
            'url': self.get_portal_url(),
        }



    def action_preview_jasper_sale_order(self):

        
        report_id = self.env.ref('by_sale.jasper_report_sale_quotation_form')
        if self.state == 'sale':
            report_id = self.env.ref('by_sale.jasper_report_sale_order_form')
        if self.amount_deposit > 0:
            report_id = self.env.ref('by_sale.jasper_report_sale_deposit_form')

        run_report = self.env['jasper.report'].browse(report_id.id).run_report([self.id],'pdf')
        return  run_report
    
    def action_preview_sale_order(self):
        # alias_domain = self.env['ir.config_parameter'].sudo().get_param('web.report.url')
        company = self.env.company
        alias_domain = company.jasperserv

        default_report = self._context.get('default_report')

        if not alias_domain:
            raise ValidationError(_('alias_domain company.jasperserv'))
        client_action = {'type': 'ir.actions.act_url',
                         'name': default_report,
                         'target': 'current',
                         'url': alias_domain + '/sale/sale_order&IDS=%7B' + str(self.id) + '%7D&output=pdf',
                         }
        return client_action
    

    def zzzzaction_preview_sale_order(self): 
        # Get the Jasper server URL from company settings
        company = self.env.company 
        alias_domain = company.jasperserv 
        default_report = self._context.get('default_report') 
        
        if not alias_domain: 
            raise ValidationError(_('alias_domain company.jasperserv')) 
        
        # Construct the URL
        url = f"{alias_domain}/sale/sale_order&IDS=%7B{str(self.id)}%7D&output=pdf"
        
        # Decode the URL
        decoded_url = unquote(url)
        
        # Create the client action
        client_action = {
            'type': 'ir.actions.act_url', 
            'name': default_report, 
            'target': 'current', 
            'url': decoded_url,
        } 


        url = 'https://odoo.cdssolution.com'
        encoded_url = quote(url)
        raise ValidationError(_('alias   %s') % (encoded_url))
        
        return client_action



    def xaction_preview_sale_order(self):
        # # # # # company = self.env.user.company_id
        # # # # # alias_domain = company.jasperserv
        # # # # # context = dict(self._context or {})
        # # # # # active_ids = context.get('active_ids', []) or []

        # # # # # active_model = context.get('active_model', []) or []

        # # # # # # parm = ','.join(map(str, active_ids)) 
        # # # # # # if active_ids == []:
        # # # # # #     parm= str(self.id)

        # # # # # parm= str(self.id)  # jasper  จะ where  โดยใช้ wz.id


        # # # # # if not alias_domain:
        # # # # #     raise UserError(_('alias_domain'))
        # # # # # url = alias_domain + '/prod/crm/crm_by_lead&IDS=%7B' + parm + '%7D&output=' + self.print_format
        # # # # # if self.report_type == 'by_lead':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/crm/crm_by_lead&IDS=%7B' + parm + '%7D&output=' + self.print_format

        # # # # # elif self.report_type == 'by_emp':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/sale/crm_by_emp&IDS=%7B' + parm + '%7D&output=' + self.print_format

        # # # # # elif self.report_type == 'by_newbie':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/crm/crm_by_first_order&IDS=%7B' + parm + '%7D&output=' + self.print_format

        # # # # # elif self.report_type == 'by_due':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/crm/crm_by_due&IDS=%7B' + parm + '%7D&output=' + self.print_format

        # # # # # elif self.report_type == 'by_topic':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/crm/crm_by_topic&IDS=%7B' + parm + '%7D&output=' + self.print_format

        # # # # # elif self.report_type == 'by_subject':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/crm/crm_by_subject&IDS=%7B' + parm + '%7D&output=' + self.print_format

        # # # # # elif self.report_type == 'by_reminder':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/crm/crm_reminder&IDS=%7B' + parm + '%7D&output=' + self.print_format

        # # # # # elif self.report_type == 'by_write_date':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/sale/crm_by_prod&IDS=%7B' + parm + '%7D&output=' + self.print_format

        # # # # # elif self.report_type == 'by_cancel_date':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/sale/crm_by_prod&IDS=%7B' + parm + '%7D&output=' + self.print_format
        # # # # # else:
        # # # # #     url = alias_domain + '/prod/crm/crm_at_date&IDS=%7B' + parm + '%7D&output=' + self.print_format




        # # # # # context = dict(self._context or {})
        # # # # # active_ids = context.get('active_ids', []) or []
        # # # # # parm = ','.join(map(str, active_ids)) 
        # # # # # if active_ids == []:
        # # # # #     parm= '[%d]' % self.id
        # # # # # report_id = False
        # # # # # if self.target_move == 'by_1':
        # # # # #     report_id = self.env.ref('oi_account_report.report_pos_1')
        # # # # # elif self.target_move == 'by_2':
        # # # # #     report_id = self.env.ref('oi_account_report.report_pos_2')
        # # # # # elif self.target_move == 'by_3':
        # # # # #     report_id = self.env.ref('oi_account_report.report_pos_3')
        # # # # # if self.target_move == 'by_4':
        # # # # #     report_id = self.env.ref('oi_account_report.report_pos_4')
        # # # # # elif self.target_move == 'by_5':
        # # # # #     report_id = self.env.ref('oi_account_report.report_pos_5')
        # # # # # elif self.target_move == 'by_6':
        # # # # #     report_id = self.env.ref('oi_account_report.report_pos_6')
        # # # # # # else:
        # # # # # #     report_id = self.env.ref('oi_account_report.report_pos_0')

        # # # # # if not report_id:
        # # # # #     raise UserError(_('Report ID is null'))
        
        # # # # # self.report_id = report_id.id

        report_ids = self.env['jasper.report'].search([('report_path','=','/prod/sale/so')])
        report_id = report_ids[0]
        
        action=self.env['jasper.report'].browse(report_id.id).run_report([self.id])


        return action
