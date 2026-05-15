# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)

class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    LINE_STATUS = [
        ('open', 'Open'),
        ('closed', 'Closed'),
        ('cancelled', 'Cancelled'),
    ]

    LINE_BUDGET_STATUS = [
        ('not_check', 'Not Check'),
        ('pass', 'Pass'),
        ('not_enough', 'Not Enough'),
    ]

    LINE_APPROVE_STATUS = [
        ('none', 'None'),
        ('pending', 'Pending'),
        ('need_review', 'Need Review'),
        ('approved', 'Approved'),
        ('cancelled', 'Cancelled'),
    ]

    ref = fields.Char(string='Ref')
    comments = fields.Text('Comments')
    po_form = fields.Boolean(string='PO Form', help="To show PO line comment message in PO Form", default=False)
    date_approve = fields.Datetime(
        related='order_id.date_approve', store=False, readonly=True, string='Date_Approve')
    date_required = fields.Datetime(
        store=True, string='Required Date', default=fields.Datetime.now)
    user_id = fields.Many2one(
        related='order_id.user_id', store=False, readonly=True, string='Buyer')
    standard_price = fields.Float(
        related='product_id.standard_price', store=False, readonly=True, string='Cost')
    cost_uom = fields.Many2one(
        related='product_id.uom_id', store=False, readonly=True, string='Cost UOM')
    cost_uom_fmt = fields.Char(
        store=False, readonly=True, compute='_compute_add_string_per', string='Cost UOM Formate')
    cost_currency_id = fields.Many2one(
        'res.currency', related='product_id.product_tmpl_id.cost_currency_id', store=False, readonly=True, string='Cost Currency')
    receipt_status = fields.Selection([
        ('pending', 'Not Received'),
        ('partial', 'Partially Received'),
        ('full', 'Fully Received'),
    ], compute="_compute_receipt_status", store=True, readonly=True, string='Receipt Status', copy=False)
    product_category = fields.Many2one(
        related='product_id.categ_id', readonly=True)
    warehouse_id = fields.Many2one('stock.warehouse', string='Warehouse', copy=True)
    line_state = fields.Selection(
        LINE_STATUS, string='Line Status', default='open', copy=False)
    line_budget_state = fields.Selection(
        LINE_BUDGET_STATUS, string='Line Budget Status', default='not_check', copy=False)
    line_approve_state = fields.Selection(
        LINE_APPROVE_STATUS, string='Line Approve Status', default='none', copy=False)
    ref_document = fields.Char(
        string='Ref Document', readonly=True, store=True)
    pr_product_qty = fields.Float(string='PR Quantity', default=1.0,readonly=True)
    pr_price_unit = fields.Float(string='PR Unit Price', readonly=True,)
    vendor_remark = fields.Char(string='Vendor Remark')
    attachment_ids = fields.Many2many(
        comodel_name='ir.attachment',
        relation='po_line_ir_attachments_rel',
        column1='po_line_id', column2='attachment_id',
        string='Attachments')
    price_unit_discounted = fields.Monetary(
        string='Unit Price (Discounted)',
        compute='_compute_price_unit_discounted'
    )
    price_unit_discounted_taxexcl = fields.Monetary('Unit Price (Tax Excl.)', compute='_compute_price_unit_discounted_tax')
    price_unit_discounted_taxincl = fields.Monetary('Unit Price (Tax Incl.)', compute='_compute_price_unit_discounted_tax')
    inventory_uom = fields.Many2one('uom.uom', string='Inventory UoM', domain="[('category_id', '=', product_uom_category_id)]")
    is_discount_readonly = fields.Boolean()
    allow_edit_price = fields.Boolean(compute="_compute_allow_edit_price")
    #HE-2090 Use free item as workaround for Free QTY function which has not been developed
    free_item = fields.Char('Free Item')
    buyer_id = fields.Many2one('buyer', string='Buyer')
    
    @api.constrains('analytic_distribution')
    def _check_analytic(self):
        for record in self:
            if not record.is_deposit:
                record.with_context({'validate_analytic': True})._validate_distribution(**{
                    'business_domain': 'purchase_order',
                    'company_id': record.company_id.id,
                })

    @api.model
    def create(self, vals):
        if 'vendor_remark' in vals:
            vals['vendor_remark'] = vals.get('vendor_remark', '')
        result = super(PurchaseOrderLine, self).create(vals)
        if result.attachment_ids:
            result.attachment_ids.write({'res_model': self._name, 'res_id': result.id})
        return result

    def write(self, vals):
        if 'vendor_remark' in vals:
            vals['vendor_remark'] = vals.get('vendor_remark', '')
            
        for record in self:
            if record.ref_document:
                new_qty = vals.get('product_qty', 0)
                if new_qty and new_qty > record.pr_product_qty:
                    raise ValidationError(_("Quantity cannot exceed the quantity specified in the PR."))
            
                new_unit = vals.get('price_unit', 0)
                if new_unit and new_unit > record.pr_price_unit: 
                    raise ValidationError(_("Price cannot exceed the price specified in the PR."))

            if not record.is_deposit:
                # Check if any line has a product_qty of 0
                if record.product_qty == 0:
                    raise ValidationError(_("Line Quantity must not equal to 0"))
    
        return super(PurchaseOrderLine, self).write(vals)
    
    @api.onchange('line_approve_state')
    def _onchange_line_approve_state(self):
        for rec in self:
            if rec.line_approve_state == 'cancelled':
                rec.line_state == 'cancelled'
    
    @api.depends('product_qty', 'qty_received', 'line_state')
    def _compute_receipt_status(self):
        for record in self:
            if record.line_state == 'cancelled':
                record.receipt_status = 'full'
            else:
                if record.product_qty > 0 and record.qty_received == 0:
                    record.receipt_status = 'pending'
                elif record.product_qty > 0 and record.qty_received < record.product_qty:
                    record.receipt_status = 'partial'
                elif record.product_qty > 0 and record.qty_received >= record.product_qty:
                    record.receipt_status = 'full'
                else:
                    record.receipt_status = False

    @api.onchange('discount')
    def _onchange_discount(self):
        for rec in self:
            rec.discount = rec.discount if rec.discount > 0 else 0

    @api.depends('price_unit', 'discount')
    def _compute_price_unit_discounted(self):
        for rec in self:
            rec.price_unit_discounted = rec.price_unit * (1 - rec.discount / 100)

    @api.depends('cost_uom')
    def _compute_add_string_per(self):
        for order in self:
            order.cost_uom_fmt = '{} {}'.format(_('Per'), order.cost_uom.name)

    @api.onchange('product_id')
    def onchange_product_id(self):
        warehouse = self.env['product.template.warehouse'].search([('company_id', '=', self.company_id.id), ('product_id', '=', self.product_id.product_tmpl_id.id)], limit=1)
        if warehouse:
            self.warehouse_id = warehouse.warehouse_id.id
        else:
            product_warehouse = self.env['product.warehouse'].search([('company_id', '=', self.company_id.id), ('product_category', '=', self.product_category.id)], limit=1)
            if product_warehouse:
                self.warehouse_id = product_warehouse.warehouse_id.id
                
        product_tmpl_buyer = self.env['product.template.buyer'].search([('company_id', '=', self.company_id.id), ('product_id', '=', self.product_id.product_tmpl_id.id)], limit=1)
        if product_tmpl_buyer:
            self.buyer_id = product_tmpl_buyer.buyer.id
        else:
            product_buyer = self.env['product.buyer'].search([('company_id', '=', self.company_id.id), ('product_category', '=', self.product_category.id)], limit=1)
            if product_buyer:
                self.buyer_id = product_buyer.buyer.id

        if not self.vendor_remark:
            vendor_remark = self.env['product.supplierinfo'].search([('company_id', '=', self.company_id.id), ('product_tmpl_id', '=', self.product_id.product_tmpl_id.id),('partner_id', '=', self.partner_id.id)], order='sequence', limit=1)
            self.vendor_remark = vendor_remark.remark if vendor_remark else None
        super().onchange_product_id()

    @api.depends('product_uom_qty', 'price_subtotal', 'price_total')
    def _compute_price_unit_discounted_tax(self):
        for line in self:
            line.update({
                'price_unit_discounted_taxexcl': line.price_subtotal / line.product_uom_qty if line.product_uom_qty else 0,
                'price_unit_discounted_taxincl': line.price_total / line.product_uom_qty if line.product_uom_qty else 0,
            })

    def _compute_product_uom_qty(self):
        super()._compute_product_uom_qty()
        for line in self:
            if line.product_id.uom_id:
                line.inventory_uom = line.product_id.uom_id.id

    def _compute_tax_id(self):
        super()._compute_tax_id()
        for line in self:
            if line.order_id.partner_id.is_non_vat:
                line.taxes_id = False

    @api.depends('product_id', 'order_id.partner_id', 'order_id.department_id')
    def _compute_analytic_distribution(self):
        super(PurchaseOrderLine, self)._compute_analytic_distribution()
        
        for line in self:
            if not line.display_type:
                arguments = {
                    "product_id": line.product_id.id,
                    "product_categ_id": line.product_id.categ_id.id,
                    "partner_id": line.order_id.partner_id.id,
                    "partner_category_id": line.order_id.partner_id.category_id.ids,
                    "company_id": line.company_id.id,
                }

                if line.order_id.department_id:
                    arguments['department_id'] =  line.order_id.department_id.id

                distribution = self.env['account.analytic.distribution.model']._get_distribution(arguments)
                line.analytic_distribution = distribution or line.analytic_distribution
    
    @api.onchange('product_id')
    def _get_default_free_item_and_vendor_remark(self):
        if self.product_id and self.order_id.partner_id and self.order_id.company_id:
            product_vendor = self.env['product.supplierinfo'].search([
                ('company_id', '=', self.order_id.company_id.id), 
                ('product_tmpl_id', '=', self.product_id.product_tmpl_id.id),
                ('partner_id', '=', self.order_id.partner_id.id), 
                ('is_active', '=', True)
            ], order='sequence', limit=1)
            self.vendor_remark = product_vendor.vendor_remark if product_vendor else ''
            self.free_item = product_vendor.free_item if product_vendor else ''
     
    def _prepare_account_move_line(self, move=False):
        result = super(PurchaseOrderLine, self)._prepare_account_move_line(move)
        if self.product_id.asset_profile_id:
            result['asset_profile_id'] = self.product_id.asset_profile_id.id
        return result

    @api.onchange('product_id')
    def _compute_allow_edit_price(self):
        for line in self:
            if line.product_id and line.order_id.partner_id:
                line.allow_edit_price = True
                supplier_info = line.env['product.supplierinfo'].search([
                    ('product_tmpl_id', '=', line.product_id.product_tmpl_id.id),
                    ('partner_id', '=', line.order_id.partner_id.id)
                ], limit=1)
                if supplier_info:
                    line.allow_edit_price = line.qty_invoiced != 0 or supplier_info.allow_edit_price

    @api.model
    def fix_attachment(self):
        _logger.info(f'Start fix_attachment of {self._name}')
        records = self.sudo().search([])
        for record in records:
            for attachment_id in record.attachment_ids:
                if attachment_id.res_id == 0:
                    _logger.info(f'Correcting... {record} {attachment_id} {self._name} {record.id}')
                    attachment_id.write({'res_model': self._name, 'res_id': record.id})
        _logger.info(f'Done fix_attachment of {self._name}')
