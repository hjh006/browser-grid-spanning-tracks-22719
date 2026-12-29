# Environment & Reproducibility (`ENVIRONMENT.md`) — Order #22719

- **Runtime**: Python `3.12` (verified on Ubuntu 24.04 host Python `3.12.16` and offline `python:3.12-slim` Docker container).
- **Dependencies**: Python 3.12 standard library only (`stdlib_only = true`, `network = false`).
- **Offline Harbor Docker Verification**:
  ```bash
  docker build -f environment/Dockerfile -t browser-grid-spanning-22719 .
  docker run --rm --network=none -v "$PWD:/bench:ro" browser-grid-spanning-22719 \
    bash -c "mkdir -p /logs/verifier && bash /bench/tests/test.sh /workspace"
  docker run --rm --network=none -v "$PWD:/bench:ro" browser-grid-spanning-22719 \
    bash -c "mkdir -p /logs/verifier && bash /bench/solution/solve.sh && bash /bench/tests/test.sh /workspace && cat /logs/verifier/reward.txt"
  ```
- **Direct Linux Host Verification**:
  ```bash
  python3 verify.py --all --report-out evidence/report.json
  ```

## Security boundary for verification and staging

- `trial/run_blind_trial.py --stage` requires a new, private destination; it refuses existing paths (including symlinks) and never deletes or overwrites their contents. Use a new path under a directory you control.
- Host-side `verify.py`, `tests/runner.py`, and `trial/run_blind_trial.py --score` execute Python candidate code with the caller process permissions. They are not sandboxes. Use host execution only for a reviewed, trusted fixed revision and never load unreviewed model output on a credential-bearing workstation.
- For untrusted candidates, use a disposable isolated container with no network, no host credentials, a read-only repository mount, a non-root process, no elevated capabilities, and resource/time limits; discard the container afterwards. The existing Harbor evaluator and historical trial evidence remain unchanged.
- The original Docker commands above demonstrate offline execution; they do not themselves prove strong isolation for arbitrary hostile code. Do not mount the Docker socket, home directory, or credential files. Disable networking for the execution phase and provision the base image separately.
- The historical verification and model trial reports refer to the original commit `afcd4763403be65684cc8ddba5b3e423b643563e`. This revision only hardens the staging helper and clarifies the runtime boundary; it does not claim a new model trial or a new benchmark run.

Example restricted candidate entrypoint (after the base image is built; `CANDIDATE_DIR` must be an explicitly selected dedicated directory containing only candidate files):

```bash
docker run --rm --init --network=none --read-only \
  --cap-drop=ALL --security-opt=no-new-privileges \
  --user=65534:65534 --pids-limit=64 --memory=512m --cpus=1 \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777 \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -v "$PWD:/bench:ro" -v "$CANDIDATE_DIR:/candidate:ro" \
  browser-grid-spanning-22719 python3 /bench/verify.py --candidate /candidate
```

Run this under a separate wall-clock watchdog. The repository and candidate are readable to the isolated process; this example does not conceal verifier data from candidate code or replace a hardened multi-tenant sandbox. The restricted command is a documented invocation, not a new run reported in the historical evidence.
