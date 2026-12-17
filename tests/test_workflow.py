"""Exercise shell orchestration with disposable test doubles, never vendor tools or a phone."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[1]
# Small command doubles validate argument handling. The ZIP is only a test fixture.
HVIGOR = """#!/bin/bash
set -eu
[[ "$1" != -v ]] || exit 0
[[ "$*" == 'assembleHap --mode module -p product=default -p module=entry@default -p buildMode=debug --no-daemon' ]]
[[ ! -f fail-build ]] || exit 42
dest=entry/build/default/outputs/default
mkdir -p "$dest"
[[ ! -f no-output ]] || exit 0
python3 - "$dest/entry-default-unsigned.hap" <<'PY'
import json, sys, zipfile
from pathlib import Path
with zipfile.ZipFile(sys.argv[1], "w") as z:
    app = json.load(open("AppScope/app.json5"))["app"]
    app["compileSdkType"] = "OpenHarmony" if Path("wrong-sdk").exists() else "HarmonyOS"
    z.writestr("module.json", json.dumps(dict(app=app, module=dict(name="entry", mainElement="EntryAbility"))))
    z.writestr("ets/modules.abc", "workflow fixture")
    for name in ("LICENSE", "NOTICE"):
        path = "resources/rawfile/" + name
        if Path("omit-" + name).exists():
            continue
        if Path("stale-" + name).exists():
            z.writestr(path, "outdated")
        else:
            z.write(Path("..") / name, path)
PY
"""
JAVA = """#!/usr/bin/env python3
from pathlib import Path
import shlex, shutil, sys
if sys.argv[1] == '-version':
    sys.exit(0)
if sys.argv[1] == '@/dev/stdin':
    args = shlex.split(sys.stdin.read())
    assert args[2] == 'sign-app'
    assert args[args.index('-keyPwd') + 1] == 'a "test" password'
    shutil.copy(args[args.index('-inFile') + 1], args[args.index('-outFile') + 1])
else:
    assert sys.argv[3] == 'verify-app'
    for flag in ['-outCertChain', '-outProfile']:
        Path(sys.argv[sys.argv.index(flag) + 1]).write_text("test")
"""
HDC = """#!/bin/bash
case "$*" in
  -v) exit 0 ;;
  'list targets') cat "$PWD/devices" ;;
  '-t phone install -r '*)
    if [[ -f reject ]]; then
        echo "transfer success"
        echo "[Fail] install bundle failed"
    else
        echo "install bundle successfully."
    fi ;;
  '-t phone shell aa start -a EntryAbility -b com.example.helloharmony') echo "start ability successfully." ;;
  *) exit 3 ;;
esac
"""


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="harmony test ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / "output"
        shutil.copytree(ROOT / "scripts", self.root / "scripts")
        for name in ("LICENSE", "NOTICE"):
            shutil.copyfile(ROOT / name, self.root / name)
        app = self.root / "HelloHarmony/AppScope"
        app.mkdir(parents=True)
        shutil.copy(ROOT / "HelloHarmony/AppScope/app.json5", app)
        self.packages = self.root / "packages"
        self.packages.mkdir()
        files = {
            "jdk/bin/javac": "#!/bin/sh\necho javac 21.0.1",
            "jdk/bin/java": JAVA,
            "command-line-tools/bin/hvigorw": HVIGOR,
            "command-line-tools/bin/ohpm": '#!/bin/bash\n[[ "$*" == -v || "$*" == "install --all" ]]',
            "command-line-tools/node/bin/node": "#!/bin/sh\nexit 0",
            "command-line-tools/sdk/default/openharmony/toolchains/hdc": HDC,
            "command-line-tools/sdk/default/openharmony/toolchains/lib/hap-sign-tool.jar": "fixture",
        }
        with zipfile.ZipFile(self.packages / "commandline-tools.zip", "w") as z:
            for name, content in files.items():
                path = self.root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
                path.chmod(0o755)
                if name.startswith("command-line-tools/"):
                    z.write(path, name)
        with tarfile.open(self.packages / "jdk21.tar.gz", "w:gz") as t:
            t.add(self.root / "jdk", arcname="jdk")
        for file in list(self.packages.iterdir()):
            Path(str(file) + ".sha256").write_text(hashlib.sha256(file.read_bytes()).hexdigest())

    def invoke(self, name, *args, ok=True):
        result = subprocess.run(["bash", self.root / f"scripts/{name}.sh", *args], cwd=self.root,
                                env={"PATH": "/usr/bin:/bin", "HOME": str(self.root)},
                                capture_output=True, text=True, timeout=15, stdin=subprocess.DEVNULL)
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        return result

    def test_reject_corrupt_tool_archive(self):
        (self.packages / "commandline-tools.zip.sha256").write_text("0" * 64)
        self.invoke("setup", "--offline", ok=False)
        self.assertFalse((self.root / ".tools/command-line-tools").exists())

    def test_partial_install_only_reports_missing_tool(self):
        (self.packages / "commandline-tools.zip").unlink()
        result = self.invoke("setup", "--offline", ok=False)
        self.assertTrue((self.root / ".tools/jdk21/bin/javac").is_file())
        self.assertNotIn("jdk21.tar.gz", result.stderr)
        self.assertIn("commandline-tools.zip", result.stderr)

    def test_rebuild_and_clean(self):
        self.invoke("setup", "--offline")
        self.invoke("setup", "--offline")
        self.assertFalse(list((self.root / ".tools").glob("setup.*")))
        for _ in range(2):
            self.invoke("build")
            self.assertTrue((self.output / "SHA256SUMS").is_file())
            self.invoke("install", ok=False)
            self.invoke("clean")
            self.assertFalse(list(self.output.glob("*.hap")))
            self.assertTrue((self.root / ".tools/jdk21").is_dir())

    def test_cross_build_cannot_be_published_as_phone_package(self):
        self.invoke("setup", "--offline")
        (self.root / "HelloHarmony/wrong-sdk").touch()
        result = self.invoke("build", ok=False)
        self.assertIn("OpenHarmony", result.stdout)
        self.assertFalse(list(self.output.glob("*.hap")))

    def test_missing_or_stale_notices_cannot_be_published(self):
        self.invoke("setup", "--offline")
        for case, name in (("omit", "NOTICE"), ("stale", "LICENSE")):
            with self.subTest(case=case, name=name):
                marker = self.root / "HelloHarmony" / f"{case}-{name}"
                marker.touch()
                result = self.invoke("build", ok=False)
                marker.unlink()
                self.assertIn(f"resources/rawfile/{name}", result.stdout)
                self.assertFalse(list(self.output.glob("*.hap")))

    def test_build_failure_does_not_publish_stale_outputs(self):
        self.invoke("setup", "--offline")
        self.invoke("build")
        (self.root / "HelloHarmony/no-output").touch()
        self.invoke("build", ok=False)
        self.assertFalse(list(self.output.glob("*.hap")))
        (self.root / "HelloHarmony/fail-build").touch()
        self.assertEqual(self.invoke("build", ok=False).returncode, 42)

    def test_signature_flow_device_selection_and_tamper(self):
        self.invoke("setup", "--offline")
        keys = self.root / ".signing"
        keys.mkdir()
        for ext in ("p12", "p7b", "cer"):
            (keys / f"debug.{ext}").write_text("fixture")
        (keys / "store.pass").write_text('a "test" password')
        self.invoke("build", "--sign")
        self.assertNotIn("password", (self.output / "build.log").read_text())
        devices = self.output / "devices"
        devices.write_text("[Empty]\n")
        self.invoke("install", ok=False)
        devices.write_text("phone\nother\n")
        self.invoke("install", ok=False)
        self.invoke("install", "unknown", ok=False)
        self.invoke("install", "phone")
        devices.write_text("phone\n")
        self.invoke("install")
        (self.output / "reject").touch()
        self.invoke("install", ok=False)
        (self.output / "reject").unlink()
        next(self.output.glob("*-signed.hap")).write_bytes(b"changed")
        self.invoke("install", ok=False)
        self.invoke("sign")
        (keys / "debug.p7b").unlink()
        self.invoke("sign", ok=False)
        self.assertFalse(list(self.output.glob("*-signed.hap")))
        self.invoke("install", ok=False)
