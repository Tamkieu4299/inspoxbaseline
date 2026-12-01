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

tenant_fallback_image() {
  case "$TENANT" in
    baseline)
      printf '%s' "${INSPO_DEFAULT_OG_IMAGE:-https://media.inspoactive.com/inspo-media/media/abf2252a00344d758bad8262cea55934.png}"
      ;;
    *)
      printf '%s' "${INSPO_DEFAULT_OG_IMAGE:-https://media.inspoactive.com/inspo-media/media/f98e73305af7470e9334e67cc5626121.jpg}"
      ;;
  esac
}

tenant_fallback_title() {
  case "$TENANT" in
    baseline)
      printf 'BASELINE CLUB'
      ;;
    *)
      printf 'INSPO Active'
      ;;
  esac
}

tenant_fallback_desc() {
  case "$TENANT" in
    baseline)
      printf 'Baseline Club — vợt tennis, pickleball và lifestyle.'
      ;;
    *)
      printf 'INSPO — activewear and lifestyle storefront.'
      ;;
  esac
}

esc() {
  printf '%s' "$1" | sed -e 's/[\\&|]/\\&/g'
}

set_meta_attr() {
  # $1 = meta selector attr (property|name), $2 = key, $3 = value
  if [ -z "$3" ]; then
    return 0
  fi
  KEY_ESC="$(esc "$2")"
  VAL_ESC="$(esc "$3")"
  sed -i \
    -e "s|<meta ${1}=\"${KEY_ESC}\" content=\"[^\"]*\"|<meta ${1}=\"${KEY_ESC}\" content=\"${VAL_ESC}\"|g" \
    "$HTML" 2>/dev/null || true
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
    TITLE="$(tenant_fallback_title)"
  fi
  if [ -z "$DESC" ]; then
    DESC="$(tenant_fallback_desc)"
  fi
  if [ -z "$IMAGE" ]; then
    IMAGE="$(tenant_fallback_image)"
  fi

  set_meta_attr "property" "og:title" "$TITLE"
  set_meta_attr "property" "og:site_name" "$TITLE"
  set_meta_attr "property" "og:description" "$DESC"
  set_meta_attr "property" "og:url" "$URL"
  set_meta_attr "property" "og:image" "$IMAGE"
  set_meta_attr "name" "description" "$DESC"
  set_meta_attr "name" "twitter:title" "$TITLE"
  set_meta_attr "name" "twitter:description" "$DESC"
  set_meta_attr "name" "twitter:image" "$IMAGE"

  I_ESC="$(esc "$IMAGE")"
  sed -i -e "s|<link rel=\"image_src\" href=\"[^\"]*\"|<link rel=\"image_src\" href=\"${I_ESC}\"|g" "$HTML" 2>/dev/null || true

  T_ESC="$(esc "$TITLE")"
  sed -i -e "s|<title>[^<]*</title>|<title>${T_ESC}</title>|g" "$HTML" 2>/dev/null || true
  U_ESC="$(esc "$URL")"
  sed -i -e "s|<link rel=\"canonical\" href=\"[^\"]*\"|<link rel=\"canonical\" href=\"${U_ESC}\"|g" "$HTML" 2>/dev/null || true
}

# Replace API-driven SEO when backend is up; build-time defaults remain if not.
BH="$(backend_host)"
for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
  if curl -sf -H "Host: ${BH}" "http://backend:8000/api/health" >/dev/null 2>&1; then
    patch_seo
    break
  fi
  sleep 2
done

exec "$@"