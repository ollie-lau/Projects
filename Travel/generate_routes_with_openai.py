import argparse
import json
import os
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DEFAULT_HIKES_PATH = ROOT / "data" / "hikes.json"
DEFAULT_ROUTES_PATH = ROOT / "data" / "routes.json"
DEFAULT_MODEL = "gpt-5-mini"


ROUTE_SCHEMA = {
    "name": "hike_route_record",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "id": {"type": "string"},
            "route_quality": {"type": "string"},
            "route_source": {"type": "string"},
            "supporting_sources": {
                "type": "array",
                "items": {"type": "string"},
            },
            "route_notes": {"type": "string"},
            "route": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "lat": {"type": "number"},
                        "lng": {"type": "number"},
                    },
                    "required": ["lat", "lng"],
                },
            },
        },
        "required": [
            "id",
            "route_quality",
            "route_source",
            "supporting_sources",
            "route_notes",
            "route",
        ],
    },
}


def parse_args():
    parser = argparse.ArgumentParser(
        description="Generate or refresh hike routes in data/routes.json using the OpenAI Responses API."
    )
    parser.add_argument("--hikes", type=Path, default=DEFAULT_HIKES_PATH)
    parser.add_argument("--routes", type=Path, default=DEFAULT_ROUTES_PATH)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--limit", type=int, default=0, help="Only process the first N hikes.")
    parser.add_argument("--sleep-seconds", type=float, default=1.0, help="Pause between API calls.")
    parser.add_argument(
        "--overwrite-existing",
        action="store_true",
        help="Replace hikes that already exist in the routes file.",
    )
    parser.add_argument(
        "--max-points-per-km",
        type=float,
        default=0.5,
        help="Target point density for returned routes. 0.5 means about one point every 2 km.",
    )
    return parser.parse_args()


def load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_routes(path: Path, routes):
    path.parent.mkdir(parents=True, exist_ok=True)
    backup_path = path.with_suffix(".bak.json")
    if path.exists():
        backup_path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")

    ordered = sorted(routes, key=lambda item: item["id"])
    path.write_text(json.dumps(ordered, indent=2), encoding="utf-8")


def make_prompt(hike, target_points):
    hike_json = json.dumps(hike, indent=2)
    return f"""
You are building route geometry for an Australian multi-day hike app.

Research the hike on the live web using the web search tool.
Prioritize official park/trail sources first. If an official GPX, KML, GeoJSON, map guide, camp sequence,
daily stage plan, or route description exists, use that. If there is no downloadable geometry, reconstruct
the route from authoritative sources such as official stage descriptions, huts, passes, camps, beaches,
trailheads, and landmarks.

Return JSON only, matching the schema exactly.

Requirements:
- The "id" must exactly match the hike id.
- "route_quality" should briefly state how trustworthy the route is, for example:
  "Official GPX-derived", "Official map reconstruction", "Estimated from official itinerary", or similar.
- "route_source" should be the single most important source URL.
- "supporting_sources" should include any extra URLs you relied on.
- "route_notes" should briefly explain how you built the route.
- "route" must be an ordered list of latitude/longitude points from start to finish.
- Aim for about {target_points} points total.
- Keep the route aligned to the actual walk corridor. Do not draw a straight line between start and finish.
- If you cannot find precise geometry, still produce the best route you can from official and authoritative descriptions.
- Do not invent locations unrelated to the hike.

Here is the hike record:
{hike_json}
""".strip()


def normalize_route_record(record):
    route = [[point["lat"], point["lng"]] for point in record["route"]]
    return {
        "id": record["id"],
        "route_quality": record["route_quality"],
        "route_source": record["route_source"],
        "supporting_sources": record["supporting_sources"],
        "route_notes": record["route_notes"],
        "route": route,
    }


def main():
    args = parse_args()

    try:
        from openai import OpenAI
    except ImportError:
        print("Missing dependency: install the OpenAI SDK with `pip install openai`.", file=sys.stderr)
        sys.exit(1)

    if not os.environ.get("OPENAI_API_KEY"):
        print("Missing OPENAI_API_KEY environment variable.", file=sys.stderr)
        sys.exit(1)

    hikes = load_json(args.hikes, [])
    existing_routes = load_json(args.routes, [])
    route_lookup = {route["id"]: route for route in existing_routes}

    client = OpenAI()

    selected_hikes = hikes[: args.limit] if args.limit > 0 else hikes
    total = len(selected_hikes)

    for index, hike in enumerate(selected_hikes, start=1):
        if hike["id"] in route_lookup and not args.overwrite_existing:
            print(f"[{index}/{total}] Skipping {hike['name']} ({hike['id']}) because a route already exists.")
            continue

        distance_km = hike.get("distance_km") or 24
        target_points = max(8, int((distance_km * args.max_points_per_km) + 0.9999))

        print(f"[{index}/{total}] Generating route for {hike['name']}...")
        response = client.responses.create(
            model=args.model,
            reasoning={"effort": "medium"},
            tools=[{"type": "web_search"}],
            tool_choice="auto",
            input=make_prompt(hike, target_points),
            text={
                "format": {
                    "type": "json_schema",
                    "name": ROUTE_SCHEMA["name"],
                    "strict": ROUTE_SCHEMA["strict"],
                    "schema": ROUTE_SCHEMA["schema"],
                }
            },
        )

        raw = response.output_text
        if not raw:
            raise RuntimeError(f"No text output returned for hike {hike['id']}.")

        parsed = json.loads(raw)
        route_lookup[hike["id"]] = normalize_route_record(parsed)
        save_routes(args.routes, list(route_lookup.values()))
        print(f"Saved route for {hike['id']}.")

        if args.sleep_seconds > 0 and index < total:
            time.sleep(args.sleep_seconds)

    print(f"Done. Wrote {len(route_lookup)} route records to {args.routes}")


if __name__ == "__main__":
    main()
