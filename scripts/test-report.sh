#!/usr/bin/env bash
# Build the same test reports as CI, locally, inside the running dev container.
# Output: reports/ in the project root (bind-mounted into the container; not tracked by git).
#
# Usage (Git Bash, project root, dev stack already up):
#   scripts/test-report.sh            # tests + coverage + e2e
#   scripts/test-report.sh --no-e2e   # skip Playwright
#   scripts/test-report.sh --no-cov   # skip coverage
#   scripts/test-report.sh --audit    # also run pip-audit over the locked runtime dependencies
#
# Network: only --audit (downloads pip-audit and queries the PyPI vulnerability service).
# Lighthouse is not run here (no Node locally); CI does it.
# The dev stack is never restarted or rebuilt. A separate test database is used so the run
# does not collide with other sessions' pytest runs.
set -euo pipefail

e2e=1 cov=1 audit=0
for arg in "$@"; do
  case "$arg" in
    --no-e2e) e2e=0 ;;
    --no-cov) cov=0 ;;
    --audit) audit=1 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

cd "$(dirname "$0")/.."
exec_web() { docker compose -f docker-compose.dev.yml exec -T -e TEST_DB_NAME=test_adrb_report -e COVERAGE_FILE=reports/.coverage web "$@"; }

rm -rf reports
mkdir -p reports
status=0

pytest_cmd=(python -m pytest -q tests -m "not contract_live" --junitxml=reports/junit/tests.xml)
if [ "$cov" = 1 ]; then
  # Sources, branch mode, omit and the fail_under threshold come from [tool.coverage] in pyproject.toml.
  exec_web "${pytest_cmd[@]}" --cov --cov-report=term:skip-covered \
    --cov-report=html:reports/coverage --cov-report=xml:reports/coverage.xml \
    --cov-report=json:reports/coverage.json || status=1
else
  exec_web "${pytest_cmd[@]}" || status=1
fi

junits=(reports/junit/tests.xml)
if [ "$e2e" = 1 ]; then
  # e2e/conftest.py keeps a trace and a screenshot of every failed test in test-results/.
  exec_web env DJANGO_ALLOW_ASYNC_UNSAFE=true \
    python -m pytest -q e2e -m "not contract_live" --junitxml=reports/junit/e2e.xml || status=1
  junits+=(reports/junit/e2e.xml)
  if [ -d test-results ]; then cp -r test-results reports/e2e-failures; fi
fi

links=()
[ -d reports/coverage ] && links+=(--link "Coverage=coverage/index.html")
[ -d reports/e2e-failures ] && links+=(--link "Failed e2e traces and screenshots=e2e-failures/")
cov_args=()
[ -f reports/coverage.json ] && cov_args+=(--coverage-json reports/coverage.json)
exec_web python scripts/test-report-html.py reports/index.html "${junits[@]}" "${links[@]}" "${cov_args[@]}"

if [ "$audit" = 1 ]; then
  exec_web sh -c 'uv export --frozen --no-dev --no-hashes --no-emit-project > reports/requirements-runtime.txt \
    && uvx pip-audit -r reports/requirements-runtime.txt --no-deps --disable-pip --strict --desc' \
    | tee reports/pip-audit.txt || status=1
fi

echo "Report: reports/index.html (exit status $status)"
exit "$status"
