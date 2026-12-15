# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

"""API blueprint for community data management plans."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast, override

from flask import g, jsonify
from flask_resources import Resource, ResourceConfig, request_parser, resource_requestctx, response_handler, route
from invenio_communities.communities.resources.config import community_error_handlers
from invenio_i18n import gettext as _
from invenio_rdm_records.resources.config import error_handlers as rdm_error_handlers
from invenio_records_resources.resources.records.resource import request_data
from marshmallow import ValidationError, fields, validate

from .proxies import current_dmp

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from flask import Blueprint, Flask, Response


DMP_ERROR_HANDLERS = cast(
    "Mapping[int | type[BaseException], Callable[[Exception], Response]]",
    {**community_error_handlers, **rdm_error_handlers},
)


class CommunityDMPResourceConfig(ResourceConfig):
    """Use the standard Invenio RDM JSON error responses."""

    blueprint_name = "oarepo_dmp"
    url_prefix = "/communities"
    error_handlers = DMP_ERROR_HANDLERS


request_community = request_parser({"community_id": fields.Str()}, location="view_args")
request_plan = request_parser({"dmp_id": fields.Str()}, location="view_args")
request_pagination = request_parser(
    {key: fields.Int(validate=validate.Range(min=1)) for key in ("page", "size")}, location="args"
)


class CommunityDMPResource(Resource):
    """Create and read plans through their owning communities."""

    @override
    def create_url_rules(self) -> list[dict[str, Any]]:
        """Expose the collection and detail paths on the API application."""
        collection = "/<community_id>/data-management-plans"
        return [
            route("GET", collection, self.search),
            route("POST", collection, self.create),
            route("GET", f"{collection}/<dmp_id>", self.read),
        ]

    @request_community
    @request_pagination
    @response_handler()
    def search(self) -> tuple[dict[str, Any], int]:
        """List the plans visible to the caller."""
        plans = current_dmp.community_plans_service.list(
            g.identity, resource_requestctx.view_args["community_id"], **resource_requestctx.args
        )
        return plans, 200

    @request_community
    @request_plan
    @response_handler()
    def read(self) -> tuple[dict[str, Any], int]:
        """Read a plan from the given community."""
        return current_dmp.community_plans_service.read(g.identity, **resource_requestctx.view_args), 200

    @request_community
    @request_data
    def create(self) -> Response:
        """Publish a plan and return its canonical detail URL."""
        data = resource_requestctx.data
        if not isinstance(data, dict):
            raise ValidationError(_("Expected a JSON object."))

        plan = current_dmp.community_plans_service.create(
            g.identity, resource_requestctx.view_args["community_id"], data
        )
        response = jsonify(plan)
        response.status_code = 201
        records = current_dmp.records_service
        record = records.record_cls.pid.resolve(plan["id"])
        response.headers["Location"] = records.links_item_tpl.expand(g.identity, record)["self"]
        return response


def create_api_blueprint(_app: Flask) -> Blueprint:
    """Create the blueprint for community-scoped DMP routes."""
    return CommunityDMPResource(CommunityDMPResourceConfig()).as_blueprint()
