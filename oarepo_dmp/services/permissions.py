# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Restrict access to plans through their owning community."""

from __future__ import annotations

from typing import TYPE_CHECKING, override

from invenio_communities.errors import CommunityDeletedError
from invenio_communities.proxies import current_communities
from invenio_pidstore.errors import PIDDoesNotExistError, ResolverError
from invenio_records_resources.services.errors import PermissionDeniedError, RecordPermissionDeniedError
from sqlalchemy.orm.exc import NoResultFound

if TYPE_CHECKING:
    from flask_principal import Identity
    from invenio_rdm_records.services.permissions import RDMRecordPermissionPolicy as PermissionPolicyBase
else:
    PermissionPolicyBase = object


class DMPCommunityPermissions(PermissionPolicyBase):
    """Apply the community's visibility to ordinary and versioned record reads."""

    @override
    def allows(self, identity: Identity) -> bool:
        """Require both the RDM permission and access to the owning community."""
        if not super().allows(identity):
            return False

        record = self.over.get("record")
        if record is None or not self.action.startswith("read"):
            return True
        community_id = record.get("community_id")
        if not community_id:
            return False
        try:
            current_communities.service.read(identity, community_id)
        except (
            CommunityDeletedError,
            PIDDoesNotExistError,
            ResolverError,
            NoResultFound,
            PermissionDeniedError,
            RecordPermissionDeniedError,
        ):
            return False
        return True
