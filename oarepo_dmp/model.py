# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Build and register the data management plan record model."""

from __future__ import annotations

from invenio_records.systemfields import ConstantField
from oarepo_model import from_yaml
from oarepo_model.api import model
from oarepo_model.customizations import AddClassField, AddEntryPoint, AddServiceComponent, PrependMixin
from oarepo_rdm.model.presets import rdm_minimal_preset

from .services.components import DMPCommunityComponent
from .services.config import DMP_DETAIL_LINK, DMPPIDProviders, RequiredDMPPIDs
from .services.permissions import DMPCommunityPermissions

dmp_model = model(
    "dmp",
    description="Data management plans",
    version="1.0.0",
    presets=[rdm_minimal_preset],
    types=[from_yaml("models/dmp.yaml", __file__)],
    metadata_type="DMPMetadata",
    record_type="DMPRecord",
    configuration={"records_alias_enabled": False},
    customizations=[
        AddClassField("Record", "is_data_management_plan", ConstantField(value=True)),
        AddClassField("Draft", "is_data_management_plan", ConstantField(value=True)),
        AddServiceComponent(DMPCommunityComponent),
        PrependMixin("PermissionPolicy", DMPCommunityPermissions),
        AddClassField("RecordServiceConfig", "pids_providers", DMPPIDProviders()),
        AddClassField("RecordServiceConfig", "pids_required", RequiredDMPPIDs()),
        AddClassField(
            "RecordServiceConfig",
            "parent_pids_providers",
            DMPPIDProviders("RDM_PARENT_PERSISTENT_IDENTIFIERS", "RDM_PARENT_PERSISTENT_IDENTIFIER_PROVIDERS"),
        ),
        AddClassField(
            "RecordServiceConfig",
            "parent_pids_required",
            RequiredDMPPIDs("RDM_PARENT_PERSISTENT_IDENTIFIERS"),
        ),
        # RDM's PID providers use the landing-page link when registering a PID.
        AddClassField(
            "RecordServiceConfig",
            "links_item",
            {"self": DMP_DETAIL_LINK, "self_html": DMP_DETAIL_LINK, "parent_html": DMP_DETAIL_LINK},
        ),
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
