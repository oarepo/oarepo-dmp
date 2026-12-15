# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Flask extension for data management plans."""

from __future__ import annotations

from functools import cached_property
from typing import TYPE_CHECKING

from invenio_communities.proxies import current_communities

from .communities import configure_communities
from .model import dmp_model
from .services.service import CommunityDMPService

if TYPE_CHECKING:
    from flask import Flask


class OARepoDMP(dmp_model.Ext):
    """Register and expose the model and its community service."""

    def init_config(self, app: Flask) -> None:
        """Register the DMP model and its managed community field."""
        super().init_config(app)
        configure_communities(app)

    @cached_property
    def community_plans_service(self) -> CommunityDMPService:
        """Service for managing data management plans within communities."""
        return CommunityDMPService(current_communities.service, self.records_service)
