"""Checks that don't require a HarmonyOS SDK. The project uses JSON-compatible JSON5."""
import json
from pathlib import Path
import re
import struct
import unittest


PROJECT = Path(__file__).resolve().parents[1] / "HelloHarmony"
MAIN = PROJECT / "entry/src/main"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class ProjectTests(unittest.TestCase):
    def test_license_and_attribution(self):
        for package in (PROJECT, PROJECT / "entry"):
            self.assertEqual(load(package / "oh-package.json5")["license"], "Apache-2.0")
        notice = (PROJECT.parent / "NOTICE").read_text(encoding="utf-8")
        self.assertIn("本项目由人人Codex平台开发。", notice)
        self.assertIn("https://renrencodex.com", notice)

    def test_build_targets(self):
        profile = load(PROJECT / "build-profile.json5")
        product, = profile["app"]["products"]
        self.assertEqual(product["runtimeOS"], "HarmonyOS")
        self.assertEqual(product["compatibleSdkVersion"], "5.0.0(12)")
        for name in ("oh-package.json5", "hvigor/hvigor-config.json5"):
            self.assertEqual(load(PROJECT / name)["modelVersion"], product["targetSdkVersion"])
        module, = profile["modules"]
        entry = PROJECT / module["srcPath"]
        self.assertEqual(load(entry / "oh-package.json5")["name"], module["name"])
        target, = module["targets"]
        self.assertIn(product["name"], target["applyToProducts"])
        self.assertIn(target["name"], [t["name"] for t in load(entry / "build-profile.json5")["targets"]])
        self.assertIn("appTasks", (PROJECT / "hvigorfile.ts").read_text())
        self.assertIn("hapTasks", (entry / "hvigorfile.ts").read_text())

    def test_launcher_and_route(self):
        module = load(MAIN / "module.json5")["module"]
        self.assertFalse(module.get("requestPermissions"))
        self.assertEqual(module["deviceTypes"], ["phone"])
        ability, = module["abilities"]
        self.assertEqual(module["mainElement"], ability["name"])
        self.assertTrue(ability["exported"])
        self.assertIn("ohos.want.action.home", ability["skills"][0]["actions"])
        entry = (MAIN / ability["srcEntry"]).read_text()
        profile = module["pages"].removeprefix("$profile:")
        route, = load(MAIN / f"resources/base/profile/{profile}.json")["src"]
        self.assertIn(f"loadContent('{route}'", entry)
        self.assertIn("@Entry", (MAIN / f"ets/{route}.ets").read_text())

    def test_resources(self):
        app = load(PROJECT / "AppScope/app.json5")["app"]
        resources = {}
        for root in (PROJECT / "AppScope", MAIN):
            base = root / "resources/base"
            for path in (base / "element").glob("*.json"):
                for kind, values in load(path).items():
                    for item in values:
                        resources[kind, item["name"]] = item["value"]
            for path in (base / "media").glob("*"):
                resources["media", path.stem] = path
        for src in [PROJECT / "AppScope/app.json5", MAIN / "module.json5", *(MAIN / "ets").rglob("*.ets")]:
            refs = re.findall(r"(?:\$|app\.)(string|color|media)[:.](\w+)", src.read_text())
            for ref in refs:
                self.assertIn(ref, resources, str(src))
        self.assertEqual(resources["string", "title"], "Hello World!")
        self.assertEqual(resources["string", "version"], "Version " + app["versionName"])
        icon = resources["media", "app_icon"].read_bytes()
        self.assertEqual(icon[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", icon[16:24]), (216, 216))
