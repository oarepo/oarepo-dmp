# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Test discovery of the installed DMP extension by Invenio."""

from __future__ import annotations

from typing import TYPE_CHECKING

from oarepo_runtime.proxies import current_runtime

if TYPE_CHECKING:
    from flask import Flask


def test_dmp_registration(appctx: Flask) -> None:
    """The API application loads the blueprint and the dedicated DMP record service."""
    extension = appctx.extensions["dmp"]
    registered_model = current_runtime.models["dmp"]

    assert appctx.blueprints["oarepo_dmp"].url_prefix == "/communities"
    assert registered_model is extension.model
    assert registered_model.service is extension.records_service
    assert registered_model not in current_runtime.rdm_models
    assert not any(rule.rule == "/dmp" or rule.rule.startswith("/dmp/") for rule in appctx.url_map.iter_rules())
