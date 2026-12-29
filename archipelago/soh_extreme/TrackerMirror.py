"""Bounded, read-only UT -> C++ Check Finder transport.

The payload contains evaluated location IDs, not a second set of access rules.
No locations/items are granted or checked by this module. Strings use UTF-8.
"""
from __future__ import annotations
import base64
import struct
import logging
from .NpcSpeech import display_region
from typing import Any

PROTOCOL = "SOHExtremeFinder1"
# Release metadata for diagnostics; never require equal releases for display.
# Keep the wire format stable across release bumps; change its identifier only
# when the data layout changes and provide an explicit compatible decoder.
VERSION = "4.0.0"
TAG = "SOHExtremeUT"
MAX_ENTRIES = 30000
MAX_BYTES = 3000000
MAGIC = b"SEFT1\0"


def _integer(value: Any, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError("Invalid tracker protocol integer")
    return value


# Older games can receive only a single SEFT1 message. Shorten display
# text only when necessary. The client groups rows by physical ID and
# uses the exact trailing age tag for filtering.
_SHORT = (
    ("Dark World: ", "DW "), ("Enemy Defeat: ", "Kill "), ("Enemy Stun: ", "Stun "),
    ("Scene Transition: ", "Exit "), ("NPC Speech: ", "Talk "), ("EXTREME ", ""),
    ("Gossip Stone Read: ", "Read "), ("Break Sign: ", "Break "), ("Light Torch: ", "Light "),
    ("Inside Ganon's Castle", "GCst"), ("Ganons Castle", "GCst"), ("Ganon's Castle", "GCst"),
    ("Dodongo's Cavern", "DC"), ("Dodongos Cavern", "DC"), ("Gerudo Training Ground", "GTG"),
    ("Jabu Jabus Belly", "Jabu"), ("Jabu Jabu's Belly", "Jabu"),
    ("Bottom of the Well", "BotW"), ("Deku Tree", "DT"), ("Ice Cavern", "IC"),
    ("Forest Temple", "FoT"), ("Fire Temple", "FiT"), ("Water Temple", "WT"),
    ("Shadow Temple", "ShT"), ("Spirit Temple", "SpT"), ("Temple of Time", "ToT"),
    ("Hyrule Field", "HF"), ("Kokiri Forest", "KF"), ("Lost Woods", "LW"),
    ("Sacred Forest Meadow", "SFM"), ("Lake Hylia", "LH"), ("Death Mountain Trail", "DMT"),
    ("Death Mountain Crater", "DMC"), ("Kakariko Village", "Kak"), ("Lon Lon Ranch", "LLR"),
    ("Zora's Domain", "ZD"), ("Zoras Domain", "ZD"), ("Zora's River", "ZR"),
    ("Zoras River", "ZR"), ("Zora's Fountain", "ZF"), ("Zoras Fountain", "ZF"),
    ("Gerudo Fortress", "GF"), ("Gerudo Valley", "GV"), ("Desert Colossus", "Colossus"),
    ("Goron City", "GC"), ("Hyrule Castle", "HC"), ("Hyrule Market", "Market"),
    (" Room ", " Rm "), (" Entrance ", " Entry "), (" Source ", " Src "),
    (" - ", " "), (" -> ", " > "), ("Switch: ", "Sw "), (" Actor ", " #"),
)

def _short_name(label):
    for old, new in _SHORT:
        label = label.replace(old, new)
    return label

# Leave headroom for both the AP JSON envelope and the legacy game callback.
SINGLE_LIMIT = 990000
PART_SIZE = 448000


def _legacy_names(rows, budget):
    labels = [_short_name(row["name"]) for row in rows]
    # For exceptionally large manifests retain the exact ID and age tag,
    # abbreviating the longest labels first. Never discard a check or status.
    excess = sum(len(name.encode("utf-8")) for name in labels) - budget
    if excess > 0:
        for idx in sorted(range(len(rows)), key=lambda i: -len(labels[i])):
            name = labels[idx]
            suffix = next((tag for tag in (" [Child]", " [Adult]", " [Any age]",
                          " [Child only]", " [Adult only]", " [Child / Adult]")
                           if name.endswith(tag)), "")
            short = "#" + str(rows[idx]["id"]) + suffix
            saved = len(name.encode("utf-8")) - len(short)
            if saved > 0:
                labels[idx] = short
                excess -= saved
            if excess <= 0:
                break
    return labels


def clock_window(clock):
    """The exact boundaries of FrozenClockWindow and TrackerClockWindow."""
    if clock is None:
        return None
    return ((1 if 0x4555 <= clock < 0x5000 else 0)
            | (2 if 0xC000 < clock < 0xE000 else 0)
            | (4 if clock <= 0x3555 or clock > 0xD556 else 0)
            | (8 if 0x4555 <= clock < 0xB889 else 0))


def encode_snapshot(*, nonce: str, request: int, revision: int, slot: int,
                    producer: str, received: int, active: set[int], checked: set[int],
                    rows: list[dict], manual_count: int = 0, ignored_count: int = 0,
                    version: str = VERSION, live_shields: int | None = None,
                    live_time: int | None = None, live_clock: int | None = None,
                    live_time_flags: int = 0, live_ammo: int | None = None,
                    live_ammo_owned: int = 0, live_rupees: int = 0,
                    live_ammo_flags: int = 0, live_ammo_state: int = 0,
                    ammo_refills: int = 0, allow_parts: bool = False,
                    base_revision: int = 0) -> str:
    if not nonce or len(nonce) > 64 or not producer or len(producer) > 64:
        raise ValueError("Invalid tracker session identity")
    if len(active) > MAX_ENTRIES or len(rows) > MAX_ENTRIES or not checked <= active:
        raise ValueError("Invalid tracker location manifest")
    if base_revision:
        if active or checked or rows or not allow_parts or not 0 < base_revision < revision:
            raise ValueError("Invalid tracker refresh")
        out = bytearray(b"SEFH1\0" + struct.pack("<Q", base_revision))
    else:
        out = bytearray(MAGIC)
    def u32(n): out.extend(struct.pack("<I", _integer(n, 0, 0xffffffff)))
    def u64(n): out.extend(struct.pack("<Q", _integer(n, 0, 0xffffffffffffffff)))
    def text(s):
        if not isinstance(s, str) or any(ord(c) < 32 or ord(c) == 127 for c in s):
            raise ValueError("Invalid tracker label")
        b = s.encode("utf-8")
        if len(b) > 2048: raise ValueError("Tracker label too long")
        out.extend(struct.pack("<H",len(b)));out.extend(b)
    text(nonce); text(producer); text(version)
    u32(slot);u64(request);u64(revision);u64(received)
    u32(manual_count);u32(ignored_count)
    u32(0xffffffff if live_shields is None else _integer(live_shields, 0, 3))
    for ids in (active, checked):
        u32(len(ids))
        for i in sorted(ids):u64(_integer(i, 1, 0x7fffffffffffffff))
    u32(len(rows));seen=set()
    rows_start = len(out)
    for row in rows:
        i=_integer(row['id'],1,0x7fffffffffffffff)
        if i in seen or i not in active or i in checked:
            raise ValueError("Duplicate, inactive, or checked tracker row")
        seen.add(i);u64(i)
        out.append(_integer(row['state'],1,4))
        text(row['name']);text(row['region'])
    rows_end = len(out)
    # Append only for a client that requested this extension. Older clients
    # continue receiving the original wire layout, independent of release labels.
    if live_time is not None:
        out.extend(b'TIME');u32(_integer(live_time, 0, 1))
    if live_clock is not None:
        if live_time is None:raise ValueError("Clock extension needs a phase")
        out.extend(b'CLCK');u32(_integer(live_clock, 0, 0xffff));u32(_integer(live_time_flags, 0, 3))
    # Explicitly negotiated by the managed client. Older clients keep their
    # original payload and continue to display checks without this extension.
    if live_ammo is not None:
        if live_clock is None:raise ValueError("Ammo extension needs a live clock")
        if live_ammo & ~live_ammo_owned:raise ValueError("Ammo without an owned container")
        out.extend(b'AMMO')
        for value in (live_ammo, live_ammo_owned):u32(_integer(value, 0, 31))
        u32(_integer(live_rupees, 0, 65535));u32(_integer(live_ammo_flags, 0, 3))
        u64(_integer(live_ammo_state, 1, 0xffffffffffffffff))
        u32(_integer(ammo_refills, 0, 31))
    limit = MAX_BYTES if allow_parts else SINGLE_LIMIT * 3 // 4
    if len(out) > limit:
        extensions = out[rows_end:]
        del out[rows_start:]
        labels = _legacy_names(rows, limit - rows_start - len(extensions) - 13 * len(rows))
        for row, label in zip(rows, labels):
            u64(row["id"])
            out.append(row["state"])
            text(label)
            text("")
        out.extend(extensions)
    if len(out) > limit:
        raise ValueError("Tracker snapshot too large")
    return base64.b64encode(out).decode('ascii')


def snapshot_rows(core, tracker_state, world, active: set[int], checked: set[int]) -> list[dict]:
    """Use the exact returned normal/glitched lists displayed by UT.

    UT's returned lists alone decide which checks are shown. Age annotations
    query those same rules using a copy of UT's evaluated inventory/events;
    they do not add/remove checks or change UT's state or filters.
    """
    normal=list(tracker_state.in_logic_locations)
    glitched=list(tracker_state.glitched_locations) if core.enable_glitched_logic else []
    aliases=getattr(core,'location_alias_map',{})
    rows=[];seen=set()
    for status,names in ((1,normal),(2,glitched)):
        state=getattr(tracker_state,'state' if status==1 else 'glitches_state',None)
        age_state=state.copy() if state is not None and names else None
        for name in names:
            try:
                loc=world.get_location(name)
                i=loc.address
            except Exception:
                # A broken lookup must not blank all the OTHER proven checks.
                # If this source knows the network ID, show that one check as
                # unverified rather than incorrectly claiming it reachable.
                i=getattr(world, 'location_name_to_id', {}).get(name)
                if type(i) is int and i in active and i not in checked and i not in seen:
                    seen.add(i)
                    rows.append({'id':i,'state':3,'name':str(name),'region':'Unverified location'})
                continue
            if type(i) is not int:
                continue  # Non-network events are not location checks.
            if i not in active or i in checked:
                # Newer APWorlds may define locations not present in an older
                # seed. The live server manifest, not the local source catalog,
                # decides which checks belong to this connection.
                continue
            if i in seen:
                # Keep the first (normal before glitched) result, avoiding a
                # single duplicate from discarding the rest of the snapshot.
                continue
            seen.add(i)
            label=getattr(world,"_er_labels",{}).get(i,str(loc.name))
            if i in aliases:label+=' ('+str(aliases[i])+')'
            if (age_state is not None and hasattr(loc,'can_reach_as_age') and
                    not hasattr(loc, 'transition_age') and not label.endswith((' [Child]', ' [Adult]', ' [Any age]'))):
                # Age-dependent scene checks already carry [Child]/[Adult] in
                # their permanent identity. Don't append the same age twice.
                # Keep transport-only use independent of AP's rule modules.
                from ._vendor_oot_soh.Enums import Ages
                try:
                    child=loc.can_reach_as_age(age_state,Ages.CHILD)
                    adult=loc.can_reach_as_age(age_state,Ages.ADULT)
                    if child and adult:label+=' [Any age]'
                    elif child:label+=' [Child]'
                    elif adult:label+=' [Adult]'
                except Exception:
                    # UT has already evaluated this location's reachability.
                    # Only its optional age annotation is unverified.
                    logging.getLogger('Client').warning('Unable to annotate age of AP location %d',i)
            try:
                region=display_region(loc)
            except Exception:
                region='Unassigned region'
            rows.append({'id':i,'state':status,'name':label,'region':region})
    # Age-dependent scene/room checks are AP-only locations, not stock SoH
    # checks. Some Universal Tracker versions omit these extra numeric locations
    # from their default location enumeration even though their source regions
    # and access rules are fully evaluated in the real CollectionState.  They
    # must still appear in Check Finder when their *physical source* is usable.
    #
    # The server manifest remains authoritative: do not recreate retired
    # checks, and never use a destination's region as proof of source access.
    # Evaluate on a COPY so age switching / region cache invalidation cannot
    # change UT's own inventory or cached frontier.
    probe_state = getattr(tracker_state, 'state', None)
    transition_entries = getattr(world, '_scene_transition_entries', ())
    if probe_state is not None and transition_entries:
        probe_state = probe_state.copy()
        player = world.player
        # The seed's ER mapping is installed after UT constructs its initial
        # CollectionState. Flush both generic and SOH-specific cached regions
        # before checking source locations against the final shuffled graph.
        if hasattr(probe_state, '_soh_extreme_invalidate'):
            probe_state._soh_extreme_invalidate(player)
        if hasattr(probe_state, 'reachable_regions'):
            probe_state.reachable_regions[player] = set()
        if hasattr(probe_state, 'blocked_connections'):
            probe_state.blocked_connections[player] = set()
        if hasattr(probe_state, 'stale'):
            probe_state.stale[player] = True
        for entry in transition_entries:
            check_id = entry['id']
            if check_id not in active or check_id in checked or check_id in seen:
                continue
            try:
                location = world.get_location(entry['name'])
                reachable = location.can_reach(probe_state)
                if not reachable:
                    continue
                label = getattr(world, '_er_labels', {}).get(check_id, str(location.name))
                region = display_region(location)
                row_state = 1
            except Exception:
                # One native transition actor may have an invalid inherited
                # rule/room anchor. Preserve all other proven checks.
                label = str(entry.get('name', f'AP location {check_id}'))
                region = 'Unverified location'
                row_state = 3
            seen.add(check_id)
            rows.append({'id': check_id, 'state': row_state,
                         'name': label, 'region': region})
    # An AP location can be active and physically present without appearing
    # in Universal Tracker's proven in-logic or glitched enumeration. This is
    # especially common for custom enemy drops and age-dependent chests. Not
    # including those rows makes the native Check Finder *look* as though the
    # location was never generated, even when the server owns it.
    #
    # The manifest is authoritative for membership; UT is authoritative for
    # accessibility. All other active, unchecked locations are explicitly
    # UNVERIFIED (state 3), never guessed reachable.
    # Universal Tracker intentionally reports accessible/glitched checks, not
    # every inaccessible check.  The game needs the COMPLETE logic state for
    # every active seed location. Evaluate those missing from UT's report
    # against the *generated* APWorld's real access rules on copies of UT's
    # CollectionState. This respects the slot's age, dungeon, soul, switch,
    # entrance, and item requirements; it does not approximate access from a
    # location's name or region.  No item/check is granted by this process.
    missing = active.difference(checked, seen)
    if missing:
        by_id = {}
        try:
            by_id = {loc.address: loc for loc in world.get_locations()
                     if type(loc.address) is int}
        except Exception:
            logging.getLogger('Client').exception(
                'SOH-EXTREME: unable to enumerate generated APWorld locations')

        by_name = {}
        for name, loc_id in getattr(world, 'location_name_to_id', {}).items():
            if type(loc_id) is int and loc_id in missing and loc_id not in by_name:
                by_name[loc_id] = str(name)
        child_slots = getattr(world, "_age_child_slots", ())

        def make_rule_state(source):
            if source is None:
                return None
            state = source.copy()
            player = world.player
            # The complete, shuffled entrance map may have been installed
            # AFTER CollectionState was first constructed. Do not reuse a
            # pre-shuffle cached frontier when evaluating these checks.
            if hasattr(state, '_soh_extreme_invalidate'):
                state._soh_extreme_invalidate(player)
            if hasattr(state, 'reachable_regions'):
                state.reachable_regions[player] = set()
            if hasattr(state, 'blocked_connections'):
                state.blocked_connections[player] = set()
            if hasattr(state, 'stale'):
                state.stale[player] = True
            return state

        rule_state = make_rule_state(getattr(tracker_state, 'state', None))
        glitch_state = (make_rule_state(getattr(tracker_state, 'glitches_state', None))
                        if core.enable_glitched_logic else None)
        for check_id in sorted(missing):
            loc = by_id.get(check_id)
            if loc is not None:
                label = getattr(world, '_er_labels', {}).get(check_id, str(loc.name))
                try:
                    region = display_region(loc)
                except Exception:
                    region = 'Unassigned region'
                try:
                    if rule_state is None:
                        state = 3  # no inventory snapshot, cannot evaluate
                    elif loc.can_reach(rule_state):
                        state = 1  # accessible with the complete APWorld rule
                    elif glitch_state is not None and loc.can_reach(glitch_state):
                        state = 2
                    else:
                        state = 4  # complete rule evaluated; currently blocked
                except Exception:
                    logging.getLogger('Client').exception(
                        'SOH-EXTREME: unable to evaluate AP location %s', check_id)
                    state = 3  # never mislabel a failed rule as inaccessible
                if state in (1, 2) and hasattr(loc, 'can_reach_as_age') and not hasattr(loc, 'transition_age'):
                    # Use the generated access rule again for age annotations,
                    # rather than guessing from an entrance destination.
                    try:
                        from ._vendor_oot_soh.Enums import Ages
                        age_probe = rule_state if state == 1 else glitch_state
                        child = loc.can_reach_as_age(age_probe, Ages.CHILD)
                        adult = loc.can_reach_as_age(age_probe, Ages.ADULT)
                        if not str(label).endswith((' [Child]', ' [Adult]', ' [Any age]')):
                            if child and adult: label += ' [Any age]'
                            elif child: label += ' [Child]'
                            elif adult: label += ' [Adult]'
                    except Exception:
                        logging.getLogger('Client').warning(
                            'Unable to annotate the age of AP location %s', check_id)
            else:
                # The server knows this ID, but this installed APWorld cannot
                # supply its generated location/access rule. Fail closed.
                label = by_name.get(check_id, f'AP location {check_id}')
                region = 'Unverified region'
                state = 3
            # The base ID is the Child variant when this seed splits a chest.
            if check_id in child_slots and not str(label).endswith(' [Child]'):
                label += ' [Child]'
            rows.append({'id': check_id, 'state': state,
                         'name': str(label), 'region': region})
    rows.sort(key=lambda r:(r['state'],r['region'],r['name'],r['id']))
    return rows
