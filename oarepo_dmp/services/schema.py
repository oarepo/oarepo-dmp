# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Data management plan validation and response serialization."""

from __future__ import annotations

from typing import Any

from invenio_i18n import gettext as _
from marshmallow import Schema, ValidationError, fields, pre_load, validates_schema

DMP_RESOURCE_TYPE = "publication-datamanagementplan"
TEMPLATE_RELATION_TYPE = "template"


class DMPMetadataValidation(Schema):
    """Require DMP metadata and at least one dataset template."""

    @pre_load
    def default_resource_type(self, data: Any, **_kwargs: Any) -> Any:
        """Use the standard DMP resource type when the client omits it."""
        if isinstance(data, dict):
            return {"resource_type": {"id": DMP_RESOURCE_TYPE}, **data}
        return data

    @validates_schema
    def validate_plan_metadata(self, data: dict[str, Any], **_kwargs: Any) -> None:
        """Validate the plan's type and verify it contains a template."""
        if data["resource_type"].get("id") != DMP_RESOURCE_TYPE:
            raise ValidationError(_("The resource type must be a data management plan."), field_name="resource_type")
        related_resources = data.get("related_resources")
        if related_resources is not None and not any(
            resource.get("relation_type", {}).get("id") == TEMPLATE_RELATION_TYPE
            and resource.get("resource_type", {}).get("id") == "dataset"
            for resource in related_resources
        ):
            raise ValidationError(_("At least one dataset template is required."), field_name="related_resources")


class DMPRelatedResourceValidation(Schema):
    """Validate template names and required metadata for other related resources."""

    @validates_schema
    def validate_related_resource(self, data: dict[str, Any], **_kwargs: Any) -> None:
        """Require a template name or the metadata of an ordinary related resource."""
        if "relation_type" not in data or "resource_type" not in data:
            return  # The fields together determine which creator rule applies to a partial input.
        if data["relation_type"].get("id") == TEMPLATE_RELATION_TYPE:
            if data["resource_type"].get("id") != "dataset":
                raise ValidationError(_("A template must have the dataset resource type."), field_name="resource_type")
            if not data.get("template_name", "").strip():
                raise ValidationError(_("A template name is required."), field_name="template_name")
            return

        errors = {}
        if "title" not in data:
            errors["title"] = [_("A title is required.")]
        if not data.get("creators"):
            errors["creators"] = [_("At least one creator is required.")]
        if errors:
            raise ValidationError(errors)


class DataManagementPlanSchema(Schema):
    """Project a serialized record to the community DMP response."""

    id = fields.String(dump_only=True)
    is_data_management_plan = fields.Boolean(dump_only=True)
    doi = fields.String(attribute="pids.doi.identifier", dump_default=None, dump_only=True)
    title = fields.String(attribute="metadata.title", dump_only=True)
    abstract = fields.String(attribute="metadata.description", dump_default=None, dump_only=True)
    resource_type = fields.Dict(attribute="metadata.resource_type", dump_only=True)
    related_resources = fields.List(fields.Dict(), attribute="metadata.related_resources", dump_only=True)
