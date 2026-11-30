set -euo pipefail

BASE_URL="${BASE_URL:-http://127.0.0.1:5000}"
: "${DEMO_PASSWORD:?Set DEMO_PASSWORD in this Git Bash terminal (same as server)}"

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
BODY="$WORK/body.json"
HEADERS="$WORK/headers.txt"

check() {
    local expected="$1" name="$2"; shift 2
    local status
    status="$(curl -sS --max-time 10 -D "$HEADERS" -o "$BODY" -w '%{http_code}' "$@")"
    if [[ "$status" != "$expected" ]]; then
        echo "FAIL [$name]: expected $expected, got $status"
        cat "$BODY"; echo
        exit 1
    fi
    echo "PASS [$name] HTTP $status"
}

read_field() {
    python -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))[sys.argv[2]])' "$BODY" "$1"
}

LOGIN_JSON="$(python -c 'import json,os;print(json.dumps({"email":"an@example.com","password":os.environ["DEMO_PASSWORD"]}))')"
BINH_JSON="$(python -c 'import json,os;print(json.dumps({"email":"binh@example.com","password":os.environ["DEMO_PASSWORD"]}))')"

# JWT: missing token -> 401; valid login -> access token.
check 401 'JWT blocks missing token' "$BASE_URL/posts"
check 200 'Login An' -X POST "$BASE_URL/auth/login" -H 'Content-Type: application/json' -d "$LOGIN_JSON"
AN="$(read_field access_token)"
REFRESH="$(read_field refresh_token)"

# Security headers from Flask-Talisman.
check 401 'Talisman headers' "$BASE_URL/posts"
grep -qi '^Content-Security-Policy:.*default-src.*none' "$HEADERS" || { echo 'FAIL CSP header'; exit 1; }
grep -qi '^X-Frame-Options: DENY' "$HEADERS" || { echo 'FAIL X-Frame-Options'; exit 1; }
echo 'PASS [Talisman] CSP + X-Frame-Options'

# JWT refresh and replay protection.
check 200 'JWT refresh' -X POST "$BASE_URL/auth/refresh" -H "Authorization: Bearer $REFRESH"
check 401 'Refresh token replay blocked' -X POST "$BASE_URL/auth/refresh" -H "Authorization: Bearer $REFRESH"

# CRUD & validation: 201/200/200/204, invalid JSON -> 400.
check 400 'Input validation rejects empty content' -X POST "$BASE_URL/posts" \
  -H "Authorization: Bearer $AN" -H 'Content-Type: application/json' \
  -d '{"content":"","visibility":"public"}'
check 201 'CREATE post' -X POST "$BASE_URL/posts" \
  -H "Authorization: Bearer $AN" -H 'Content-Type: application/json' \
  -d '{"content":"Hello BTVN2","visibility":"private"}'
POST_ID="$(read_field id)"
check 200 'READ post' -H "Authorization: Bearer $AN" "$BASE_URL/posts/$POST_ID"
check 200 'LIST posts' -H "Authorization: Bearer $AN" "$BASE_URL/posts"
check 200 'PATCH post' -X PATCH "$BASE_URL/posts/$POST_ID" \
  -H "Authorization: Bearer $AN" -H 'Content-Type: application/json' -d '{"content":"Updated"}'
check 200 'PUT post' -X PUT "$BASE_URL/posts/$POST_ID" \
  -H "Authorization: Bearer $AN" -H 'Content-Type: application/json' \
  -d '{"content":"Replaced","visibility":"public"}'
check 204 'DELETE post' -X DELETE "$BASE_URL/posts/$POST_ID" -H "Authorization: Bearer $AN"
check 404 'Deleted post not found' -H "Authorization: Bearer $AN" "$BASE_URL/posts/$POST_ID"

# Authorization with a user without posts:read/posts:write.
check 200 'Login Binh' -X POST "$BASE_URL/auth/login" -H 'Content-Type: application/json' -d "$BINH_JSON"
BINH="$(read_field access_token)"
check 403 'Scope denies posts read' -H "Authorization: Bearer $BINH" "$BASE_URL/posts"

BAD_JSON='{"email":"an@example.com","password":"incorrect"}'
for i in 1 2 3; do
    check 401 "Wrong password attempt $i" -X POST "$BASE_URL/auth/login" \
      -H 'Content-Type: application/json' -d "$BAD_JSON"
done
check 429 'Flask-Limiter blocks 6th login request' -X POST "$BASE_URL/auth/login" \
  -H 'Content-Type: application/json' -d "$BAD_JSON"

echo 'ALL CHECKS PASSED: JWT, Talisman, Limiter, input validation, CRUD, authorization.'
