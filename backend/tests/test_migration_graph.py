import unittest

from alembic.config import Config
from alembic.script import ScriptDirectory


class MigrationGraphTest(unittest.TestCase):
    def test_neon_and_incubadora_histories_share_one_head(self):
        scripts = ScriptDirectory.from_config(Config("alembic.ini"))
        merge = scripts.get_revision("d9f4b7a261ce")

        self.assertEqual(scripts.get_heads(), ["b74b93bdef20"])
        self.assertEqual(scripts.get_revision("b74b93bdef20").down_revision, "df057ebf278a")
        self.assertEqual(scripts.get_revision("df057ebf278a").down_revision, "79bdf042ac18")
        self.assertEqual(scripts.get_revision("79bdf042ac18").down_revision, "61fe4b10a272")
        self.assertEqual(scripts.get_revision("61fe4b10a272").down_revision, merge.revision)
        self.assertEqual(set(merge.down_revision), {"8dbfe91a22c4", "b6d2c4e8f901"})
        self.assertEqual(scripts.get_revision("b6d2c4e8f901").down_revision, "f4e7a1c8b2d5")


if __name__ == "__main__":
    unittest.main()
