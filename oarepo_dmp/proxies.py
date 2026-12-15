# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Access to the active DMP extension."""

from __future__ import annotations

from flask import current_app
from werkzeug.local import LocalProxy

current_dmp = LocalProxy(lambda: current_app.extensions["dmp"])
