# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Build and register the data management plan record model."""

from __future__ import annotations

from oarepo_model.api import model
from oarepo_model.customizations import AddEntryPoint
from oarepo_rdm.model.presets import rdm_minimal_preset

dmp_model = model(
    "dmp",
    description="Data management plans",
    version="1.0.0",
    presets=[rdm_minimal_preset],
    metadata_type="RDMMinimalMetadata",
    configuration={"records_alias_enabled": False},
    customizations=[
        # The installed package supplies its own extension and community API blueprint.
        AddEntryPoint("invenio_base.apps", "dmp", None),
        AddEntryPoint("invenio_base.api_apps", "dmp", None),
        AddEntryPoint("invenio_base.blueprints", "dmp", None),
        AddEntryPoint("invenio_base.api_blueprints", "dmp", None),
        AddEntryPoint("invenio_base.api_blueprints", "dmp_files", None),
        AddEntryPoint("invenio_base.api_blueprints", "dmp_draft_files", None),
        AddEntryPoint("invenio_base.api_blueprints", "dmp_media_files", None),
        AddEntryPoint("invenio_base.api_blueprints", "dmp_draft_media_files", None),
    ],
)

# Make the generated database, schema and index entry points visible before Invenio loads extensions.
dmp_model.register()
