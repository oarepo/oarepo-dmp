# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Fixtures for the OARepo RDM test application."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest
from invenio_access.permissions import system_identity
from invenio_app.factory import create_api
from invenio_communities.cli import communities as community_commands
from invenio_rdm_records.fixtures import FixturesEngine
from invenio_vocabularies.proxies import current_service as vocabularies
from oarepo_model.api import model
from oarepo_model.customizations import AddFacetGroup
from oarepo_rdm.model.presets import rdm_minimal_preset
from oarepo_rdm.oai.percolator import init_percolators

from oarepo_dmp.proxies import current_dmp

if TYPE_CHECKING:
    from collections.abc import Callable

    from flask import Flask
    from oarepo_model.model import InvenioModel

    from oarepo_dmp.services.service import CommunityDMPService


@pytest.fixture(scope="module")
def create_app(dataset_model: InvenioModel) -> Callable[..., Flask]:
    """Use Invenio's API factory so it loads the installed entry points."""
    return create_api


@pytest.fixture(scope="session")
def dataset_model() -> InvenioModel:
    """Install an ordinary model to exercise shared record searches."""
    dataset = model(
        "test_dataset",
        version="1.0.0",
        presets=[rdm_minimal_preset],
        types=[{"Metadata": {"properties": {"title": {"type": "keyword", "required": True}}}}],
        metadata_type="Metadata",
        customizations=[AddFacetGroup("default", ["metadata.title"], exists_ok=True)],
    )
    dataset.register()
    return dataset


@pytest.fixture(scope="module")
def app_config(app_config: dict[str, Any]) -> dict[str, Any]:
    """Use OARepo's local JSON schema resolver for records and vocabularies."""
    app_config.update(
        JSONSCHEMAS_HOST="localhost",
        RECORDS_REFRESOLVER_CLS="invenio_records.resolver.InvenioRefResolver",
        RECORDS_REFRESOLVER_STORE="invenio_jsonschemas.proxies.current_refresolver_store",
    )
    return app_config


@pytest.fixture
def plan_data() -> dict[str, Any]:
    """Provide a DMP with a creator and a template awaiting its own creator."""
    return {
        "community_id": str(uuid4()),
        "files": {"enabled": False},
        "metadata": {
            "title": "Data management plan",
            "description": "Retention and preservation of measurement data.",
            "creators": [{"person_or_org": {"type": "organizational", "name": "Research group"}}],
            "related_resources": [
                {
                    "template_name": "Measurement template",
                    "title": "Measurement dataset",
                    "relation_type": {"id": "template"},
                    "resource_type": {"id": "dataset"},
                    "description": "Hourly measurements.",
                    "languages": [{"id": "ces"}],
                },
            ],
        },
    }


@pytest.fixture(scope="module")
def dmp_vocabularies(database: Any, search: Any) -> FixturesEngine:
    """Load the vocabulary terms used by published DMPs in the tests."""
    vocabularies.create_type(system_identity, "relationtypes", "rlt")
    vocabularies.create_type(system_identity, "resourcetypes", "rsrct")
    vocabularies.create_type(system_identity, "languages", "lng")
    for vocabulary, term, title in (
        ("relationtypes", "cites", "Cites"),
        ("resourcetypes", "publication-datamanagementplan", "Data management plan"),
        ("resourcetypes", "dataset", "Dataset"),
        ("languages", "ces", "Czech"),
    ):
        vocabularies.create(system_identity, {"type": vocabulary, "id": term, "title": {"en": title}})

    fixtures = FixturesEngine(system_identity)
    fixtures.add_to("dmp-vocabularies")
    return fixtures


@pytest.fixture(scope="module")
def plans(appctx: Flask, dmp_vocabularies: FixturesEngine) -> CommunityDMPService:
    """Initialize the community index mappings and use the registered service."""
    result = appctx.test_cli_runner().invoke(community_commands, ["custom-fields", "init"])
    assert result.exit_code == 0, result.output
    init_percolators()
    return current_dmp.community_plans_service
