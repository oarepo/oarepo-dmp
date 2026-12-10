# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""API blueprint for community data management plans."""

from __future__ import annotations

from typing import TYPE_CHECKING

from flask import Blueprint

if TYPE_CHECKING:
    from flask import Flask


def create_api_blueprint(_app: Flask) -> Blueprint:
    """Create the blueprint for community-scoped DMP routes."""
    return Blueprint("oarepo_dmp", __name__, url_prefix="/communities")
