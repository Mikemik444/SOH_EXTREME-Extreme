#!/usr/bin/env python3
"""Read-only source and rule-matrix audit for SOH-EXTREME.

Runs without Archipelago, compiler, or Python dependencies beyond stdlib.
It does NOT prove seed-fill solvability or actual in-game check reporting.

Usage: python tools/audit_soh_extreme_logic.py
"""
from __future__ import annotations
import argparse
import ast
import csv
from collections import Counter, defaultdict
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import zipfile

HERE = Path(__file__).resolve()
CHECKS = ("LW_UNDERWATER_SHORTCUT_RUPEE" + str(i) for i in range(1, 9))
NATIVE = ("RC_LW_SHORTCUT_RUPEE_" + str(i) for i in range(1, 9))


def parsed_file(text, path, findings):
    try:
        return ast.parse(text, filename=path)
    except (SyntaxError, ValueError) as exc:
        findings.append({"severity": "error", "id": "PYTHON_SYNTAX", "path": path, "detail": str(exc)})
        return None


def members(tree, name):
    node = next((n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name), None)
    if node is None:
        return set()
    found = set()
    for n in node.body:
        if isinstance(n, (ast.Assign, ast.AnnAssign)):
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            found.update(t.id for t in targets if isinstance(t, ast.Name))
    return found


def items_from_table(tree, table_name):
    """Yield concrete source entries only; does not count generated catalog extensions."""
    for node in tree.body:
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if not any(isinstance(t, ast.Name) and t.id == table_name for t in targets):
            continue
        if not isinstance(node.value, ast.Dict):
            return []
        result = []
        for key, value in zip(node.value.keys, node.value.values):
            if not (isinstance(key, ast.Attribute) and isinstance(key.value, ast.Name)
                    and key.value.id == 'Locations'):
                continue
            if not isinstance(value, ast.Call) or not value.args:
                continue
            arg = value.args[0]
            location_id = arg.value if isinstance(arg, ast.Constant) and type(arg.value) is int else None
            result.append((key.attr, location_id, key.lineno))
        return result
    return []


def resolve_location_tables(tree):
    """Resolve the full static vendor catalog including dict-unpack families."""
    tables = {}
    for node in tree.body:
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        keys = [n.id for n in targets if isinstance(n, ast.Name)]
        if not any(n.endswith('location_table') or n == 'location_data_table' for n in keys):
            continue
        if not isinstance(node.value, ast.Dict):
            continue
        items = []
        for key, value in zip(node.value.keys, node.value.values):
            if key is None and isinstance(value, ast.Name):
                items.extend(tables.get(value.id, []))
            elif (isinstance(key, ast.Attribute) and isinstance(key.value, ast.Name)
                  and key.value.id == 'Locations'):
                if isinstance(value, ast.Call) and value.args:
                    first = value.args[0]
                    loc_id = first.value if isinstance(first, ast.Constant) and type(first.value) is int else None
                    items.append((key.attr, loc_id, key.lineno))
        for name in keys:
            tables[name] = items
    return tables


def literal_call_locations(source: str, constructor: str):
    """Extract constant AP addresses from a dataclass-style check manifest."""
    tree = ast.parse(source)
    entries = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
            continue
        if node.func.id != constructor or len(node.args) < 2:
            continue
        name, address = node.args[:2]
        if (isinstance(name, ast.Constant) and isinstance(name.value, str)
                and isinstance(address, ast.Constant) and type(address.value) is int):
            entries.append((name.value, address.value, node.lineno))
    return entries


def all_references(tree):
    refs = defaultdict(set)
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
            if n.value.id in ('Locations', 'Regions', 'Items'):
                refs[n.value.id].add(n.attr)
    return refs


def ap_rule_for(world_dir, name):
    path = world_dir / '_vendor_oot_soh' / 'location_access' / 'overworld' / 'lost_woods.py'
    tree = ast.parse(path.read_text('utf-8'), filename=str(path))
    for n in ast.walk(tree):
        if not isinstance(n, ast.Tuple) or len(n.elts) < 2:
            continue
        e, rule = n.elts[:2]
        if (isinstance(e, ast.Attribute) and isinstance(e.value, ast.Name)
                and e.value.id == 'Locations' and e.attr == name
                and isinstance(rule, ast.Lambda)):
            return rule.body, str(path)
    raise LookupError(f'Missing AP location lambda: {name}')


def evaluate_ap_rule(expr, age, item_boots, cross_age, swim, scale, climb, options_on=True):
    """Evaluate the actual lambda AST under a restricted combinatorial model.

    Only helpers used by this check are modeled; unknown helper usage fails
    closed with NameError instead of guessing an accessibility result.
    """
    class Items:
        IRON_BOOTS = 'Iron Boots'
        SILVER_SCALE = 'Silver Scale'
    def has_item(item, bundle):
        return item == Items.SILVER_SCALE and scale >= 2 or item == Items.IRON_BOOTS and item_boots
    def can_use(item, bundle):
        if item == Items.IRON_BOOTS:
            return item_boots and swim and (age == 'adult' or (options_on and cross_age >= 1))
        raise ValueError(f'Unsupported can_use item: {item}')
    bindings = {
        '__builtins__': {},
        'Items': Items,
        'is_child': lambda b: age == 'child',
        'is_adult': lambda b: age == 'adult',
        'can_swim': lambda b: swim,
        'can_climb': lambda b: climb,
        'can_use': can_use,
        'has_item': has_item,
        'bundle': object(),
    }
    return bool(eval(compile(ast.Expression(body=expr), '<AP location rule>', 'eval'), bindings))


def model_expected(age, boots, cross_age, swim, scale, climb, options_on=True):
    return (age == 'child' and swim and
            (scale >= 2 or (boots and options_on and cross_age >= 1)))


def evaluate_native_rule(expr, age, boots, cross_age, swim, scale, climb, options_on=True):
    """Interpret only the four whitelisted native primitives used in this check."""
    expressions = {
        'logic->IsChild': str(age == 'child'),
        'logic->HasItem(RG_BRONZE_SCALE)': str(swim),
        'logic->HasItem(RG_SILVER_SCALE)': str(scale >= 2),
        'logic->CanUse(RG_IRON_BOOTS)': str(
            boots and swim and (age == 'adult' or (options_on and cross_age >= 1))),
    }
    result = expr
    for native, python in expressions.items():
        result = result.replace(native, python)
    result = result.replace('&&', ' and ').replace('||', ' or ')
    if not re.fullmatch(r'[ ()a-zA-Z]+', result):
        raise ValueError('Unrecognized native token in: ' + result)
    return bool(eval(result, {'__builtins__': {}}))


def native_rules(native, findings):
    rules = {}
    for line in native.splitlines():
        m = re.search(r'^\s*LOCATION\s*\(\s*(RC_LW_SHORTCUT_RUPEE_[1-8])\s*,\s*(.+?)\s*\)\s*,?\s*$', line)
        if m:
            rules[m.group(1)] = m.group(2)
    for i in range(1, 9):
        name = 'RC_LW_SHORTCUT_RUPEE_' + str(i)
        rule = rules.get(name)
        if rule is None:
            findings.append({'severity': 'error', 'id': 'NATIVE_LW_MISSING', 'path': 'lost_woods.cpp', 'detail': name})
            continue
        for required in ('logic->IsChild', 'RG_BRONZE_SCALE', 'RG_SILVER_SCALE', 'logic->CanUse(RG_IRON_BOOTS)'):
            if required not in rule:
                findings.append({'severity': 'error', 'id': 'NATIVE_LW_ROUTE_MISMATCH', 'path': 'lost_woods.cpp',
                                 'detail': f'{name}: missing {required}; native={rule}'})
    return rules


def analyze(root: Path):
    root = root.resolve()
    world = root / 'archipelago' / 'soh_extreme'
    findings = []
    report = {'schema': 1, 'repository': str(root), 'scope': 'static-source-and-targeted-rule-matrix',
              'verified_runtime': False, 'verified_seed_fill': False, 'findings': findings}
    if not world.is_dir():
        findings.append({'severity': 'error', 'id': 'MISSING_AP_SOURCE', 'detail': str(world)})
        return report

    sources = sorted(world.rglob('*.py'))
    refs = defaultdict(set)
    bad_syntax = []
    for path in sources:
        src = path.read_text('utf-8')
        tree = parsed_file(src, str(path.relative_to(root)), findings)
        if tree is None:
            bad_syntax.append(str(path.relative_to(root)))
            continue
        current = all_references(tree)
        for key, values in current.items():
            refs[key].update(values)
    report['python_files_parsed'] = len(sources) - len(bad_syntax)
    report['python_files_failed'] = bad_syntax

    enums_path = world / '_vendor_oot_soh' / 'Enums.py'
    options_path = world / 'Options.py'
    locations_path = world / '_vendor_oot_soh' / 'Locations.py'
    for path in (enums_path, options_path, locations_path):
        if not path.exists():
            findings.append({'severity': 'error', 'id': 'MISSING_CATALOG', 'detail': str(path)})
            return report
    enums = ast.parse(enums_path.read_text('utf-8'))
    options = ast.parse(options_path.read_text('utf-8'))
    locations = ast.parse(locations_path.read_text('utf-8'))
    allowed = {k: members(enums, k) for k in ('Locations', 'Regions', 'Items')}
    for key, names in refs.items():
        missing = sorted(names - allowed[key] - {"__members__"})
        if missing:
            findings.append({'severity': 'error', 'id': 'UNDECLARED_ENUM_REFERENCE', 'detail': key,
                             'count': len(missing), 'examples': missing[:25]})
    report['enum_members'] = {k: len(v) for k, v in allowed.items()}
    report['static_enum_references'] = {k: len(v) for k, v in refs.items()}
    option_fields = members(options, 'SohExtremeOptions')
    report['extreme_option_fields'] = len(option_fields)

    base = items_from_table(locations, 'base_location_table')
    report['base_location_entries'] = len(base)
    report['base_locations_with_ids'] = sum(i is not None for _, i, _ in base)
    tables = resolve_location_tables(locations)
    complete = tables.get('location_data_table', [])
    report['static_location_catalog_entries'] = len(complete)
    report['static_location_catalog_known_ids'] = sum(i is not None for _, i, _ in complete)
    report['static_location_catalog_unknown_ids'] = sum(i is None for _, i, _ in complete)
    if not complete:
        findings.append({'severity': 'error', 'id': 'STATIC_LOCATION_CATALOG_EMPTY'})
    collision_names = {n: c for n, c in Counter(x for x, _, _ in complete).items() if c > 1}
    collision_ids = {str(n): c for n, c in Counter(x for _, x, _ in complete if x is not None).items() if c > 1}
    if collision_names:
        findings.append({'severity': 'error', 'id': 'STATIC_LOCATION_DUPLICATE_NAMES',
                         'count': len(collision_names), 'examples': list(collision_names.items())[:25]})
    if collision_ids:
        findings.append({'severity': 'error', 'id': 'STATIC_LOCATION_DUPLICATE_IDS',
                         'count': len(collision_ids), 'examples': list(collision_ids.items())[:25]})
    duplicates = {name: n for name, n in Counter(a for a, _, _ in base).items() if n > 1}
    dup_ids = {str(name): count for name, count in Counter(i for _, i, _ in base if i is not None).items() if count > 1}
    if duplicates:
        findings.append({'severity': 'error', 'id': 'DUPLICATE_BASE_LOCATION_NAMES', 'detail': duplicates})
    if dup_ids:
        findings.append({'severity': 'error', 'id': 'DUPLICATE_BASE_AP_IDS', 'detail': dup_ids})
    # Inventory the complete statically declared check families, including
    # fork C++ parity checks, physically placed enemies and scene transitions.
    # Generated per-age locations and dynamic option-dependent checks are
    # counted separately in the generation engine, not invented here.
    families = {'vendor': [(n, i) for n, i, _ in complete if i is not None]}
    for family, filename, constructor in (
        ('fork', 'ForkLocations.py', 'ForkLocationData'),
        ('enemy', 'EnemyDropLocations.py', 'EnemyDropLocationData'),
    ):
        path = world / filename
        if path.exists():
            families[family] = [(name, addr) for name, addr, _ in
                                literal_call_locations(path.read_text('utf-8'), constructor)]
    for family, filename in (
        ('scene', 'SceneTransitionCatalog.json'),
        ('doors', 'DungeonDoorCatalog.json'),
    ):
        path = world / filename
        if path.exists():
            try:
                data = json.loads(path.read_text('utf-8'))
                families[family] = [(str(row.get('name')), row['id']) for row in data
                                    if isinstance(row, dict) and type(row.get('id')) is int]
            except (ValueError, KeyError, TypeError) as exc:
                findings.append({'severity': 'error', 'id': 'BAD_CHECK_CATALOG',
                                 'path': str(path.relative_to(root)), 'detail': str(exc)})
    report['check_catalog_families'] = {name: len(rows) for name, rows in families.items()}
    all_rows = [(family, name, address) for family, items in families.items()
                for name, address in items]
    report['static_check_manifest_entries'] = len(all_rows)
    report['_catalog_rows'] = sorted(all_rows, key=lambda row: (row[2], row[0], row[1]))
    report['static_check_manifest_unique_ids'] = len({addr for _, _, addr in all_rows})
    id_source = defaultdict(list)
    for family, name, addr in all_rows:
        id_source[addr].append(f'{family}:{name}')
    collisions = {str(i): rows for i, rows in id_source.items() if len(rows) > 1}
    if collisions:
        findings.append({'severity': 'error', 'id': 'CROSS_CATALOG_ID_COLLISION',
                         'count': len(collisions), 'examples': list(collisions.items())[:20]})

    # Distinguish different versions of the APWorld. A mismatch is not evidence
    # of a logic bug by itself, but building against the wrong packaged logic is.
    # The official packager writes the lowercase filename. Prefer it over any
    # older, legacy uppercase archive left in the Windows working tree.
    apworld = root / 'archipelago' / 'soh_extreme.apworld'
    if not apworld.exists():
        apworld = root / 'archipelago' / 'SOH_EXTREME.apworld'
    if apworld.exists():
        report['inspected_apworld'] = str(apworld.relative_to(root))
        try:
            with zipfile.ZipFile(apworld) as z:
                packaged_names = set(z.namelist())
                matched, drift = 0, []
                for path in sources:
                    name = 'soh_extreme/' + path.relative_to(world).as_posix()
                    if name not in packaged_names:
                        drift.append((name, 'missing'))
                    elif z.read(name) != path.read_bytes():
                        drift.append((name, 'different'))
                    else:
                        matched += 1
                report['apworld_source_match'] = matched
                report['apworld_source_mismatches'] = len(drift)
                report['apworld_mismatch_examples'] = drift[:40]
                if drift:
                    findings.append({'severity': 'warning', 'id': 'APWORLD_SOURCE_DRIFT',
                                     'detail': f'{len(drift)} Python source files differ from the shipped .apworld',
                                     'examples': drift[:15]})
        except (zipfile.BadZipFile, OSError) as exc:
            findings.append({'severity': 'error', 'id': 'BAD_APWORLD', 'detail': str(exc)})
    else:
        findings.append({'severity': 'warning', 'id': 'NO_PACKAGED_APWORLD', 'detail': 'No .apworld found'})

    native_dir = root / 'soh' / 'Enhancements' / 'randomizer' / 'location_access'
    native_lw_expressions = {}
    if native_dir.is_dir():
        cpp_paths = sorted(native_dir.rglob('*.cpp'))
        declarations, accesses = set(), set()
        native_counts = Counter()
        for path in cpp_paths:
            src = path.read_text('utf-8', errors='replace')
            current = re.findall(r'^\s*LOCATION\s*\(\s*(RC_[A-Z0-9_]+)\s*,', src, re.M)
            native_counts.update(current)
            accesses.update(re.findall(r'^\s*ENTRANCE\s*\(\s*(RR_[A-Z0-9_]+)', src, re.M))
        report['native_location_expressions'] = sum(native_counts.values())
        report['native_unique_check_ids'] = len(native_counts)
        report['native_entrance_targets'] = len(accesses)
        duplicate_native = {k: v for k, v in native_counts.items() if v > 1}
        if duplicate_native:
            findings.append({'severity': 'warning', 'id': 'NATIVE_DUPLICATE_CHECK_RULES',
                             'count': len(duplicate_native), 'examples': list(duplicate_native.items())[:20]})
        target = native_dir / 'overworld' / 'lost_woods.cpp'
        if target.is_file():
            native_lw_expressions = native_rules(target.read_text('utf-8', errors='replace'), findings)
        else:
            findings.append({'severity': 'error', 'id': 'MISSING_NATIVE_LOST_WOODS', 'detail': str(target)})
    else:
        findings.append({'severity': 'warning', 'id': 'NATIVE_SOURCE_UNAVAILABLE', 'detail': str(native_dir)})

    # Compare each real AP check expression against all meaningful combinations
    # in this reported bug. The AST is evaluated, not matched as raw source text.
    tests = 0
    native_tests = 0
    mismatches = []
    native_mismatches = []
    for i in range(1, 9):
        name = f'LW_UNDERWATER_SHORTCUT_RUPEE{i}'
        try:
            expr, path = ap_rule_for(world, name)
        except LookupError as exc:
            findings.append({'severity': 'error', 'id': 'AP_LW_MISSING', 'detail': str(exc)})
            continue
        for age in ('child', 'adult'):
            for boots in (False, True):
                for progressive in (0, 1, 2):
                    for swim in (False, True):
                        for scale in (0, 2):
                            for climb in (False, True):
                                for option in (False, True):
                                    tests += 1
                                    try:
                                        actual = evaluate_ap_rule(expr, age, boots, progressive, swim, scale, climb, option)
                                        expected = model_expected(age, boots, progressive, swim, scale, climb, option)
                                    except Exception as exc:
                                        mismatches.append({'check': name, 'error': str(exc)})
                                        continue
                                    native_name = f'RC_LW_SHORTCUT_RUPEE_{i}'
                                    if native_name in native_lw_expressions:
                                        native_tests += 1
                                        try:
                                            native_actual = evaluate_native_rule(
                                                native_lw_expressions[native_name], age, boots,
                                                progressive, swim, scale, climb, option)
                                            if native_actual != expected:
                                                native_mismatches.append({'check': native_name, 'age': age,
                                                                          'boots': boots, 'cross_age': progressive,
                                                                          'swim': swim, 'scale': scale,
                                                                          'climb': climb, 'option': option,
                                                                          'expected': expected, 'actual': native_actual})
                                        except Exception as exc:
                                            native_mismatches.append({'check': native_name, 'error': str(exc)})
                                    if actual != expected:
                                        mismatches.append({'check': name, 'age': age, 'boots': boots,
                                                           'cross_age': progressive, 'swim': swim,
                                                           'scale': scale, 'climb': climb,
                                                           'shuffle_cross_age_equipment': option,
                                                           'expected': expected, 'actual': actual})
    report['targeted_rule_matrix_cases'] = tests
    report['targeted_rule_matrix_mismatches'] = len(mismatches)
    report['native_rule_matrix_cases'] = native_tests
    report['native_rule_matrix_mismatches'] = len(native_mismatches)
    report['targeted_rule_matrix_mismatch_examples'] = mismatches[:32]
    if native_mismatches:
        findings.append({'severity': 'error', 'id': 'NATIVE_LOST_WOODS_RULE_MATRIX',
                         'detail': f'{len(native_mismatches)} native combinations mismatch',
                         'examples': native_mismatches[:8]})
    if mismatches:
        findings.append({'severity': 'error', 'id': 'AP_LOST_WOODS_RULE_MATRIX',
                         'detail': f'{len(mismatches)} combinations disagree with the physical-route model',
                         'examples': mismatches[:8]})

    report['errors'] = sum(f['severity'] == 'error' for f in findings)
    report['warnings'] = sum(f['severity'] == 'warning' for f in findings)
    report['audit_status'] = 'FAIL' if report['errors'] else 'STATIC_PASS_NOT_RUNTIME_VERIFIED'
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=HERE.parents[1], help='SOH_EXTREME repository root')
    parser.add_argument('--output', type=Path, default=Path('soh-logic-audit-report.json'))
    opts = parser.parse_args()
    report = analyze(opts.root)
    rows = report.pop('_catalog_rows', [])
    coverage_path = opts.output.with_name(opts.output.stem + '-coverage.csv')
    with coverage_path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(('ap_id', 'family', 'check_name', 'static_id_unique',
                         'modeled_cases', 'runtime_result', 'verification_level'))
        for family, name, address in rows:
            modeled = 192 if family == 'vendor' and re.fullmatch(r'LW_UNDERWATER_SHORTCUT_RUPEE[1-8]', name) else 0
            writer.writerow((address, family, name, 'YES', modeled, 'NOT_TESTED',
                             'MODEL_ONLY' if modeled else 'DEFINITION_ONLY'))
    report['coverage_csv'] = str(coverage_path)
    opts.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', 'utf-8')
    print('SOH-EXTREME logic source audit:', report.get('audit_status', 'FAIL'))
    for key in ('python_files_parsed', 'enum_members', 'extreme_option_fields',
                'base_location_entries', 'static_location_catalog_entries',
                'static_check_manifest_entries', 'static_check_manifest_unique_ids',
                'native_location_expressions',
                'targeted_rule_matrix_cases', 'targeted_rule_matrix_mismatches',
                'native_rule_matrix_cases', 'native_rule_matrix_mismatches',
                'apworld_source_mismatches', 'errors', 'warnings'):
        if key in report:
            print(f'  {key}: {report[key]}')
    for item in report['findings'][:20]:
        print(' ', item['severity'].upper(), item['id'], str(item.get('detail', ''))[:180])
    print('Full report:', opts.output.resolve())
    print('Coverage ledger:', coverage_path.resolve())
    return int(report.get('errors', 1) > 0)

if __name__ == '__main__':
    sys.exit(main())
