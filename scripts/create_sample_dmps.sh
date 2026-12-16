#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

set -euo pipefail

: "${REPO_TOKEN:?Set REPO_TOKEN to a personal access token for the development repository.}"
repo_url=${REPO_URL:-https://localhost:5000}
repo_url=${repo_url%/}
slug=${DMP_COMMUNITY_SLUG:-dmp-demo-$(date -u +%Y%m%d-%H%M%S)-$$}

curl_options=(--fail-with-body --silent --show-error)
if [[ -n ${REPO_CA_CERT:-} ]]; then
    curl_options+=(--cacert "$REPO_CA_CERT")
fi

post_json() {
    local url=$1 payload=$2 response
    if ! response=$(curl --disable "${curl_options[@]}" --header @/dev/fd/3 \
        --json "$payload" --url "$url" 3<<<"Authorization: Bearer $REPO_TOKEN"); then
        printf 'POST failed for %s\n%s\n' "$url" "$response" >&2
        return 1
    fi
    printf '%s\n' "$response"
}

community_payload=$(jq -cn --arg slug "$slug" '{
    slug: $slug,
    metadata: {title: ("DMP deposit demo (" + $slug + ")")},
    access: {visibility: "public", record_submission_policy: "open"}
}')

plan_payloads=$(jq -c '.[] | {metadata: (. + {
    creators: [{person_or_org: {type: "organizational", name: "Demo Research Group"}}],
    related_resources: (.related_resources | map(. + {
        resource_type: {id: "dataset"}, relation_type: {id: "template"}
    }))
})}' <<'JSON'
[
  {
    "title": "Environmental monitoring plan",
    "description": "Collection and retention of weather and water quality measurements.",
    "related_resources": [
      {
        "title": "Weather station observations",
        "description": "Hourly temperature, humidity and wind observations.",
        "publisher": "Demo Environmental Observatory"
      },
      {
        "title": "Water quality measurements",
        "description": "Monthly measurements of dissolved oxygen and pH.",
        "publisher": "Demo Environmental Observatory",
        "creators": [{"person_or_org": {"type": "organizational", "name": "Demo Water Lab"}}]
      }
    ]
  },
  {
    "title": "Survey data management plan",
    "description": "Documentation and sharing of anonymized survey data.",
    "related_resources": [
      {
        "title": "Anonymized questionnaire responses",
        "description": "Responses, codebook and survey methodology.",
        "version": "1.0"
      }
    ]
  },
  {
    "title": "Microscopy data management plan",
    "description": "Storage and annotation of microscopy images.",
    "related_resources": [
      {
        "title": "Processed microscopy images",
        "description": "Processed images and accompanying annotations.",
        "publisher": "Demo Imaging Facility",
        "publication_date": "2025-01-15"
      }
    ]
  }
]
JSON
)

community=$(post_json "$repo_url/api/communities" "$community_payload")
community_id=$(jq -er '.id | strings | select(length > 0)' <<<"$community")
collection="$repo_url/api/communities/$community_id/data-management-plans"

printf 'Community %s (%s)\n%s/communities/%s\n' "$slug" "$community_id" "$repo_url" "$slug"
while IFS= read -r payload; do
    plan=$(post_json "$collection" "$payload")
    jq -er 'select(.is_data_management_plan == true) | "DMP \(.id) — \(.title)"' <<<"$plan"
done <<<"$plan_payloads"
printf 'DMP API collection\n%s\n' "$collection"
