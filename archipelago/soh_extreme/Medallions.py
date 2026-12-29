"""Two independent vanilla temple courses. No new checks on legacy manifests."""
from ._vendor_oot_soh.Enums import Ages, Regions
from ._vendor_oot_soh.Locations import SohLocation

OPTION = "enable_medallion_except_light_has_effects"
SPIRIT, FIRE = 500_000_000, 700_000_000
RUNS = {SPIRIT: ("Spirit Run: ", "Spirit Medallion"), FIRE: ("Boss Rush: ", "Fire Medallion")}
TEMPLES = ("Forest Temple", "Fire Temple", "Water Temple", "Shadow Temple", "Spirit Temple")
SCENES = ("Bmori1", "HIDAN", "MIZUsin", "HAKAdan", "jyasinzou")
BOSSES = ("Phantom Ganon", "Volvagia", "Morpha", "Bongo Bongo", "Twinrova")
BOSS_ROOMS = tuple(t + " Boss Room" for t in TEMPLES)


def stage(name):
    # The source of an exit is physical. The destination can be shuffled.
    origin = str(name).partition(" -> ")[0].split(": ", 1)[-1].removeprefix("EXTREME ").replace("Bongo-Bongo", "Bongo Bongo")
    if " MQ" in origin:
        return None
    for i, title in enumerate(TEMPLES):
        if origin.startswith((title, SCENES[i] + " Room", BOSSES[i])):
            return i
    return None


VAULTS = (("Forest", "Briar Crown"), ("Fire", "Cinder Forge"), ("Water", "Moonwell"),
          ("Spirit", "Twin Mirrors"), ("Shadow", "Veil of Night"))
BEACONS = {f"Dark World: {title} Beacon {n+1}": (390900000 + 3*i + n, f"Dark World: {element} Medallion")
           for i, (element, title) in enumerate(VAULTS) for n in range(3)}


class BeaconLocation(SohLocation):
    def can_reach_as_age(self, state, age):
        return state.has("Light Medallion", self.player) and state.has(self.medal, self.player)


def registry(normal):
    result = {name: pair[0] for name, pair in BEACONS.items()}
    for name, base in normal.items():
        if not base or not 0 < base < 200_000_000:
            continue
        index = stage(name)
        if index is None:
            continue
        result["Spirit Run: " + name] = base + SPIRIT
        if BOSSES[index] in name.replace("Bongo-Bongo", "Bongo Bongo").partition(" -> ")[0]:
            result["Boss Rush: " + name] = base + FIRE
    return result


def dark_revision(world):
    if getattr(world, "using_ut", False):
        return int(world.passthrough.get("extreme_soh_cvars", {}).get("DarkMedallionRevision", 0))
    return 2


def can_start(state, player, medal, world=None):
    if world is None:
        world = state.multiworld.worlds[player]
    if dark_revision(world):
        return state.has(medal, player)
    return state.has(medal, player) or (state.has("Light Medallion", player)
                                      and state.has("Dark World: " + medal, player))


def course_state(world, state, run):
    """Re-solve room events with direct temple or boss spawns and shared equipment."""
    p = world.player
    revision = getattr(state, "_dark_revision", 0)
    cache = state.__dict__.setdefault("_medal_views", {})
    cached = cache.get((p, run))
    if cached and cached[0] == revision:
        return cached[1]
    view = state.copy()
    view._medal_entrypoints = {p: world._medal_roots[run]}
    view.rule_builder_cache[p].clear()
    view._soh_extreme_invalidate(p)
    view._soh_extreme_age[p] = Ages.null
    view.stale[p] = True
    events = world._medal_events
    for loc in events:
        view.prog_items[p].pop(loc.item.name, None)
        regular = getattr(loc, "_regular_event", None)
        if regular is not None:
            view.advancements.discard(regular)
            view.locations_checked.discard(regular)
    view.advancements.difference_update(events)
    view.locations_checked.difference_update(events)
    view.sweep_for_advancements(locations=events)
    cache[p, run] = revision, view
    return view


class RunLocation(SohLocation):
    def can_reach_as_age(self, state, age):
        if not can_start(state, self.player, RUNS[self.run][1], self.owner_world):
            return False
        view = course_state(self.owner_world, state, self.run)
        for i in range(self.index):
            if not view.has(TEMPLES[i] + " Completed", self.player):
                return False
        return self.source.can_reach_as_age(view, age)


def create(world):
    if not getattr(world.options, OPTION).value:
        return
    active = set(world.passthrough.get("extreme_active_locations", ())) if world.using_ut else None
    locations = tuple(world.get_locations())
    # Both the stock rooms and native actor routes have independent entry
    # edges. Boss rush lands beyond the key door in both graphs.
    regions = {str(r.name): r for r in world.multiworld.get_regions(world.player)}
    world._medal_roots = {
        run: tuple(regions[key] for title in TEMPLES for prefix in ("", "EXTREME Enemy Route: ")
                   if (key := prefix + title + suffix) in regions)
        for run, suffix in ((SPIRIT, " Entryway"), (FIRE, " Boss Room"))
    }
    world._medal_events = tuple(
        loc for loc in locations if loc.address is None and loc.item and loc.item.code is None
        and loc.item.advancement and loc.item.player == world.player
        and str(loc.parent_region.name).removeprefix("EXTREME Enemy Route: ").startswith(TEMPLES))
    labels = getattr(world, "_er_labels", {})
    world._er_labels = labels
    child_slots = set(getattr(world, "_age_child_slots", ()))
    count = 0
    if world.options.add_dark_world.value and dark_revision(world) >= 2:
        for name, (address, medal) in BEACONS.items():
            if active is not None and address not in active:
                continue
            loc = BeaconLocation(world.player, name, address, regions["Menu"])
            loc.medal = medal
            loc.access_rule = lambda state, check=loc: check.can_reach(state)
            loc.item_rule = lambda item, m=medal: item.player != world.player or item.name not in ("Light Medallion", m)
            labels[address] = name.rsplit(" Beacon", 1)[0]
            loc.parent_region.locations.append(loc)
            count += 1
    for source in locations:
        base = source.address
        if not base or not 0 < base < 200_000_000:
            continue
        index = stage(source.name)
        if index is None:
            continue
        parent = str(source.parent_region.name)
        for run, (prefix, medal) in RUNS.items():
            if run == FIRE and parent != BOSS_ROOMS[index]:
                continue
            name = prefix + source.name
            address = base + run
            if active is not None and address not in active:
                continue
            assert world.location_name_to_id.get(name) == address, name
            loc = RunLocation(world.player, name, address, source.parent_region)
            loc.run, loc.index, loc.source, loc.owner_world = run, index, source, world
            loc.access_rule = lambda state, check=loc: check.can_reach(state)
            loc.item_rule = source.item_rule
            if hasattr(source, "_er_display_region"):
                loc._er_display_region = source._er_display_region
            if base in child_slots:
                child_slots.add(address)
            labels[address] = prefix + labels.get(base, str(source.name))
            source.parent_region.locations.append(loc)
            count += 1
    world._age_child_slots = frozenset(child_slots)
    if active is None:
        rewards = [world.create_filler() for _ in range(count)]
        world.item_pool.extend(rewards)
        world.multiworld.itempool.extend(rewards)
