#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMMUNITY_JSON="$SCRIPT_DIR/sample_community.json"

repo_url=${REPO_URL:-https://localhost:5000}
repo_url=${repo_url%/}
slug_prefix=$(jq -er '.slug' "$COMMUNITY_JSON")
slug=${DMP_COMMUNITY_SLUG:-$slug_prefix-$(date -u +%Y%m%d-%H%M%S)-$$}

./run.sh invenio rdm-records add-to-fixture dmp-vocabularies
./run.sh invenio communities custom-fields init -f data_management_plans
./run.sh invenio users create --password testtest test@test.com || echo "Trying the existing demo account."
./run.sh invenio users activate test@test.com
./run.sh invenio roles create admin || echo "Trying the existing admin role."
admin_access=$(./run.sh invenio access show --role admin)
if ! grep -Fxq 'role:admin:superuser-access::allow' <<<"$admin_access"; then
    ./run.sh invenio access allow superuser-access role admin
fi
./run.sh invenio roles add test@test.com admin || echo "The demo account may already have the admin role."

token=$(./run.sh invenio tokens create -n demo-data -u test@test.com)
echo "API token created for demo-data user (test@test.com)."

post_json() {
    local url=$1 payload=$2 response
    if ! response=$(curl --disable -k --fail-with-body --silent --show-error -X POST \
        -H "Content-Type: application/json" --header @/dev/fd/3 \
        --data-binary "$payload" "$url" 3<<<"Authorization: Bearer $token"); then
        printf 'POST failed for %s\n%s\n' "$url" "$response" >&2
        return 1
    fi
    printf '%s\n' "$response"
}

community_payload=$(jq -c --arg slug "$slug" '.slug = $slug | .metadata.title += (" (" + $slug + ")")' "$COMMUNITY_JSON")
community=$(post_json "$repo_url/api/communities" "$community_payload")
community_id=$(jq -er '.id | strings | select(length > 0)' <<<"$community")
collection="$repo_url/api/communities/$community_id/data-management-plans"

printf 'Community %s (%s)\n%s/communities/%s\n' "$slug" "$community_id" "$repo_url" "$slug"
for template_json in "$SCRIPT_DIR"/sample_dmp_record*.json; do
    plan=$(post_json "$collection" "@$template_json")
    jq -er 'select(.is_data_management_plan == true) | "DMP \(.id) — \(.title)"' <<<"$plan"
done
printf 'DMP API collection\n%s\n' "$collection"
