#!/usr/bin/env bash
#
# Run the conformance harness against one of the reference servers.
#
#   bash scripts/run-conformance.sh python               the Python coordinator
#   bash scripts/run-conformance.sh typescript           the standalone TypeScript server
#   bash scripts/run-conformance.sh typescript-package   the TypeScript coordinator,
#                                                        behind the playground's server
#   bash scripts/run-conformance.sh core                 the small Core server, on the
#                                                        Core vectors alone
#
# Both implementations answer the same vectors. Running one language here
# and the other in the same checkout is what keeps them honest: a vector that
# passes on one side and fails on the other is a cross-language divergence,
# not a local bug.
set -euo pipefail

LANG_TARGET="${1:-}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"
ENDPOINT=/chap
ARGS=()

case "$LANG_TARGET" in
  python)
    PORT=8775
    START=(python3 reference/python/server.py --port "$PORT")
    ;;
  typescript|ts)
    PORT=8776
    START=(npx tsx reference/core-plus-review/server.ts)
    export PORT
    ;;
  typescript-package)
    PORT=8777
    ENDPOINT=/rpc
    # The playground keeps its log in a file. This one is thrown away.
    CHAP_DATA_DIR="$(mktemp -d)"
    START=(npx tsx reference/playground/src/server.ts)
    export PORT CHAP_DATA_DIR
    ;;
  core)
    PORT=8778
    START=(npx tsx reference/core/server.ts)
    ARGS=(--core-only)
    export PORT
    ;;
  *)
    echo "usage: $0 {python|typescript|typescript-package|core}" >&2
    exit 2
    ;;
esac

if [ ! -d conformance/harness/node_modules ]; then
  echo "Installing harness dependencies."
  (cd conformance/harness && npm install --no-audit --no-fund)
fi

echo "Starting the $LANG_TARGET reference server on port $PORT."
"${START[@]}" >/tmp/chap-conformance-server.log 2>&1 &
SERVER_PID=$!

cleanup() {
  kill "$SERVER_PID" 2>/dev/null || true
  wait "$SERVER_PID" 2>/dev/null || true
}
trap cleanup EXIT

for _ in $(seq 1 40); do
  if curl -fsS -o /dev/null "http://localhost:$PORT$ENDPOINT" \
      -X POST -H 'content-type: application/json' \
      -d '{"jsonrpc":"2.0","id":"probe","method":"workspace.describe","params":{}}' 2>/dev/null; then
    break
  fi
  sleep 0.25
done

cd conformance/harness
npx tsx harness.ts --url="http://localhost:$PORT$ENDPOINT" ${ARGS[@]+"${ARGS[@]}"}
