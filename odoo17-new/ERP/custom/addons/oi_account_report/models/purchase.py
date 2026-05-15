# -*- coding: utf-8 -*-
from datetime import datetime, timedelta
from odoo import models, fields, api , _
from odoo.exceptions import  ValidationError

class JasperPurchase(models.Model):
    _inherit = "purchase.order"

    has_alternatives = fields.Boolean(string="There ",default=False )





    def action_preview_jasper_purchase_order(self):

        run_report = self.env['jasper.report'].browse(1).run_report([self.id],'pdf')
        return  run_report
    
    def action_preview_purchase_order(self):
        company = self.env.company
        alias_domain = company.jasperserv
        default_report = self._context.get('default_report')
        # files = self.file_type

        if not alias_domain:
            raise ValidationError(_('alias_domain company.jasperserv'))
        client_action = {'type': 'ir.actions.act_url',
                         'name': default_report,
                         'target': 'current',
                         'url': alias_domain + '/prod/purchase/po&IDS=%7B' + str(self.id) + '%7D&output=pdf',
                         }
        return client_action



class JasperPurchaseRequest(models.Model):
    _inherit = "purchase.request"





    def action_preview_jasper_purchase_request(self):

        run_report = self.env['jasper.report'].browse(1).run_report([self.id],'pdf')
        return  run_report
    
    def action_preview_purchase_request(self):
        company = self.env.company
        alias_domain = company.jasperserv
        default_report = self._context.get('default_report')
        # files = self.file_type

        if not alias_domain:
            raise ValidationError(_('alias_domain company.jasperserv'))
        client_action = {'type': 'ir.actions.act_url',
                         'name': default_report,
                         'target': 'current',
                         'url': alias_domain + '/prod/purchase/pr&IDS=%7B' + str(self.id) + '%7D&output=pdf',
                         }
        return client_action

