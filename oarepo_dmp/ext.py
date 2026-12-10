# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""Flask extension for data management plans."""

from __future__ import annotations

from .model import dmp_model

OARepoDMP = dmp_model.Ext
