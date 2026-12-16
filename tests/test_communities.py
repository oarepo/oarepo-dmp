# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Exercise the community-scoped lifecycle and permissions of DMPs."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock
from uuid import uuid4

import pytest
from flask_principal import AnonymousIdentity, Identity, UserNeed
from invenio_access.permissions import any_user, authenticated_user, system_identity
from invenio_accounts.proxies import current_datastore
from invenio_communities.proxies import current_communities
from invenio_db import db as database_session
from invenio_db.uow import UnitOfWork
from invenio_pidstore.errors import PIDDoesNotExistError
from invenio_rdm_records.proxies import current_rdm_records_service
from invenio_records_resources.services.custom_fields import KeywordCF
from invenio_records_resources.services.errors import PermissionDeniedError, RecordPermissionDeniedError

from oarepo_dmp.communities import DMP_IDS_FIELD
from oarepo_dmp.proxies import current_dmp

if TYPE_CHECKING:
    from flask import Flask

    from oarepo_dmp.services.service import CommunityDMPService


@pytest.fixture(scope="module")
def app_config(app_config: dict[str, Any]) -> dict[str, Any]:
    """Enable the access options exercised by the tests and add an instance field."""
    app_config.update(
        COMMUNITIES_CUSTOM_FIELDS=[KeywordCF("project_code")],
        COMMUNITIES_ALLOW_RESTRICTED=True,
        RDM_ALLOW_RESTRICTED_RECORDS=True,
        RDM_USER_MODERATION_ENABLED=False,
    )
    return app_config


def _community_data(slug: str, *, visibility: str = "public") -> dict[str, Any]:
    return {"slug": slug, "metadata": {"title": slug}, "access": {"visibility": visibility}}


def _guest() -> AnonymousIdentity:
    identity = AnonymousIdentity()
    identity.provides.add(any_user)
    return identity


def test_community_plan_lifecycle(
    db: Any, location: Any, plans: CommunityDMPService, plan_data: dict[str, Any]
) -> None:
    """Let a community owner create a plan and protect its link during edits."""
    user = current_datastore.create_user(email="dmp-owner@example.test", active=True)
    database_session.session.flush()
    owner = Identity(user.id)
    owner.user = user
    owner.provides.update({UserNeed(user.id), any_user, authenticated_user})

    communities = current_communities.service
    data = _community_data("dmp-lifecycle")
    community = communities.create(
        owner, {**data, "custom_fields": {"project_code": "initial", DMP_IDS_FIELD: ["injected"]}}
    )
    assert community.data["custom_fields"] == {"project_code": "initial"}
    assert plans.list(owner, community.id) == {"hits": {"hits": [], "total": 0}}
    with pytest.raises(PermissionDeniedError):
        plans.create(_guest(), community.id, plan_data)

    plan = plans.create(owner, community.id, plan_data)
    expected_fields = {"project_code": "initial", DMP_IDS_FIELD: [plan["id"]]}
    assert communities.read(owner, community.id).data["custom_fields"] == expected_fields
    assert plans.read(owner, community.id, plan["id"]) == plan

    # Community replacement requests may omit the managed field or echo modified values.
    for custom_fields in ({"project_code": "updated"}, {"project_code": "updated", DMP_IDS_FIELD: []}):
        updated = communities.update(owner, community.id, {**data, "custom_fields": custom_fields})
        assert updated.data["custom_fields"] == {"project_code": "updated", DMP_IDS_FIELD: [plan["id"]]}

    plans.delete(system_identity, community.id, plan["id"], {})
    assert communities.read(owner, community.id).data["custom_fields"] == {"project_code": "updated", DMP_IDS_FIELD: []}
    with pytest.raises(PIDDoesNotExistError):
        plans.read(owner, community.id, plan["id"])


def test_plan_visibility_and_existing_links(
    db: Any, location: Any, appctx: Flask, plans: CommunityDMPService, plan_data: dict[str, Any]
) -> None:
    """Resolve older plans and filter stale, cross-community and inaccessible IDs before paging."""
    communities = current_communities.service
    public = communities.create(system_identity, _community_data("dmp-public"))
    private = communities.create(system_identity, _community_data("dmp-private", visibility="restricted"))

    # This is how a plan could have been created before the community service was introduced.
    records = current_dmp.records_service
    with UnitOfWork() as uow:
        draft = records.create(system_identity, {**plan_data, "community_id": public.id}, uow=uow)
        assert not draft.errors
        existing = records.publish(system_identity, draft.id, uow=uow)
        uow.commit()
    # Reproduce the stored metadata of a plan published before templates had names.
    legacy = records.record_cls.pid.resolve(existing.id)
    template = legacy["metadata"]["related_resources"][0]
    legacy["metadata"] = {
        **legacy["metadata"],
        "related_resources": [{key: value for key, value in template.items() if key != "template_name"}],
    }
    legacy.commit()
    database_session.session.commit()

    with pytest.raises(PIDDoesNotExistError):
        plans.read(system_identity, public.id, existing.id)
    with pytest.raises(PIDDoesNotExistError):
        plans.link_existing(system_identity, private.id, existing.id)
    plans.link_existing(system_identity, public.id, existing.id)
    plans.link_existing(system_identity, public.id, existing.id)
    assert communities.read(system_identity, public.id).data["custom_fields"][DMP_IDS_FIELD] == [existing.id]
    response = appctx.test_client().get(f"/communities/{public.id}/data-management-plans/{existing.id}")
    assert response.status_code == 200
    existing_template = response.json["related_resources"][0]
    assert existing_template["title"] == "Measurement dataset"
    assert "template_name" not in existing_template

    restricted_plan = plans.create(
        system_identity, public.id, {**plan_data, "access": {"record": "restricted", "files": "restricted"}}
    )
    response = appctx.test_client().get(f"/communities/{public.id}")
    assert response.status_code == 200
    assert response.json["custom_fields"][DMP_IDS_FIELD] == [existing.id, restricted_plan["id"]]

    other_plan = plans.create(system_identity, private.id, plan_data)

    public_record = communities.record_cls.pid.resolve(public.id)
    public_record.custom_fields = {
        DMP_IDS_FIELD: ["missing-plan", other_plan["id"], restricted_plan["id"], existing.id, existing.id],
    }
    public_record.commit()
    database_session.session.commit()

    guest = _guest()
    result = plans.list(guest, public.id, size=1)
    assert result["hits"]["total"] == 1
    assert [plan["id"] for plan in result["hits"]["hits"]] == [existing.id]
    assert plans.list(guest, public.id, page=2, size=1) == {"hits": {"hits": [], "total": 1}}
    with pytest.raises(PIDDoesNotExistError):
        plans.read(guest, public.id, restricted_plan["id"])
    with pytest.raises(PIDDoesNotExistError):
        plans.read(system_identity, public.id, other_plan["id"])
    with pytest.raises(RecordPermissionDeniedError):
        plans.list(guest, private.id)
    with pytest.raises(RecordPermissionDeniedError):
        plans.read(guest, private.id, other_plan["id"])
    with pytest.raises(RecordPermissionDeniedError):
        current_rdm_records_service.read(guest, other_plan["id"])


def test_community_plan_rolls_back_on_community_write_error(
    db: Any, location: Any, plans: CommunityDMPService, plan_data: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Roll back the published record and its draft if saving the link fails."""
    communities = current_communities.service
    community = communities.create(system_identity, _community_data("dmp-rollback"))
    records = current_dmp.records_service
    with monkeypatch.context() as patches:
        patches.setattr(communities.record_cls, "commit", Mock(side_effect=RuntimeError("community write failed")))
        with pytest.raises(RuntimeError, match="community write failed"):
            plans.create(system_identity, community.id, plan_data)

    assert records.record_cls.model_cls.query.count() == 0
    assert records.draft_cls.model_cls.query.count() == 0
    assert plans.list(system_identity, community.id) == {"hits": {"hits": [], "total": 0}}


def test_concurrent_creates_keep_both_links(
    database: Any, location: Any, appctx: Flask, plans: CommunityDMPService, plan_data: dict[str, Any]
) -> None:
    """Preserve both links when two transactions create plans for the same community."""
    community_id = current_communities.service.create(
        system_identity, _community_data(f"dmp-concurrent-{uuid4().hex[:8]}")
    ).id
    barrier = Barrier(2)

    def create_plan() -> str:
        with appctx.app_context():
            barrier.wait(timeout=10)
            return plans.create(system_identity, community_id, plan_data)["id"]

    with ThreadPoolExecutor(max_workers=2) as workers:
        creations = [workers.submit(create_plan) for _ in range(2)]
        plan_ids = {creation.result(timeout=30) for creation in creations}

    database_session.session.expire_all()
    community = current_communities.service.read(system_identity, community_id)
    assert len(plan_ids) == 2
    assert set(community.data["custom_fields"][DMP_IDS_FIELD]) == plan_ids
