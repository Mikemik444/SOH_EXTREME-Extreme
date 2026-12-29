"""Offline pack build only. Export option-matched profiles for already-issued servers."""
import json
from pathlib import Path
from worlds.soh_extreme.NativeFinder import NativeFinder
from worlds.soh_extreme import PopLogic as P
from worlds.soh_extreme._vendor_oot_soh import LogicHelpers as H


class Profile(P.Compiler):
    def __init__(self, finder):
        super().__init__(finder)
        self.prices = []
        self.keep = []
        # Vanilla purchases are local events. Their shelves change per roll,
        # even when the randomized AP checks and all options stay identical.
        stock = self.w.shop_vanilla_items if self.w.options.shuffle_shops.value else {}
        self.shelves = sorted(map(str, stock))
        self.goods = sorted(set(map(str, stock.values())))

    def routes(self, v):
        if not self.shelves:
            return super().routes(v)
        events = self.events[v]
        shops = [l for l in events if str(l.name) in self.shelves]
        if not shops:
            return super().routes(v)
        self.events[v] = [l for l in events if str(l.name) not in self.shelves]
        try:
            super().routes(v)
        finally:
            self.events[v] = events
        for loc in shops:
            index = self.shelves.index(str(loc.name)) + 1
            access = self.any(*(self.location(loc, age, v) for age in P.AGES))
            for i, item in enumerate(self.goods, 1):
                self.inputs[self.node('e', v, item)].add(self.all(access, self.node('s', index, i)))


    def resolve(self, v, age, rule):
        kind = type(rule).__qualname__.split('.')[0]
        if kind == 'CanAffordSlot':
            name = str(rule.location)
            if name not in self.prices:
                self.prices.append(name)
            return self.node('p', self.prices.index(name)+1, self.item_ids[str(P.Items.PROGRESSIVE_WALLET)])
        if kind in ('FrozenClockWindow','FrozenTimePhase'):
            option = self.w.options.frozen_starting_time
            before = option.value
            try:
                choices = []
                for i in range(1,5):
                    option.value = i
                    if super().resolve(v, age, rule):
                        choices.append(self.node('f', i))
                return self.any(*choices)
            finally:
                option.value = before
        return super().resolve(v, age, rule)

    def location(self, l, age, v=0):
        if l.address is None and l.item and l.item.name == 'HC OGC Rainbow Bridge Built':
            # Re-resolve only this predicate for the server's randomized bridge.
            o = self.w.options
            options = [o.rainbow_bridge, None, o.rainbow_bridge_stones_required,
                       o.rainbow_bridge_medallions_required, o.rainbow_bridge_dungeon_rewards_required,
                       o.rainbow_bridge_dungeons_required, o.rainbow_bridge_skull_tokens_required, None]
            before = [x.value if x is not None else None for x in options]
            paths = []
            try:
                for i, x in enumerate(options):
                    o.rainbow_bridge.value = i
                    if i == 6:
                        paths.append(self.node('b', 6, self.item_ids[str(P.Items.GOLD_SKULLTULA_TOKEN)]))
                        continue
                    for n in (range(x.range_start, x.range_end+1) if 2<=i<=5 else [0]):
                        if 2<=i<=5:
                            x.value = n
                        rule = H.can_build_rainbow_bridge((l.parent_region.name,self.w)).resolve(self.w)
                        self.keep.append(rule)
                        paths.append(self.all(self.node('b', i, n), self.rule(v,age,rule)))
                return self.all(self.region(v,age,l.parent_region.name),self.any(*paths))
            finally:
                for x,value in zip(options,before):
                    if x is not None:
                        x.value = value
        return super().location(l,age,v)


def build(data):
    finder = NativeFinder()
    finder.connect(data, 'Local', 'Profile', set(data['extreme_active_locations']))
    w = finder.world
    w._extreme_live_shields = w._extreme_live_time = w._extreme_live_clock = w._extreme_live_ammo = None
    w._extreme_live_time_flags = 0
    g = Profile(finder)
    result = g.compile()
    result['prices'] = g.prices
    if g.shelves:
        result['shelves'] = g.shelves
        result['goods'] = g.goods
    options = data['extreme_all_options']
    omit = {'rainbow_bridge','frozen_starting_time','progression_balancing','accessibility','death_link','trap_link',
            'time_speed_after_unlock','hint_dist','fast_playthrough'}
    result['options'] = {k:int(x) for k,x in options.items() if isinstance(x,int) and k not in omit
                         and not (k.startswith('rainbow_bridge_') and k.endswith('_required'))
                         and not k.startswith(('extreme_trap','hint_','start_with_','skip_cutscene'))}
    result['notes'] = sorted(options.get('song_note_songs', []))
    result['tricks'] = sorted(options.get('tricks_in_logic', []))
    result['trials'] = sorted(data.get('required_trials', []))
    print('gates',len(result['g']),'checks',len(finder.locations),'errors',g.errors.most_common(6))
    return result

if __name__ == '__main__':
    # Run as a release author with the correct installed generator version.
    import sys
    result = build(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8-sig')))
    Path(sys.argv[2]).write_text(json.dumps(result), encoding='utf8')
