# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Configure the community field managed by the DMP service."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, override

from invenio_communities.communities.services.components import DefaultCommunityComponents
from invenio_records_resources.services.custom_fields import KeywordCF
from invenio_records_resources.services.records.components import ServiceComponent

if TYPE_CHECKING:
    from flask import Flask
    from flask_principal import Identity

DMP_IDS_FIELD = "data_management_plans"


class PreserveDMPField(ServiceComponent):
    """Preserve the stored DMP links during ordinary community writes."""

    @override
    def create(self, identity: Identity, **kwargs: Any) -> None:
        """Discard links submitted as part of community creation."""
        kwargs["data"].get("custom_fields", {}).pop(DMP_IDS_FIELD, None)

    @override
    def update(self, identity: Identity, **kwargs: Any) -> None:
        """Supply the current links to the community custom fields component."""
        custom_fields = kwargs["data"].setdefault("custom_fields", {})
        stored_fields = kwargs["record"].custom_fields or {}
        if DMP_IDS_FIELD in stored_fields:
            custom_fields[DMP_IDS_FIELD] = stored_fields[DMP_IDS_FIELD]
        else:
            custom_fields.pop(DMP_IDS_FIELD, None)


def configure_communities(app: Flask) -> None:
    """Add the managed list and protect it before community components persist data."""
    fields = app.config.get("COMMUNITIES_CUSTOM_FIELDS", ())
    if not any(field.name == DMP_IDS_FIELD for field in fields):
        app.config["COMMUNITIES_CUSTOM_FIELDS"] = [*fields, KeywordCF(name=DMP_IDS_FIELD, multiple=True)]

    components = app.config.get("COMMUNITIES_SERVICE_COMPONENTS", DefaultCommunityComponents)
    if PreserveDMPField not in components:
        app.config["COMMUNITIES_SERVICE_COMPONENTS"] = [PreserveDMPField, *components]
