# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Exercise the data management plan schema and the RDM record lifecycle."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from unittest.mock import Mock

import pytest
from invenio_access.permissions import system_identity
from invenio_communities.proxies import current_communities
from invenio_db.uow import UnitOfWork
from invenio_rdm_records.proxies import current_rdm_records_service
from invenio_rdm_records.services.schemas.metadata import MetadataSchema
from invenio_search.utils import build_alias_name
from invenio_vocabularies.proxies import current_service as vocabularies
from marshmallow import ValidationError
from oarepo_runtime.proxies import current_runtime

from oarepo_dmp.services.schema import DataManagementPlanSchema

if TYPE_CHECKING:
    from flask import Flask
    from invenio_rdm_records.fixtures import FixturesEngine


@pytest.fixture
def dmp_service(appctx: Flask) -> Any:
    """Use the service registered by the installed Flask extension."""
    return appctx.extensions["dmp"].records_service


@pytest.fixture
def ark_provider(appctx: Flask, monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Simulate a repository requiring ARKs from its ordinary record services."""
    provider = Mock()
    provider.name = "ark"
    provider.validate.return_value = (
        False,
        [{"field": "pids.ark", "messages": ["DmpDraft does not belong to a service using ARKs"]}],
    )
    ark_config = {"providers": ["ark"], "required": True, "is_enabled": lambda _app: True}
    for config_prefix in ("RDM", "RDM_PARENT"):
        schemes_key = f"{config_prefix}_PERSISTENT_IDENTIFIERS"
        providers_key = f"{config_prefix}_PERSISTENT_IDENTIFIER_PROVIDERS"
        monkeypatch.setitem(appctx.config, schemes_key, {**appctx.config[schemes_key], "ark": ark_config})
        monkeypatch.setitem(appctx.config, providers_key, [*appctx.config[providers_key], provider])
    return provider


@pytest.mark.parametrize("empty_creators", [False, True])
def test_template_accepts_missing_creators(dmp_service: Any, plan_data: dict[str, Any], empty_creators: bool) -> None:
    """A named template can leave the dataset title and creators to the depositor."""
    template = plan_data["metadata"]["related_resources"][0]
    template.pop("title")
    if empty_creators:
        template["creators"] = []

    data, errors = dmp_service.schema.load(plan_data)

    assert not errors
    assert data["metadata"]["resource_type"] == {"id": "publication-datamanagementplan"}
    template = data["metadata"]["related_resources"][0]
    assert template["template_name"] == "Measurement template"
    assert "title" not in template
    assert not template.get("creators")


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"resource_type": {"id": "publication-article"}}, "resource_type"),
        ({"relation_type": {"id": "cites"}}, "creators"),
        ({"creators": [{}]}, "creators"),
        ({"template_name": "  "}, "template_name"),
    ],
)
def test_invalid_related_resource(
    dmp_service: Any, plan_data: dict[str, Any], changes: dict[str, Any], field: str
) -> None:
    """Report validation errors on the relevant field of a related resource."""
    plan_data["metadata"]["related_resources"][0].update(changes)

    with pytest.raises(ValidationError) as error:
        dmp_service.schema.load(plan_data)

    assert field in error.value.messages["metadata"]["related_resources"][0]


def test_plan_requires_a_template(dmp_service: Any, plan_data: dict[str, Any]) -> None:
    """A regular related resource alone does not satisfy the template requirement."""
    metadata = plan_data["metadata"]
    resource = metadata["related_resources"][0]
    resource["relation_type"] = {"id": "cites"}
    resource["creators"] = metadata["creators"]

    with pytest.raises(ValidationError) as error:
        dmp_service.schema.load(plan_data)

    assert "related_resources" in error.value.messages["metadata"]


def test_regular_related_resource_requires_title(dmp_service: Any, plan_data: dict[str, Any]) -> None:
    """The title exception only applies to dataset templates."""
    metadata = plan_data["metadata"]
    metadata["related_resources"].append(
        {"resource_type": {"id": "dataset"}, "relation_type": {"id": "cites"}, "creators": metadata["creators"]}
    )

    with pytest.raises(ValidationError) as error:
        dmp_service.schema.load(plan_data)

    assert "title" in error.value.messages["metadata"]["related_resources"][1]


def test_dataset_requires_creators(plan_data: dict[str, Any]) -> None:
    """The standard dataset metadata schema still requires a creator."""
    template = plan_data["metadata"]["related_resources"][0]
    dataset_metadata = {key: value for key, value in template.items() if key not in {"relation_type", "template_name"}}
    dataset_metadata["publication_date"] = "2026-12-10"

    with pytest.raises(ValidationError) as error:
        MetadataSchema().load(dataset_metadata)

    assert "creators" in error.value.messages


def test_published_plan_round_trip(
    db: Any,
    location: Any,
    search_clear: Any,
    dmp_service: Any,
    plan_data: dict[str, Any],
    ark_provider: Mock,
    dmp_vocabularies: FixturesEngine,
) -> None:
    """Initialize the fixture twice, then publish, read and index a DMP."""
    template_term = vocabularies.read(system_identity, ("relationtypes", "template")).data
    dmp_vocabularies.add_to("dmp-vocabularies")
    assert vocabularies.read(system_identity, ("relationtypes", "template")).data == template_term
    assert template_term["title"] == {"cs": "Šablona", "en": "Template"}
    assert vocabularies.read(system_identity, ("relationtypes", "cites")).data["title"] == {"en": "Cites"}

    community = current_communities.service.create(
        system_identity,
        {"slug": "dmp-schema-test", "metadata": {"title": "DMP test"}, "access": {"visibility": "public"}},
    )
    plan_data["community_id"] = community.id
    plan_data["is_data_management_plan"] = False
    with UnitOfWork() as uow:
        draft = dmp_service.create(system_identity, plan_data, uow=uow)
        assert not draft.errors
        assert draft.data["is_data_management_plan"] is True
        published = dmp_service.publish(system_identity, draft.id, uow=uow)
        uow.commit()
    result = dmp_service.read(system_identity, published.id)

    ark_provider.validate.assert_not_called()
    assert "ark" not in result.data["pids"]
    assert "ark" not in result.data["parent"].get("pids", {})
    assert "ark" not in dmp_service.config.pids_providers
    assert "ark" not in dmp_service.config.parent_pids_providers
    assert "ark" in current_rdm_records_service.config.pids_required
    assert result.data["community_id"] == plan_data["community_id"]
    detail = DataManagementPlanSchema().dump(result.data)
    assert detail["is_data_management_plan"] is True
    assert detail["doi"] is None
    assert detail["abstract"] == plan_data["metadata"]["description"]
    assert detail["resource_type"]["id"] == "publication-datamanagementplan"
    template = detail["related_resources"][0]
    assert template["template_name"] == "Measurement template"
    assert template["title"] == "Measurement dataset"
    assert template["relation_type"] == {"id": "template", "title": template_term["title"]}
    assert template["description"] == "Hourly measurements."
    assert template["languages"][0]["id"] == "ces"
    assert "creators" not in template

    record = current_runtime.models["dmp"].record_cls.pid.resolve(published.id)
    document = search_clear.get(index=build_alias_name(record.index._name), id=str(record.id))["_source"]
    assert document["is_data_management_plan"] is True
    assert document["community_id"] == plan_data["community_id"]
    assert document["metadata"]["related_resources"][0]["template_name"] == template["template_name"]
