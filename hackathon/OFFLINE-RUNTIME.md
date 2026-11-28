# Offline recovery on the demo Mac

## Run the communication demo with Python alone

Use this path for the child choice board, caregiver window and paired pilot form. An existing Python 3.9 or later installation and local browser are enough. The exchange passed with the Mac’s built-in Python 3.9.6 and with Python 3.13.7, with site packages disabled.

```sh
python3 empath/server.py --communication-only --port 8767
```

Open the [child board on port 8767](http://127.0.0.1:8767/communicate) and create a new caregiver view. The app skips the caption model and sensor in this mode. Run `python3 scripts/empath-stage.py --mode manual --port 8767` in another terminal.

## Restore the full sensor and caption environment

This separate 199 MiB recovery kit requires an existing native arm64 CPython 3.13 installation. It was tested with CPython 3.13.7 and macOS 27.3. If you received `EMpath-offline-mac-arm64.zip`, unpack it into the extracted EMpath project first.

```sh
mkdir -p .build/hackathon
unzip /path/to/EMpath-offline-mac-arm64.zip -d .build/hackathon
```

Run from the EMpath project root. Have about 1 GiB free for the fresh environment. Stop the communication-only server before starting the full server on the same port.

```sh
(
  set -e
  empath_runtime="$PWD/.build/hackathon/offline-runtime"
  (cd "$empath_runtime" && shasum -a 256 -c SHA256SUMS.txt)
  empath_recovery="$(mktemp -d "$PWD/.build/hackathon/empath-recovery.XXXXXX")"
  python3 -m venv "$empath_recovery"
  "$empath_recovery/bin/python" -m pip --isolated --disable-pip-version-check install \
    --no-index --only-binary=:all: --require-hashes \
    --find-links "$empath_runtime/wheelhouse" -r "$empath_runtime/requirements.lock"
  XDG_CACHE_HOME="$empath_runtime/cache" "$empath_recovery/bin/python" \
    empath/server.py --model tiny.en --port 8767
)
```

Open the child view on port 8767. Use the same port for the stage preflight and open a new caregiver window from the child view. [Recovery child view](http://127.0.0.1:8767/communicate) · [Stage preflight](STAGE-CHECK.md)

```sh
python3 scripts/empath-stage.py --mode manual --port 8767
```

## What was verified

- A fresh environment installed all 24 locked distributions from the wheelhouse with hashes enforced and no package index. The actual EMpath server warmed `tiny.en` and answered the health, child and caregiver routes on a new loopback port. Outbound network access was blocked during installation and launch.
- The wheelhouse contains publisher wheels from PyPI and one Whisper wheel built locally from OpenAI’s hash-verified `20250625` source release. `PROVENANCE.json` records the origins and digests. The included `tiny.en.pt` matches the SHA-256 pinned in that Whisper release. [Publisher release and model license](https://pypi.org/project/openai-whisper/20250625/)
- Rehearse sensor contact, microphone access if used, and projection separately. The kit restores the core server and uses the installed browser and system tools on the demo Mac. [Demo runbook](DEMO.md)
