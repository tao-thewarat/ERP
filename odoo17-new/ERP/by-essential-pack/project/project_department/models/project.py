# © 2014 Joël Grand-Guillaume (Camptocamp)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
from odoo import fields, models


class ProjectTask(models.Model):
    _inherit = "project.task"

    project_department_id = fields.Many2one(
        related="project_id.department_id",
        string="Project Department",
        store=True,
    )


class ProjectProject(models.Model):
    _inherit = "project.project"

    department_id = fields.Many2one(
        comodel_name="hr.department", string="Project Department"
    )
    owner_id = fields.Many2one('res.users', string='Project Owner', default=lambda self: self.env.user, tracking=True)
    create_uid = fields.Many2one('res.users', 'Saved by', index=True, readonly=True, default=lambda self: self.env.user)