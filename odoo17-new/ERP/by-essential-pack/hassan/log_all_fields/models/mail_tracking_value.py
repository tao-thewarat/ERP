import logging
from datetime import datetime
from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class MailTracking(models.Model):
    _inherit = 'mail.tracking.value'

    @api.depends('mail_message_id', 'field_id')
    def _compute_field_groups(self):
        for tracking in self:
            field = None
            if tracking.field_id:
                model = self.env[tracking.field_id.model]
                field = model._fields.get(tracking.field_id.name)
            tracking.field_groups = field.groups if field else 'base.group_system'

    @api.model
    def _create_tracking_values(self, initial_value, new_value, col_name, col_info, record):
        field = self.env['ir.model.fields']._get(record._name, col_name)
        if not field:
            raise ValueError(f'Unknown field {col_name} on model {record._name}')

        values = {'field_id': field.id}

        try:
            values = super()._create_tracking_values(
                initial_value, new_value, col_name, col_info, record)
        except Exception as e:
            _logger.warning(f'{e}')
        return values
