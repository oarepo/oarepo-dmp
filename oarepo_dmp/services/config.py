# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Persistent identifier configuration for data management plans."""

from __future__ import annotations

from typing import Any, override

from invenio_rdm_records.services.customizations import FromConfigRequiredPIDs


class RequiredDMPPIDs(FromConfigRequiredPIDs):
    """Use the instance's PID configuration with optional DOI for plans."""

    @override
    def __get__(self, obj: Any, objtype: type | None = None) -> list[str]:
        return [scheme for scheme in super().__get__(obj, objtype) if scheme != "doi"]
