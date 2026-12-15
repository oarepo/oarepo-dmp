# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Persist the owning community through the RDM draft lifecycle."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, override

from invenio_communities.errors import CommunityDeletedError
from invenio_communities.proxies import current_communities
from invenio_drafts_resources.services.records.components import ServiceComponent
from invenio_i18n import gettext as _
from invenio_pidstore.errors import PIDDoesNotExistError, ResolverError
from invenio_records_resources.services.errors import RecordPermissionDeniedError
from marshmallow import ValidationError
from sqlalchemy.orm.exc import NoResultFound

if TYPE_CHECKING:
    from flask_principal import Identity
    from invenio_records_resources.records.api import Record


class DMPCommunityComponent(ServiceComponent):
    """Store the canonical ID of the community to which the plan belongs."""

    @override
    def read(self, identity: Identity, **kwargs: Any) -> None:
        """Require access to the owning community even for a direct record read."""
        record = kwargs["record"]
        community_id = record.get("community_id")
        if not community_id:
            raise RecordPermissionDeniedError(action_name="read", record=record)
        try:
            current_communities.service.read(identity, community_id)
        except (
            CommunityDeletedError,
            PIDDoesNotExistError,
            ResolverError,
            NoResultFound,
            RecordPermissionDeniedError,
        ) as error:
            raise RecordPermissionDeniedError(action_name="read", record=record) from error

    @override
    def create(
        self,
        identity: Identity,
        data: dict[str, Any] | None = None,
        record: Record | None = None,
        errors: list[dict[str, Any]] | None = None,
        **_kwargs: Any,
    ) -> None:
        """Set the community on the draft and preserve it on later updates."""
        if record is not None and data and "community_id" in data:
            community_id = data["community_id"]
            if record.get("community_id", community_id) != community_id:
                raise ValidationError(
                    _("The plan already belongs to a different community."), field_name="community_id"
                )
            record["community_id"] = community_id

    update_draft = create

    @override
    def publish(
        self, identity: Identity, draft: Record | None = None, record: Record | None = None, **_kwargs: Any
    ) -> None:
        """Copy the owning community from the draft to the record."""
        if draft is not None and record is not None:
            record["community_id"] = draft["community_id"]

    @override
    def edit(
        self, identity: Identity, draft: Record | None = None, record: Record | None = None, **_kwargs: Any
    ) -> None:
        """Copy a published plan's owning community into its draft."""
        if draft is not None and record is not None and "community_id" in record:
            draft["community_id"] = record["community_id"]

    new_version = edit
