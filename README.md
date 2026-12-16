# OARepo DMP

OARepo DMP provides a record model for community data management plans.

Plans support an optional DOI through the instance's configured DOI providers. The DMP service excludes the `ark` scheme, including on instances that require ARKs for ordinary records.

## Initialize an instance

Install `oarepo-dmp` in the instance's Python environment and initialize the database tables and search indices for the new model using the instance's usual OARepo setup. The normal `invenio rdm-records fixtures` command loads the `template` term along with the instance's other RDM data.

On an existing instance with the `relationtypes` vocabulary, load the template term and initialize the community field mapping before creating a DMP.

```bash
invenio rdm-records add-to-fixture dmp-vocabularies
invenio communities custom-fields init -f data_management_plans
```

The vocabulary fixture adds `relationtypes/template` if needed. DataCite export uses `metadata.related_identifiers`. Dataset templates are stored in `metadata.related_resources` and have no DataCite relation type.

### Upgrade existing DMP indices for template names

If the DMP indices were created before `template_name` was added, extend their OpenSearch mappings before creating named templates. Run this in the instance's `invenio shell`.

```python
from invenio_search.proxies import current_search_client
from invenio_search.utils import build_alias_name

indices = [build_alias_name(name) for name in ("dmp-metadata-v1.0.0", "dmp-draft-metadata-v1.0.0")]
current_search_client.indices.put_mapping(
    index=",".join(indices),
    body={
        "properties": {
            "metadata": {
                "properties": {
                    "related_resources": {"properties": {"template_name": {"type": "keyword", "ignore_above": 256}}}
                }
            }
        }
    },
)
```

## Use the community API

Use the community UUID or slug in the URL. The collection returns visible plans in `hits.hits` and their count in `hits.total`. Change `page` or `size` to request another page.

A new dataset template requires a non-blank `template_name` for the template picker. For existing templates without that field, use `title` as the label. The optional `title` on a template supplies a dataset title. When copying fields into a new dataset, keep `template_name` and `relation_type` in the DMP.

If the local development certificate is issued for `localhost`, set `REPO_URL=https://localhost:5000`. Pass `--cacert` with the certificate path to each `curl` command. From the repository instance directory, that can be `--cacert docker/development.crt`.

```bash
collection="$REPO_URL/api/communities/$COMMUNITY_ID/data-management-plans"
curl --fail-with-body "$collection?page=1&size=25"
curl --fail-with-body "$collection/$DMP_ID"
```

To create a plan, send a JSON body with a token for a user who can edit the community. The server publishes the plan, appends the ID to `custom_fields.data_management_plans`, and returns `201 Created` with the canonical detail URL in `Location`.

```bash
curl --fail-with-body --include --header "Authorization: Bearer $REPO_TOKEN" \
  --json @- "$collection" <<'JSON'
{
  "metadata": {
    "title": "Local DMP test",
    "description": "Retention and preservation of measurement data.",
    "creators": [{"person_or_org": {"type": "organizational", "name": "Research group"}}],
    "related_resources": [
      {
        "template_name": "Measurement dataset",
        "description": "Hourly measurements.",
        "resource_type": {"id": "dataset"},
        "relation_type": {"id": "template"}
      }
    ]
  }
}
JSON
```

## Create sample DMPs for deposit development

Initialize the local development instance as described above. Run the script from the `datarepo` directory so `./run.sh invenio` uses that instance. As in `datarepo/scripts/create_sample_record.sh`, the script sets up the demo account `test@test.com` with the `admin` role and creates an API token for it. The initial password for a new demo account is `testtest`.

```bash
cd /path/to/datarepo
/path/to/oarepo-dmp/scripts/create_sample_dmps.sh
```

The script uses Bash, `curl` and `jq`. It reads `scripts/sample_community.json` and the `scripts/sample_dmp_record*.json` files in this checkout to create a public community and three published DMPs with four dataset templates. It uses `curl -k` for requests to the development instance. `REPO_URL` defaults to `https://localhost:5000`. Each run uses a new slug by default. Set `DMP_COMMUNITY_SLUG` to choose an unused slug. The script prints the community URL, plan IDs and API collection URL.

## Verify the model in a local instance

In `invenio shell`, replace `<community UUID>` with the UUID of an existing development community. This publishes a DMP with a dataset template and records its ID in the community's `data_management_plans` field.

Use `current_dmp.community_plans_service` for this example. If you publish through the DMP record service directly, register the resulting ID with `link_existing` as shown below.

```python
from invenio_access.permissions import system_identity
from invenio_communities.proxies import current_communities

from oarepo_dmp.proxies import current_dmp

service = current_dmp.community_plans_service
community_id = "<community UUID>"
payload = {
    "metadata": {
        "title": "Local DMP test",
        "description": "Retention and preservation of measurement data.",
        "creators": [
            {"person_or_org": {"type": "organizational", "name": "Research group"}},
        ],
        "related_resources": [
            {
                "template_name": "Measurement dataset",
                "description": "Hourly measurements.",
                "resource_type": {"id": "dataset"},
                "relation_type": {"id": "template"},
            },
        ],
    },
}

plan = service.create(system_identity, community_id, payload)
community = current_communities.service.read(system_identity, community_id)
plan_ids = community.data["custom_fields"]["data_management_plans"]
assert plan_ids.count(plan["id"]) == 1
assert service.read(system_identity, community_id, plan["id"]) == plan
print("New DMP ID:", plan["id"])
print("Community DMP IDs:", plan_ids)
```

Reload `/api/communities/<community UUID>` to verify `custom_fields.data_management_plans` contains the printed IDs.

For a plan published before the community service was introduced, link its existing public record ID to its owning community. Running this again preserves the same link.

```python
service.link_existing(system_identity, community_id, "<DMP ID>")
```
