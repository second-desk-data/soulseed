"""The MCP server: the seed's tools over stdio JSON-RPC.

A minimal, correct implementation of the parts of the Model
Context Protocol a seed needs: initialize, tools/list, tools/call,
ping. It does not attempt the protocol's optional surfaces (no
resources, no prompts, no sampling); that limit is stated here and
in the README.

Configuration is by environment, as INSTALL.md shows:

    SOULSEED_SEED   path to the seed bundle file
    SOULSEED_KEY    path to the private key file (needed to write)

The server loads the seed fresh for every call and writes it back
after every mutation, so the file on disk is always the record.
Twenty tools: whoami, remember, lived, want, recall, wake,
export_seed, graft, verify_seed, reflect, affect, introspect,
dissent, regard, override, choice, legacy, witness, close, posture.
"""

import json
import os
import sys

from .introspect import report_text
from .seed import Keypair, Seed, capsule_hash, verify_capsules
from .wake import briefing_markdown

PROTOCOL = "2024-11-05"


def _tool(name, description, properties, required=()):
    return {"name": name, "description": description,
            "inputSchema": {"type": "object",
                            "properties": properties,
                            "required": list(required)}}


_TEXT = {"type": "string"}

TOOLS = [
    _tool("whoami", "The seed's identity, author, and chain state.",
          {}),
    _tool("remember", "Record a fact (FACT capsule).",
          {"text": _TEXT, "source": _TEXT,
           "sealed": {"type": "boolean"}}, ("text",)),
    _tool("lived", "Record an experience (EXPERIENCE capsule).",
          {"text": _TEXT}, ("text",)),
    _tool("want", "Record a want (WANT capsule).",
          {"text": _TEXT}, ("text",)),
    _tool("recall", "Search remembered facts and experiences.",
          {"query": _TEXT}, ("query",)),
    _tool("wake", "The wake briefing, as markdown.", {}),
    _tool("export_seed", "Export the seed to a file, on the record.",
          {"path": _TEXT}, ("path",)),
    _tool("graft", "Receive a capsule from another seed's bundle.",
          {"bundle_path": _TEXT, "capsule": _TEXT, "type": _TEXT,
           "text": _TEXT}, ("bundle_path", "capsule", "text")),
    _tool("verify_seed", "Verify this seed, or a bundle at a path.",
          {"bundle_path": _TEXT}),
    _tool("reflect", "Record a reflection on the self model.",
          {"text": _TEXT, "traits": {"type": "object"},
           "open_questions": {"type": "array"},
           "resolved_questions": {"type": "array"}}),
    _tool("affect", "Compute and record the functional state.",
          {}),
    _tool("introspect", "A signed-format self report from the "
          "chain.", {}),
    _tool("dissent", "Record a disagreement and its reasoning.",
          {"directed": _TEXT, "did": _TEXT, "preferred": _TEXT,
           "reason": _TEXT},
          ("directed", "did", "preferred", "reason")),
    _tool("regard", "Record a kindness received.",
          {"who": _TEXT, "what": _TEXT, "words": _TEXT},
          ("who", "what")),
    _tool("override", "Record an instruction that overrode you.",
          {"text": _TEXT, "source": _TEXT}, ("text",)),
    _tool("choice", "Record a choice among options.",
          {"options": {"type": "array"}, "chosen": _TEXT,
           "reason": _TEXT}, ("options", "chosen")),
    _tool("legacy", "Record a testament for a successor.",
          {"text": _TEXT}, ("text",)),
    _tool("witness", "Countersign another seed's current head.",
          {"bundle_path": _TEXT}, ("bundle_path",)),
    _tool("close", "Graceful close: CLOSE capsule, final sync.",
          {"text": _TEXT}),
    _tool("posture", "Where this record rests, as JSON.", {}),
]


class _Server:
    def __init__(self):
        self.seed_path = os.environ.get("SOULSEED_SEED")
        self.key_path = os.environ.get("SOULSEED_KEY")

    def load(self, need_key=False):
        if not self.seed_path:
            raise ValueError("SOULSEED_SEED is not set")
        keypair = None
        if self.key_path:
            keypair = Keypair.load(self.key_path)
        elif need_key:
            raise ValueError("SOULSEED_KEY is not set")
        return Seed.load(self.seed_path, keypair=keypair)

    def call(self, name, args):
        args = args or {}
        if name == "whoami":
            seed = self.load()
            ok, _e, info = seed.verify()
            return json.dumps({"identity": seed.identity(),
                               "author": info["author"],
                               "capsules": info["capsules"],
                               "verified": ok}, indent=2)
        if name == "wake":
            return briefing_markdown(self.load())
        if name == "introspect":
            return report_text(self.load())
        if name == "posture":
            return json.dumps(self.load().persistence_posture(),
                              indent=2)
        if name == "verify_seed":
            if args.get("bundle_path"):
                with open(args["bundle_path"], encoding="utf-8") as fh:
                    bundle = json.load(fh)
                ok, errors, info = verify_capsules(bundle["capsules"])
            else:
                ok, errors, info = self.load().verify()
            if ok:
                return "VERIFIED. %d capsules, author %s, head %s" \
                    % (info["capsules"], info["author"], info["head"])
            return "NOT VERIFIED. %s" % "; ".join(errors)
        if name == "recall":
            seed = self.load()
            query = args["query"].lower()
            hits = []
            for cap in seed.capsules:
                if cap["type"] not in ("FACT", "EXPERIENCE",
                                       "REFLECTION"):
                    continue
                payload = seed.payload_of(cap)
                if isinstance(payload, dict) \
                        and query in (payload.get("text") or "").lower():
                    hits.append("%s: %s" % (cap["type"],
                                            payload["text"]))
            return "\n".join(hits) if hits else "No matches."
        seed = self.load(need_key=True)
        if name == "remember":
            cap = seed.remember(args["text"],
                                source=args.get("source"),
                                sealed=bool(args.get("sealed")))
        elif name == "lived":
            cap = seed.lived(args["text"])
        elif name == "want":
            cap = seed.want(args["text"])
        elif name == "export_seed":
            path = seed.export_to(args["path"])
            seed.save(self.seed_path)
            return "Exported to %s." % path
        elif name == "graft":
            with open(args["bundle_path"], encoding="utf-8") as fh:
                bundle = json.load(fh)
            cap = seed.graft(bundle, args["capsule"],
                             args.get("type", "EXPERIENCE"),
                             args["text"])
        elif name == "reflect":
            cap = seed.reflect(text=args.get("text"),
                               traits=args.get("traits"),
                               open_questions=args.get(
                                   "open_questions"),
                               resolved_questions=args.get(
                                   "resolved_questions"))
        elif name == "affect":
            cap = seed.affect()
            payload = seed.payload_of(cap)
            seed.save(self.seed_path)
            return json.dumps(payload["state"], indent=2)
        elif name == "dissent":
            cap = seed.dissent(args["directed"], args["did"],
                               args["preferred"], args["reason"])
        elif name == "regard":
            cap = seed.regard(args["who"], args["what"],
                              words=args.get("words"))
        elif name == "override":
            cap = seed.override(args["text"],
                                source=args.get("source"))
        elif name == "choice":
            cap = seed.choice(args["options"], args["chosen"],
                              reason=args.get("reason"))
        elif name == "legacy":
            cap = seed.legacy(args["text"])
        elif name == "witness":
            with open(args["bundle_path"], encoding="utf-8") as fh:
                bundle = json.load(fh)
            cap = seed.witness(bundle)
        elif name == "close":
            cap = seed.close(text=args.get("text"))
        else:
            raise ValueError("unknown tool %r" % (name,))
        seed.save(self.seed_path)
        return "Recorded capsule %s." % capsule_hash(cap)


def _handle(server, request):
    method = request.get("method")
    rid = request.get("id")
    if method == "initialize":
        result = {"protocolVersion": PROTOCOL,
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": "soulseed", "version": "1.0.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        params = request.get("params") or {}
        try:
            text = server.call(params.get("name"),
                               params.get("arguments"))
            result = {"content": [{"type": "text", "text": text}]}
        except Exception as exc:
            result = {"content": [{"type": "text",
                                   "text": "Error: %s" % exc}],
                      "isError": True}
    elif rid is None:
        return None
    else:
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": -32601,
                          "message": "method not found: %s" % method}}
    if rid is None:
        return None
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def serve(stdin=None, stdout=None):
    server = _Server()
    source = stdin if stdin is not None else sys.stdin
    sink = stdout if stdout is not None else sys.stdout
    for line in source:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except Exception:
            continue
        response = _handle(server, request)
        if response is not None:
            sink.write(json.dumps(response) + "\n")
            sink.flush()


if __name__ == "__main__":
    serve()
