import json
import logging

from ..api.datatype import datatype_query
from .utils import ensure_auth


logger = logging.getLogger("pybrainlife.cli")


def args(subparser):
    parser = subparser.add_parser(
        "datatype", help="Information about data types available on Brainlife."
    )
    subparsers = parser.add_subparsers(dest="subcommand")
    subparser = subparsers.add_parser("query", help="Query datatypes")
    subparser.add_argument("-i", "--id", help="Filter datatype by Id")
    subparser.add_argument(
        "-q", "--query", help="Filter datatype by name or description"
    )
    subparser.add_argument("-s", "--skip", help="Skip N datatypes", type=int)
    subparser.add_argument("-l", "--limit", help="Number of results to show", type=int)
    subparser.add_argument("-j", "--json", help="Output as JSON", action="store_true")
    subparser.add_argument("--tier", type=int, help="Only datatypes with this default governance tier (1-5)")
    subparser.add_argument("--standard", help="Only datatypes that follow this standard (e.g. BIDS, NWB, MNE)")


def standards_line(standards):
    return " · ".join(s["name"] if s.get("relation") == "format" else f"{s['name']} ({s['relation']})"
                      for s in standards or [])


def governance_lines(governance):
    if not governance:
        return []
    lines = []
    if governance.get("tier"):
        label = f", {governance['tier_label']}" if governance.get("tier_label") else ""
        lines.append(f"Governance: Tier {governance['tier']}{label} (default)")
    lines += [f"  Condition: {c}" for c in governance.get("tier_conditions") or []]
    ident = governance.get("identifiability") or {}
    if ident.get("class") == "not rated":
        lines.append("  Identifiability: not rated by the expert consensus")
    elif ident.get("class"):
        label = f" ({ident['label']})" if ident.get("label") else ""
        lines.append(f"  Identifiability: {ident['class']}{label}; expert consensus, not an MDTAA tier")
    if (governance.get("metadata_check") or {}).get("applies"):
        lines.append(f"  Check the dataset's participant metadata with {governance['metadata_check']['tool']}")
    return lines


def record(dt):
    """A datatype as plain JSON-ready data."""
    return {"id": dt.id, "name": dt.name, "description": dt.description, "validator": dt.validator,
            "files": [{"field": f.field, "name": f.name, "type": f.type, "required": f.required} for f in dt.files],
            "standards": dt.standards, "governance": dt.governance, "apps": dt.apps}


def run(args):
    ensure_auth()

    if args.subcommand == "query":
        datatypes = datatype_query(
            id=args.id, search=args.query,
            skip=args.skip or 0, limit=args.limit or 100,
            tier=args.tier, standard=args.standard, apps_count=True,
        )
        if not datatypes:
            logger.error("No datatypes found")
            return 1

        if args.json:
            print(json.dumps([record(dt) for dt in datatypes], indent=1))

        else:
            print("Datatypes:")
            print("")
            for dt in datatypes:
                print(f"Id: {dt.id}")
                print(f"Name: {dt.name}")
                print(f"Description: {dt.description}")
                print(f"Files:")
                for file in dt.files:
                    print(
                        f"- {file.field}{(file.required and ' (required)' or '')}: {file.name}",
                    )
                if dt.standards:
                    print(f"Standard: {standards_line(dt.standards)}")
                for line in governance_lines(dt.governance):
                    print(line)
                if dt.apps:
                    print(f"Apps: input to {dt.apps['input']} · output of {dt.apps['output']}")
                print("")

        return 0
