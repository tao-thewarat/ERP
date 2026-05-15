from odoo import api, fields, models, _
import re  # Import the re module for regular expression matching
from odoo.exceptions import ValidationError


class AccountMoveSend(models.TransientModel):
    _inherit = 'account.move.send'
    
    cc_emails = fields.Char(string='Cc', help='Email addresses to send a copy of email to, separated by commas.')
    
    @api.constrains('cc_emails')
    def _check_cc_emails(self):
        if self.cc_emails:
            emails = self.cc_emails.split(',')
            for email in emails:
                if not re.match(r"[^@]+@[^@]+\.[^@]+", email.strip()):
                    raise ValidationError(_("Invalid email address: %s") % email.strip())

    # Override the _send_mail method to add the send cc email feature.
    # The origin method does not return a new_message object, 
    # so we cannot just super() it and then send the cc to cc_emails.
    # We need to copy the code from the original method and modify it to 
    # send cc emails here!
    # 
    # In the future, if the Odoo community base code return the new_message object,
    # we can just super() it and then send the cc emails here.
    @api.model
    def _send_mail(self, move, mail_template, **kwargs):
        """ Send the journal entry passed as parameter by mail. """
        partner_ids = kwargs.get('partner_ids', [])
        author_id = kwargs.pop('author_id')

        new_message = move\
            .with_context(
                no_new_invoice=True,
                mail_notify_author=author_id in partner_ids,
            ).message_post(
                message_type='comment',
                **kwargs,
                **{
                    'email_layout_xmlid': 'mail.mail_notification_layout_with_responsible_signature',
                    'email_add_signature': not mail_template,
                    'mail_auto_delete': mail_template.auto_delete,
                    'mail_server_id': mail_template.mail_server_id.id,
                    'reply_to_force_new': False,
                },
            )

        # Prevent duplicated attachments linked to the invoice.
        new_message.attachment_ids.write({
            'res_model': new_message._name,
            'res_id': new_message.id,
        })

        # Send a copy of the email to the cc_emails.
        if new_message.mail_ids and len(new_message.mail_ids) > 0:
            # Get the first previously sent email of this new_message.
            mail = new_message.mail_ids[0]
            # We will resend it to the cc_emails.
            self.env['mail.mail'].sudo().create({
                'email_from': mail.email_from,
                'email_to': self.cc_emails,
                'message_type': mail.message_type,
                'subject': mail.subject,
                'body_html': mail.body_html,
                'attachment_ids': [(6, 0, mail.attachment_ids.ids)],
                'mail_message_id': new_message.id,
                'is_notification': True,
                'references': mail.references,
                'headers': mail.headers,
                'auto_delete': True,
            }).send()
