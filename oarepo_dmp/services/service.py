# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Manage a community's published data management plans."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

from invenio_communities.errors import CommunityDeletedError
from invenio_db import db
from invenio_i18n import gettext as _
from invenio_pidstore.errors import PIDDoesNotExistError, ResolverError
from invenio_rdm_records.services.errors import RecordDeletedException, ValidationErrorWithMessageAsList
from invenio_records_resources.services.errors import RecordPermissionDeniedError
from invenio_records_resources.services.uow import RecordCommitOp, unit_of_work
from marshmallow import ValidationError
from sqlalchemy.orm.exc import NoResultFound

from ..communities import DMP_IDS_FIELD
from .schema import DataManagementPlanSchema

if TYPE_CHECKING:
    from collections.abc import Sequence

    from flask_principal import Identity
    from invenio_communities.communities.records.api import Community
    from invenio_communities.communities.services import CommunityService
    from invenio_db.uow import UnitOfWork
    from invenio_rdm_records.services.services import RDMRecordService
    from invenio_records_resources.services.records.results import RecordItem


class CommunityDMPService:
    """Publish, resolve and remove plans in the scope of one community."""

    def __init__(self, communities: CommunityService, records: RDMRecordService) -> None:
        """Use the configured Invenio community and DMP record services."""
        self._communities = communities
        self._records = records

    @unit_of_work()
    def create(
        self, identity: Identity, community_id: str, data: dict[str, Any], *, uow: UnitOfWork | None = None
    ) -> dict[str, Any]:
        """Publish a plan and add its ID to the community in one transaction."""
        uow = cast("UnitOfWork", uow)
        community = self._community_for_update(identity, community_id)
        payload = {"files": {"enabled": False}, **data, "community_id": str(community.id)}
        draft = self._records.create(identity, payload, uow=uow)
        if draft.errors:
            raise ValidationErrorWithMessageAsList(message=draft.errors)
        plan = self._records.publish(identity, draft.id, uow=uow)
        self._add_plan_id(community, plan.id, uow)
        return DataManagementPlanSchema().dump(self._read_plan(identity, str(community.id), plan.id).data)

    @unit_of_work()
    def link_existing(
        self, identity: Identity, community_id: str, dmp_id: str, *, uow: UnitOfWork | None = None
    ) -> None:
        """Register a plan that already belongs to this community."""
        uow = cast("UnitOfWork", uow)
        community = self._community_for_update(identity, community_id)
        plan = self._read_plan(identity, str(community.id), dmp_id)
        self._add_plan_id(community, plan.id, uow)

    def read(self, identity: Identity, community_id: str, dmp_id: str) -> dict[str, Any]:
        """Read a visible plan registered in the given community."""
        community = self._communities.read(identity, community_id)
        custom_fields = community.data.get("custom_fields") or {}
        if dmp_id not in (custom_fields.get(DMP_IDS_FIELD) or []):
            raise PIDDoesNotExistError("dmp", dmp_id)
        return DataManagementPlanSchema().dump(self._read_plan(identity, community.id, dmp_id).data)

    def list(self, identity: Identity, community_id: str, *, page: int = 1, size: int = 25) -> dict[str, Any]:
        """Count visible plans and return the requested page in registration order."""
        if page < 1:
            raise ValidationError(_("Page must be greater than zero."), field_name="page")
        if size < 1:
            raise ValidationError(_("Page size must be greater than zero."), field_name="size")

        community = self._communities.read(identity, community_id)
        custom_fields = community.data.get("custom_fields") or {}
        plan_ids = custom_fields.get(DMP_IDS_FIELD) or []
        visible_plans = []
        for dmp_id in dict.fromkeys(plan_ids):
            try:
                plan = self._read_plan(identity, community.id, dmp_id)
            except PIDDoesNotExistError:
                continue
            visible_plans.append(plan.data)

        start = (page - 1) * size
        hits = DataManagementPlanSchema(many=True).dump(visible_plans[start : start + size])
        return {"hits": {"hits": hits, "total": len(visible_plans)}}

    @unit_of_work()
    def delete(
        self, identity: Identity, community_id: str, dmp_id: str, data: dict[str, Any], *, uow: UnitOfWork | None = None
    ) -> None:
        """Delete a registered plan and remove its community link in one transaction."""
        uow = cast("UnitOfWork", uow)
        community = self._community_for_update(identity, community_id)
        plan_ids = (community.custom_fields or {}).get(DMP_IDS_FIELD) or []
        if dmp_id not in plan_ids:
            raise PIDDoesNotExistError("dmp", dmp_id)
        self._read_plan(identity, str(community.id), dmp_id)
        self._records.delete_record(identity, dmp_id, data, uow=uow)
        self._store_plan_ids(community, [plan_id for plan_id in plan_ids if plan_id != dmp_id], uow)

    def _read_plan(self, identity: Identity, community_id: str, dmp_id: str) -> RecordItem:
        try:
            plan = self._records.read(identity, dmp_id)
        except (
            PIDDoesNotExistError,
            ResolverError,
            NoResultFound,
            RecordDeletedException,
            RecordPermissionDeniedError,
        ) as error:
            raise PIDDoesNotExistError("dmp", dmp_id) from error

        plan_data = plan.data
        if plan_data.get("is_data_management_plan") is not True or plan_data.get("community_id") != community_id:
            raise PIDDoesNotExistError("dmp", dmp_id)
        return plan

    def _community_for_update(self, identity: Identity, community_id: str) -> Community:
        record_cls = self._communities.record_cls
        community = record_cls.pid.resolve(community_id)
        self._communities.require_permission(identity, "update", record=community)
        # Refresh after taking the lock to see plans committed by another writer.
        db.session.refresh(community.model, with_for_update=True)
        community = cast("Community", record_cls.get_record(str(community.id)))
        if community.deletion_status.is_deleted:
            raise CommunityDeletedError(community)
        self._communities.require_permission(identity, "update", record=community)
        return community

    def _add_plan_id(self, community: Community, dmp_id: str, uow: UnitOfWork) -> None:
        plan_ids = (community.custom_fields or {}).get(DMP_IDS_FIELD) or []
        if dmp_id not in plan_ids:
            self._store_plan_ids(community, [*plan_ids, dmp_id], uow)

    def _store_plan_ids(self, community: Community, plan_ids: Sequence[str], uow: UnitOfWork) -> None:
        community["custom_fields"] = {**(community.custom_fields or {}), DMP_IDS_FIELD: list(plan_ids)}
        uow.register(RecordCommitOp(community, indexer=self._communities.indexer))
