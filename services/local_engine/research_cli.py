"""Review a bibliographic query, retrieve only approved metadata, then select it."""
import argparse
import json
import sys

from .research import prepare_search, search, select_catalog, Denied

MAX_INPUT = 256 * 1024


def invalid_constant(_):
    raise ValueError("Invalid JSON")


def unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("Duplicate JSON key")
        value[key] = item
    return value


def read_json(stream):
    raw = stream.read(MAX_INPUT + 1)
    if len(raw) > MAX_INPUT:
        raise Denied("JSON input exceeds 256 KiB")
    return json.loads(raw, parse_constant=invalid_constant, object_pairs_hook=unique_object)


def main(argv=None, *, stdin=None, stdout=None, retrieve=search):
    args = argparse.ArgumentParser(description="Bibliographic metadata only; no full-text claims or AI calls")
    commands = args.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("prepare", help="Print the exact query; does not contact the network")
    plan.add_argument("registry", choices=("crossref", "pubmed"))
    plan.add_argument("query")
    plan.add_argument("--limit", type=int, default=5)
    run = commands.add_parser("search", help="Read a reviewed query JSON from stdin")
    run.add_argument("--approve", required=True, help="Exact approval_sha256 printed by prepare")
    choose = commands.add_parser("select", help="Read a metadata catalog from stdin; no network")
    choose.add_argument("id", nargs="+", help="Select exact ref-… IDs, up to five")
    options = args.parse_args(argv)
    stdin = stdin if stdin is not None else sys.stdin.buffer
    stdout = stdout if stdout is not None else sys.stdout
    try:
        if options.command == "prepare":
            result = prepare_search(options.registry, options.query, limit=options.limit)
        elif options.command == "search":
            result = retrieve(read_json(stdin), approved_sha256=options.approve)
        else:
            result = select_catalog(read_json(stdin), options.id)
    except (Denied, PermissionError, ValueError, RecursionError, UnicodeError) as exc:
        # Registry errors are sanitized by research._fetch; don't echo raw data.
        args.error(str(exc) if isinstance(exc, (Denied, PermissionError)) else "Invalid JSON input")
    json.dump(result, stdout, ensure_ascii=False, allow_nan=False, indent=2)
    stdout.write("\n")


if __name__ == "__main__":
    main()
