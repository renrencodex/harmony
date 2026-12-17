"""Validate the selected HAP against the source manifest, before publishing or installing it."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile


PROJECT = Path(__file__).resolve().parents[1] / 'HelloHarmony'


def verify_hap(filename, sdk_type):
    expected = json.loads((PROJECT / 'AppScope/app.json5').read_text(encoding='utf-8'))['app']
    with ZipFile(filename) as hap:
        if hap.testzip() or hap.getinfo('ets/modules.abc').file_size == 0:
            raise ValueError('HAP 校验失败或缺少 ArkTS 字节码')
        manifest = json.loads(hap.read('module.json'))
    app, module = manifest['app'], manifest['module']
    for field in ('bundleName', 'versionCode', 'versionName'):
        if app[field] != expected[field]:
            raise ValueError(f'HAP 的 {field} 与当前工程不符')
    if module['name'] != 'entry' or module['mainElement'] != 'EntryAbility':
        raise ValueError('HAP 入口与工程不符')
    if app['compileSdkType'] != sdk_type:
        raise ValueError(f"要求 {sdk_type} 包，实际为 {app['compileSdkType']}")
    print(f"{sdk_type} / {app['bundleName']} / {app['versionName']} 校验通过")


if __name__ == '__main__':
    verify_hap(sys.argv[1], sys.argv[2])
