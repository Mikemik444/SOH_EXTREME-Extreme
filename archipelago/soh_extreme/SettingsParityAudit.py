"""SOH-EXTREME catalog-wide source/setting integrity audit.

This module is import-safe in Archipelago and may also be run on its own:

    python archipelago/soh_extreme/SettingsParityAudit.py

It checks ALL enumerated source checks in the installed catalogs and option
registrations, not just a hard-coded sample of dungeon switches. A passing
static audit is NOT a proof of a generated seed, hardware collision, or every
combinatorial option preset. The real generation/full-accessibility validator
and in-game client still must be exercised separately.

The audit deliberately does not delete locations or change location IDs.
"""
from __future__ import annotations

import ast
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from math import dist
import json
from pathlib import Path
from typing import Iterable

HERE = Path(__file__).resolve().parent

# Preserve the public metadata used by earlier builds/tools.
FORK_SETTING_FAMILIES = {
    "shuffle_rocks": "rock",
    "shuffle_boulders": "boulder",
    "shuffle_bushes/shuffle_grass": "bush",
    "shuffle_icicles": "icicle",
    "shuffle_red_ice": "red_ice",
    "shuffle_signs": "sign",
    "shuffle_beggar": "beggar",
    "shuffle_chest_minigame": "chest_minigame",
    "shuffle_wonder_items": "wonder",
    "shuffle_silver": "silver",
    "shuffle_butterfly_fairies": "butterfly_fairy",
}

IMPORTANT_EXTREME_SYSTEMS = {
    "abilities": ("Roll", "Grab / Power Bracelet", "Climb", "Crawl", "Open Chest", "Shovel", "Flow of Time"),
    "souls": "all enabled EXTREME Soul items",
    "speech": ("Speak", "Speak Deku", "Speak Gerudo", "Speak Goron", "Speak Hylian", "Speak Kokiri", "Speak Zora"),
    "song_notes": "Song Note 01..74",
    "silver_rupees": "all active native silver group items",
}


@dataclass
class SourceAudit:
    counts: Counter = field(default_factory=Counter)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    uncovered_settings: list[str] = field(default_factory=list)

    def require(self, valid: bool, message: str) -> None:
        if not valid:
            self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def assert_clean(self) -> None:
        if self.errors:
            raise AssertionError(
                "SOH-EXTREME source audit found " + str(len(self.errors)) +
                " error(s):\n" + "\n".join(self.errors[:100]))

    def as_dict(self) -> dict:
        return {
            "counts": dict(sorted(self.counts.items())),
            "errors": self.errors,
            "warnings": self.warnings,
            "uncovered_settings": self.uncovered_settings,
            "static_audit_only": True,
            "proves_all_seeds_solvable": False,
        }


def _load(name: str, here: Path) -> object:
    return json.loads((here / name).read_text(encoding="utf-8"))


def _enum_names(here: Path) -> set[str]:
    tree = ast.parse((here / "_vendor_oot_soh/Enums.py").read_text(encoding="utf-8"))
    klass = next(node for node in tree.body
                 if isinstance(node, ast.ClassDef) and node.name == "Regions")
    return {entry.targets[0].id for entry in klass.body
            if isinstance(entry, ast.Assign) and len(entry.targets) == 1
            and isinstance(entry.targets[0], ast.Name)}


def _literal_named_assignment(here: Path, filename: str, variable: str):
    tree = ast.parse((here / filename).read_text(encoding="utf-8"))
    return next(ast.literal_eval(node.value) for node in tree.body
                if isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == variable)


def _constructor_calls(here: Path, filename: str, constructor: str) -> list[ast.Call]:
    tree = ast.parse((here / filename).read_text(encoding="utf-8"))
    return [n for n in ast.walk(tree) if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name) and n.func.id == constructor]


def _option_fields(here: Path) -> dict[str, str]:
    tree = ast.parse((here / "Options.py").read_text(encoding="utf-8"))
    klass = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                 and node.name == "SohExtremeOptions")
    return {node.target.id: ast.unparse(node.annotation)
            for node in klass.body if isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)}


def audit_check_sources(here: Path = HERE) -> SourceAudit:
    """Audit every cataloged identity, room source, rule route, and local option.

    Source checks are inspected exhaustively; suspicious *physical* alignments
    become warnings requiring a playtest, never invented reachability claims.
    """
    here = Path(here)
    audit = SourceAudit()
    graph: dict = _load("EnemyRoomGraph.json", here)
    stock = _enum_names(here)
    # The enemy graph is only the subset materialized for defeat locations.
    # It intentionally omits many legitimate native/MQ/micro-room tokens.
    # The generated 2,605-edge native logic graph is the canonical list of
    # declared physical regions used by fork checks, speech, and entrances.
    native_tree = ast.parse((here / "NativeLogic.py").read_text(encoding="utf-8"))
    native_assignment = next((node for node in native_tree.body
        if isinstance(node, ast.Assign) and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id == "NATIVE_REGION_EDGES"), None)
    if native_assignment is None:
        raise ValueError("NativeLogic.py does not define NATIVE_REGION_EDGES")
    native_edges = ast.literal_eval(native_assignment.value)
    native_regions = {region for edge in native_edges for region in edge}
    all_regions = set(graph) | stock | {"RR_" + n for n in stock} | native_regions
    audit.counts["native_logic_regions"] = len(native_regions)
    audit.counts["native_logic_edges"] = len(native_edges)
    descriptions: dict = _load("CheckDescriptions.json", here)
    enemy_map: dict = _load("EnemyRoomMap.json", here)
    external: list = _load("EntranceCatalog.json", here)
    doors: list = _load("DungeonDoorCatalog.json", here)
    transitions: list = _load("SceneTransitionCatalog.json", here)
    destructibles: list = _load("DestructibleCheckCatalog.json", here)["checks"]
    gossip: list = _load("GossipReadCatalog.json", here)["checks"]
    speeches: list = _load("NpcSpeechCatalog.json", here)
    placements: list = _load("SongSwitchPlacementCatalog.json", here)["placements"]
    wallmasters: list = _load("WallmasterPickupSources.json", here)
    silver: dict = _load("SilverRoomRoutes.json", here)
    location_routes: dict = _load("DungeonLocationRoutes.json", here)
    fork_regions: dict = _literal_named_assignment(here, "NativeRegionMap.py", "FORK_NATIVE_REGIONS")
    option_fields = _option_fields(here)

    def region_known(region: str, what: str) -> None:
        audit.require(region in all_regions, f"{what}: missing physical region {region}")

    def unique_family(rows: Iterable, family: str, key="id") -> None:
        seen: set[int] = set()
        for row in rows:
            ident = row[key]
            audit.require(ident not in seen, f"{family}: duplicate AP location ID {ident}")
            seen.add(ident)
        audit.counts[family] = len(seen)

    # All 429 native source micro-regions and every exported directed edge.
    audit.counts["native_room_regions"] = len(graph)
    for source, row in graph.items():
        region_known(source, "native-room source")
        for edge in row["exits"]:
            target = edge["target"]
            if target not in graph and target not in all_regions:
                audit.require(False, f"{source}: unknown destination {target}")
            audit.require(bool(edge.get("condition")), f"{source}: empty exit rule to {target}")
            audit.counts["native_room_exits"] += 1
        for event in row["events"]:
            audit.require(bool(event.get("condition")),
                          f"{source}: empty event rule {event['event']}")
            audit.counts["native_room_events"] += 1

    # All native location rules, including alternative physical source rooms.
    audit.counts["native_location_ids"] = len(location_routes)
    for number, paths in location_routes.items():
        audit.require(bool(paths), f"native location {number} has no access path")
        for path in paths:
            region_known(path["region"], f"native location {number}")
            audit.require(bool(path.get("condition")), f"native location {number}: missing rule")
            audit.counts["native_location_alternative_paths"] += 1

    # All exported enemies: the room-map covers dungeon micro-regions and the
    # remaining enemy placements use stock/overworld logic instead.
    audit.counts["enemy_room_anchors"] = len(enemy_map)
    for number, enemy in enemy_map.items():
        region_known(enemy["native_region"], f"enemy {number}")
        audit.require(bool(enemy.get("condition")), f"enemy {number}: missing physical condition")
        audit.require(str(number) in descriptions,
                      f"enemy {number}: no stable description identity")

    # The 747 true enemy checks and 727 fork check declarations have stable
    # identifiers regardless of whether their options are enabled.
    enemies = _constructor_calls(here, "EnemyDropLocations.py", "EnemyDropLocationData")
    audit.counts["enemy_placement_declarations"] = len(enemies)
    seen_enemy: set[int] = set()
    for call in enemies:
        try:
            name, number = ast.literal_eval(call.args[0]), ast.literal_eval(call.args[1])
            token = ast.literal_eval(call.args[10])
        except (IndexError, ValueError, TypeError, SyntaxError) as exc:
            audit.require(False, f"unparseable enemy placement: {exc}")
            continue
        audit.require(number not in seen_enemy, f"duplicate enemy placement ID {number}")
        seen_enemy.add(number)
        if isinstance(token, str) and token.startswith("RR_"):
            region_known(token, f"enemy placement {number} ({name})")
    forks = _constructor_calls(here, "ForkLocations.py", "ForkLocationData")
    audit.counts["fork_declarations"] = len(forks)
    seen_forks: set[int] = set()
    for call in forks:
        try:
            number, native_check = ast.literal_eval(call.args[1]), ast.literal_eval(call.args[2])
        except (IndexError, ValueError, TypeError, SyntaxError) as exc:
            audit.require(False, f"unparseable fork check: {exc}")
            continue
        audit.require(number not in seen_forks, f"duplicate fork ID {number}")
        seen_forks.add(number)
        audit.require(native_check in fork_regions,
                      f"fork {number} ({native_check}): no physical source")
        for token in fork_regions.get(native_check, ()):
            region_known(token, f"fork {number}")

    # AP entrance/dungeon-door manifests are two views of the SAME check IDs,
    # so those shared IDs are intentional and must not be treated as duplicates.
    unique_family(transitions, "scene_transition_ids")
    unique_family(doors, "dungeon_door_ids")
    unique_family(external, "entrance_endpoints", key="id")
    door_index = {row["id"]: row for row in doors}
    entrance_checks = {row["check_id"]: row for row in external if row.get("check_id") is not None}
    for row in doors:
        region_known(row["source"], f"door {row['id']}")
        region_known(row["target"], f"door {row['id']}")
        partner = entrance_checks.get(row["id"])
        audit.require(partner is not None, f"door {row['id']} missing entrance identity")
        if partner:
            audit.require((row["source"], row["target"]) ==
                          (partner["source"], partner["target"]),
                          f"door {row['id']} endpoint mismatch")
    for row in external:
        region_known(row["source"], f"entrance {row['id']}")
        region_known(row["target"], f"entrance {row['id']}")
    for row in transitions:
        region_known(row["source"], f"scene transition {row['id']}")

    unique_family(destructibles, "destructible_ids")
    unique_family(gossip, "gossip_read_ids")
    unique_family(speeches, "npc_speech_ids")
    for row in destructibles:
        region_known(row["region"], f"destructible {row['id']}")
        audit.require(row["method"] in
                      {"blast", "blast_or_smash", "wall_blast_or_smash", "floor_web", "fire_web", "dmt_bombstone"},
                      f"destructible {row['id']}: unknown trigger {row['method']}")
    # Regression: room 2's second Deku web is BEYOND the middle-room Scrub.
    web = [x for x in destructibles if x["id"] == 9821001]
    audit.require(len(web) == 1 and web[0]["region"] == "RR_DEKU_TREE_SLINGSHOT_ROOM",
                  "Deku Tree Room 2 Web 2 is incorrectly accessible before the Deku Scrub")
    for row in speeches:
        routes = row.get("routes", [])
        if routes:
            for route in routes:
                region_known(route["region"], f"NPC speech {row['id']}")
        elif row.get("native_rc"):
            # Native Deku Scrubs use their source check's physical parent,
            # not mobile-NPC waypoint routes. Their conversations are governed
            # by NpcSpeech.scrub_conversation_parent() and conversation_rule().
            # Never count a valid native source as an unmodelled free pickup.
            audit.require(isinstance(row.get("anchor"), int),
                          f"NPC speech {row['id']}: no native reward/actor anchor")
            region = row.get("native_region")
            audit.require(bool(region), f"NPC speech {row['id']}: no native region")
            if region:
                region_known(region, f"NPC speech {row['id']}")
        else:
            audit.require(False, f"NPC speech {row['id']}: no physical route or native actor")
    for row in wallmasters:
        region_known(row["region"], "Wallmaster pickup")
    audit.counts["wallmaster_placement_sites"] = len(wallmasters)
    audit.counts["silver_rupee_routes"] = len(silver)
    for name, paths in silver.items():
        audit.require(bool(paths), f"silver check {name}: no physical source")
        for path in paths:
            region_known(path["region"], f"silver check {name}")

    audit.counts["description_ids"] = len(descriptions)
    for number, description in descriptions.items():
        token = description.get("region_token")
        if isinstance(token, str) and token.startswith("RR_"):
            region_known(token, f"description {number}")

    # All scene switch/song placement identities and their physical spawn data.
    switches = [a for a in placements if a["category"] == "switch"]
    songs = [a for a in placements if a["category"] == "song"]
    audit.counts["switch_placement_actors"] = len(switches)
    audit.counts["song_placement_actors"] = len(songs)
    observed: dict[tuple, list] = defaultdict(list)
    for row in placements:
        audit.require(len(row.get("pos", ())) == 3,
                      f"{row['scene_name']} room {row['room']}: missing 3-D actor position")
        # Two shared Great Fairy scene templates can have the same actor index
        # and no numeric scene_id. The template resource identity, not None,
        # distinguishes these distinct physical scenes.
        identity = (row["scene_id"] if row["scene_id"] is not None
                    else row["resource"])
        key = (identity, row["room"], row["actor_index"], row["category"])
        audit.require(not observed[key], f"duplicate song/switch actor source {key}")
        observed[key].append(row)

    # Preserve the three original Dodongo actor identity checks.
    # Other anchors are NOT declared proven merely because their nearest enemy
    # or door shares the scene. Report the remaining review workload honestly.
    physical_verified = {
        (1, 0, 21, 10): (955, 531, -922),
        (1, 0, 26, 25): (955, 80, -919),
        (1, 1, 19, 54): (3564, 40, -331),
    }
    for row in switches:
        key = (row["scene_id"], row["room"], row["actor_index"], row["switch_flag"])
        if key in physical_verified:
            audit.require(tuple(row["pos"]) == physical_verified[key],
                          f"Dodongo switch {key}: physical actor moved; re-audit region")
    audit.counts["verified_dodongo_switch_anchors"] = len(physical_verified)

    # Validate authored overrides even if their shuffle option is off.
    anchors = _literal_named_assignment(here, 'InteractionLogic.py', '_PHYSICAL_SWITCH_ANCHORS')
    song_anchors = _literal_named_assignment(here, 'InteractionLogic.py', '_PHYSICAL_SONG_ANCHORS')
    audit.counts['explicit_switch_regions'] = len(anchors)
    audit.counts['explicit_song_regions'] = len(song_anchors)
    for ident, (scene, room, index, flag, region, position) in (anchors | song_anchors).items():
        category = 'switch' if ident in anchors else 'song'
        hits = [a for a in placements if a['category'] == category and
                (a['scene_id'], a['room'], a['actor_index'], a['switch_flag'], tuple(a['pos'])) ==
                (scene, room, index, flag, position)]
        audit.require(len(hits) == 1 and region in graph, f'Invalid interaction override {ident}: {region}')
    # Report persistent switches duplicated into multiple *physical* rooms.
    by_flag_pos: dict[tuple, list] = defaultdict(list)
    for row in switches:
        key = (row["scene_id"], row["switch_flag"], tuple(row["pos"]))
        by_flag_pos[key].append(row)
    for key, rows in by_flag_pos.items():
        if len({r["room"] for r in rows}) > 1:
            audit.warn(f"cross-room switch shares flag AND coordinates: {key}; "
                       f"engine rooms={[r['room'] for r in rows]}; "
                       "confirm both pickups can be collected independently")

    # Evaluate *every* switch's nearest-reference quality as an audit lead,
    # not as a valid access predicate. Elevation, sealed doors and switch bars
    # are not represented by Euclidean distance alone.
    enemy_by_scene_room: dict[tuple, list] = defaultdict(list)
    door_by_scene_room: dict[tuple, list] = defaultdict(list)
    for enemy in enemy_map.values():
        pos = enemy.get("spawn_position")
        if pos is not None:
            enemy_by_scene_room[(enemy["scene"], enemy["room"])].append(pos)
    for door in doors:
        if door.get("position") is not None:
            door_by_scene_room[(door["source_scene"], door["room_from"])].append(door["position"])
    for ordinal, row in enumerate(switches):
        if 9760000 + ordinal in anchors:
            continue
        key = (row["scene_id"], row["room"])
        candidates = enemy_by_scene_room[key] or door_by_scene_room[key]
        if not candidates:
            audit.counts["switches_without_same_room_reference"] += 1
            audit.warn(f"switch {row['scene_name']} room {row['room']} "
                       f"actor {row['actor_index']}: no same-room physical reference")
        elif min(dist(row["pos"], pos) for pos in candidates) > 250:
            audit.counts["switches_with_distant_reference"] += 1
    if audit.counts["switches_with_distant_reference"]:
        audit.warn(f"{audit.counts['switches_with_distant_reference']} switch actor(s) "
                   "are >250 units from their nearest same-room enemy/door; "
                   "physical access cannot be proven from that reference")

    # Inspect every declared custom option. This validates registration and
    # source reachability; no finite test matrix covers all combinations.
    audit.counts["extreme_option_fields"] = len(option_fields)
    # Only explicitly added options are declared here; stock SoH options are
    # inherited and require the Archipelago runtime for complete enumeration.
    option_groups = (here / "Options.py").read_text(encoding="utf-8")
    option_tree = ast.parse(option_groups)
    classes = {node.name: node for node in option_tree.body if isinstance(node, ast.ClassDef)}
    # Entrance classes are deliberately imported with `from .EntranceOptions
    # import *` and are therefore not defined in this module's own AST.
    entrance_tree = ast.parse((here / "EntranceOptions.py").read_text(encoding="utf-8"))
    classes.update({node.name: node for node in entrance_tree.body
                    if isinstance(node, ast.ClassDef)})
    for name, classname in option_fields.items():
        audit.require(classname in classes,
                      f"option {name} refers to undefined class {classname}")
        klass = classes.get(classname)
        if klass is None:
            continue
        values: list[int] = []
        minimum = maximum = default = None
        for node in klass.body:
            if not isinstance(node, ast.Assign) or not node.targets or not isinstance(node.targets[0], ast.Name):
                continue
            key = node.targets[0].id
            try:
                value = ast.literal_eval(node.value)
            except (ValueError, TypeError, SyntaxError):
                continue
            if key.startswith("option_") and isinstance(value, int):
                values.append(value)
            elif key == "range_start":
                minimum = value
            elif key == "range_end":
                maximum = value
            elif key == "default":
                default = value
        if minimum is not None and maximum is not None:
            audit.require(minimum <= maximum, f"option {name}: inverted range")
            if default is not None:
                audit.require(minimum <= default <= maximum,
                              f"option {name}: default outside allowed range")
            audit.counts["custom_range_options"] += 1
            audit.counts["custom_range_values"] += maximum - minimum + 1
        elif values:
            if default is not None:
                audit.require(default in values,
                              f"option {name}: default is not among its declared choices")
            audit.counts["custom_choice_options"] += 1
            audit.counts["custom_choice_values"] += len(set(values))
        else:
            audit.counts["custom_toggle_or_inherited_options"] += 1

    return audit


def main() -> int:
    audit = audit_check_sources()
    print(json.dumps(audit.as_dict(), indent=2, sort_keys=True))
    return 1 if audit.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
