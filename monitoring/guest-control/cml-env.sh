# Source a private Bash configuration outside this checkout.
set -a
source "${CML_CREDENTIALS_FILE:-$HOME/.config/amc-voip-qos-v2/controller.env}"
: "${CML_SSH_FINGERPRINT:?set the verified CML SSH fingerprint}"
: "${CML_USERNAME:?}" "${CML_PASSWORD:?}" "${CML_URL:?}"
: "${AMC_LAB_ID:?}" "${AMC_WAN_ID:?}"
set +a
UVX=${UVX:-$HOME/.local/bin/uvx}
