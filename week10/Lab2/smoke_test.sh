#!/usr/bin/env bash
# Run from Lab2 with its venv active and the same JWT_SECRET as the API.
set -euo pipefail
: "${JWT_SECRET:?Set JWT_SECRET to the value used by the API}"
BASE_URL="${BASE_URL:-http://127.0.0.1:5000}"

make_token() {
  python - "$1" <<'PY'
import os
import sys
import time
import uuid
import jwt

mode = sys.argv[1]
print(jwt.encode(
    {"sub": "smoke-" + uuid.uuid4().hex,
     "exp": int(time.time()) + (-60 if mode == "expired" else 300)},
    os.environ["JWT_SECRET"], algorithm="HS256"))
PY
}

assert_status() {
  local expected="$1"
  shift
  local response status
  response=$(curl --silent --show-error --max-time 10 \
    --write-out $'\n%{http_code}' "$@" "$BASE_URL/items")
  status="${response##*$'\n'}"
  if [[ "$status" != "$expected" ]]; then
    printf 'FAIL: expected %s, received %s\n%s\n' "$expected" "$status" "$response" >&2
    exit 1
  fi
  printf 'HTTP %s OK\n' "$status"
  if [[ "$expected" == 201 ]]; then
    printf '%s' "${response%$'\n'*}" | python -c \
      'import json,sys; assert json.load(sys.stdin) == {"id": 42, "name": "book"}'
  fi
}

# Use distinct, random subjects so repeated runs do not share user buckets.
TOKEN=$(make_token valid)
EXPIRED_TOKEN=$(make_token expired)
assert_status 401 -X POST -H 'Content-Type: application/json' -d '{"name":"book"}'
assert_status 401 -X POST -H 'Authorization: Bearer invalid' -H 'Content-Type: application/json' -d '{"name":"book"}'
assert_status 401 -X POST -H "Authorization: Bearer $EXPIRED_TOKEN" -H 'Content-Type: application/json' -d '{"name":"book"}'
assert_status 400 -X POST -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"name":""}'
assert_status 201 -X POST -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"name":"book"}'

RATE_TOKEN=$(make_token valid)
for ((i=1; i<=10; i++)); do
  assert_status 201 -X POST -H "Authorization: Bearer $RATE_TOKEN" -H 'Content-Type: application/json' -d '{"name":"book"}'
done
assert_status 429 -X POST -H "Authorization: Bearer $RATE_TOKEN" -H 'Content-Type: application/json' -d '{"name":"book"}'
printf 'All HTTP smoke checks passed.\n'
