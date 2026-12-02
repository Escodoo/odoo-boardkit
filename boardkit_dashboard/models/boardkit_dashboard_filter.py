# Copyright 2026 - TODAY, Marcel Savegnago <marcel.savegnago@escodoo.com.br>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command, _, api, fields, models
from odoo.exceptions import ValidationError

from .boardkit_dashboard_item import ITEM_MODEL_DOMAIN


class BoardkitDashboardFilter(models.Model):
    _name = "boardkit.dashboard.filter"
    _description = "Boardkit Dashboard Predefined Filter"
    _order = "sequence, id"

    name = fields.Char(string="Filter Label", required=True, translate=True)
    sequence = fields.Integer(default=10)
    dashboard_id = fields.Many2one(
        comodel_name="boardkit.dashboard",
        required=True,
        ondelete="cascade",
        index=True,
    )
    model_domain_ids = fields.One2many(
        comodel_name="boardkit.dashboard.filter.domain",
        inverse_name="filter_id",
        string="Model Domains",
        copy=True,
    )
    model_ids = fields.Many2many(
        comodel_name="ir.model", string="Models", compute="_compute_model_ids"
    )
    default_enabled = fields.Boolean(
        string="Enabled by Default",
        help="Apply this filter automatically when the dashboard is opened.",
    )

    @api.depends("model_domain_ids.model_id")
    def _compute_model_ids(self):
        for dashboard_filter in self:
            dashboard_filter.model_ids = dashboard_filter.model_domain_ids.model_id

    @api.model_create_multi
    def create(self, vals_list):
        filters = super().create(vals_list)
        filters._check_model_domains()
        return filters

    @api.constrains("model_domain_ids")
    def _check_model_domains(self):
        if any(not dashboard_filter.model_domain_ids for dashboard_filter in self):
            raise ValidationError(_("Add at least one model to the filter."))

    def _get_config(self):
        self.ensure_one()
        return {
            "id": self.id,
            "name": self.name,
            "model": self.model_ids.model if len(self.model_ids) == 1 else False,
            "model_label": ", ".join(self.model_ids.mapped("name")),
            "default_enabled": self.default_enabled,
        }

    def _export_config(self):
        self.ensure_one()
        domains = [
            {"model": line.model_name, "domain": line.domain}
            for line in self.model_domain_ids
        ]
        return {
            "name": self.name,
            "sequence": self.sequence,
            "default_enabled": self.default_enabled,
            **(domains[0] if len(domains) == 1 else {"model_domains": domains}),
        }

    @api.model
    def _import_config(self, dashboard, filters):
        values = []
        for config in filters:
            domains = config.get("model_domains", [config])
            commands = []
            for domain in domains:
                model = self.env["ir.model"]._get(domain.get("model") or "")
                if model:
                    commands.append(
                        Command.create(
                            {
                                "model_id": model.id,
                                "domain": domain.get("domain") or "[]",
                            }
                        )
                    )
            if commands:
                values.append(
                    {
                        "dashboard_id": dashboard.id,
                        "name": config.get("name") or _("Filter"),
                        "sequence": config.get("sequence", 10),
                        "model_domain_ids": commands,
                        "default_enabled": config.get("default_enabled", False),
                    }
                )
        return self.create(values)


class BoardkitDashboardFilterDomain(models.Model):
    _name = "boardkit.dashboard.filter.domain"
    _description = "Boardkit Dashboard Predefined Filter Domain"

    filter_id = fields.Many2one(
        comodel_name="boardkit.dashboard.filter",
        required=True,
        ondelete="cascade",
    )
    model_id = fields.Many2one(
        comodel_name="ir.model",
        string="Model",
        required=True,
        ondelete="cascade",
        domain=ITEM_MODEL_DOMAIN,
        help="The filter is applied to every dashboard item based on this model.",
    )
    model_name = fields.Char(related="model_id.model", string="Model Name")
    domain = fields.Char(required=True, default="[]")

    _sql_constraints = [
        (
            "filter_model_uniq",
            "unique(filter_id, model_id)",
            "Each model can only appear once on a predefined filter.",
        ),
    ]

    @api.constrains("domain", "model_id")
    def _check_domain(self):
        for rec in self:
            try:
                rec.filter_id.dashboard_id._eval_domain(rec.domain, rec.model_name)
            except Exception as error:
                raise ValidationError(
                    _(
                        "Invalid domain on filter %(name)s for %(model)s: %(error)s",
                        name=rec.filter_id.name,
                        model=rec.model_id.name,
                        error=error,
                    )
                ) from error
