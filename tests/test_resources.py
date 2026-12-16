# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Exercise the community DMP API and the ordinary record search routes."""

from __future__ import annotations

from secrets import token_urlsafe
from typing import TYPE_CHECKING, Any
from unittest.mock import patch
from uuid import uuid4

import pytest
from invenio_access.permissions import system_identity
from invenio_communities.proxies import current_communities
from invenio_oauth2server.models import Token
from invenio_rdm_records.services.pids.providers.oai import OAIPIDProvider
from invenio_search.utils import build_alias_name
from oarepo_runtime.proxies import current_runtime
from pytest_invenio.user import UserFixtureBase

from oarepo_dmp.proxies import current_dmp

if TYPE_CHECKING:
    from flask import Flask

    from oarepo_dmp.services.service import CommunityDMPService


@pytest.fixture(scope="module")
def app_config(app_config: dict[str, Any]) -> dict[str, Any]:
    """Give the API a mount prefix and enable restricted communities."""
    app_config.update(
        SITE_API_URL="https://repo.example.test/api",
        COMMUNITIES_ALLOW_RESTRICTED=True,
        RDM_USER_MODERATION_ENABLED=False,
    )
    return app_config


@pytest.fixture
def owner(appctx: Flask, db: Any) -> tuple[UserFixtureBase, dict[str, str]]:
    """Create a real account and authenticate requests using its personal token."""
    user = UserFixtureBase(email=f"dmp-owner-{uuid4().hex}@example.test", password=token_urlsafe()).create(appctx, db)
    token = Token.create_personal("DMP API test", user.user.id, scopes=["deposit:write", "deposit:actions"])
    db.session.commit()
    return user, {"Authorization": f"Bearer {token.access_token}"}


def test_community_plan_api(
    appctx: Flask,
    db: Any,
    location: Any,
    plans: CommunityDMPService,
    owner: tuple[UserFixtureBase, dict[str, str]],
    plan_data: dict[str, Any],
) -> None:
    """Publish through a community slug, then resolve the canonical list and detail."""
    user, headers = owner
    communities = current_communities.service
    community = communities.create(
        user.identity, {"slug": "api-dmp", "metadata": {"title": "DMP API"}, "access": {"visibility": "public"}}
    )
    other = communities.create(
        system_identity, {"slug": "api-other", "metadata": {"title": "Other"}, "access": {"visibility": "public"}}
    )
    client = appctx.test_client()
    collection = f"/communities/{community.id}/data-management-plans"
    assert client.get(collection).json == {"hits": {"hits": [], "total": 0}}
    assert client.post(collection, json=plan_data).status_code == 403
    assert client.post(collection, json=[], headers=headers).status_code == 400
    invalid = client.post(collection, json={"metadata": {"title": "No template"}}, headers=headers)
    assert invalid.status_code == 400
    assert "metadata.related_resources" in {error["field"] for error in invalid.json["errors"]}

    metadata = plan_data["metadata"]
    template = metadata["related_resources"][0]
    unnamed = {key: value for key, value in template.items() if key != "template_name"}
    invalid = client.post(collection, json={"metadata": {**metadata, "related_resources": [unnamed]}}, headers=headers)
    assert invalid.status_code == 400
    assert "metadata.related_resources.0.template_name" in {error["field"] for error in invalid.json["errors"]}
    assert client.get(collection).json["hits"]["total"] == 0

    metadata["related_resources"].append(
        {**template, "template_name": "Named dataset template", "creators": metadata["creators"]}
    )
    template.pop("title")
    with patch.object(OAIPIDProvider, "update", autospec=True, side_effect=OAIPIDProvider.update) as update_oai:
        created = client.post(
            "/communities/api-dmp/data-management-plans",
            json={**plan_data, "community_id": other.id, "is_data_management_plan": False},
            headers=headers,
        )
    assert created.status_code == 201, created.json
    plan = created.json
    detail = f"{collection}/{plan['id']}"
    assert created.headers["Location"] == f"{appctx.config['SITE_API_URL']}{detail}"
    assert update_oai.call_count == 1
    assert update_oai.call_args.kwargs["url"] == created.headers["Location"]
    assert plan["is_data_management_plan"] is True
    assert plan["doi"] is None
    assert plan["title"] == metadata["title"]
    assert plan["abstract"] == metadata["description"]
    assert plan["resource_type"]["id"] == "publication-datamanagementplan"
    first, second = plan["related_resources"]
    assert first["template_name"] == "Measurement template"
    assert "title" not in first
    assert first["resource_type"]["id"] == "dataset"
    assert first["relation_type"]["id"] == "template"
    assert first["languages"][0]["id"] == "ces"
    assert "creators" not in first
    assert second["template_name"] == "Named dataset template"
    assert second["title"] == "Measurement dataset"
    assert second["creators"][0]["person_or_org"]["name"] == "Research group"
    assert client.get(detail).json == plan
    assert client.get(f"{collection}?page=1&size=1").json == {"hits": {"hits": [plan], "total": 1}}
    assert client.get(f"{collection}?page=2&size=1").json == {"hits": {"hits": [], "total": 1}}
    assert client.get(f"{collection}?size=0").status_code == 400
    assert client.get(f"/communities/{other.id}/data-management-plans/{plan['id']}").status_code == 404
    assert client.get(f"{collection}/missing").status_code == 404
    assert client.get(f"/communities/{community.id}").json["custom_fields"]["data_management_plans"] == [plan["id"]]
    assert client.get(f"/dmp/{plan['id']}").status_code == 404


def test_restricted_community_api(
    appctx: Flask, db: Any, location: Any, plans: CommunityDMPService, plan_data: dict[str, Any]
) -> None:
    """The community and generic record endpoints all protect a private plan."""
    community = current_communities.service.create(
        system_identity,
        {"slug": "api-private", "metadata": {"title": "Private"}, "access": {"visibility": "restricted"}},
    )
    plan = plans.create(system_identity, community.id, plan_data)
    client = appctx.test_client()
    collection = f"/communities/{community.id}/data-management-plans"
    record = f"/records/{plan['id']}"
    for path in (collection, f"{collection}/{plan['id']}", record, f"{record}/versions", f"{record}/versions/latest"):
        response = client.get(path)
        assert response.status_code == 403, (path, response.json)
        assert "hits" not in response.json
        assert "title" not in response.json


def test_dmp_is_separate_from_rdm_search(
    appctx: Flask,
    db: Any,
    location: Any,
    search_clear: Any,
    plans: CommunityDMPService,
    owner: tuple[UserFixtureBase, dict[str, str]],
    plan_data: dict[str, Any],
) -> None:
    """Ordinary records remain in global, community, and dashboard searches after DMP publication."""
    user, headers = owner
    community = current_communities.service.create(
        user.identity, {"slug": "search-dmp", "metadata": {"title": "Search"}, "access": {"visibility": "public"}}
    )
    datasets = current_runtime.models["test_dataset"].service
    draft = datasets.create(user.identity, {"files": {"enabled": False}, "metadata": {"title": "Ordinary dataset"}})
    assert not draft.errors
    dataset = datasets.publish(user.identity, draft.id)
    dataset_record = datasets.record_cls.pid.resolve(dataset.id)
    # The minimal test model shares the search schema without installing community membership support.
    search_clear.update(
        index=build_alias_name(dataset_record.index._name),
        id=str(dataset_record.id),
        body={"doc": {"parent": {"communities": {"ids": [community.id]}}}},
        refresh=True,
    )

    client = appctx.test_client()
    paths = ("/records", f"/communities/{community.id}/records", "/user/records")
    before = {}
    for path in paths:
        response = client.get(path, headers=headers)
        assert response.status_code == 200, (path, response.json)
        assert response.json["hits"]["total"] == 1
        assert [hit["id"] for hit in response.json["hits"]["hits"]] == [dataset.id]
        before[path] = response.json.get("aggregations")
    assert before["/records"]

    plan = plans.create(user.identity, community.id, plan_data)
    records = current_dmp.records_service
    records.indexer.refresh()
    dmp_record = records.record_cls.pid.resolve(plan["id"])
    assert dataset_record.index.search_alias in current_runtime.published_indices
    assert dmp_record.index.search_alias not in current_runtime.published_indices
    assert records.draft_cls.index.search_alias not in current_runtime.draft_indices
    dmp_index = build_alias_name(dmp_record.index._name)
    assert search_clear.get(index=dmp_index, id=str(dmp_record.id))["_source"]["is_data_management_plan"] is True
    for path in paths:
        response = client.get(path, headers=headers)
        assert response.status_code == 200, (path, response.json)
        assert response.json["hits"]["total"] == 1
        assert [hit["id"] for hit in response.json["hits"]["hits"]] == [dataset.id]
        assert response.json.get("aggregations") == before[path]
