# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Fixtures for the OARepo RDM test application."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from invenio_app.factory import create_api

if TYPE_CHECKING:
    from collections.abc import Callable

    from flask import Flask


@pytest.fixture(scope="module")
def create_app() -> Callable[..., Flask]:
    """Use Invenio's API factory so it loads the installed entry points."""
    return create_api
