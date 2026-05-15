# -*- coding: utf-8 -*-
# Copyright (C) 2011-present Almacom (Thailand) Ltd. All rights reserved.

import time
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

class SelectInvoice(models.TransientModel):
    _name="select.invoice"
    _description="Wizard Select Invoice"

    @api.model
    def _get_partner(self):
        active_id = self._context.get("active_id")
        active_model = self._context.get("active_model")
        if active_id and active_model:
            model = self.env[active_model].browse(active_id)
            return model.partner_id and model.partner_id.id

    @api.model
    def _get_currency(self):
        active_id = self._context.get("active_id")
        active_model = self._context.get("active_model")
        if active_id and active_model:
            model = self.env[active_model].browse(active_id)
            return model.currency_id and model.currency_id.id

    @api.model
    def _get_currency(self):
        active_id = self._context.get("active_id")
        active_model = self._context.get("active_model")
        if active_id and active_model:
            model = self.env[active_model].browse(active_id)
            return model.currency_id and model.currency_id.id


    @api.model
    def _get_date(self):
        active_id = self._context.get("active_id")
        active_model = self._context.get("active_model")
        if active_id and active_model:
            model = self.env[active_model].browse(active_id)
            if active_model=='account.payment':
                return model.payment_date
            elif active_model=='account.bill':
                return model.date

    @api.model
    def _get_partner_type(self):
        active_id = self._context.get("active_id")
        active_model = self._context.get("active_model")
        if active_id and active_model:
            model = self.env[active_model].browse(active_id)
            if active_model=='account.payment':
                if model.partner_id:
                    return model.partner_type
                else:
                    if model.payment_type == 'outbound':
                        return 'supplier'
                    elif model.payment_type == 'inbound':
                        return 'customer'
            elif active_model=='account.bill':
                if model.type == 'in':
                    return 'supplier'
                elif model.type == 'out':
                    return 'customer'

    partner_id = fields.Many2one("res.partner", "Partner", default=_get_partner)
    invoice_ids = fields.Many2many('account.move', string='Invoice')
    currency_id = fields.Many2one('res.currency', string='Currency',default=_get_currency)
    date = fields.Date(string="Date", default=_get_date)
    partner_type = fields.Selection([('customer', 'Customer'), ('supplier', 'Vendor')],default= _get_partner_type)


    def btn_select(self):
        """
            model to use : ['account.bill' , 'account.payment']
        """
        context = {}
        active_id = self._context.get("active_id")
        active_model = self._context.get("active_model")
        model_line = self.env["%s.line"%(active_model)]
        department_defualt = 0
        branch_defualt = 0
        for bc in self:
            for inv in bc.invoice_ids:
                destination_account_id = inv.mapped('line_ids.account_id').filtered( lambda account: account.account_type in ('asset_receivable', 'liability_payable'))[0]
                
                model =  self.env[active_model].browse(active_id)
                currency_id = model.currency_id
                vals = {"invoice_id": inv.id,"currency_id": currency_id.id}
                vals.update(model_line.onchange_invoice(inv.id,currency_id)["value"])

                if active_model == 'account.bill':
                    vals["bill_id"] = active_id
                    context = "{'type':'out'}"
                elif active_model == 'account.payment':
                    vals["payment_id"] = active_id
                    vals["account_id"] = destination_account_id and destination_account_id.id or model.destination_account_id.id
                    
                    # raise UserError(_('Ycccccconth. %s |||| %s' % (str(model),str(model.branch_id.id),)))
                    vals["branch_id"] = (inv.branch_id and inv.branch_id.id) or (model.branch_id and model.branch_id.id or False )
                    branch_defualt = (inv.branch_id and inv.branch_id.id) or (model.branch_id and model.branch_id.id or False ) 
                    # vals["branch_id"] = model.branch_id.id
                    vals["department_id"] = (inv.department_id and inv.department_id.id) or (model.department_id and model.department_id.id or False )
                    department_defualt  = (inv.department_id and inv.department_id.id) or (model.department_id and model.department_id.id or False )
                    vals["project_id"] = (inv.project_id and inv.project_id.id) or (model.project_id and model.project_id.id or False )



                model_line.create(vals)

        # if active_model == 'account.bill':
        #     self.env[active_model].browse(active_id).update_invoice_and_je()


        
        if active_model == 'account.payment':
            payment =  self.env[active_model].browse(active_id)
            payment._paid_amount()
            payment.btn_compute_taxes()

            
            currency_id = payment.currency_id.id
            currency = self.env["res.currency"].browse(currency_id).with_context(date=payment.payment_date)

            payment.write({"department_id" : department_defualt, "branch_id" : branch_defualt })


            
            #currency_rate = [i.currency_rate for i in self.invoice_ids]
            #if currency_rate:
                #self.env[active_model].browse(active_id).write({"currency_rate":currency_rate[0]})
            #payment.update({
                    #'currency_id': invoice.currency_id and invoice.currency_id.id or False,
                    ##'payment_type': invoice.type in ('out_invoice','out_refund','out_out_charge') and 'inbound' or 'outbound',
                    #'partner_id': invoice.commercial_partner_id and invoice.commercial_partner_id.id or False,
                    #'communication': invoice.reference
                #})
                #lines= {"invoice_id": invoice.id,
                        #'currency_id': invoice.currency_id and invoice.currency_id.id or False,
                        #"account_id": invoice.account_id and invoice.account_id.id or False,
                        #"amount_total": 'out_refund' not in invoice.type and invoice.amount_total or -invoice.amount_total,
                        #"amount_remain": 'out_refund' not in invoice.type and invoice.residual or -invoice.residual,
                        #"amount": 'refund' not in invoice['type'] and invoice.residual or -invoice.residual
                #}
                #payment_line.create(lines)
        return True
        #return {
            #'name': 'Select Invoices',
            #'view_type': 'form',
            #"view_mode": 'form',
            #'res_model': active_model,
            #'type': 'ir.actions.act_window',
            #'res_id': active_id,
            #'active_id': active_id,
            #'context': context
        #}
