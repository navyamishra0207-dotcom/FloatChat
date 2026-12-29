#!/bin/bash
# Runs ingest and API together; if either exits, stop the other so the container restarts.
set -u
# Create the schema once, so the two processes do not race to switch a new database to WAL.
python -c 'import config; config.connect().close()' || exit 1
python pipeline_worker.py &
worker=$!
python app.py &
api=$!
tools=$api
# The tool API for the portal runs only when a token is set.
if [ -n "${ARGO_API_TOKEN:-}" ]; then
  python api.py &
  tools=$!
fi
trap 'kill $worker $api $tools 2>/dev/null; wait; exit 143' TERM INT
# Polled instead of `wait -n`, which needs bash 4.3 (macOS ships 3.2).
while kill -0 $worker 2>/dev/null && kill -0 $api 2>/dev/null && kill -0 $tools 2>/dev/null; do
  sleep 1
done
kill $worker $api $tools 2>/dev/null
wait
exit 1
