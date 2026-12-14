"""Fail-closed source registration audit for SOH-EXTREME's Archipelago checks.

This audits *authored registration*, NOT actual gameplay reachability.  It uses
Python AST and JSON so it can run without Archipelago installed.  All active
stock checks must also pass the runtime `included_locations` invariant in
_vendor_oot_soh/Regions.py for their actual options.

This script deliberately does not treat an explicit True_ access rule as
missing: free pickups can be legitimate; the REGION entrance graph still
controls reaching them. The actual physical interaction remains an independent
audit concern.
"""
from __future__ import annotations

import ast
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def audit(here: Path = HERE) -> dict:
    here = Path(here)
    vendor = here / '_vendor_oot_soh'
    tree = ast.parse((vendor / 'Locations.py').read_text(encoding='utf-8'))
    stock: dict[str, dict] = {}
    duplicate_id = defaultdict(list)
    tables: dict[str, list[str]] = {}
    problems: list[str] = []

    for node in tree.body:
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if len(targets) != 1 or not isinstance(targets[0], ast.Name) or not isinstance(node.value, ast.Dict):
            continue
        table = targets[0].id
        for key, value in zip(node.value.keys, node.value.values):
            if not (isinstance(key, ast.Attribute) and isinstance(key.value, ast.Name)
                    and key.value.id == 'Locations' and isinstance(value, ast.Call)
                    and isinstance(value.func, ast.Name) and value.func.id == 'SohLocData'):
                continue
            if not value.args:
                problems.append(f'{table}.{key.attr}: no AP ID')
                continue
            try:
                ident = ast.literal_eval(value.args[0])
            except (TypeError, ValueError, SyntaxError):
                problems.append(f'{table}.{key.attr}: ID not statically readable')
                continue
            if not isinstance(ident, int):
                continue  # Not a numeric Archipelago check; event-only.
            if key.attr in stock:
                problems.append(f'{key.attr}: duplicate table definition')
            stock[key.attr] = {'id': ident, 'table': table}
            duplicate_id[ident].append(key.attr)
            tables.setdefault(table, []).append(key.attr)

    for ident, names in duplicate_id.items():
        if len(names) != 1:
            problems.append(f'AP stock ID {ident}: duplicated by {names}')

    authored: dict[str, tuple] = {}
    unparsed_calls = []
    codepath = vendor / 'location_access'
    for source in sorted(codepath.rglob('*.py')):
        syntax = ast.parse(source.read_text(encoding='utf-8'), filename=str(source))
        for node in ast.walk(syntax):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == 'add_locations' and len(node.args) == 3):
                continue
            region = ast.unparse(node.args[0])
            entries = node.args[2]
            if isinstance(entries, (ast.List, ast.Tuple)):
                pairs = entries.elts
            elif (isinstance(entries, ast.ListComp)
                  and len(entries.generators) == 1
                  and isinstance(entries.generators[0].iter, ast.Name)):
                # The archery range defines a list of (location, rule) pairs
                # and wraps each in the Gerudo card requirement at registration.
                var = entries.generators[0].iter.id
                pairs = []
                for parent in ast.walk(syntax):
                    if isinstance(parent, (ast.Assign, ast.AnnAssign)):
                        names = (parent.targets if isinstance(parent, ast.Assign)
                                 else [parent.target])
                        if any(isinstance(x, ast.Name) and x.id == var for x in names):
                            if isinstance(parent.value, (ast.List, ast.Tuple)):
                                pairs.extend(parent.value.elts)
                if not pairs:
                    problems.append(f'{source}:{node.lineno}: empty dynamic location list {var}')
            else:
                unparsed_calls.append(f'{source.relative_to(here)}:{node.lineno}')
                continue
            for pair in pairs:
                if not isinstance(pair, ast.Tuple) or len(pair.elts) != 2:
                    problems.append(f'{source}:{node.lineno}: location missing explicit rule')
                    continue
                key, rule = pair.elts
                if not (isinstance(key, ast.Attribute) and isinstance(key.value, ast.Name)
                        and key.value.id == 'Locations'):
                    problems.append(f'{source}:{node.lineno}: unsupported location expression {ast.unparse(key)}')
                    continue
                if key.attr in authored:
                    problems.append(f'{key.attr}: multiple location-rule registrations')
                if not isinstance(rule, (ast.Lambda, ast.Call, ast.Attribute, ast.Name)):
                    problems.append(f'{key.attr}: unexpected access rule type {type(rule).__name__}')
                authored[key.attr] = (region, ast.unparse(rule),
                                      str(source.relative_to(here)), pair.lineno,
                                      isinstance(entries, ast.ListComp))
    if unparsed_calls:
        problems.extend(f'cannot audit dynamic location registration {x}' for x in unparsed_calls)

    for name in stock:
        if name not in authored:
            problems.append(f'{name} (AP {stock[name]["id"]}): no region / authored rule')
    enums = ast.parse((vendor / 'Enums.py').read_text('utf-8'))
    locations_class = next(node for node in enums.body
                           if isinstance(node, ast.ClassDef) and node.name == 'Locations')
    enum_names = {node.targets[0].id for node in locations_class.body
                  if isinstance(node, ast.Assign) and len(node.targets) == 1
                  and isinstance(node.targets[0], ast.Name)}
    inactive_authored = []
    for name in authored:
        if name not in stock:
            if name in enum_names:
                # The source retains access rules for disabled/commented-out
                # actors. They are not active AP checks (no numeric SohLocData).
                inactive_authored.append(name)
            else:
                problems.append(f'{name}: authored rule but unknown Locations enum')

    # These are native checks which have intentionally FALSE access logic.
    # They are only included when true_no_logic is selected, where rules are
    # explicitly ignored by the APWorld. Their physical parent is still real.
    for name in ('HC_NL_TREE_1', 'HC_NL_TREE_2'):
        registered = authored.get(name)
        if registered is None or registered[0] != 'Regions.HC_PAST_GATE' or registered[1] != 'lambda b: False_()':
            problems.append(f'{name}: no-logic-only native check must be explicitly false in HC_PAST_GATE')

    # Add all source families to a stable ID census. Room/option activation is
    # validated by their existing runtime installers and seed manifest checks.
    ids: dict[int, str] = {v['id']: f'stock:{name}' for name, v in stock.items()}
    other_counts = Counter()
    for filename, ctor, idarg, family in (
        ('EnemyDropLocations.py', 'EnemyDropLocationData', 1, 'enemy'),
        ('ForkLocations.py', 'ForkLocationData', 1, 'fork'),
    ):
        tree = ast.parse((here / filename).read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == ctor):
                continue
            try:
                ident = ast.literal_eval(node.args[idarg])
            except (IndexError, ValueError, TypeError, SyntaxError):
                problems.append(f'{filename}:{node.lineno}: unparseable AP check ID')
                continue
            if ident in ids:
                problems.append(f'AP ID {ident} collision: {ids[ident]} vs {family}')
            ids[ident] = f'{family}:{node.lineno}'
            other_counts[family] += 1
    for filename, family in (
        ('DungeonDoorCatalog.json', 'door'),
        ('SceneTransitionCatalog.json', 'scene'),
    ):
        rows = json.loads((here / filename).read_text('utf-8'))
        for entry in rows:
            ident = entry.get('id')
            if not isinstance(ident, int):
                problems.append(f'{filename}: invalid check ID {ident!r}')
                continue
            if ident in ids:
                problems.append(f'AP ID {ident} collision: {ids[ident]} vs {family}')
            ids[ident] = f'{family}:{entry.get("name", "?")}'
            other_counts[family] += 1

    for filename, family, collection in (
        ('NpcSpeechCatalog.json', 'npc_speech', None),
        ('DestructibleCheckCatalog.json', 'destructible', 'checks'),
        ('GossipReadCatalog.json', 'gossip_read', 'checks'),
    ):
        data = json.loads((here / filename).read_text(encoding='utf-8'))
        rows = data[collection] if collection else data
        for row in rows:
            ident = row.get('id')
            name = row.get('name')
            if not isinstance(ident, int) or not isinstance(name, str) or not name:
                problems.append(f'{filename}: invalid numeric identity or name')
                continue
            if ident in ids:
                problems.append(f'AP ID {ident} collision: {ids[ident]} vs {family}:{name}')
            ids[ident] = f'{family}:{name}'
            other_counts[family] += 1

    # Age-specific chest and crossing IDs are generated from these base IDs
    # under the corresponding settings. Count candidate identities separately:
    # replacing the ordinary check with two age-specific checks is not an
    # additional 2x pool for every normal seed.
    chest_tree = ast.parse((here / 'PhysicalChestTypes.py').read_text(encoding='utf-8'))
    chest_values = next(ast.literal_eval(node.value) for node in chest_tree.body
                        if isinstance(node, ast.Assign)
                        and any(isinstance(t, ast.Name) and t.id == 'CHEST_TYPES_BY_AP_ID'
                                for t in node.targets))
    potential_chests = {ident for ident in chest_values if 0 < ident < 1000 and ident != 47}
    for ident in potential_chests:
        if ident not in ids:
            problems.append(f'AgeChests: chest source {ident} is not a declared AP check')
        if ident + 60_000_000 in ids:
            problems.append(f'AgeChests: adult check {ident + 60_000_000} collides with a check ID')

    # Every scene transition/entrance target is represented by the same IDs
    # in the door or scene catalogs. Check invalid ids separately from null.
    entrance = json.loads((here / 'EntranceCatalog.json').read_text('utf-8'))
    endpoints = 0
    for edge in entrance:
        ident = edge.get('check_id')
        if ident == 0:
            continue  # reserved sentinel, never a location
        if ident not in ids:
            problems.append(f'entrance {edge.get("name", edge.get("id"))}: check ID {ident} not registered')
        endpoints += 1

    if 'if world.included_locations:' not in (vendor / 'Regions.py').read_text('utf-8'):
        problems.append('Regions.py: no generation-time missing-stock-location failure check')

    return {'numeric_checks_declared': len(ids),
            'stock_numeric_checks': len(stock),
            'stock_rules_authored': len(set(stock) & set(authored)),
            'family_counts': dict(other_counts),
            'entrance_endpoints_audited': endpoints,
            'potential_age_chest_variants': len(potential_chests),
            'potential_age_transition_variants': len(json.loads((here / 'DungeonDoorCatalog.json').read_text('utf-8'))) * 2
                + len(json.loads((here / 'SceneTransitionCatalog.json').read_text('utf-8'))) * 2,
            'inactive_authored_location_names': sorted(inactive_authored),
            'source_modules_scanned': len(list(codepath.rglob('*.py'))),
            'declared_stock_ids': sorted(ids),
            'stock_rows': [{'id': meta['id'], 'name': name,
                            'table': meta['table'], 'region': authored.get(name, ('MISSING',))[0],
                            'rule': authored.get(name, ('', 'MISSING'))[1],
                            'source': authored.get(name, ('', '', 'MISSING'))[2],
                            'rule_registration': 'PASS' if name in authored else 'FAIL',
                            'physical_correctness': 'NOT_RUNTIME_VERIFIED'}
                           for name, meta in sorted(stock.items(), key=lambda x: x[1]['id'])],
            'issues': problems,
            'static_source_only': True,
            'all_options_and_seeds_proven': False}


def main():
    result = audit()
    print(f"Stock locations: {result['stock_rules_authored']}/{result['stock_numeric_checks']} authored and connected")
    print(f"All numeric checks: {result['numeric_checks_declared']} (catalog/registration only)")
    print(f"Entrance endpoints checked: {result['entrance_endpoints_audited']}")
    print(f"Source registration issues: {len(result['issues'])}")
    for issue in result['issues'][:30]:
        print('  ERROR:', issue)
    raise SystemExit(1 if result['issues'] else 0)


if __name__ == '__main__':
    main()
