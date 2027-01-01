"""Command line for the registry.

    aiko-registry pack PATH [-o OUT]           build a reproducible .aiko
    aiko-registry check PATH                   the store's checks on a plugin's folder
    aiko-registry validate                     check listings, policy, revocations
    aiko-registry ingest REPO TAG [--plugin ID]  list a release the release workflow made
    aiko-registry verify [FILE ...] [--no-attest]  check listed bytes and attestations
    aiko-registry index --serial N [-o OUT] [--sign]  generate (and sign) the index
    aiko-registry parts --serial N -o FOLDER [--sign]  the same list in parts, with its root
    aiko-registry check-index FILE             check a signed index, root or ratings against keys/
    aiko-registry ratings [-o OUT] [--sign] [--create-discussions]  count votes into ratings.json
    aiko-registry official-pending             official plugins with an unlisted version
    aiko-registry keygen                       a new index key pair
"""

import argparse
import json
import os
import sys
from pathlib import Path

from . import RATINGS_SCHEMA, ROOT_SCHEMA
from .canonical import RATINGS_CONTEXT, ROOT_CONTEXT, canonical
from .check import check
from .github import GitHubError
from .index import build
from .ingest import IngestError, ingest, verify
from .listing import load, problems
from .parts import check_parts, write_parts
from .ratings import ratings
from .manifest import ManifestError, read_manifest
from .pack import PackError, pack, package_name
from .sign import SignatureError, generate, load_keys, sign
from .sign import verify as verify_signature

ROOT = Path(__file__).resolve().parents[1]
SIGNING_KEY_ENV = "AIKO_REGISTRY_SIGNING_KEY"


def _active_keyid(root: Path) -> str:
    data = json.loads((root / "keys" / "index-keys.json").read_text(encoding="utf-8"))
    return str(data["active"])


def official_pending(root: Path) -> list[dict[str, str]]:
    """Official plugins whose plugin.toml version has no listing yet."""
    listed = {(l.id, str(v["version"])) for l in load(root) for v in l.versions}
    pending = []
    for folder in sorted(p.parent for p in (root / "official").glob("*/plugin.toml")):
        m = read_manifest(folder)
        if folder.name != m.id:
            raise ManifestError(f"official/{folder.name}: the folder must be named after the id")
        if (m.id, m.version) not in listed:
            pending.append({"id": m.id, "version": m.version, "tag": f"{m.id}-v{m.version}"})
    return pending


def _envelope(root: Path, signed: dict, *, do_sign: bool, context: bytes | None = None) -> str:
    """The envelope as canonical text, signed with the active key when asked."""
    kwargs = {"context": context} if context else {}
    if do_sign:
        key = os.environ.get(SIGNING_KEY_ENV, "").strip()
        if not key:
            raise SignatureError(f"${SIGNING_KEY_ENV} is empty")
        envelope = sign(signed, keyid=_active_keyid(root), private_b64=key, **kwargs)
        verify_signature(envelope, load_keys(root / "keys" / "index-keys.json"), **kwargs)
    else:
        envelope = {"signatures": [], "signed": signed}
    return canonical(envelope).decode("utf-8") + "\n"


def _write(text: str, output: Path | None) -> None:
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="aiko-registry")
    parser.add_argument("--root", type=Path, default=ROOT, help="the registry checkout")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("pack")
    p.add_argument("path", type=Path)
    p.add_argument("-o", "--output", type=Path)
    p = sub.add_parser("check")
    p.add_argument("path", type=Path)
    sub.add_parser("validate")
    p = sub.add_parser("ingest")
    p.add_argument("repo")
    p.add_argument("tag")
    p.add_argument("--plugin")
    p = sub.add_parser("verify")
    p.add_argument("files", nargs="*", help="version files to check; none: all")
    p.add_argument("--no-attest", action="store_true", help="skip the attestation check")
    p = sub.add_parser("index")
    p.add_argument("--serial", type=int, required=True)
    p.add_argument("-o", "--output", type=Path)
    p.add_argument("--sign", action="store_true", help=f"sign with ${SIGNING_KEY_ENV}")
    p = sub.add_parser("parts")
    p.add_argument("--serial", type=int, required=True)
    p.add_argument("-o", "--output", type=Path, required=True, help="the folder to write")
    p.add_argument("--sign", action="store_true", help=f"sign with ${SIGNING_KEY_ENV}")
    p = sub.add_parser("check-index")
    p.add_argument("file", type=Path)
    p = sub.add_parser("ratings")
    p.add_argument("-o", "--output", type=Path)
    p.add_argument("--sign", action="store_true", help=f"sign with ${SIGNING_KEY_ENV}")
    p.add_argument(
        "--create-discussions", action="store_true", help="open a missing plugin's discussion"
    )
    sub.add_parser("official-pending")
    sub.add_parser("keygen")

    args = parser.parse_args(argv)
    root: Path = args.root
    try:
        if args.command == "pack":
            m = read_manifest(args.path)
            data = pack(args.path)
            out = args.output or Path(package_name(m.id, m.version))
            out.write_bytes(data)
            print(f"Wrote {out} ({len(data)} bytes)")
        elif args.command == "check":
            result = check(root, args.path)
            for line in result.notes:
                print(f"note: {line}")
            for line in result.errors:
                print(f"error: {line}", file=sys.stderr)
            if result.errors:
                return 1
            print(f"{result.manifest.id} {result.manifest.version} passes the store's checks")
        elif args.command == "validate":
            found = problems(root)
            for line in found:
                print(f"error: {line}", file=sys.stderr)
            if found:
                return 1
            print(f"{len(load(root))} plugins, all listings valid")
        elif args.command == "ingest":
            for path in ingest(root, args.repo, args.tag, plugin_id=args.plugin):
                print(f"Wrote {path.relative_to(root)}")
        elif args.command == "verify":
            found = verify(root, args.files or None, attest=not args.no_attest)
            for line in found:
                print(f"error: {line}", file=sys.stderr)
            if found:
                return 1
            print("Every checked version matches its bytes")
        elif args.command == "index":
            signed = build(root, serial=args.serial)
            _write(_envelope(root, signed, do_sign=args.sign), args.output)
        elif args.command == "parts":
            signed = write_parts(build(root, serial=args.serial), args.output)
            text = _envelope(root, signed, do_sign=args.sign, context=ROOT_CONTEXT)
            _write(text, args.output / "root.json")
        elif args.command == "ratings":
            signed = ratings(root, create=args.create_discussions)
            _write(
                _envelope(root, signed, do_sign=args.sign, context=RATINGS_CONTEXT), args.output
            )
            if args.output:
                print(f"Wrote {args.output}: {len(signed['plugins'])} plugins rated")
        elif args.command == "check-index":
            envelope = json.loads(args.file.read_text(encoding="utf-8"))
            keys = load_keys(root / "keys" / "index-keys.json")
            claimed = (envelope.get("signed") or {}).get("schema")
            if claimed == RATINGS_SCHEMA:
                signed = verify_signature(envelope, keys, context=RATINGS_CONTEXT)
                print(f"Signed ratings, {len(signed['plugins'])} plugins")
            elif claimed == ROOT_SCHEMA:
                signed = verify_signature(envelope, keys, context=ROOT_CONTEXT)
                check_parts(signed, args.file.parent)
                print(
                    f"Signed root, serial {signed['serial']}, "
                    f"{signed['count']} plugins in {len(signed['parts'])} parts"
                )
            else:
                signed = verify_signature(envelope, keys)
                print(f"Signed index, serial {signed['serial']}, {len(signed['plugins'])} plugins")
        elif args.command == "official-pending":
            print(json.dumps(official_pending(root)))
        else:
            private, public = generate()
            print(f"public  {public}")
            print(f"private {private}   (put it in the {SIGNING_KEY_ENV} secret; never commit)")
    except (ManifestError, PackError, IngestError, GitHubError, SignatureError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
