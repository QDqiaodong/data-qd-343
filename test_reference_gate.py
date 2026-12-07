import tempfile
import unittest
from pathlib import Path

from reference_gate import Catalog, ReferenceConflict


class CatalogTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'routes.sqlite3'
        self.catalog = Catalog(self.path)

    def test_guard_is_persistent_and_old_route_remains_readable(self):
        self.catalog.put_route('west', 'unregistered', 'retry=1')
        self.catalog.enable_guard()
        reopened = Catalog(self.path)
        reopened.enable_guard()
        with self.assertRaises(ReferenceConflict):
            reopened.put_route('east', 'unregistered', 'retry=2')
        self.assertIsNone(reopened.get_route('east'))
        reopened.put_route('west', 'unregistered', 'retry=8')
        self.assertEqual(reopened.get_route('west'), ('unregistered', 'retry=8'))
        self.assertEqual(reopened.orphans(), (('west', 'unregistered'),))

    def test_bad_retarget_rolls_back_and_target_can_be_repaired(self):
        self.catalog.put_route('west', 'unregistered', 'retry=1')
        self.catalog.enable_guard()
        with self.assertRaises(ReferenceConflict):
            self.catalog.put_route('west', 'still-missing', 'retry=9')
        self.assertEqual(self.catalog.get_route('west'), ('unregistered', 'retry=1'))
        self.catalog.add_target('registered')
        self.catalog.put_route('west', 'registered', 'retry=4')
        self.assertEqual(self.catalog.orphans(), ())
        with self.assertRaises(ReferenceConflict):
            self.catalog.remove_target('registered')
        self.catalog.put_route('east', 'registered', 'retry=2')
        self.assertEqual(self.catalog.get_route('east'), ('registered', 'retry=2'))
