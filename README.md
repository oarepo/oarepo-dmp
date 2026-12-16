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

## Use the community API

Use the community UUID or slug in the URL. The collection returns visible plans in `hits.hits` and their count in `hits.total`. Change `page` or `size` to request another page.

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
        "title": "Measurement dataset",
        "resource_type": {"id": "dataset"},
        "relation_type": {"id": "template"}
      }
    ]
  }
}
JSON
```

## Create sample DMPs for deposit development

Initialize the instance as described above, then run `scripts/create_sample_dmps.sh` with Bash, `curl` and `jq`. Use a personal access token for an account that can create communities. The script creates a public community and three published DMPs with four dataset templates, including templates with and without a creator.

```bash
export REPO_URL=https://localhost:5000
export REPO_CA_CERT=/path/to/datarepo/docker/development.crt
read -rs -p 'Repository token: ' REPO_TOKEN
printf '\n'
export REPO_TOKEN
./scripts/create_sample_dmps.sh
```

Set `REPO_CA_CERT` when the instance uses a local development certificate. Each run uses a new slug by default. Set `DMP_COMMUNITY_SLUG` to choose an unused slug. The script prints the community URL, plan IDs and API collection URL. Sign in with the same account to select the community in the deposit form.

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
                "title": "Measurement dataset",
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
