# -*- coding: utf-8 -*-
# Copyright (C) 2011-present Almacom (Thailand) Ltd. All rights reserved.

import time
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

class SelectInvoice(models.TransientModel):
    _name="select.bill.issue"
    _description="Wizard Select Bill Issue"

    @api.model
    def _get_partner(self):
        active_id = self._context.get("active_id")
        active_model = self._context.get("active_model")
        model = self.env[active_model].browse(active_id)
        return model.partner_id and model.partner_id.id

    @api.model
    def _get_date(self):
        active_id = self._context.get("active_id")
        active_model = self._context.get("active_model")
        if active_id and active_model:
            model = self.env[active_model].browse(active_id)
            if active_model=='account.payment':
                return model.payment_date
    @api.model
    def _get_type(self):
        active_id = self._context.get("active_id")
        active_model = self._context.get("active_model")
        if active_id and active_model:
            model = self.env[active_model].browse(active_id)
            if active_model=='account.payment':
                if  model.partner_type =='customer':
                    return 'out'
                elif  model.partner_type =='supplier':
                    return 'in'
                else:
                    return 'out'
            elif active_model=='account.bill':
                return model.type

    @api.model
    def _get_currency(self):
        active_id = self._context.get("active_id")
        active_model = self._context.get("active_model")
        if active_id and active_model:
            model = self.env[active_model].browse(active_id)
            return model.currency_id and model.currency_id.id

    partner_id = fields.Many2one("res.partner", "Partner", default=_get_partner)
    bill_ids = fields.Many2many('account.bill', string='Bill Issue')
    date = fields.Date(string="Date", default=_get_date)
    type = fields.Selection([('out', 'Customer'), ('in', 'Vendor')],default= _get_type)
    currency_id = fields.Many2one('res.currency', string='Currency',default=_get_currency)

    def btn_select(self):
        """
            model to use : ['account.bill' , 'account.payment']
        """
        context = {}
        active_id = self._context.get("active_id")
        active_model = self._context.get("active_model")
        model_line = self.env["%s.line"%(active_model)]
        for bc in self:
            for bill in bc.bill_ids:
                for bl in bill.lines:
                    inv = bl.invoice_id
                    destination_account_id = inv.mapped('line_ids.account_id').filtered( lambda account: account.user_type_id.type in ('receivable', 'payable'))[0]
                    if not inv.amount_residual:
                        continue
                    model =  self.env[active_model].browse(active_id)
                    currency_id = model.currency_id
                    vals = {"invoice_id": inv.id}
                    vals.update(model_line.onchange_invoice(inv.id,currency_id)["value"])

                    if inv.amount_residual >= bl.amount:
                        vals["amount"] = bl.amount
                        # raise UserError(_('Plase set %s  %s'%(vals, bl.amount,)))
                         
              
                    if active_model == 'account.bill':
                        vals["bill_id"] = active_id
                        context = "{'type':'out'}"
                    elif active_model == 'account.payment':
                        vals["payment_id"] = active_id
                        vals["account_id"] = destination_account_id and destination_account_id.id or model.destination_account_id.id
                        vals["branch_id"] = (inv.branch_id and inv.branch_id.id) or (model.branch_id and model.branch_id.id or False )
                        vals["department_id"] = (inv.department_id and inv.department_id.id) or (model.department_id and model.department_id.id or False )
                        vals["project_id"] = (inv.project_id and inv.project_id.id) or (model.project_id and model.project_id.id or False )
                        

                    model_line.create(vals)

        if active_model == 'account.bill':
            self.env[active_model].browse(active_id).update_invoice_and_je()
        elif active_model == 'account.payment':
            self.env[active_model].browse(active_id).btn_compute_taxes()
        return True
        #return {
            #'name': 'Bill Issues',
            #'view_type': 'form',
            #"view_mode": 'form',
            #'res_model': active_model,
            #'type': 'ir.actions.act_window',
            #'res_id': active_id,
            #'active_id': active_id,
            #'context': context
        #}
