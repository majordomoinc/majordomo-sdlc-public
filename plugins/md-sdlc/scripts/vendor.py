"""
vendor.py -- copy the container's sync modules into this addon.

The installed plugin holds only what the build copies into it, so mdsync.py
cannot import majordomo-ai-sdlc's server/controller/sdlc. These modules are copied here byte
for byte instead; majordomo-ai-sdlc's server/controller/tests/test_direct_user.py
fails when a copy drifts from its source. Run this after changing any of them:

    python addons/direct-user/scripts/vendor.py [path/to/majordomo-ai-sdlc/server/controller/sdlc]

The source is the argument, else MAJORDOMO_SDLC_SRC, else a majordomo-ai-sdlc
checkout next to this repository.
"""
from __future__ import annotations

import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SOURCE = os.path.join(HERE, "..", "..", "..", "..", "majordomo-ai-sdlc", "server", "controller", "sdlc")
TARGET = os.path.join(HERE, "sdlc")
# Stdlib-only, and they import only each other.
MODULES = ("__init__.py", "config.py", "events.py", "transport.py", "versions.py", "syncer.py", "gitops.py",
           "provider.py")


def source_dir(argv: list[str]) -> str:
    if len(argv) > 1:
        return os.path.normpath(argv[1])
    return os.path.normpath(os.environ.get("MAJORDOMO_SDLC_SRC") or DEFAULT_SOURCE)


def main() -> None:
    source = source_dir(sys.argv)
    if not os.path.isdir(source):
        raise SystemExit(f"error: {source} not found; pass majordomo-ai-sdlc's server/controller/sdlc "
                         "as the argument or set MAJORDOMO_SDLC_SRC")
    os.makedirs(TARGET, exist_ok=True)
    for name in MODULES:
        shutil.copyfile(os.path.join(source, name), os.path.join(TARGET, name))
        print(f"copied sdlc/{name}")


if __name__ == "__main__":
    main()
