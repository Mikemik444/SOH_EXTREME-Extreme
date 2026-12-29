"""Compile resolved, per-slot reachability into monotone, data-only gates for PopTracker.

No placed items or server addresses enter this data. Each output is a pair of
gates (child, adult). References allow loops between regions and local events.
Unsupported predicates are explicitly unknown, never assumed accessible.
"""
from collections import Counter, defaultdict
from . import Regions, EntranceRandomizer, object_soul_for_area
from ._vendor_oot_soh.Enums import Ages, Items

AGES = (Ages.CHILD, Ages.ADULT)
UNKNOWN = -1


class Branch(Exception):
    pass


class Unsupported(Exception):
    pass


class Number:
    def __init__(self, gate):
        self.gate = gate

    def __ge__(self, value):
        return self.gate(value)

    def __gt__(self, value):
        return self.gate(value + 1)

    def __lt__(self, value):
        return not self.gate(value)

    def __le__(self, value):
        return not self.gate(value + 1)

    def __bool__(self):
        return self.gate(1)


class Membership:
    def __init__(self, test):
        self.test = test

    def __contains__(self, key):
        return self.test(key)

    def isdisjoint(self, entries):
        return not any(e in self for e in entries)


class Probe:
    """Observe small custom predicates without mutating AP's CollectionState."""
    _soh_extreme_has_slotlock = False
    allow_partial_entrances = False

    def __init__(self, graph, view, age):
        self.graph, self.view, self.age = graph, view, age
        self.multiworld = graph.w.multiworld
        self._soh_extreme_stale = {1: False}
        self._soh_extreme_age = {1: age}
        self.rule_builder_cache = {1: {}}
        self._soh_extreme_child_reachable_regions = {1: Membership(lambda r: self.region(r, AGES[0]))}
        self._soh_extreme_adult_reachable_regions = {1: Membership(lambda r: self.region(r, AGES[1]))}
        if view == 1:
            self._dark_view_owner = graph.w

    def ask(self, gate):
        if gate in (0, 1):
            return bool(gate)
        if gate not in self.path:
            raise Branch(gate)
        return self.path[gate]

    def has(self, name, player, count=1):
        return self.ask(self.graph.has(self.view, name, count))

    def has_any(self, names, player):
        return any(self.has(n, player) for n in names)

    def has_all(self, names, player):
        return all(self.has(n, player) for n in names)

    def count(self, name, player):
        return Number(lambda n: self.has(name, player, n))

    def region(self, region, age):
        return self.ask(self.graph.region(self.view, age, getattr(region, 'name', region)))

    def can_reach_region(self, region, player):
        return self.region(region, self._soh_extreme_age[player])

    def _soh_extreme_can_reach_as_age(self, region, age, player):
        return self.region(region, age)

    def _soh_extreme_is_child(self, player):
        return self._soh_extreme_age[player] == Ages.CHILD

    def _soh_extreme_is_adult(self, player):
        return self._soh_extreme_age[player] == Ages.ADULT

    def trace(self, f):
        # Positive access rules only. For a branch X the sufficient condition
        # is the false arm OR (X AND the true arm). Bound expansion for plugins.
        self.path = {}
        budget = 160

        def step():
            nonlocal budget
            budget -= 1
            if budget < 0:
                raise Unsupported('branch limit')
            self.rule_builder_cache[1].clear()
            self._soh_extreme_age[1] = self.age
            try:
                return int(bool(f()))
            except Branch as e:
                gate = e.args[0]
            self.path[gate] = False
            no = step()
            self.path[gate] = True
            yes = step()
            del self.path[gate]
            if no == 1 and yes != 1:
                raise Unsupported('non-monotone')
            return self.graph.any(no, self.graph.all(gate, yes))
        return step()


class Compiler:
    def __init__(self, finder):
        self.finder = finder
        self.w = w = finder.world
        self.nodes = {}
        self.inputs = defaultdict(set)
        self.cache = {}
        self.errors = Counter()
        self.unknown = Counter()
        self.start = Counter(str(i.name) for i in w.multiworld.precollected_items[1] if i.code is None)
        self.item_ids = {str(k): v for k, v in w.item_name_to_id.items() if v is not None}
        self.aliases = defaultdict(list)
        for name in self.item_ids:
            for alias in w._combined_soul_aliases(name):
                self.aliases[str(alias)].append(name)
        self.events = {0: [l for l in finder.events if l.item and l.item.advancement and l.item.code is None]}
        self.replaced = {}
        self.dark = {}
        self.runs = {}
        if getattr(w.options, 'add_dark_world', False):
            self.setup_worlds()
        if getattr(w, '_medal_roots', None):
            from .Medallions import RUNS
            for run in RUNS:
                self.events[run] = w._medal_events
                self.runs[run] = w._medal_roots[run]
        for v, events in self.events.items():
            self.replaced[v] = {str(l.item.name) for l in events}
        if 1 in self.events:
            self.replaced[1].update(str(l.item.name) for l in getattr(w, '_dark_reset_events', ()))

    def setup_worlds(self):
        from . import DarkQuest as Q, DarkWorld as D
        self.events[1] = list(getattr(self.w, '_dark_room_events', ()))
        self.supplies = set()
        for name, sources in getattr(self.w, '_dark_shared_sources', ()):
            self.supplies.add(str(name))
            self.events[1].extend(sources)
        names = set(getattr(self.w, '_dark_silver_groups', ()))
        if D.split_inventory(self.w):
            names.update((*D.SOULS, *D.QUEST, *D.NOTES, *D.EFFECTS))
        for name in Q.NORMAL_FLAGS:
            if Q.SWITCH_SCENES[name] != 13 or getattr(self.w, '_dark_castle_progress', False):
                names.update(name + suffix for suffix in ('', ' [Child]', ' [Adult]'))
        self.dark = {str(name): D.PREFIX + str(name) for name in names}
        for d, name in Q.SMALL.items():
            key = str(Items[Q.DUNGEONS[d].removeprefix('GERUDO_') + '_SMALL_KEY'])
            self.dark[key] = name
            self.dark[key.replace('Small Key', 'Key Ring')] = None
        for d, name in Q.BOSS.items():
            self.dark[str(Items[Q.DUNGEONS[d] + '_BOSS_KEY'])] = name
        if getattr(self.w, '_dark_castle_progress', False):
            self.dark[str(Items.GANONS_CASTLE_SMALL_KEY)] = Q.CASTLE_KEY
            self.dark[str(Items.GANONS_CASTLE_KEY_RING)] = None
        self.dark[str(Items.SKELETON_KEY)] = None
        self.locks = set(map(str, Q.OVERWORLD_LOCKS))

    def node(self, *spec):
        return self.nodes.setdefault(spec, len(self.nodes) + 2)

    def all(self, *gates):
        if 0 in gates:
            return 0
        args = set(gates) - {1}
        if len(args) < 2:
            return next(iter(args), 1)
        return self.node('a', *sorted(args))

    def any(self, *gates):
        if 1 in gates:
            return 1
        args = set(gates) - {0}
        if len(args) < 2:
            return next(iter(args), 0)
        return self.node('o', *sorted(args))

    def threshold(self, count, gates):
        count -= gates.count(1)
        gates = [g for g in gates if g not in (0, 1)]
        if count <= 0:
            return 1
        if count > len(gates):
            return 0
        if count == 1:
            return self.any(*gates)
        if count == len(gates):
            return self.all(*gates)
        return self.node('t', count, *sorted(gates))

    def region(self, v, age, name):
        return self.node('r', v, age, str(name))

    def raw(self, name, n=1):
        if n <= 0:
            return 1
        code = self.item_ids.get(str(name))
        return self.node('i', code, n) if code is not None else 0

    def has(self, v, name, n=1):
        name = str(name)
        key = (v, name, n)
        if key not in self.cache:
            self.cache[key] = self.inventory(v, name, n)
        return self.cache[key]

    def inventory(self, v, name, n):
        o = self.w.options
        if n <= 0:
            return 1
        if v == 1 and name in self.dark:
            mapped = self.dark[name]
            return self.has(0, mapped, n) if mapped else 0
        if v == 1 and name in self.locks:
            return self.any(self.has(0, name, n), self.raw('Skeleton Key') if n == 1 else 0)
        if v and name not in self.replaced[v]:
            return self.has(0, name, n)
        if not v and self.start[name] >= n:
            return 1
        gates = []
        if v == 1 and name in self.supplies:
            gates.append(self.has(0, name, n))
        if name in self.replaced[v]:
            gates.append(self.node('e', v, name) if n == 1 else UNKNOWN)
        if name == 'Strength Upgrade' and o.shuffle_grab.value:
            n += 1
        gates.append(self.raw(name, n))
        if n == 1:
            if name == 'Grab / Power Bracelet' and o.shuffle_grab.value:
                gates.append(self.raw('Strength Upgrade'))
            if name == 'Swim' and o.shuffle_swim.value:
                gates.append(self.raw('Progressive Scale'))
            gates.extend(self.raw(a) for a in self.aliases.get(name, ()))
            if o.song_note_shuffle.value:
                song = name.removeprefix('Dark World: ')
                notes = self.w.SONG_NOTE_GROUPS.get(song)
                if notes:
                    if song != name:
                        gates.append(self.raw('Dark World: Progressive ' + song, len(notes)))
                    else:
                        gates.append(self.threshold(len(notes), [self.raw(note) for note in notes] +
                                                    [self.raw('Progressive ' + song, i+1) for i in range(len(notes))]))
        return self.any(*gates)

    def rule(self, v, age, r):
        key = (v, age, id(r))
        if key not in self.cache:
            try:
                self.cache[key] = self.resolve(v, age, r)
            except (AttributeError, TypeError, KeyError, ValueError, Unsupported) as e:
                self.errors[type(r).__qualname__, str(e)[:100]] += 1
                self.cache[key] = UNKNOWN
        return self.cache[key]

    def resolve(self, v, age, r):
        kind = type(r).__qualname__.split('.')[0]
        if kind in ('And', 'Or'):
            return (self.all if kind == 'And' else self.any)(*(self.rule(v, age, c) for c in r.children))
        if kind == 'IsChild':
            return int(age == Ages.CHILD)
        if kind == 'IsAdult':
            return int(age == Ages.ADULT)
        if kind == 'Has':
            return self.has(v, r.item_name, r.count)
        if kind in ('HasAll', 'HasAny'):
            return (self.all if kind == 'HasAll' else self.any)(*(self.has(v, k) for k in r.item_names))
        if kind in ('HasAllCounts', 'HasAnyCount'):
            return (self.all if kind == 'HasAllCounts' else self.any)(*(self.has(v, k, n) for k,n in dict(r.item_counts).items()))
        if kind == 'HasGroupUnique':
            return self.threshold(r.count, [self.has(v, k) for k in r.item_names])
        if kind == 'HasFromList':
            return self.threshold(r.count, [self.has(v, k, i+1) for k in r.item_names for i in range(r.count)])
        if kind == 'NativeAsAge':
            return self.rule(v, AGES[int(r.adult)], r.inner)
        if kind == 'NativeRegionAgeAccess':
            return self.region(v, AGES[int(r.adult)], r.region_name)
        if kind in ('HeartsAtLeast','GVUpperStreamDropHealth'):
            n = getattr(r, 'amount', 2) - self.w.options.starting_hearts.value
            if n <= 0:
                return 1
            return self.threshold(n*4, [self.raw(k, i+1) for k in
                (Items.PIECE_OF_HEART, Items.PIECE_OF_HEART_WINNER) for i in range(n*4)] +
                [self.raw(Items.HEART_CONTAINER, i+1) for i in range(n)] * 4)
        if kind == 'HasBottleCount':
            return self.rule(v, age, r.child)
        if kind == 'PreviousDivingRound':
            loc = self.w.get_location(r.location_name)
            return self.location(loc, age, v)
        if kind == 'CanWinTriforceHunt':
            return self.raw(r.item_name, self.w.triforce_pieces_required)
        if kind in ('HasLiveAmmo', 'GraveTime'):
            return self.rule(v, age, r.fallback)
        if kind == 'SongNotesComplete':
            return self.threshold(len(r.notes), [self.has(v, note) for note in r.notes] +
                                  [self.has(v, 'Progressive ' + r.song, i+1) for i in range(len(r.notes))])
        if kind == 'function':
            c = r.__code__
            args = r.__defaults__ or ()
            if c.co_freevars == ('old_rule','rule') and c.co_filename.endswith('Rules.py'):
                return (self.all if c.co_firstlineno == 104 else self.any)(
                    *(self.rule(v, age, el.cell_contents) for el in r.__closure__))
            if c.co_filename.endswith('Expedition.py') and len(args)==2:
                act, route = args
                anchor = route.__defaults__
                if len(anchor)==3:
                    parent, room, layout = anchor
                    entry = self.all(self.region(v, age, parent.name), self.mq(layout.d, age, ('recital',room)))
                else:
                    entry = self.rule(v, age, route)
                return self.all(self.rule(v, age, act), entry)
            if c.co_filename.endswith('DeathAccess.py'):
                if len(args)==3:
                    from .DarkQuest import BOSS
                    d,key,soul = args
                    return self.all(self.rule(1,age,soul),self.raw(BOSS[d]) if d in BOSS else 1,self.mq(d,age,key))
                return self.death_rule(r, age)
            if c.co_filename.endswith('DarkQuest.py'):
                if len(args)==1:
                    return self.rule(v, age, args[0]) if v != 1 else 0
                if len(args)==2:
                    return self.mq(args[0].d, age, args[1]) if v == 1 else 0
                cells = dict(zip(c.co_freevars, (x.cell_contents for x in r.__closure__ or ())))
                if 'combat' in cells:
                    from .DarkQuest import BOSS
                    d = cells['dungeon']
                    return self.all(self.raw(BOSS[d]) if d in BOSS else 1,
                                    self.rule(v, age, cells['combat']), self.mq(d, age, cells['trigger']))
            if c.co_filename.endswith('DarkWorld.py') and len(args)==1 and isinstance(args[0],str):
                return self.all(self.raw('Light Medallion'), self.has(1, args[0]))
        probe = Probe(self, v, age)
        return probe.trace(lambda: r(probe))

    def mq(self, d, age, name):
        return self.node('m', d, age, name)

    def run_start(self, medal):
        from .Medallions import dark_revision
        if dark_revision(self.w):
            return self.raw(medal)
        return self.any(self.raw(medal), self.all(self.raw('Light Medallion'), self.raw('Dark World: ' + medal)))

    def death_rule(self, fn, age):
        from . import Medallions as M
        def capture(f):
            return dict(zip(f.__code__.co_freevars, (x.cell_contents for x in f.__closure__ or ())))
        by_age = capture(capture(fn)['by_age'])
        def group(v, entries):
            return self.any(*(self.all(self.region(v, age, region.name),
                                       self.rule(v, age, test) if test is not None else 1)
                              for region, test in entries))
        result = [group(0,by_age[k]) for k in ('outside','temples','bosses')]
        if 1 in self.events:
            result.append(self.all(self.raw('Light Medallion'),
                                   self.any(*(group(1,entries) for entries in by_age['dark_groups']))))
        for run in self.runs:
            medal = M.RUNS[run][1]
            start = self.run_start(medal)
            result.append(self.all(start, self.any(group(run,[by_age['bosses'][3]]),
                              group(run,by_age['forest']) if run==M.SPIRIT else 0)))
        return self.any(*result)

    def location(self, l, age, v=0):
        if v==0 and getattr(l.can_reach_as_age,'__name__','')=='dark_trial':
            return self.all(self.raw('Light Medallion'),self.location(l,age,1))
        if getattr(l, '_extreme_age_child_guard', False) and age != Ages.CHILD:
            return 0
        kind = type(l).__name__
        if kind == 'MirrorLocation':
            return self.all(self.raw('Light Medallion'), self.location(l.source, age, 1))
        if kind == 'BeaconLocation':
            return self.all(self.raw('Light Medallion'), self.raw(l.medal))
        if kind == 'RunLocation':
            from .Medallions import RUNS, TEMPLES
            medal = RUNS[l.run][1]
            return self.all(self.run_start(medal),
                            self.location(l.source, age, l.run),
                            *(self.has(l.run, t + ' Completed') for t in TEMPLES[:l.index]))
        if kind == 'ActionLocation':
            if l.slot is not None and l.slot != age:
                return 0
            return self.all(self.raw('Light Medallion') if l.dark else 1, self.rule(1 if l.dark else v, age, l.access_rule))
        if kind == 'QuestLocation':
            if l.slot_age is not None and l.slot_age != age:
                return 0
            from . import DarkQuest as Q
            key, layout, *extra = l.access_rule.__defaults__
            gates = [self.raw('Light Medallion'), self.region(1, age, l.parent_region.name), self.mq(layout.d, age, key)]
            if len(extra) == 3:
                combat, slot, needs_open = extra
                if needs_open:
                    gates.append(self.raw('Open Chest'))
                if combat:
                    gates.append(self.rule(1, age, combat))
                    if layout.d in Q.BOSS:
                        gates.append(self.raw(Q.BOSS[layout.d]))
            return self.all(*gates)
        if getattr(l, 'transition_age', age) != age:
            return 0
        return self.all(self.region(v, age, l.parent_region.name), self.rule(v, age, l.access_rule))

    def routes(self, v):
        w = self.w
        mode = w.options.shuffle_boulder_soul.value
        boulder = 1
        if mode and not EntranceRandomizer.enabled(w):
            boulder = self.has(v, object_soul_for_area("Normal Boulder Soul", mode, "Death Mountain Trail"))
        for age in AGES:
            self.inputs[self.region(v, age, Regions.ROOT)].add(1)
            for root in self.runs.get(v, ()):
                start = w.options.starting_age == ('child' if age == Ages.CHILD else 'adult')
                self.inputs[self.region(v, age, root.name)].add(1 if start else self.has(v, 'Time Travel'))
            for region in w.multiworld.get_regions(1):
                src = self.region(v, age, region.name)
                for edge in region.exits:
                    if edge.connected_region is None:
                        continue
                    name = edge.connected_region.name
                    if age == Ages.CHILD and name == Regions.GF_JAIL_WINDOW:
                        continue
                    gate = self.rule(v, age, edge.access_rule)
                    if age == Ages.CHILD and name.startswith(('Dodongos Cavern ', 'EXTREME Enemy Route: Dodongos Cavern ')):
                        gate = self.all(gate, boulder)
                    self.inputs[self.region(v, age, name)].add(self.all(src, gate))
            for l in self.events[v]:
                self.inputs[self.node('e', v, str(l.item.name))].add(self.location(l, age, v))

    def compile(self):
        for v in self.events:
            self.routes(v)
        if getattr(self.w, '_dark_layouts', None):
            self.layouts()
        outputs = [(int(i), *(self.location(l, a) for a in AGES)) for i, l in sorted(self.finder.locations.items())]
        # Encode integers only. Slot data is never executed by Lua.
        specs = {}
        for spec, key in self.nodes.items():
            if spec[0] in ('e','r','m'):
                deps = sorted(self.inputs.get(key, set()) - {0, key})
                if not deps and spec[0] == 'm' and key not in self.inputs and str(spec[3]).startswith(('RC_', 'LOGIC_')):
                    self.unknown[str(spec[3])] += 1
                    deps = [UNKNOWN]
                spec = ('o', *deps)
            specs[key] = spec
        needed = set()
        queue = [k for _,a,b in outputs for k in (a,b)]
        while queue:
            k = queue.pop()
            if k < 2 or k in needed:
                continue
            needed.add(k)
            spec = specs[k]
            if spec[0] != 'i':
                queue.extend(spec[2 if spec[0]=='t' else 1:])
        gates = ';'.join(op + ' '.join(map(str, (k,*args))) for k in sorted(needed) for op,*args in [specs[k]])
        return {'v': 1, 'g': gates, 'c': ';'.join(' '.join(map(str,row)) for row in outputs)}

    def layouts(self):
        for d, layout in enumerate(self.w._dark_layouts):
            for age in AGES:
                self.layout(d, layout, age)

    def layout(self, d, layout, age):
        from . import DarkQuest as Q, Expedition
        from functools import lru_cache
        state = Probe(self, 1, age)
        def fact(key):
            return self.mq(d, age, key)
        def add(key, gate):
            self.inputs[fact(key)].add(gate)
        def switch(flag):
            if not self.w.options.switch_flag_item.value:
                return 1
            suffix = Q.age_label(age) if self.w.options.switch_flag_item.value == 2 else ''
            return self.raw(Q.flag_name(d, flag) + suffix)
        def owned(flag):
            return state.ask(switch(flag))

        @lru_cache(None)
        def expr(atom):
            if not isinstance(atom, tuple):
                return int(bool(atom))
            op, *args = atom
            if op in ('&&','||'):
                return (self.all if op == '&&' else self.any)(expr(args[0]),expr(args[1]))
            if op in ('!', '?'):
                condition = expr(args[0])
                if condition not in (0, 1):
                    return UNKNOWN
                return 1-condition if op=='!' else expr(args[1 if condition else 2])
            if op in ('IsChild','IsAdult'):
                return int(age == (Ages.CHILD if op == 'IsChild' else Ages.ADULT))
            if op in ('Get','SpiritCertainAccess'):
                return fact(args[0])
            if op in ('HasItem','CanUse') and args[0][3:] in Q.SILVER and self.w.options.shuffle_silver.value==0:
                return fact('LOGIC_' + args[0][3:])
            if op == 'AnyAgeTime':
                return expr(args[0])
            if op == 'SpiritShared':
                return self.any(self.all(fact(args[0]),expr(args[1])),
                                self.all(fact(args[3]),expr(args[4])) if len(args)>4 else 0)
            if op == 'WaterLevel':
                low = self.any(fact('LOGIC_WATER_LOW'), self.all(fact('LOGIC_WATER_COULD_LOW_FROM_HIGH'),
                               expr(('CanUse','RG_ZELDAS_LULLABY'))))
                mid = self.any(fact('LOGIC_WATER_MIDDLE'), self.all(low, fact('LOGIC_WATER_COULD_MIDDLE')))
                levels = {'LOW':low,'MID':mid,'HIGH':fact('LOGIC_WATER_HIGH')}
                return self.any(*(levels[k] for k in args[0][3:].split('_OR_')))
            if op == 'GetOption':
                name = {'RSK_BLUE_FIRE_ARROWS':'blue_fire_arrows', 'RSK_SHUFFLE_NPC_SOUL':'shuffle_npc_soul',
                        'RSK_SHUFFLE_SPEAK':'shuffle_speak',
                        'RO_DUNGEON_ENTRANCE_SHUFFLE_OFF':'shuffle_dungeon_entrances'}[args[0]]
                val = getattr(getattr(self.w.options,name,None),'value',0)
                return int(not val if name=='shuffle_dungeon_entrances' else bool(val))
            if op in ('>=','>'):
                op,args = args[0][0],[args[1]+(op=='>')]
            for i, arg in enumerate(args):
                if isinstance(arg, tuple):
                    # A shorter range or weaker item becomes sufficient once
                    # its condition is met. The longer-range route remains valid.
                    cond, yes, no = arg[1:] if arg[0]=='?' else (arg, True, False)
                    gate = expr(cond)
                    def alternative(x):
                        return expr((op,*args[:i],x,*args[i+1:]))
                    if gate in (0,1):
                        return alternative(yes if gate else no)
                    return self.any(alternative(no), self.all(gate,alternative(yes)))
            key = op,tuple(Q.EnemyDistance[a[3:]] if isinstance(a,str) and a.startswith('ED_') else a for a in args)

            if key not in layout.predicates:
                layout.predicates[key] = layout.rule(*key).resolve(self.w)
            return self.rule(1, age, layout.predicates[key])

        entry = expr(Q.ENTRY_RULES[d])
        add(Q.ROOTS[d],entry)
        if d==5:
            add('LOGIC_WATER_HIGH',entry)
            if self.w.options.switch_flag_item.value:
                add('LOGIC_WATER_MQ_B1_SWITCH',self.all(entry,switch(14)))
        if d==6 and age==Ages.CHILD:
            adult = self.region(1,Ages.ADULT,Q.ENTRIES[d])
            for key in ('LOGIC_SPIRIT_PUSHED_4F_MIRRORS','LOGIC_SPIRIT_PLATFORM_LOWERED'):
                add(key,self.all(entry,adult,self.mq(d,Ages.ADULT,'RR_SPIRIT_TEMPLE_BOSS_ENTRYWAY')))
            if not self.w.options.switch_flag_item.value:
                add('RC_SPIRIT_TEMPLE_MQ_CHILD_HAMMER_SWITCH_CHEST',self.all(adult,
                    self.mq(d,Ages.ADULT,'LOGIC_SPIRIT_MQ_TIME_TRAVEL_CHEST'),
                    fact('RR_SPIRIT_TEMPLE_MQ_CHILD_SIDE_HUB'),expr(('HasItem','RG_OPEN_CHEST'))))

        # Reachable with at most k keys, preserving directed switch shutters.
        maxkeys = sum(int(x[3]) for x in Q.DOORS[d]) if d in Q.SMALL else 0
        def path(room, k):
            return fact(('door',room,k))
        add(('door',0,0),entry)
        for k in range(maxkeys+1):
            for a,b,flag,cost,boss in Q.DOORS[d]:
                if k < cost:
                    continue
                key = self.raw(Q.SMALL[d], k) if k else 1
                gate = self.all(key,self.raw(Q.BOSS[d]) if boss and d in Q.BOSS else 1)
                add(('door',b,k),self.all(path(a,k-cost),gate))
                add(('door',a,k),self.all(path(b,k-cost),gate,switch(flag) if flag is not None else 1))
        def physical(room):
            return self.any(*(path(room,k) for k in range(maxkeys+1)))
        access = Membership(lambda room:state.ask(physical(room)))
        rooms = Membership(lambda key:state.ask(fact(key)))
        def test(a):
            return state.ask(expr(a))
        allowed,door,button = layout._route_rules(state,test,access,rooms,rooms,owned,
                                                   self.w.options.switch_flag_item.value)
        def run(f):
            try:
                return state.trace(f)
            except (Unsupported,AttributeError,KeyError,TypeError,ValueError) as e:
                self.errors['MQ '+str(d), str(e)[:96]]+=1
                return UNKNOWN
        for room,(dungeon,edges) in Q.GRAPH.items():
            if dungeon!=d:
                continue
            for kind,name,cond in edges:
                if kind=='E' and name not in Q.GRAPH and not name.endswith('BOSS_ENTRYWAY'):
                    continue
                add(name,self.all(fact(room),run(lambda:allowed(room,kind,name,cond))))
        for key in Q.BY_DUNGEON[d]:
            add(key,self.all(entry,run(lambda:door(key,rooms))))
        for key,room,region,action in Q.ACTOR_RULES[d]:
            gate = (fact('LOGIC_WATER_MQ_B1_OPENED_PILLAR') if key in Q.WATER_PILLAR_TORCHES else
                    run(lambda:Q.interaction_action(test,action,rooms)))
            add(key,self.all(physical(room),fact(region),gate))
        for (scene,room),anchors in Expedition.MQ.items():
            if scene==(11 if d==10 else d):
                add(('recital',room),self.all(physical(room),self.any(*(fact(r) for r in anchors))))
        for code,row in Q.SWITCHES.items():
            if row[0]==d:
                add(code,self.all(entry,run(lambda:button(code,*row))))
