# -*- coding: utf-8 -*-
'''
Created on Jun 8, 2020

@author: Zuhair Hammadi
'''
from odoo import models, fields
import requests
from odoo.exceptions import MissingError

class ResCompany(models.Model):
    _inherit = 'res.company'


    jasperserv = fields.Char(string='jasper Server')
    
class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    jasper_report_url = fields.Char("Jasper Report Server URL", config_parameter='jasper_report.url')
    jasper_report_user = fields.Char("Jasper Report Server User", config_parameter='jasper_report.user')
    jasper_report_password = fields.Char("Jasper Report Server Passowrd", config_parameter='jasper_report.password')
    
    def jasper_test(self):
        url = "%s/rest_v2/serverInfo" % self.jasper_report_url        
        try:
            res = requests.get(url, auth=(self.jasper_report_user, self.jasper_report_password))
            status = requests.status_codes._codes[res.status_code][0]
            notification_type = 'success' if res.status_code==200 else 'warning'
            
        except Exception as e:
            status = str(e)
            notification_type= 'danger'
            
        return {
            'type' : 'ir.actions.client',
            'tag' : 'display_notification',
            'params' : {
                'type': notification_type,
                'sticky' : True,
                'message' : status,
                'title' : 'Jasper Server Connection'                                
                }
            }
    
    def upload_reports(self):
        # We must implement this method in our main repository. 
        # In PRINC SmartERP project, we have implemented this method in the 
        # medodoo-addons/jasperreports_common/models/res_config_settings.py
        raise MissingError('You must implement this method in your main repository')
