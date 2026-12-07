"""Regression: loading scene-transition checks works with older BoulderEntrances.

The Archipelago runtime isn't required. Execute the real top-level import and
mapping statements while injecting older/current module shapes into sys.modules.
"""
import ast
from contextlib import contextmanager
from pathlib import Path
import sys
import types
import unittest

WORLD = Path(__file__).resolve().parents[1]


@contextmanager
def _mock_boulder_module(with_scene_export):
    root_name = '_soh_import_compat_test'
    child_name = root_name + '.BoulderEntrances'
    package = types.ModuleType(root_name)
    package.__path__ = [str(WORLD)]
    boulder = types.ModuleType(child_name)
    source = (WORLD / 'BoulderEntrances.py').read_text(encoding='utf-8')
    exec(compile(source, str(WORLD / 'BoulderEntrances.py'), 'exec'), boulder.__dict__)
    if not with_scene_export:
        delattr(boulder, 'SCENE_CHECK_SOUL_KINDS')
    old_root = sys.modules.get(root_name)
    old_child = sys.modules.get(child_name)
    sys.modules[root_name] = package
    sys.modules[child_name] = boulder
    setattr(package, 'BoulderEntrances', boulder)
    try:
        yield root_name, boulder
    finally:
        for name, old in ((root_name, old_root), (child_name, old_child)):
            if old is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old


def _execute_scene_import(package_name, source):
    tree = ast.parse(source)
    body = []
    for node in tree.body:
        if (isinstance(node, ast.ImportFrom) and node.level == 1 and
                any(a.name == 'BoulderEntrances' for a in node.names)):
            body.append(node)
        elif isinstance(node, ast.Assign) and any(
                (isinstance(target, ast.Name) and target.id == 'SCENE_CHECK_SOUL_KINDS') or
                (isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name) and
                 target.value.id == 'SCENE_CHECK_SOUL_KINDS')
                for target in node.targets):
            body.append(node)
    assert len(body) == 3, 'SceneTransitions must import and initialize the scene mapping'
    namespace = {'__package__': package_name}
    exec(compile(ast.fix_missing_locations(ast.Module(body=body, type_ignores=[])),
                 'SceneTransitions.py', 'exec'), namespace)
    return namespace['SCENE_CHECK_SOUL_KINDS']


class SceneTransitionImportCompatibility(unittest.TestCase):
    def test_older_boulder_module_without_scene_export(self):
        scene_source = (WORLD / 'SceneTransitions.py').read_text(encoding='utf-8')
        with _mock_boulder_module(False) as (package_name, boulder):
            mapping = _execute_scene_import(package_name, scene_source)
            self.assertEqual(mapping[832], 'Normal Boulder Soul')
            self.assertEqual(mapping[1214], 'Red Boulder Soul')
            self.assertEqual(mapping[1400], 'Normal Boulder Soul')
            self.assertNotIn(832, boulder.ENDPOINT_SOUL_KINDS)

    def test_current_boulder_module_with_scene_export(self):
        scene_source = (WORLD / 'SceneTransitions.py').read_text(encoding='utf-8')
        with _mock_boulder_module(True) as (package_name, boulder):
            mapping = _execute_scene_import(package_name, scene_source)
            self.assertEqual(mapping, boulder.SCENE_CHECK_SOUL_KINDS)

    def test_packed_apworld_matches_fixed_source(self):
        from zipfile import ZipFile
        path = WORLD.parent / 'soh_extreme.apworld'
        with ZipFile(path) as archive:
            self.assertIsNone(archive.testzip())
            scene_source = archive.read('soh_extreme/SceneTransitions.py').decode('utf-8')
            boulder_source = archive.read('soh_extreme/BoulderEntrances.py').decode('utf-8')
        self.assertEqual(scene_source, (WORLD / 'SceneTransitions.py').read_text(encoding='utf-8'))
        self.assertEqual(boulder_source, (WORLD / 'BoulderEntrances.py').read_text(encoding='utf-8'))
        with _mock_boulder_module(False) as (package_name, _):
            self.assertEqual(_execute_scene_import(package_name, scene_source)[832],
                             'Normal Boulder Soul')


if __name__ == '__main__':
    unittest.main()
