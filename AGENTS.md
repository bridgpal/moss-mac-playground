# Agent setup guide

- Target native arm64 macOS with 16 GB or more unified memory. Check architecture, memory, free disk and available ports before setup.
- Run `bash setup.sh`. Use the pinned sources and verified weights; do not substitute the full precision model.
- Launch with `bash Start.command`. Leave it running when handing the interface to the user.
- Verify the page and generate the neutral fox/garden prompt from README. Wait for an actual 832×576 PNG in outputs; report measured duration. Do not claim verification based only on HTTP status.
- Keep generation controls hidden and preserve workflow.json defaults unless asked to change them.
- Never commit .runtime, .venv, outputs, logs, user prompts, credentials or model weights.
- Before publishing, inspect the staged files. Use only neutral examples in documentation and tests.
- Interface code has no third-party dependencies. Do not add a frontend framework or extra server package for routine changes.

## Start, status, stop

- Start: `bash Start.command` from the repository folder. Keep the process alive.
- Status: GET `http://127.0.0.1:8188/status` returns idle/running/done/error.
- Stop: `bash Stop.command`; wait for ports 8188 and 8190 to close. This cancels any in-progress generation. Do not kill unrelated processes.
- All managed dependencies are under this folder. No global Python packages or shell profile edits are needed.
