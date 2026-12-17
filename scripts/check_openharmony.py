"""Compile a disposable OpenHarmony copy without changing the HarmonyOS phone project."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from verify_hap import NOTICES, PROJECT, verify_hap


ROOT = PROJECT.parent
TOOLS = ROOT / '.tools' / 'review'
OUTPUT = ROOT / 'output' / 'openharmony'
HVIGOR = TOOLS / 'node_modules/@ohos/hvigor/bin/hvigor.js'


def build_environment():
    sdk = TOOLS / 'sdk'
    java_home = Path(os.getenv('HARMONY_JDK_HOME', ROOT / '.tools/jdk21'))
    if not (sdk / '26.0.0/ets').is_dir() or not HVIGOR.is_file() or not (java_home / 'bin/java').is_file():
        raise SystemExit('缺少独立验证工具，请查看 README.md 的 OpenHarmony 编译检查部分。')
    env = dict(os.environ, JAVA_HOME=str(java_home), HOME=str(TOOLS / 'home'),
               OHOS_BASE_SDK_HOME=str(sdk), NODE_PATH=str(TOOLS / 'node_modules'),
               PATH=f"{java_home}/bin:{os.environ['PATH']}")
    env.pop('DEVECO_SDK_HOME', None)
    Path(env['HOME']).mkdir(exist_ok=True)
    return env


def compile_project(copy, env):
    """Build and verify an isolated project. The caller owns its temporary directory."""
    shutil.copytree(PROJECT, copy, ignore=shutil.ignore_patterns(
        'build', '.generated', '.hvigor', 'oh_modules', 'node_modules', 'local.properties', '.idea'))
    for name in NOTICES:
        shutil.copyfile(ROOT / name, copy.parent / name)
    profile = copy / 'build-profile.json5'
    config = json.loads(profile.read_text())
    config['app']['products'][0].update(runtimeOS='OpenHarmony',
                                       compileSdkVersion='26.0.0', compatibleSdkVersion=12)
    config['app']['signingConfigs'] = []
    profile.write_text(json.dumps(config))
    module = copy / 'entry/src/main/module.json5'
    config = json.loads(module.read_text())
    config['module']['deviceTypes'] = ['default']
    module.write_text(json.dumps(config))
    subprocess.run(['node', HVIGOR, 'assembleHap', '--mode', 'module', '-p', 'product=default',
                    '-p', 'module=entry@default', '-p', 'buildMode=debug', '--no-daemon'],
                   cwd=copy, env=env, check=True)
    package, = (copy / 'entry/build/default/outputs/default').glob('*-unsigned.hap')
    verify_hap(package, 'OpenHarmony')
    return package


def build():
    env = build_environment()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    version = json.loads((PROJECT / 'AppScope/app.json5').read_text())['app']['versionName']
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version):
        raise ValueError('应用版本必须为三段数字')
    target = OUTPUT / f'HelloHarmony-{version}-OpenHarmony-unsigned.hap'
    checksum = OUTPUT / 'SHA256SUMS'
    target.unlink(missing_ok=True)
    checksum.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(dir=OUTPUT) as tmp:
        package = compile_project(Path(tmp) / 'HelloHarmony', env)
        package.replace(target)
    checksum.write_text(f'{hashlib.sha256(target.read_bytes()).hexdigest()}  {target.name}\n')
    print(target)


if __name__ == '__main__':
    build()
