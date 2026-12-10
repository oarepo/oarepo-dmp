# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Add DMP vocabulary entries through the OARepo fixtures command."""

from __future__ import annotations

from pathlib import Path
from typing import Any, override

import click
from invenio_access.permissions import system_identity
from invenio_db import db
from invenio_pidstore.errors import PIDDoesNotExistError
from invenio_rdm_records.fixtures.fixture import FixtureMixin
from invenio_vocabularies.proxies import current_service
from invenio_vocabularies.records.models import VocabularyType


class DMPVocabularyFixture(FixtureMixin):
    """Add packaged relation types while preserving existing vocabulary entries."""

    def __init__(self, search_paths: list[Path], filename: str) -> None:
        """Use the installed fixture as a fallback for instance data."""
        super().__init__([*search_paths, Path(__file__).with_name("data")], filename)

    @override
    def load(self) -> None:
        """Load the DMP terms after initialization of the base RDM vocabulary."""
        if db.session.get(VocabularyType, "relationtypes") is None:
            raise click.ClickException("Initialize the relationtypes vocabulary before loading dmp-vocabularies.")
        super().load()

    def create(self, entry: dict[str, Any]) -> None:
        """Create the term if the instance has no entry with the same ID."""
        try:
            current_service.read(system_identity, ("relationtypes", entry["id"]))
        except PIDDoesNotExistError:
            current_service.create(system_identity, {**entry, "type": "relationtypes"})
