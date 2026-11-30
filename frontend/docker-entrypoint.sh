#!/bin/sh
set -eu

HTML="/usr/share/nginx/html/index.html"
TENANT="${INSPO_TENANT_SLUG:-shop1}"
LANG="${INSPO_SEO_LANG:-vi}"
FALLBACK_URL="${INSPO_STOREFRONT_URL:-}"

backend_host() {
  if [ -n "${INSPO_BACKEND_HOST:-}" ]; then
    printf '%s' "$INSPO_BACKEND_HOST"
    return
  fi
  if [ -n "$FALLBACK_URL" ]; then
  printf '%s' "$FALLBACK_URL" | sed -E 's#^https?://([^/]+).*#\1#'
    return
  fi
  printf 'localhost'
}

patch_seo() {
  if [ ! -f "$HTML" ]; then
    return 0
  fi
  if ! command -v curl >/dev/null 2>&1 || ! command -v jq >/dev/null 2>&1; then
    return 0
  fi

  BH="$(backend_host)"
  JSON="$(curl -sf -H "X-Tenant: ${TENANT}" -H "Host: ${BH}" "http://backend:8000/api/site/seo?lang=${LANG}" 2>/dev/null)" || return 0

  TITLE="$(printf '%s' "$JSON" | jq -r '.title // empty')"
  DESC="$(printf '%s' "$JSON" | jq -r '.description // empty')"
  IMAGE="$(printf '%s' "$JSON" | jq -r '.image_url // empty')"
  URL="$(printf '%s' "$JSON" | jq -r '.canonical_url // empty')"
  if [ -z "$URL" ] && [ -n "$FALLBACK_URL" ]; then
    URL="$FALLBACK_URL"
  fi
  case "$URL" in
    */) ;;
    *) URL="${URL}/" ;;
  esac

  if [ -z "$TITLE" ]; then
    case "$TENANT" in
      baseline)
        TITLE="BASELINE CLUB"
        DESC="${DESC:-Baseline Club — vợt tennis, pickleball và lifestyle.}"
        ;;
      *)
        TITLE="INSPO Active"
        DESC="${DESC:-INSPO — activewear and lifestyle storefront.}"
        ;;
    esac
  fi

  esc() {
    printf '%s' "$1" | sed -e 's/[\\&|]/\\&/g'
  }

  T_ESC="$(esc "$TITLE")"
  D_ESC="$(esc "$DESC")"
  I_ESC="$(esc "$IMAGE")"
  U_ESC="$(esc "$URL")"

  sed -i \
    -e "s|__SEO_TITLE__|${T_ESC}|g" \
    -e "s|__SEO_DESCRIPTION__|${D_ESC}|g" \
    -e "s|__SEO_IMAGE__|${I_ESC}|g" \
    -e "s|__SEO_URL__|${U_ESC}|g" \
    "$HTML" 2>/dev/null || true
}

# Replace API-driven SEO; keep placeholders if backend is not up yet (build-time defaults remain).
BH="$(backend_host)"
for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
  if curl -sf -H "Host: ${BH}" "http://backend:8000/api/health" >/dev/null 2>&1; then
    patch_seo
    break
  fi
  sleep 2
done

exec "$@"