# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Fixtures for the OARepo RDM test application."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest
from invenio_access.permissions import system_identity
from invenio_app.factory import create_api
from invenio_rdm_records.fixtures import FixturesEngine
from invenio_vocabularies.proxies import current_service as vocabularies

if TYPE_CHECKING:
    from collections.abc import Callable

    from flask import Flask


@pytest.fixture(scope="module")
def create_app() -> Callable[..., Flask]:
    """Use Invenio's API factory so it loads the installed entry points."""
    return create_api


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
