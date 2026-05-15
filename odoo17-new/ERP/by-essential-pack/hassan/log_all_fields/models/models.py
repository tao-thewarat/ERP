# -*- coding: utf-8 -*-

from odoo import api, fields, models, _, tools


class ir_model(models.Model):
    _inherit = "ir.model"

    track = fields.Boolean('track', help='Track the changes on chatter?', default=False)


class mail_thread(models.AbstractModel):
    _inherit = "mail.thread"
    @tools.ormcache('self.env.uid', 'self.env.su')
    def _track_get_fields(self):
        super(mail_thread, self)._track_get_fields()
        tracked_fields = []
        Model = self.env['ir.model']
        if Model.search([('model', '=', str(self._name))]).track:
            for name, field in self._fields.items():
                if name not in ['write_date', '__last_update', 'asset_remaining_value', 'asset_depreciated_value']:
                    tracked_fields.append(name)
        else:
            for name, field in self._fields.items():
                if getattr(field, 'track_visibility', None) or getattr(field, 'tracking', None):
                    tracked_fields.append(name)
        if tracked_fields:
            return set(self.fields_get(tracked_fields))
        return set()
