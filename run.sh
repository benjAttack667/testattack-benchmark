#!/usr/bin/env bash
set -euo pipefail

NO_RESET=0
if [[ "${1:-}" == "--no-reset" ]]; then
  NO_RESET=1
fi

REPO_ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$REPO_ROOT"

echo "== TestAttack Benchmark (Docker) =="

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker CLI not found. Install Docker (Desktop) first." >&2
  exit 1
fi

if ! docker info >/dev/null 2>&1; then
  echo "Docker daemon is not reachable. Start Docker Desktop / Docker Engine." >&2
  exit 1
fi

if [[ $NO_RESET -eq 0 ]]; then
  echo "Resetting containers (clean run)..."
  docker compose down --remove-orphans >/dev/null 2>&1 || true
fi

echo "Starting ELK (elasticsearch/kibana/logstash)..."
docker compose up -d --build elasticsearch kibana logstash >/dev/null

echo "Configuring Kibana (importing data views)..."
# Run the one-shot setup container to import saved objects.
if ! docker compose up --no-build kibana_setup >/dev/null; then
  echo "Kibana setup failed. Recent logs:" >&2
  docker compose logs kibana_setup --no-color >&2 || true
  docker compose logs kibana --tail=200 --no-color >&2 || true
  exit 1
fi

echo "Waiting for Elasticsearch on http://localhost:9200 ..."
DEADLINE=$((SECONDS + 180))
while [[ $SECONDS -lt $DEADLINE ]]; do
  if curl -fsS "http://localhost:9200" >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

if ! curl -fsS "http://localhost:9200" >/dev/null 2>&1; then
  echo "Elasticsearch did not become ready within 3 minutes." >&2
  echo "Check: docker compose logs elasticsearch" >&2
  exit 1
fi

echo "Elasticsearch is ready. Running benchmark..."
docker compose run --rm benchmark

echo ""
echo "Done."
echo "Kibana UI:  http://localhost:5601"
echo "ES API:     http://localhost:9200"
echo ""
echo "To stop everything:"
echo "  docker compose down"

echo ""
echo "Tip: to rerun without resetting containers:"
echo "  ./run.sh --no-reset"
