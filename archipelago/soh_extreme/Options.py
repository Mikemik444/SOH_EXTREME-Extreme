from dataclasses import dataclass, fields
from Options import Toggle, Choice, Range, OptionGroup, OptionSet
from ._vendor_oot_soh.Options import AgeInteractionChoice, FirstInteraction, SohOptions, soh_option_groups
from .EntranceOptions import *
from .SongNotes import SONG_NOTE_KEYS, normalize_song_selection

class ShuffleCrossAgeEquipment(Toggle):
    """Shuffle two copies of Progressive Cross-Age Equipment (default Off).

    The first grants Child Link the ability to equip adult-only gear. The
    second also lets Adult Link equip child-only gear, including swords and
    shields. It never grants the actual weapons, tunics, boots or ammo.
    """
    display_name = "Shuffle Cross-Age Equipment"
    default = 0

class ShuffleRoll(Toggle):
    """Shuffle the ability to roll."""
    display_name = "Shuffle Roll"

class ShuffleGrab(Toggle):
    """Shuffle Link's basic grab/lift ability (Power Bracelet tier)."""
    display_name = "Shuffle Grab / Power Bracelet"

class ShuffleClimb(Toggle):
    """Shuffle the ability to climb climbable surfaces."""
    display_name = "Shuffle Climb"

class ShuffleCrawl(Toggle):
    """Shuffle the ability to crawl through crawlspaces."""
    display_name = "Shuffle Crawl"

class ShuffleAdultLinkAbilityToCrawl(Toggle):
    """Add a separate Adult Crawl ability.  Adult Link can use crawlspaces only after receiving the item.

    When Shuffle Crawl is also enabled, adult Link needs both Crawl and Adult Link Crawl.
    """
    display_name = "Shuffle Adult Link Ability to Crawl"
    default = 0

class ShuffleSpeak(Choice):
    """Speech ability: one shared Speak item or one item per language."""
    display_name = "Shuffle Speak"
    option_off = 0
    option_on = 1
    option_individual_languages = 2
    default = 0

class ShuffleOpenChest(Choice):
    """Shuffle chest-opening ability. Progressive requires a second copy for large chests."""
    display_name = "Shuffle Open Chest"
    option_off = 0
    option_on = 1
    option_progressive = 2
    default = 0

class ShuffleEnemyDrops(Toggle):
    """The first defeat of each finite vanilla enemy placement is an Archipelago check.

    Every placed enemy instance has its own persistent check. Re-killing the same
    placement cannot resend it; ordinary native randomized drops continue normally
    after that placement's AP check is complete.
    """
    display_name = "Shuffle Enemy Drops"

class ShuffleEnemySoul(Choice):
    display_name = "Shuffle Enemy Soul"
    option_off = 0
    option_all_enemies_as_1 = 1
    option_individual_enemies = 2
    default = 0

class EnemySoulBehavior(Choice):
    display_name = "Enemy Soul Locked Behavior"
    option_gone_until_found = 0
    option_invincible_until_found = 1
    default = 0
class ShuffleNpcSoul(Choice):
    """Off, global, regional, or regional/global alternative."""
    display_name = "Shuffle NPC Soul"
    option_false = 0
    option_true = 1
    option_regions = 2
    option_regions_and_global = 3
    default = 0
class ShuffleAnimalSoul(Choice):
    display_name = "Shuffle Animal Soul"
    option_off = 0
    option_all_animals_as_1 = 1
    option_individual_animals = 2
    default = 0
class ShufflePotSoul(Choice):
    """Off, one global Pot Soul, or one Soul per native check area."""
    display_name = "Shuffle Pot Soul"
    option_false = 0
    option_true = 1
    option_regions = 2
    option_regions_and_global = 3
    default = 0
class ShuffleCrateSoul(Toggle):
    display_name = "Shuffle Crate Soul"
class ShuffleGrassSoul(Choice):
    """Grass Soul can be one item, one item per area, or one per N named patches."""
    display_name = "Shuffle Grass Soul"
    option_false = 0
    option_true = 1
    option_regions = 2
    option_sections = 3
    option_regions_and_global = 4
    default = 0

class ShuffleSectionCount(Range):
    """Grass patches per Section Soul (1-50, default 5).

    A value of 1 gives every named grass placement its own Section Soul.
    Archipelago's Range parser also supports `random`, which picks one
    uniformly random size from 1-50 for each newly generated seed. The resolved
    integer is exported to both the native client and Universal Tracker.
    Invalid integers must raise an error instead of being clamped.
    """
    display_name = "Grass Soul Section Size"
    range_start = 1
    range_end = 50
    default = 5

    def __init__(self, value: int):
        if type(value) is not int or not self.range_start <= value <= self.range_end:
            raise ValueError(
                f"shuffle_section_count must be a whole number between "
                f"{self.range_start} and {self.range_end}; received {value!r}"
            )
        super().__init__(value)

class ShuffleBushSoul(Toggle):
    display_name = "Shuffle Bush Soul"

class ShuffleRockSoul(Choice):
    """Small carryable Rock Souls, independent of Boulder Souls and Rock Sanity.

    The Regions mode creates a Soul only for physical areas with at least one
    small rock or a rock-blocked entrance, even with Rock Sanity disabled.
    """
    display_name = "Shuffle Rock Soul"
    option_false = 0
    option_true = 1
    option_regions = 2
    option_regions_and_global = 3
    default = 0

class ShuffleBoulderSoul(Choice):
    """Add four independent progression items: Normal, Red (hammer-breakable),
    Silver, and Golden Boulder Souls. Strength upgrades are still needed
    to lift the corresponding large rocks and heavy blocks.
    """
    display_name = "Shuffle Boulder Souls (Normal / Red / Silver / Golden)"
    option_false = 0
    option_true = 1
    option_regions = 2
    option_regions_and_global = 3
    default = 0
class ShuffleTreeSoul(Toggle):
    display_name = "Shuffle Tree Soul"
class ShuffleBeehiveSoul(Toggle):
    display_name = "Shuffle Beehive Soul"
class ShuffleSignSoul(Toggle):
    display_name = "Shuffle Sign Soul"
class ShuffleSkulltulaSoul(Toggle):
    display_name = "Shuffle Skulltula Soul"
class ShuffleBusinessScrubSoul(Toggle):
    display_name = "Shuffle Scrub Soul"
class ShuffleShovel(Toggle):
    display_name = "Shuffle Shovel"
class ShuffleBeanSouls(Toggle):
    """Shuffle the ten native per-area Bean Souls."""
    display_name = "Shuffle Bean Souls"
class SongCheckLocations(Toggle):
    """Each eligible physical song-effect spot will be a separate AP check.

    Owned effects activate on scene entry. Play the correct song at the spot
    to send its separate check, in either order. Walk up to an unlocked
    Water Temple emblem to select that level. Board the boat to start it.
    """
    display_name = "Song Check Locations"
    default = 0

class ShuffleDivingGameRupees(Toggle):
    """Thirty diving-game rupees across three rounds become independent AP checks.

    Stage 1 has 5 pickups, stage 2 has 10, stage 3 has 15. The existing
    Silver Scale prize remains attached to the original first-stage win.
    """
    display_name = "Shuffle Diving Game Rupees (3 Stages)"
    default = 0

class SwitchSendsCheck(FirstInteraction):
    """False disables physical switch checks. True shares each check across ages.
    Age-dependent gives Child and Adult separate checks for reachable actions.
    Standing on a floor plate submits its On AP location without activating it.

    True two-position toggles need separate activation checks for both states.
    Timed and toggle switches also have checks, and are physically usable only
    after their matching unlock item has been received.
    """
    display_name = "Switch Sends Check"
    default = 0

class SwitchFlagItem(FirstInteraction):
    """False uses ordinary switches. True gives each scene flag one shared item.
    Age-dependent gives each age its own unlock for the dungeons it can enter.
    This does not change Switch Sends Check.

    Owned switches activate on scene entry or receipt in that scene. Timers,
    toggles and pressure plates then behave normally. Activation alone
    never sends a check. Enable Switch Sends Check for physical checks.
    """
    display_name = "Switch Flag Item"
    default = 0

class AgeDependentChests(Choice):
    """Give each eligible physical chest an independent Child and Adult reward.

    Off uses the original single chest reward/flag. Overworld applies to chests
    outside dungeons; Dungeons restricts it to dungeons; All includes both.
    A second reward is never
    added for an age that cannot physically reach the chest with full items.
    Requires a new seed and the matching SOH-EXTREME native client.
    """
    display_name = "Age Dependent Chests"
    option_off = 0
    option_overworld = 1
    option_all = 2
    option_dungeons = 3
    default = 0

class GossipStoneReadChecks(FirstInteraction):
    """False disables reads. True shares each read. Age-dependent gives a
    separate reward for each age that can reach the same stone.
    Add one independent AP reward for first talking to each uniquely identifiable
    Gossip Stone (40 total). This is separate from fairy drops and NPC Speech.
    Hints themselves remain normal. Stones lacking reliable actor identity are
    intentionally excluded to prevent misreported checks.
    """
    display_name = "Gossip Stone Read Checks"
    default = 0

class BombableWallChecks(Choice):
    """One separate AP check per identified breakable wall or floor when destroyed.

    Verified dungeon walls, Goron City breakable walls, and overworld obstacles
    are cataloged from the game assets. The Dodongo's Cavern entrance boulder
    is a distinct destruction check and still requires its Boulder Soul.
    Age/room/setup variants sharing one persistent scene switch grant only
    one reward, so every generated check can actually be collected.
    Ambiguous scene-shared and scripted actors are excluded.
    """
    display_name="Bombable Wall Destruction Checks"
    option_off=0
    option_dungeons=1
    option_overworld=2
    option_all=3
    default=0

class WebDestructionChecks(Toggle):
    """One AP check per uniquely identified Deku Tree web, on destruction."""
    display_name="Web Destruction Checks"
    default=0

class SceneTransitionChecks(Choice):
    """Physical first-traversal checks for scene entrances and dungeon doors.

    Disabled: no checks.
    Enabled: one check per directed crossing, regardless of Link's age.
    Age Dependent: independently check Child and Adult crossings, but only for
    ages supported by the physical source. The AP client must be rebuilt to
    report the age-specific server ID. New seed required for changing modes.
    """
    display_name = "Scene Transition Checks"
    option_disabled = 0
    option_enabled = 1
    option_age_dependent = 2
    alias_off = 0
    alias_on = 1
    alias_no = 0
    alias_yes = 1
    default = 0

class NpcSpeechSanity(FirstInteraction):
    """The first conversation with each catalogued NPC is an Archipelago check.
    False disables checks. True shares the first talk. Age-dependent gives
    each reachable age its own first talk. Moving characters and transformed
    versions share one check; a shopkeeper has one check, not one per shelf.
    NPC Soul, the NPC's language, and physical access apply when shuffled.
    Changing this option or upgrading a legacy speech seed requires generation
    with the matching APWorld; a client update cannot add server locations.
    """
    display_name = "NPC Speech Sanity"

class SongNoteShuffle(Choice):
    """Split the songs selected by Song Note Songs into Progressive song items.

    Collect the required copies of Progressive [Song]: 6 for most songs,
    8 for Bolero, 5 for Serenade, and 7 for Nocturne. Playing still requires
    an Ocarina and its shuffled buttons. Selected songs' notes use the normal
    item pool; unselected songs keep the ordinary Shuffle Songs placement mode.
    Starting with a selected song grants its complete note group. Selecting
    all splits all twelve songs into the existing 74 Progressive song copies.
    """
    display_name = "Song Note Shuffle"
    option_off = 0
    option_individual_notes = 1
    default = 0

class SongNoteSongs(OptionSet):
    """Songs to split when Song Note Shuffle is Individual Notes.

    Use all for every song, or a list of song names. Accepted keys:
    zeldas_lullaby, eponas_song, sarias_song, suns_song, song_of_time,
    song_of_storms, minuet_of_forest, bolero_of_fire, serenade_of_water,
    requiem_of_spirit, nocturne_of_shadow, prelude_of_light.
    Full names such as Zelda's Lullaby are also accepted. Unselected songs
    remain complete songs; an empty list splits none. This list is ignored
    when Song Note Shuffle is off. All overrides any additional listed songs.
    """
    display_name = "Song Note Songs"
    valid_keys = frozenset({"all", *SONG_NOTE_KEYS})
    default = frozenset({"all"})

    def __init__(self, value, random_str=None):
        super().__init__(normalize_song_selection(value), random_str)


class ShuffleFlowOfTime(Toggle):
    """Freeze normal time progression until Flow of Time is collected.

    Sun's Song can still select day or night when it can be played. Time stays
    at the selected phase until Flow of Time is found.
    """
    display_name = "Shuffle Flow of Time"

class FrozenStartingTime(Choice):
    display_name = "Frozen Starting Time"
    # "random" is reserved by Archipelago's Choice metaclass. Keep the
    # native zero sentinel under a valid name, accepting legacy YAML below.
    option_randomized = 0
    option_dawn = 1
    option_day = 2
    option_dusk = 3
    option_night = 4
    default = 0

    @classmethod
    def from_text(cls, text: str):
        if text.lower() == "random":
            return cls(cls.option_randomized)
        return super().from_text(text)

class TimeSpeedAfterUnlock(Choice):
    display_name = "Time Speed After Unlock"
    option_normal = 0
    option_2x = 1
    option_3x = 2
    option_4x = 3
    default = 0

class DeathLink(Toggle):
    """Send your deaths to other DeathLink players and receive theirs."""
    display_name = "Death Link"

class TrapLink(Toggle):
    """Share received traps with other players using the Archipelago TrapLink protocol."""
    display_name = "Trap Link"

class ExtremeTrapPool(Choice):
    display_name = "Extreme Trap Pool"
    option_off = 0
    option_ice_only = 1
    option_expanded = 2
    default = 0
class ExtremeIceTraps(Toggle):
    display_name = "Extreme Ice Traps"
class ExtremeFireTraps(Toggle):
    display_name = "Extreme Fire Traps"
class ExtremeSlowTraps(Toggle):
    display_name = "Extreme Slow Traps"
class ExtremeMagicSuckTraps(Toggle):
    display_name = "Extreme Magic Suck Traps"
class ExtremeHealthDrainTraps(Toggle):
    display_name = "Extreme Health Drain Traps"
class ExtremeTrapFillerReplacement(Range):
    display_name = "Extreme Trap Filler Replacement %"
    range_start = 0
    range_end = 100
    default = 0


# Native location families added by the SOH-EXTREME Ship fork but not present in
# the stock Archipelago-SoH option dataclass.  These are first-class AP options
# so an AP save never inherits an invisible local randomizer value.
class ShuffleRocks(FirstInteraction):
    """False disables small rock checks. True gives one reward per rock.
    Age-dependent gives a reward at each reachable age. Boulders are separate.
    """
    display_name = "Shuffle Rocks"
class ShuffleBoulders(Choice):
    """Which boulder locations become checks (separate from Boulder Souls)."""
    display_name = "Shuffle Boulders"
    option_off = 0
    option_dungeons = 1
    option_overworld = 2
    option_all = 3
    default = 0
class ShuffleBushes(Toggle):
    display_name = "Shuffle Bushes"
class ShuffleIcicles(Toggle):
    display_name = "Shuffle Icicles / Stalagmites"
class ShuffleRedIce(Toggle):
    display_name = "Shuffle Red Ice"
class BreakableSignChecks(FirstInteraction):
    """Receive a check when a piece breaks off a wooden sign.
    False disables break checks. True shares each reward. Age-dependent
    gives each reachable age its own reward. Independent of Shuffle Signs.
    """
    display_name = "Breakable Sign Checks"


class ShuffleSigns(AgeInteractionChoice):
    """False / off disables signs. True / all shuffles every sign.
    Age-dependent gives each reachable age a reward for reading the sign.
    The one-time Royal Tomb opening stays shared. Dungeon and overworld
    scopes keep one shared reward per sign.
    """
    display_name = "Shuffle Signs"
    option_off = 0
    option_dungeons = 1
    option_overworld = 2
    option_all = 3
    option_age_dependent = 4
    alias_false = 0
    alias_true = 3
    default = 0
class ShuffleBeggar(Toggle):
    display_name = "Shuffle Market Beggar"
class ShuffleChestMinigame(Toggle):
    display_name = "Shuffle Treasure Chest Game"
class ShuffleWonderItems(Choice):
    display_name = "Shuffle Wonder Items"
    option_off = 0
    option_dungeons = 1
    option_overworld = 2
    option_all = 3
    default = 0
class ShuffleSilver(Choice):
    display_name = "Shuffle Silver Rupees"
    option_off = 0
    option_on = 1
    option_wallet = 2
    option_start_with = 3
    default = 0
class ShuffleButterflyFairies(Toggle):
    display_name = "Shuffle Butterfly Fairies"

@dataclass
class SohExtremeOptions(SohOptions):
    shuffle_overworld_entrances: ShuffleOverworldEntrances
    shuffle_interior_entrances: ShuffleInteriorEntrances
    shuffle_dungeon_entrances: ShuffleDungeonEntrances
    shuffle_grotto_entrances: ShuffleGrottoEntrances
    shuffle_boss_entrances: ShuffleBossEntrances
    shuffle_one_way_entrances: ShuffleOneWayEntrances
    shuffle_wallmaster_pickups: ShuffleWallmasterPickups
    shuffle_owl_drops: ShuffleOwlDrops
    shuffle_warp_songs: ShuffleWarpSongs
    shuffle_child_spawn: ShuffleChildSpawn
    shuffle_adult_spawn: ShuffleAdultSpawn
    shuffle_dungeon_doors: ShuffleDungeonDoors
    mixed_entrance_pools: MixedEntrancePools
    entrance_reachability: EntranceReachability
    shuffle_rocks: ShuffleRocks
    shuffle_boulders: ShuffleBoulders
    shuffle_bushes: ShuffleBushes
    shuffle_icicles: ShuffleIcicles
    shuffle_red_ice: ShuffleRedIce
    shuffle_signs: ShuffleSigns
    breakable_sign_checks: BreakableSignChecks
    shuffle_beggar: ShuffleBeggar
    shuffle_chest_minigame: ShuffleChestMinigame
    shuffle_wonder_items: ShuffleWonderItems
    shuffle_silver: ShuffleSilver
    shuffle_butterfly_fairies: ShuffleButterflyFairies
    shuffle_cross_age_equipment: ShuffleCrossAgeEquipment
    shuffle_roll: ShuffleRoll
    shuffle_grab: ShuffleGrab
    shuffle_climb: ShuffleClimb
    shuffle_crawl: ShuffleCrawl
    shuffle_adult_link_ability_to_crawl: ShuffleAdultLinkAbilityToCrawl
    shuffle_speak: ShuffleSpeak
    shuffle_open_chest: ShuffleOpenChest
    shuffle_enemy_drops: ShuffleEnemyDrops
    shuffle_enemy_soul: ShuffleEnemySoul
    enemy_soul_behavior: EnemySoulBehavior
    shuffle_npc_soul: ShuffleNpcSoul
    shuffle_animal_soul: ShuffleAnimalSoul
    shuffle_pot_soul: ShufflePotSoul
    shuffle_crate_soul: ShuffleCrateSoul
    shuffle_grass_soul: ShuffleGrassSoul
    shuffle_section_count: ShuffleSectionCount
    shuffle_bush_soul: ShuffleBushSoul
    shuffle_rock_soul: ShuffleRockSoul
    shuffle_boulder_soul: ShuffleBoulderSoul
    shuffle_tree_soul: ShuffleTreeSoul
    shuffle_beehive_soul: ShuffleBeehiveSoul
    shuffle_sign_soul: ShuffleSignSoul
    shuffle_skulltula_soul: ShuffleSkulltulaSoul
    shuffle_business_scrub_soul: ShuffleBusinessScrubSoul
    shuffle_shovel: ShuffleShovel
    shuffle_bean_souls: ShuffleBeanSouls
    song_check_locations: SongCheckLocations
    switch_sends_check: SwitchSendsCheck
    shuffle_diving_game_rupees: ShuffleDivingGameRupees
    switch_flag_item: SwitchFlagItem
    scene_transition_checks: SceneTransitionChecks
    gossip_stone_read_checks: GossipStoneReadChecks
    bombable_wall_checks: BombableWallChecks
    web_destruction_checks: WebDestructionChecks
    age_dependent_chests: AgeDependentChests
    npc_speech_sanity: NpcSpeechSanity
    song_note_shuffle: SongNoteShuffle
    song_note_songs: SongNoteSongs
    shuffle_flow_of_time: ShuffleFlowOfTime
    frozen_starting_time: FrozenStartingTime
    time_speed_after_unlock: TimeSpeedAfterUnlock
    death_link: DeathLink
    trap_link: TrapLink
    extreme_trap_pool: ExtremeTrapPool
    extreme_ice_traps: ExtremeIceTraps
    extreme_fire_traps: ExtremeFireTraps
    extreme_slow_traps: ExtremeSlowTraps
    extreme_magic_suck_traps: ExtremeMagicSuckTraps
    extreme_health_drain_traps: ExtremeHealthDrainTraps
    extreme_trap_filler_replacement: ExtremeTrapFillerReplacement

# SohWebWorld has already been created by the time this module is imported.
# Archipelago's WebWorld metaclass mutates soh_option_groups in-place by adding
# the common "Item & Location Options" group. Reusing that injected group in a
# second WebWorld causes a duplicate-options assertion, so copy only SoH's
# game-specific groups. Archipelago will inject the common group for this world.
_base_option_groups = [group for group in soh_option_groups if group.name != "Item & Location Options"]

extreme_option_groups = list(_base_option_groups) + [
    ENTRANCE_GROUP,
    OptionGroup("SOH-EXTREME Fork Location Shuffles", [
        ShuffleRocks, ShuffleBoulders, ShuffleBushes, ShuffleIcicles, ShuffleRedIce,
        ShuffleSigns, BreakableSignChecks, ShuffleBeggar, ShuffleChestMinigame, ShuffleWonderItems,
        ShuffleSilver, ShuffleButterflyFairies,
    ]),
    OptionGroup("SOH-EXTREME Abilities & Souls", [
        ShuffleCrossAgeEquipment, ShuffleRoll, ShuffleGrab, ShuffleClimb, ShuffleCrawl, ShuffleAdultLinkAbilityToCrawl, ShuffleSpeak, ShuffleOpenChest,
        ShuffleEnemySoul, EnemySoulBehavior, ShuffleNpcSoul, ShuffleAnimalSoul, ShufflePotSoul, ShuffleCrateSoul,
        ShuffleGrassSoul, ShuffleSectionCount, ShuffleBushSoul, ShuffleRockSoul, ShuffleBoulderSoul, ShuffleTreeSoul, ShuffleBeehiveSoul,
        ShuffleSignSoul, ShuffleSkulltulaSoul, ShuffleBusinessScrubSoul, ShuffleShovel, ShuffleBeanSouls,
    ]),
    OptionGroup("SOH-EXTREME World Features", [
        ShuffleEnemyDrops, SceneTransitionChecks, NpcSpeechSanity, GossipStoneReadChecks, BombableWallChecks, WebDestructionChecks,
        SongCheckLocations, SwitchSendsCheck, SwitchFlagItem,
        SongNoteShuffle, SongNoteSongs, ShuffleFlowOfTime, FrozenStartingTime, TimeSpeedAfterUnlock,
    ]),
    OptionGroup("SOH-EXTREME Traps & Links", [
        DeathLink, TrapLink, ExtremeTrapPool, ExtremeIceTraps, ExtremeFireTraps, ExtremeSlowTraps,
        ExtremeMagicSuckTraps, ExtremeHealthDrainTraps, ExtremeTrapFillerReplacement,
    ]),
]


# Archipelago's template generator reads options_dataclass. Because this dataclass
# subclasses the official SoH SohOptions dataclass, every stock SoH 1.4.2 option
# remains present in generated templates. Fail loudly if that ever stops being true.
_BASE_OPTION_NAMES = {field.name for field in fields(SohOptions)}
_EXTREME_OPTION_NAMES = {field.name for field in fields(SohExtremeOptions)} - _BASE_OPTION_NAMES
_missing_base_options = _BASE_OPTION_NAMES - {field.name for field in fields(SohExtremeOptions)}
if _missing_base_options:
    raise RuntimeError(
        "SOH-EXTREME lost inherited Ship of Harkinian options: "
        + ", ".join(sorted(_missing_base_options))
    )
