"""Guard: /run/media must stay traversable, or no removable drive can be opened.

/run/media is tmpfs: it is recreated on every boot and its mode decides whether
the desktop user can reach the filesystems mounted below it. udisks creates it
0755 on the first mount and systemd creates it 0755 for the Second_Drive entry;
nothing pinned the mode, so a boot where something else created it first with a
private umask left every external drive unopenable in GNOME Files — Files says
"You do not have the permissions necessary to view the contents of <label>"
while `mount` shows a correct uid=1000 mount underneath. The symptom disappears
after a reboot because /run is wiped and the mode is recreated.

This reads the shipped configuration like the other source guards in this
directory: nothing is run and nothing touches the network.
"""

import os
import re
import unittest

_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))

# "d <path> <mode> <user> <group> <age>"
_RULE = re.compile(r'"d\s+/run/media\s+(\S+)\s+(\S+)\s+(\S+)\s+-"')


def _read(*parts):
    with open(os.path.join(_ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class RunMediaMode(unittest.TestCase):

    def test_mode_is_pinned_in_the_base_configuration(self):
        """The rule must sit in configuration.nix, which no role can switch off."""
        src = _read("configuration.nix")
        match = _RULE.search(src)
        self.assertIsNotNone(
            match,
            'missing tmpfiles rule \'d /run/media 0755 root root -\' in configuration.nix',
        )
        mode, user, group = match.groups()
        self.assertEqual(mode, "0755", "/run/media must be world-traversable")
        self.assertEqual(user, "root")
        self.assertEqual(group, "root")

    def test_rule_is_not_role_gated(self):
        """A role-gated rule would leave the other roles' drives unopenable."""
        for module in ("role-logic.nix", "roles.nix"):
            src = _read("modules", "core", module)
            self.assertNotIn("/run/media", src, f"{module} must not gate the /run/media mode")


if __name__ == "__main__":
    unittest.main()
