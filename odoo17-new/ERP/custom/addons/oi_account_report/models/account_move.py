# -*- coding: utf-8 -*-
from datetime import datetime, timedelta
from odoo import models, fields, api
from odoo.exceptions import  ValidationError



class JasperAccountMove(models.Model):
    _inherit = "account.move"







    def action_preview_jasper_invoice(self):

        run_report = self.env['jasper.report'].browse(1).run_report([self.id],'pdf')
        # # act = {
        # #     'type': 'ir.actions.act_window',
        # #     'res_model': 'wizard.employee.report',
        # #     'view_mode': 'form',
        # #     'target': 'new',
        # #     'res_id': self.id
        # # }
        return  run_report


    def action_print_bill(self):
        # alias_domain = self.env['ir.config_parameter'].sudo().get_param('web.report.url')
        company = self.env.company
        alias_domain = company.jasperserv

        default_report = self._context.get('default_report')

        # files = self.file_type

        if not alias_domain:
            raise ValidationError(_('alias_domain company.jasperserv'))
        client_action = {'type': 'ir.actions.act_url',
                         'name': default_report,
                         'target': 'current',
                         'url': alias_domain + '/prod/account/tax_inv_bill&IDS=%7B' + str(self.id) + '%7D&output=pdf',
                         }
        return client_action
    

    
    def action_print_preview_invoice(self):
        # alias_domain = self.env['ir.config_parameter'].sudo().get_param('web.report.url')
        company = self.env.company
        alias_domain = company.jasperserv

        default_report = self._context.get('default_report')

        # files = self.file_type
        url = alias_domain + '/prod/account/tax_inv_bill&IDS=%7B' + str(self.id) + '%7D&output=pdf'
        if self.move_type in ['out_invoice', 'out_refund']:
            url = alias_domain + '/prod/account/invoice&IDS=%7B' + str(self.id) + '%7D&output=pdf'

        if not alias_domain:
            raise ValidationError(_('alias_domain company.jasperserv'))
        client_action = {'type': 'ir.actions.act_url',
                         'name': default_report,
                         'target': 'current',
                         'url': url,
                         }
        return client_action
    
    #in use
    def action_print_invoice(self):
        receipt = self.env.context.get('receipt')
        non_vat = self.env.context.get('non_vat')

        
        report_id = self.env.ref('by_account.jasper_report_account_move_invoice_form')
        if self.move_type in ['out_invoice','in_invoice']:
            report_id = self.env.ref('by_account.jasper_report_account_move_invoice_form')
        elif self.move_type in ['in_refund','out_refund'] and not non_vat:
            report_id = self.env.ref('by_account.jasper_report_account_move_credit_note_tax_invoice_form')
        elif self.move_type in ['in_refund','out_refund'] and non_vat:
            report_id = self.env.ref('by_account.jasper_report_account_move_credit_note_non_vat_form')
        else:
            report_id = self.env.ref('by_account.jasper_report_account_move_invoice_form')

        if receipt and self.move_type in ['out_invoice','in_invoice']:
            report_id = self.env.ref('by_account.jasper_report_account_move_sale_receipt_tax_invoice_form') #ใบเสร็จ

        run_report = self.env['jasper.report'].browse(report_id.id).run_report([self.id],'pdf')
        return  run_report




    def generate_report(self):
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
