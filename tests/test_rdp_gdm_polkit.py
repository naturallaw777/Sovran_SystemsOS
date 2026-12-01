"""Guards for the polkit grant that lets GNOME Remote Desktop create remote displays.

GDM 51.2 fixes CVE-2026-132858 by requiring polkit authorization for
CreateRemoteDisplay. The action's default is auth_admin, which the system
daemon cannot satisfy, so without a grant every RDP connection died at the
handover. GNOME Remote Desktop 51.1 ships the companion rule; until nixpkgs
carries it, modules/rdp.nix mirrors that rule.

The rule must stay as narrow as upstream's: one action, the daemon user, the
daemon's own unit. Anything broader would reopen the CVE for other callers.
Like the other nix-file checks these read the shipped source as text: nothing
is run and nothing touches the network.
"""

import os
import re
import unittest

_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))

ACTION = "org.gnome.displaymanager.displayfactory.manage-user-displays"


def _read(*parts):
    with open(os.path.join(_ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def _without_comments(src):
    """The source with whole-line `#` comments removed."""
    return "\n".join(l for l in src.splitlines() if not l.lstrip().startswith("#"))


def _extra_config_block(code):
    """The text inside `security.polkit.extraConfig = '' ... '';`."""
    match = re.search(r"security\.polkit\.extraConfig\s*=\s*''(.*?)'';", code, re.S)
    assert match, "security.polkit.extraConfig is not set in modules/rdp.nix"
    return match.group(1)


class TheDaemonMayCreateRemoteDisplays(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.module = _read("modules", "rdp.nix")
        cls.code = _without_comments(cls.module)
        cls.rule = _extra_config_block(cls.code)

    def test_the_module_is_imported(self):
        self.assertIn("./rdp.nix", _read("modules", "modules.nix"))

    def test_the_grant_is_gated_on_the_rdp_feature(self):
        self.assertRegex(
            self.code,
            r"lib\.mkIf\s+config\.sovran_systemsOS\.features\.rdp\s*\{",
        )

    def test_the_rule_grants_the_action_to_the_daemon_under_its_own_unit(self):
        self.assertRegex(
            self.rule,
            r'action\.id === "' + re.escape(ACTION) + r'" &&\s*'
            r'subject\.user === "gnome-remote-desktop" &&\s*'
            r'subject\.system_unit === "gnome-remote-desktop\.service"\s*\)\s*'
            r"return polkit\.Result\.YES;",
        )

    def test_the_action_is_granted_nowhere_else(self):
        self.assertEqual(self.code.count(ACTION), 1)

    def test_no_rule_returns_yes_without_the_daemon_checks(self):
        for ret in re.findall(r"return polkit\.Result\.YES;", self.rule):
            self.assertEqual(self.rule.count(ret), 1)
        self.assertEqual(len(re.findall(r"polkit\.addRule\(", self.rule)), 1)

    def test_the_rule_has_no_nix_interpolation(self):
        # The rule lives in a Nix `''` string: a `${` would be interpolated.
        self.assertNotIn("${", self.rule)


if __name__ == "__main__":
    unittest.main()
