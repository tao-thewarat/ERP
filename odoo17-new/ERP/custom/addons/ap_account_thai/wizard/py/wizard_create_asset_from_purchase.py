# -*- coding: utf-8 -*-
# Copyright (C) 2011-present Almacom (Thailand) Ltd. All rights reserved.

from odoo import models, fields, api, _
from odoo.tools.safe_eval import safe_eval
from odoo.exceptions import UserError
import time

class CreateAsset(models.TransientModel):
    _name="create.asset"
    _description="Wizard create asset from purchase"


    def _get_date(self):
        invoice_obj = self.env['account.invoice']
        invoice_id = self._context.get('action_id')

        if not invoice_id:
            return False
        invoice = invoice_obj.browse(invoice_id)
        return invoice.date_invoice


    def _get_invoice(self):
        return self._context.get('action_id')


    invoice_id = fields.Many2one("account.invoice","Vender Bill" , default =_get_invoice)
    date_from = fields.Date("Purchase Date",default =_get_date)
    categ_id = fields.Many2one("account.asset.category","Category",required=True, )
    lines = fields.One2many("create.asset.line","asset_id","Assets")
    duration = fields.Integer("Duration (Year)",required=True,help="Duration of depreciation in years",related='categ_id.duration')

    #account info
    account_asset_id = fields.Many2one("account.account","Fixed Asset Account",required=True,related='categ_id.account_asset_id')
    account_depr_asset_id = fields.Many2one("account.account","Depreciation Entries: Asset Account",required=True,related='categ_id.account_depreciation_id')
    account_depr_expense_id = fields.Many2one("account.account","Depreciation Entries: Expense Account",required=True,related='categ_id.account_depreciation_expense_id')

    account_profit_id = fields.Many2one("account.account","Gain from Asset Account",required=True,related='categ_id.account_profit_id')
    account_loss_id = fields.Many2one("account.account","Loss from Asset Account",required=True,related='categ_id.account_loss_id')
    tax_id = fields.Many2one("account.tax","Output Vat",required=True,related='categ_id.tax_id')
    tax_duration = fields.Integer("Duration",related='categ_id.tax_duration' )
    dep_rate = fields.Float("Depreciation Rate (%)", required=True,related='categ_id.dep_rate')
    tax_dep_rate = fields.Float("Depreciation Rate (%)",related='categ_id.tax_dep_rate')
    method = fields.Selection([('linear', 'Linear'), ('degressive', 'Degressive')], string='Computation Method', required=True, default='linear',related='categ_id.method')
    tax_method = fields.Selection([('linear', 'Linear'), ('degressive', 'Degressive')], string='Tax Computation Method', required=True, default='linear',related='categ_id.tax_method')
    #dep_method = fields.Selection([("line", "Straight Line"), ("decline", "Declining Balance")], "Depreciation Method", required=True)
    #tax_dep_method = fields.Selection([("line", "Straight Line"), ("decline", "Declining Balance")], "Tax Depreciation Method")

    @api.onchange('categ_id')
    def onchange_categ(self):
        if not self.categ_id:
            return {}
        if self.categ_id.dep_rate !=0 and self.categ_id.tax_dep_rate != 0:
            self.update({
                "account_asset_id": self.categ_id.account_asset_id.id,
                "account_depr_asset_id": self.categ_id.account_depreciation_id.id,
                "account_depr_expense_id": self.categ_id.account_depreciation_expense_id.id,
                "account_profit_id": self.categ_id.account_profit_id,
                "account_loss_id": self.categ_id.account_loss_id,
                "tax_id": self.categ_id.tax_id,
                "duration": int(100 / self.categ_id.dep_rate),
                "tax_duration": int(100 / self.categ_id.dep_rate),
                "dep_rate":self.categ_id.dep_rate,
                "tax_dep_rate":self.categ_id.tax_dep_rate,
                "method":self.categ_id.method,
                "tax_method":self.categ_id.tax_method,
            })
        else:
            self.update({
                "account_asset_id": self.categ_id.account_asset_id.id,
                "account_depr_asset_id": self.categ_id.account_depreciation_id.id,
                "account_depr_expense_id": self.categ_id.account_depreciation_expense_id.id,
                "duration": int( self.categ_id.dep_rate),
                "account_profit_id": self.categ_id.account_profit_id,
                "account_loss_id": self.categ_id.account_loss_id,
                "tax_id": self.categ_id.tax_id,
                "tax_duration": int(self.categ_id.tax_dep_rate),
                "dep_rate":self.categ_id.dep_rate,
                "tax_dep_rate":self.categ_id.tax_dep_rate,
                "method":self.categ_id.method,
                "tax_method":self.categ_id.tax_method,

            })

    @api.model
    def create(self, vals):
        res = super(CreateAsset, self).create(vals)
        return res
    @api.multi
    def write(self, vals):
        res = super(CreateAsset, self).write(vals)
        return res

    @api.multi
    def btn_compute(self):
        for asset in self:
            #get lines which prevouisly compute
            line_ids = self.env["create.asset.line"].search([('asset_id','=',asset.id)])
            if line_ids:
                line_ids.unlink()

            inv = asset.invoice_id
            _row = 0
            for row in inv.invoice_line_ids:
                if row.account_id.user_type_id.id != 8:
                    _row = 1
                if asset.account_asset_id.id == row.account_id.id:
                    _row = 2

            for ivl in inv.invoice_line_ids:
                if _row == 1:
                    raise UserError(_('Cannot create Fixed Asset with difference Account code.'))
                elif _row == 0:
                    raise UserError(_('Cannot create Fixed Asset with difference Account code.'))
                elif not asset.account_asset_id.id == ivl.account_id.id :
                    continue

                elif asset.account_asset_id.id == ivl.account_id.id and _row == 2:
                    if ivl.asset_id:
                        raise UserError(_('This invoice is already used to create Fixed Asset.'))
                #Create entries to lines
                #Qty per line
                    for qty in range(int(ivl.quantity)):
                        price_unit_signed = ivl.price_subtotal_signed/ivl.quantity
                        vals={
                            "asset_id": asset.id,
                            "name": ivl.name,
                            #"location_id": asset.location_id.id,
                            "date_from": asset.date_from,
                            "categ_id": asset.categ_id.id,
                            #"department_id": asset.department_id.id,
                            "duration": asset.duration,
                            # need amount untaxed
                            "amount_compute" : price_unit_signed,
                            "amount_purchase" : price_unit_signed,
                            "partner_id" : ivl.partner_id.id,
                            "ref_purchase": inv.number or "XXX",
                            "salvage":1,
                            "qty":1
                        ,   'tax_duration': asset.tax_duration
                        ,   'dep_rate': asset.dep_rate
                        ,   'tax_dep_rate': asset.tax_dep_rate
                        ,   "account_asset_id":asset.account_asset_id.id
                        ,   "account_depr_asset_id": asset.account_depr_asset_id.id
                        ,   "account_depr_expense_id": asset.account_depr_expense_id.id
                        ,   "account_profit_id":asset.account_profit_id.id
                        ,   "account_loss_id" : asset.account_loss_id.id
                        ,   "tax_id": asset.tax_id.id
                        ,   "analytic_id" :  ivl.account_analytic_id and ivl.account_analytic_id.id or False
                        ,   "analytic_tag_ids" : ivl.analytic_tag_ids and [[6, False, ivl.analytic_tag_ids.ids]] or False
                        ,   "invoice_line_ids" : ivl.id
                        }
                        asset.env["create.asset.line"].create(vals)
        return {'type': 'ir.actions.do_nothing'}

    @api.model
    def default_get(self, fields):
        rec = super(CreateAsset, self).default_get(fields)
        invoice_model = self.env['account.invoice']
        invoice_id = self._context.get('action_id')
        invoice = invoice_model.browse(invoice_id)

        if invoice.type !='in_invoice':
            raise UserError(_('This Invoice is  Not type Purchase.'))
        if invoice.state != 'open':
            raise UserError(_('This Invoice Status must be "OPEN" only.'))
        if invoice.asset_count !=0:
            raise UserError(_('This Invoice is already used to create Fixed Asset'))
        return rec


    @api.multi
    def btn_done(self):
        asset_obj = self.env["account.asset.asset"]
        xml_id = False
        for asset in self:
            if not asset.lines:
                raise UserError(_('Cannot Create Fixed Asset without lines.'))
            for line in asset.lines:
                vals={
                        #"name": line.name
                        "name": line.name
                    ,   "number":'/'
                    ,   'date_actual_start':  line.date_from
                    ,   'date_tax_actual_start': line.date_from
                    ,   'date_purchase': line.date_from
                    #,   "location_id": line.location_id.id
                    ,   "date_actual_start": line.date_from
                    ,   "category_id": line.categ_id.id
                    ,   'tax_duration': line.tax_duration
                    ,   "duration": line.duration
                    ,   'dep_rate': line.dep_rate
                    ,   'tax_dep_rate': line.tax_dep_rate
                    ,   'invoice_id': asset.invoice_id.id
                    ,   'supplier_id': asset.invoice_id.partner_id.id
                    ,   'value':line.amount_compute
                    ,   'value_normal':line.amount_compute
                    ,   'price_computed': line.amount_compute
                    ,   'price_purchase': line.amount_compute
                    ,   'tax_price_computed': line.amount_compute
                    ,   "reference": line.ref_purchase or "XXX"
                    ,   "salvage_value":line.salvage
                    ,   "partner_id" : line.partner_id.id
                    ,   "qty":line.qty
                    #,   "department_id": line.department_id.id
                    ,   "fixed_asset_account_id":line.account_asset_id.id
                    ,   "accum_dep_account_id": line.account_depr_asset_id.id
                    ,   "dep_exp_account_id": line.account_depr_expense_id.id
                    ,   "account_profit_id":line.account_profit_id.id
                    ,   "account_loss_id" : line.account_loss_id.id
                    ,   "tax_id": line.tax_id.id
                    ,   "state": 'draft'
                    ,   "method": asset.categ_id.method
                    ,   "tax_method": asset.categ_id.tax_method
                    ,   "account_analytic_id" : line.analytic_id and line.analytic_id.id or False
                    ,   "account_analytic_tag" : line.analytic_tag_ids and [[6, False, line.analytic_tag_ids.ids]] or False
                    }
                ref = asset_obj.create(vals)
                line.invoice_line_ids.update({"asset_id": ref.id})

        xml_id = "ac_account_thai.action_account_asset_asset_form_ac_thai"
        if xml_id:
            result = self.env.ref(xml_id).read()[0]
            asset_domain = safe_eval(result['domain'])
            asset_domain.append(('invoice_id', '=', self.invoice_id.id))
            result['domain'] = asset_domain
            return result
        return True

class CreateAssetLine(models.TransientModel):
    _name="create.asset.line"

    asset_id = fields.Many2one("create.asset","Asset",ondelete="cascade")
    name =fields.Char("Asset Name",size=256)
    date_from = fields.Date("Purchase Date")
    categ_id = fields.Many2one("account.asset.category","Category")
    duration = fields.Integer("Duration",required=True,help="Duration of depreciation in years")
    tax_duration = fields.Float("Tax Duration")
    dep_rate = fields.Float("Depreciation Rate (%)", required=True)
    tax_dep_rate = fields.Float("Tax Depreciation Rate (%)",)
    amount_purchase = fields.Float("Price Purchase",required=True,index=1)
    amount_compute = fields.Float("Grass Value",digits=(16,2),required=True)
    ref_purchase = fields.Char("Invoice",size=64,index=True)
    qty = fields.Integer("Quantity",required=1)
    salvage = fields.Float("Salvage Value",required=True)
    partner_id = fields.Many2one('res.partner', string='Partner', readonly=True, states={'draft': [('readonly', False)]})

    account_asset_id = fields.Many2one("account.account","Asset Account",required=True)
    account_depr_asset_id = fields.Many2one("account.account","Depreciation Entries: Asset Account",required=True)
    account_depr_expense_id = fields.Many2one("account.account","Depreciation Entries: Expense Account",required=True)
    account_profit_id = fields.Many2one("account.account","Gain from Asset Account",required=True)
    account_loss_id = fields.Many2one("account.account","Loss from Asset Account",required=True)
    tax_id = fields.Many2one("account.tax","Output Vat",required=True)
    analytic_id = fields.Many2one("account.analytic.account","Analytic Account")
    analytic_tag_ids = fields.Many2many('account.analytic.tag', string='Analytic Tags')
    invoice_line_ids = fields.Many2one('account.invoice.line', string='Invoice Lines')

    @api.model
    def create(self, vals):
        res = super(CreateAssetLine, self).create(vals)
        return res

    @api.onchange('categ_id')
    def onchange_categ(self):
        if not self.categ_id:
            return {}
        if self.categ_id.dep_rate !=0 and self.categ_id.tax_dep_rate != 0:
            self.update({
                "account_asset_id": self.categ_id.account_asset_id.id,
                "account_depr_asset_id": self.categ_id.account_depreciation_id.id,
                "account_depr_expense_id": self.categ_id.account_depreciation_expense_id.id,
                "account_profit_id": self.categ_id.account_profit_id,
                "account_loss_id": self.categ_id.account_loss_id,
                "tax_id": self.categ_id.tax_id,
                "duration": int(100 / self.categ_id.dep_rate),
                "tax_duration": int(100 / self.categ_id.dep_rate),
                "dep_rate":self.categ_id.dep_rate,
                "tax_dep_rate":self.categ_id.tax_dep_rate,
            })
        else:
            self.update({
                "account_asset_id": self.categ_id.account_asset_id.id,
                "account_depr_asset_id": self.categ_id.account_depreciation_id.id,
                "account_depr_expense_id": self.categ_id.account_depreciation_expense_id.id,
                "duration": int(self.categ_id.dep_rate),
                "account_profit_id": self.categ_id.account_profit_id,
                "account_loss_id": self.categ_id.account_loss_id,
                "tax_id": self.categ_id.tax_id,
                "tax_duration": int(self.categ_id.tax_dep_rate),
                "dep_rate":self.categ_id.dep_rate,
                "tax_dep_rate":self.categ_id.tax_dep_rate,

            })


