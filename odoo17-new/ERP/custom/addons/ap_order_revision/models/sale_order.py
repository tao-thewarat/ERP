# Copyright 2013 Agile Business Group sagl (<http://www.agilebg.com>)
# Copyright 2016 Serpent Consulting Services Pvt. Ltd.
# Copyright 2018 Dreambits Technologies Pvt. Ltd. (<http://dreambits.in>)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import api, fields, models
from odoo.tools.translate import _
from odoo.exceptions import  UserError,ValidationError
import dateutil.parser

class SaleOrder(models.Model):
    _inherit = "sale.order"
    _order = 'name desc, revision_number desc'

    @api.depends('state')
    def _compute_type_name(self):
        for order in self:
            order.type_name = _('Revision') if order.revision_number > 0 else _('Sale Order')

    @api.depends('current_revision_id', 'old_revision_ids')
    def _has_old_revisions(self):
        for sale_order in self:
            sale_order.has_old_revisions = False
            if sale_order.old_revision_ids:
                sale_order.has_old_revisions = True


    type_name = fields.Char(string="Type Name", compute='_compute_type_name')

    current_revision_id = fields.Many2one('sale.order',
                                          'Current revision',
                                          readonly=True,
                                          copy=False)
    
    current_state = fields.Selection(related='current_revision_id.state', string='Current State',readonly=True,index=True)


    old_revision_ids = fields.One2many('sale.order',
                                       'current_revision_id',
                                       'Old revisions',
                                       readonly=True,
                                       context={'active_test': False})
    revision_number = fields.Integer('Revision',
                                     copy=False,
                                     default=0)
    # # unrevisioned_name = fields.Char('Order Reference',
    # #                                 copy=True,
    # #                                 readonly=True)
    

    unrevisioned_name = fields.Char(compute='_compute_complete_name', store=True, readonly=False, precompute=True)
    active = fields.Boolean('Active',
                            default=True)
    lock = fields.Boolean('Locked',
                            default=False)                      
    state = fields.Selection(selection_add=[('release','Release')])

    has_old_revisions = fields.Boolean('Has old revisions',
                                       compute='_has_old_revisions')


    commitment_date = fields.Datetime('Delivery Date',
                                      states={'draft': [('readonly', False)], 'sent': [('readonly', False)], 'release': [('readonly', False)], 'sale': [('readonly', False)]},
                                      copy=True, readonly=True,
                                      help="This is the delivery date promised to the customer. "
                                           "If set, the delivery order will be scheduled based on "
                                           "this date rather than product lead times.")
    # v17
    @api.depends('name', 'revision_number')
    def _compute_complete_name(self):
        for order in self:
            if order.revision_number > 0:
                order.unrevisioned_name = '%s #%d' % (order.name, order.revision_number)
            else:
                order.unrevisioned_name = order.name


    # v17
    def _can_be_confirmed(self):
        self.ensure_one()
        return self.state in {'draft', 'sent', 'release'}




    # # # # # # _sql_constraints = [
    # # # # # #     ('revision_unique',
    # # # # # #      'unique(unrevisioned_name, revision_number, company_id)',
    # # # # # #      'Order Reference and revision must be unique per Company.'),
    # # # # # # ]

    # # # # @api.constrains('lock','state')
    # # # # def _check_locked(self):
    # # # #     for order in self:
    # # # #         if order.lock:
    # # # #             raise ValidationError(_('Order is Locked. \n  sales order gets released ,Go to Release Order #'))

    @api.returns("self", lambda value: value.id)
    def copy(self, default=None):
        if default is None:
            default = {}

        if self.type_id and self.type_id.sequence_id:
            sequence_id = self.type_id.sequence_id.next_by_id() 
            default["name"] = self.type_id.sequence_id.next_by_id()  or "New"
            # default["unrevisioned_name"] = default["name"]


        elif default.get("name", "New") == "New":
            seq = self.env["ir.sequence"]
            
            default["name"] = seq.next_by_code("sale.order") or "New"
            default["revision_number"] = 0
            # default["unrevisioned_name"] = default["name"]

        else:
            name = default.get("name", "New")
            # default['name'] = name
            # default['revision_number'] = 0
            # default['unrevisioned_name'] = name



        return super(SaleOrder, self).copy(default=default)

    # # # @api.returns("self", lambda value: value.id)
    # # # def copy(self, default=None):
    # # #     if default is None:
    # # #         default = {}

    # # #     if self.type_id:
    # # #         seq = self.env["ir.sequence"]
    # # #         # type_id = self.env["sale.order.type"].browse(default['type_id'])
    # # #         type_id = self.type_id
    # # #         default["name"] = seq.next_by_code("sale.order") or "/"
    # # #         default["unrevisioned_name"] = default["name"]


    # # #     elif default.get("name", "New") == "New":
    # # #         seq = self.env["ir.sequence"]
            
    # # #         default["name"] = seq.next_by_code("sale.order") or "/"
    # # #         default["revision_number"] = 0
    # # #         default["unrevisioned_name"] = default["name"]

    # # #     else:
    # # #         name = default.get("name", "New")
    # # #         # default['name'] = name
    # # #         # default['revision_number'] = 0
    # # #         default['unrevisioned_name'] = name
    # # #     return super(SaleOrder, self).copy(default=default)


    def copy_revision_with_context(self):
        default_data = self.default_get([])
        # new_rev_number = self.revision_number + 1
        max_number = self.old_revision_ids.mapped('revision_number')
        max_number = max_number and max(self.old_revision_ids.mapped('current_revision_id.revision_number')) or 0
        new_rev_number = max_number + 1

        # self.product_bundle_value_ids = order_lines
        default_data.update({
            'revision_number': new_rev_number,
            'validity_date': self.validity_date,
            'unrevisioned_name': self.unrevisioned_name,
            # 'name': '%s-%02d' % (self.unrevisioned_name, new_rev_number),
            'project_id' : self.project_id.id or False,
            'old_revision_ids': [(4, self.id, False)],
            # # 'state' : 'release'
        })
        new_revision = self.copy(default_data)
        # new_revision.name = '%s-%02d' % (self.name, new_rev_number)
        new_revision.name = '%s' % (self.name,)
        new_revision.revision_number = new_rev_number

        self.old_revision_ids.write({
            'current_revision_id': new_revision.id,
        })
        self.write({'active': True,
                    'lock': True,
                    'state': 'cancel',
                    'current_revision_id': new_revision.id,
                    })

        return new_revision

    def copy_release_with_context(self):
        default_data = self.default_get([])
        new_rev_number = self.revision_number 
        # max_number = self.old_revision_ids.mapped('revision_number')
        # max_number = max_number and max(self.old_revision_ids.mapped('current_revision_id.revision_number')) or 0
        # new_rev_number = max_number + 1

        # self.product_bundle_value_ids = order_lines
        default_data.update({
            'revision_number': new_rev_number,
            'unrevisioned_name': self.unrevisioned_name,
            'name': '%s' % (self.unrevisioned_name),
            'project_id' : self.project_id.id or False,
            'old_revision_ids': [(4, self.id, False)],
            'state' : 'release'
        })
        new_revision = self.copy(default_data)
        # new_revision.name = '%s-%02d' % (self.name, new_rev_number)
        # Replace 'QO' at the beginning of self.name with 'SO'
        # # # # # if self.name.startswith('QO'):
        # # # # #     new_revision.name = 'SO' + self.name[2:]  # Remove 'QO' and add 'SO'
        # # # # # else:
        # # # # #     new_revision.name = self.name  # Keep the name unchanged if it doesn't start with 'QO'

        new_revision.revision_number = new_rev_number
        # # order = self.mapped('old_revision_ids')
        for order in self:
            order.old_revision_ids.write({
                'current_revision_id': new_revision.id,
            })
            order.write({'active': True,
                        'lock': True,
                        'state': 'sent',
                        'current_revision_id': new_revision.id,
                        })

        return new_revision


    def action_quotation_sent(self):
        if self.filtered(lambda so: so.state != 'draft'):
            raise UserError(_('Only draft orders can be marked as sent directly.'))
        for order in self:
            order.message_subscribe(partner_ids=order.partner_id.ids)
        # self.write({'state': 'sent'})


    @api.model
    def create(self, values):
        if 'unrevisioned_name' not in values:
            # # if values.get('name', '/') == '/':
            # #     seq = self.env['ir.sequence']
            # #     values['name'] = seq.next_by_code('sale.order') or '/'
            values['unrevisioned_name'] = values.get('name', '/')
        return super(SaleOrder, self).create(values)


    # def write(self, vals):
    #     res = super(SaleOrder, self).write(vals)

    #     if self.state == 'draft':
    #         self.update_flow(self)     

    #     return res

    def create_revision(self):

        revision_ids = []
        # Looping over sale order records
        
        for sale_order_rec in self:
            # Calling  Copy method
            copied_sale_rec = sale_order_rec.copy_revision_with_context()
            copied_sale_rec.update_infomation()
            # self.create_project(copied_sale_rec)


            msg = _('New Release created: %s') % copied_sale_rec.name
            copied_sale_rec.message_post(body=msg)
            sale_order_rec.message_post(body=msg)
            revision_ids.append(copied_sale_rec.id)
            # copied_sale_rec._add_order_line()  #---โยกไปที่ขั้นตอน confirm 

        action = {
            'type': 'ir.actions.act_window',
            'name': _('New Revisions'),
            'res_model': 'sale.order',
            'domain': "[('id', 'in', %s)]" % revision_ids,
            'auto_search': True,
            'views': [
                (self.env.ref('sale.view_quotation_tree').id, 'tree'),
                (self.env.ref('sale.view_order_form').id, 'form')],
            'target': 'current',
            'nodestroy': True,
        }
        return action


    def create_release(self):
    
        revision_ids = []
        for sale_order_rec in self:
            # Calling  Copy method
            copied_sale_rec = sale_order_rec.copy_release_with_context()
            copied_sale_rec.update_infomation()
            # # self.create_project(copied_sale_rec)
            type_id = copied_sale_rec.type_id or False
            if type_id and type_id.sale_sequence_id:
                sequence_id = type_id.sale_sequence_id or False
                if sequence_id:
                    # seq_date = dateutil.parser.parse(copied_sale_rec.date_order).date()
                    name = sequence_id.with_context(ir_sequence_date=copied_sale_rec.validity_date).next_by_id()  
                    copied_sale_rec.name = name

            msg = _('Release: %s') % copied_sale_rec.name
            copied_sale_rec.message_post(body=msg)
            sale_order_rec.message_post(body=msg)
            revision_ids.append(copied_sale_rec.id)
            # copied_sale_rec._add_order_line()  #---โยกไปที่ขั้นตอน confirm 

        action = {
            'type': 'ir.actions.act_window',
            'name': _(msg),
            'res_model': 'sale.order',
            'domain': "[('id', 'in', %s)]" % revision_ids,
            'auto_search': True,
            'views': [
                (self.env.ref('sale.view_quotation_tree').id, 'tree'),
                (self.env.ref('sale.view_order_form').id, 'form')],
            'target': 'current',
            'nodestroy': True,
        }
        return action




    def update_infomation(self):
        try:

            for l in self.order_line:
                name = '%s ' % (l.product_id.name or '')
                l.update({'name': name})

        except Exception as e:
            pass
        return True
