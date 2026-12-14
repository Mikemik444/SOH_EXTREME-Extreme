"""Physical entrances blocked by movable/breakable boulders or covering rocks.

These IDs refer to *source* openings in EntranceCatalog.json.  Their
Rock/Boulder Soul requirement must travel with the source when shuffled.  A
reverse path into the overworld is not normally Soul-dependent just because
its vanilla counterpart was covered by a boulder. The HC Din's Fire fountain
exit is an explicit exception: it leads through the blocked crawlspace itself.

Do not place generic bombable ground holes, Song of Storms holes, tree holes,
or bombable *walls* here unless a real rock/boulder blocks that doorway.
"""

# 4: DMT rock outside Dodongo's Cavern (BgSpot16Bombstone)
# 1214: DMC Great Fairy entrance, Hammer boulders
# 1400: HC Boulder Crawlspace to Din's Fire fountain
# Grottos: uncovered by rock/boulder or Silver Gauntlets/Hammer.
# 1817/1818 are Lost Woods grottos hidden under rock obstructions.
BOULDER_BLOCKED_ENDPOINTS = frozenset({
    4, 1214, 1400,
    1792, 1795, 1797, 1798, 1801, 1807, 1808, 1812, 1817, 1818, 1823,
})

# These source edges already include the age-specific obstacle and the
# unobstructed Adult route. Keep their physical soul in the region census,
# but never stack an all-ages soul on their exits or transition checks.
AGE_SPECIFIC_BOULDER_ENDPOINTS = frozenset({4})

# Actor/obstacle-specific categories. Do NOT treat every obstructed opening
# as a Normal Boulder: the Hammer-only red boulder and the small Rock at the
# Gerudo Valley ledge have different items. These are physical SOURCE gates.
# The check following a randomized exit uses the same source gate.
ENDPOINT_SOUL_KINDS = {
    4: "Normal Boulder Soul",           # DMT Dodongo's Cavern bombstone
    1214: "Red Boulder Soul",          # DMC Great Fairy hammer red boulders
    1400: "Normal Boulder Soul",       # HC Din's Fire boulder crawlspace
    1792: "Normal Boulder Soul",       # Desert Colossus buried grotto
    1795: "Normal Boulder Soul",       # Zora's River raised boulder
    1797: "Red Boulder Soul",          # DMC Hammer Grotto
    1798: "Normal Boulder Soul",       # DMC Upper Grotto
    1801: "Normal Boulder Soul",       # DMT Cow Grotto
    1807: "Normal Boulder Soul",       # HF northwest boulder grotto
    1808: "Normal Boulder Soul",       # HF near Market boulder grotto
    1812: "Normal Boulder Soul",       # HF southeast boulder grotto
    1817: "Normal Boulder Soul",       # LW North Grotto
    1818: "Normal Boulder Soul",       # LW Tunnel Grotto
    1823: "Rock Soul",                  # GV silver rock *small* grotto obstruction:
                                         # native route uses CanBreakRocks()
}
assert set(ENDPOINT_SOUL_KINDS) == BOULDER_BLOCKED_ENDPOINTS

# Scene Transition checks normally inherit the *forward* physical source
# obstacle.  Din's Fire fountain is the exception: its exit deposits Link
# inside the very same blocked HC boulder crawlspace. Merely reaching the
# fountain through a shuffled entrance does not grant its exit check without
# the Hyrule Castle Normal Boulder Soul.
#
# This check-only exception must NOT make all reverse grotto/fountain exits
# Soul-gated. Entrances themselves retain their endpoint source rules.
SCENE_CHECK_SOUL_KINDS = dict(ENDPOINT_SOUL_KINDS)
SCENE_CHECK_SOUL_KINDS[832] = "Normal Boulder Soul"  # HC fountain -> boulder crawlspace
BOULDER_BLOCKED_SCENE_CHECKS = frozenset(
    11000000 + endpoint for endpoint in SCENE_CHECK_SOUL_KINDS)
