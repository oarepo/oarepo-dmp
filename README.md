# OARepo DMP

OARepo DMP provides a record model for community data management plans.

Plans support an optional DOI through the instance's configured DOI providers. The DMP service excludes the `ark` scheme, including on instances that require ARKs for ordinary records.

## Initialize an instance

Install `oarepo-dmp` in the instance's Python environment and initialize the database tables and search indices for the new model using the instance's usual OARepo setup. The normal `invenio rdm-records fixtures` command loads the `template` term along with the instance's other RDM data.

On an existing instance with the `relationtypes` vocabulary, run this command before creating a DMP.

```bash
invenio rdm-records add-to-fixture dmp-vocabularies
```

The command adds `relationtypes/template` if needed. DataCite export uses `metadata.related_identifiers`. Dataset templates are stored in `metadata.related_resources` and have no DataCite relation type.

## Verify the model in a local instance

In `invenio shell`, replace `<community UUID>` with the UUID of an existing development community. This example publishes a DMP with a dataset template whose creator can be supplied later.

```python
from invenio_access.permissions import system_identity
from invenio_db.uow import UnitOfWork
from oarepo_runtime.proxies import current_runtime

from oarepo_dmp.services.schema import DataManagementPlanSchema

service = current_runtime.models["dmp"].service
payload = {
    "community_id": "<community UUID>",
    "files": {"enabled": False},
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

with UnitOfWork() as uow:
    draft = service.create(system_identity, payload, uow=uow)
    if draft.errors:
        raise ValueError(draft.errors)
    published = service.publish(system_identity, draft.id, uow=uow)
    uow.commit()

record = service.read(system_identity, published.id)
DataManagementPlanSchema().dump(record.data)
```
