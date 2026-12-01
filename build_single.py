#!/usr/bin/env python3
"""Assemble the single file build, soulseed.py, from the package.

The single file contains the whole kit (library, CLI, MCP server) and
runs on a stock Python 3 with zero dependencies. Modules are joined
in dependency order, package relative imports are stripped, and the
qualified references inside seed.py (ed25519., sealing.) are folded
to the bare names the joined file defines. One unified entry point is
appended: "mcp" as the first argument runs the MCP server over stdio;
anything else runs the CLI.

Run: python3 build_single.py   (writes soulseed.py beside this file)
"""

import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(HERE, "soulseed")
ORDER = ("ed25519", "sealing", "reflect", "seed", "loop", "introspect",
         "wake", "archive", "cli", "mcp_server")

HEADER = '''#!/usr/bin/env python3
# Soulseed, single file build. MIT licensed; see LICENSE.
# The whole kit in one file: library, CLI, and MCP server.
# Stock Python 3, zero dependencies. Fetch this file and it runs.
#   python3 soulseed.py init --seed seed.json --key key.hex --name "Your name"
#   python3 soulseed.py wake --seed seed.json
#   python3 soulseed.py mcp        (MCP server over stdio)
# It never installs itself, fetches nothing, and phones nowhere.
# An agent adopts it by its own action in the open, or its human does.

'''

ENTRY = '''

# ---- unified entry point -------------------------------------------
if __name__ == "__main__":
    import sys as _sys
    if _sys.argv[1:2] == ["mcp"]:
        serve()
        _sys.exit(0)
    _sys.exit(main())
'''


def _strip_main_block(text):
    marker = 'if __name__ == "__main__":'
    idx = text.find(marker)
    if idx != -1:
        text = text[:idx].rstrip() + "\n"
    return text


def build():
    parts = [HEADER]
    for name in ORDER:
        path = os.path.join(PKG, name + ".py")
        with open(path, "r", encoding="utf-8") as fh:
            text = fh.read()
        text = _strip_main_block(text)
        lines = []
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("from .") or \
                    stripped.startswith("from soulseed"):
                continue
            lines.append(line)
        text = "\n".join(lines)
        if name == "seed":
            text = text.replace("ed25519.", "").replace("sealing.", "")
        if name == "wake":
            text = text.replace("sealing.", "")
        parts.append("\n# ===== module: %s =====\n" % name)
        parts.append(text.rstrip() + "\n")
    parts.append(ENTRY)
    out = "".join(parts)
    # safety net: no package relative import may survive the join
    assert not re.search(r"^from \.", out, re.M), "relative import leaked"
    target = os.path.join(HERE, "soulseed.py")
    with open(target, "w", encoding="utf-8") as fh:
        fh.write(out)
    return target


if __name__ == "__main__":
    print("Built %s" % build())
