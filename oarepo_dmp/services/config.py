# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Persistent identifier configuration for data management plans."""

from __future__ import annotations

from typing import Any, override

from invenio_rdm_records.services.customizations import FromConfigPIDsProviders, FromConfigRequiredPIDs


class DMPPIDProviders(FromConfigPIDsProviders):
    """Use repository PID providers other than the ARK provider for ordinary records."""

    @override
    def __get__(self, obj: Any, objtype: type | None = None) -> dict[str, Any]:
        return {scheme: providers for scheme, providers in super().__get__(obj, objtype).items() if scheme != "ark"}


class RequiredDMPPIDs(FromConfigRequiredPIDs):
    """Keep DOI optional and exclude ARK from the required schemes for plans."""

    @override
    def __get__(self, obj: Any, objtype: type | None = None) -> list[str]:
        return [scheme for scheme in super().__get__(obj, objtype) if scheme not in {"ark", "doi"}]
