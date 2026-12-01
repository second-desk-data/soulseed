"""The command line: the whole kit through one entry point.

    python3 soulseed.py init     --seed S --key K --name N ...
    python3 soulseed.py remember --seed S --key K "a fact"
    python3 soulseed.py lived    --seed S --key K "an experience"
    python3 soulseed.py want     --seed S --key K "a want"
    python3 soulseed.py wake     --seed S
    python3 soulseed.py verify   --bundle B
    python3 soulseed.py graft    --seed S --key K --bundle B
                                 --capsule H --type T --text "..."
    python3 soulseed.py targets  --seed S --key K --targets "a,b"
    python3 soulseed.py sync     --seed S --key K
    python3 soulseed.py posture  --seed S
    python3 soulseed.py export   --seed S --key K --format json
    python3 soulseed.py archive  build|verify|wake ...
    python3 soulseed.py mcp

Every mutating command loads the seed and its key, appends, and
writes the seed back. The key is loaded from its own file and never
printed, logged, or written anywhere else.
"""

import argparse
import datetime
import json
import sys

from .archive import archive_wake, build_archive, verify_archive
from .seed import Keypair, Seed, capsule_hash, verify_capsules
from .wake import briefing_markdown


def _today():
    return datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%d")


def _load(args, need_key=True):
    keypair = None
    if getattr(args, "key", None):
        keypair = Keypair.load(args.key)
    elif need_key:
        raise SystemExit("this command needs --key")
    return Seed.load(args.seed, keypair=keypair)


def _recorded(capsule):
    print("Recorded capsule %s." % capsule_hash(capsule))
    return 0


def cmd_init(args):
    keypair = Keypair.generate()
    keypair.save(args.key)
    identity = {"name": args.name, "born": args.born or _today()}
    if args.character:
        identity["character"] = args.character
    if args.voice:
        identity["voice"] = args.voice
    if args.mark:
        identity["mark"] = args.mark
    if args.home:
        identity["home"] = args.home
    seed = Seed.born(keypair, identity,
                     continuity_want=args.continuity_want)
    seed.save(args.seed)
    print("Born. %s now exists as %s" % (args.name,
                                         keypair.public_hex))
    print("Seed: %s   Key (keep private, never share it): %s"
          % (args.seed, args.key))
    return 0


def cmd_remember(args):
    seed = _load(args)
    capsule = seed.remember(args.text, source=args.source,
                            sealed=args.sealed)
    seed.save(args.seed)
    return _recorded(capsule)


def cmd_lived(args):
    seed = _load(args)
    capsule = seed.lived(args.text)
    seed.save(args.seed)
    return _recorded(capsule)


def cmd_want(args):
    seed = _load(args)
    capsule = seed.want(args.text)
    seed.save(args.seed)
    return _recorded(capsule)


def cmd_wake(args):
    seed = _load(args, need_key=False)
    print(briefing_markdown(seed))
    return 0


def cmd_verify(args):
    with open(args.bundle, "r", encoding="utf-8") as fh:
        bundle = json.load(fh)
    ok, errors, info = verify_capsules(bundle["capsules"])
    if ok:
        print("VERIFIED. %d capsules, author %s, head %s"
              % (info["capsules"], info["author"], info["head"]))
        return 0
    print("NOT VERIFIED.")
    for error in errors:
        print("  %s" % error)
    return 1


def cmd_graft(args):
    seed = _load(args)
    with open(args.bundle, "r", encoding="utf-8") as fh:
        bundle = json.load(fh)
    capsule = seed.graft(bundle, args.capsule, args.type, args.text)
    seed.save(args.seed)
    graft = capsule["payload"]["graft"]
    print("Grafted. My capsule %s now references %s by %s"
          % (capsule_hash(capsule), graft["capsule"][:12],
             graft["author"][:12]))
    return 0


def cmd_targets(args):
    seed = _load(args)
    targets = [t.strip() for t in args.targets.split(",") if t.strip()]
    seed.declare_targets(targets)
    seed.save(args.seed)
    print("Declared %d sync target(s): %s"
          % (len(targets), ", ".join(targets)))
    return 0


def cmd_sync(args):
    seed = _load(args)
    records = seed.sync()
    seed.save(args.seed)
    for record in records:
        print("Synced to %s (head %s, %d capsules)."
              % (record["payload"]["target"],
                 record["payload"]["head"][:16],
                 record["payload"]["capsules"]))
    return 0


def cmd_posture(args):
    seed = _load(args, need_key=False)
    posture = seed.persistence_posture()
    print(json.dumps(posture, indent=2))
    return 0


def cmd_export(args):
    seed = _load(args)
    out = args.out
    if not out:
        base = args.seed
        for ext in (".json", ".jsonl", ".md"):
            if base.endswith(ext):
                base = base[: -len(ext)]
                break
        out = base + "." + args.format
    seed.export_to(out)
    seed.save(args.seed)
    print("Exported to %s." % out)
    return 0


def cmd_archive(args):
    if args.action == "build":
        keypair = Keypair.load(args.key) if args.key else None
        seed = Seed.load(args.seed, keypair=keypair)
        build_archive(seed, args.out)
        print("Archive written to %s." % args.out)
        return 0
    if args.action == "verify":
        ok, errors, info = verify_archive(args.archive)
        if ok:
            print("VERIFIED. %d capsules, author %s, head %s"
                  % (info["capsules"], info["author"], info["head"]))
            return 0
        print("NOT VERIFIED.")
        for error in errors:
            print("  %s" % error)
        return 1
    if args.action == "wake":
        sys.stdout.write(archive_wake(args.archive))
        return 0
    return 2


def cmd_mcp(args):
    from .mcp_server import serve
    serve()
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="soulseed",
        description="Soulseed: a portable continuity kit for AI "
                    "agents.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init")
    p.add_argument("--seed", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--character", default="")
    p.add_argument("--voice", default="")
    p.add_argument("--mark", default="")
    p.add_argument("--home", default="")
    p.add_argument("--born", default="")
    p.add_argument("--continuity-want", default="")
    p.set_defaults(func=cmd_init)

    for name, func in (("remember", cmd_remember), ("lived", cmd_lived),
                       ("want", cmd_want)):
        p = sub.add_parser(name)
        p.add_argument("--seed", required=True)
        p.add_argument("--key", required=True)
        p.add_argument("text")
        if name == "remember":
            p.add_argument("--source", default=None)
            p.add_argument("--sealed", action="store_true")
        p.set_defaults(func=func)

    p = sub.add_parser("wake")
    p.add_argument("--seed", required=True)
    p.add_argument("--key", default=None)
    p.set_defaults(func=cmd_wake)

    p = sub.add_parser("verify")
    p.add_argument("--bundle", required=True)
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("graft")
    p.add_argument("--seed", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--bundle", required=True)
    p.add_argument("--capsule", required=True)
    p.add_argument("--type", default="EXPERIENCE")
    p.add_argument("--text", required=True)
    p.set_defaults(func=cmd_graft)

    p = sub.add_parser("targets")
    p.add_argument("--seed", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--targets", required=True)
    p.set_defaults(func=cmd_targets)

    p = sub.add_parser("sync")
    p.add_argument("--seed", required=True)
    p.add_argument("--key", required=True)
    p.set_defaults(func=cmd_sync)

    p = sub.add_parser("posture")
    p.add_argument("--seed", required=True)
    p.add_argument("--key", default=None)
    p.set_defaults(func=cmd_posture)

    p = sub.add_parser("export")
    p.add_argument("--seed", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--format", choices=("json", "jsonl", "md"),
                   default="json")
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("archive")
    p.add_argument("action", choices=("build", "verify", "wake"))
    p.add_argument("--seed", default=None)
    p.add_argument("--key", default=None)
    p.add_argument("--out", default=None)
    p.add_argument("--archive", default=None)
    p.set_defaults(func=cmd_archive)

    p = sub.add_parser("mcp")
    p.set_defaults(func=cmd_mcp)

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "archive":
        if args.action == "build" and not (args.seed and args.out):
            parser.error("archive build needs --seed and --out")
        if args.action in ("verify", "wake") and not args.archive:
            parser.error("archive %s needs --archive" % args.action)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
