"""Prepare an isolated Linux Previewer and compile HelloHarmony for it."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
SDK = ROOT / '.tools/review/sdk/26.0.0'
COMMON = SDK / 'previewer/common'
COMPILER = SDK / 'ets/build-tools/ets-loader/bin/ark/build/bin/es2abc'


def event_symbols(library):
    exports = subprocess.check_output(['nm', '-D', '--defined-only', library], text=True)
    return {line.split()[-1] for line in exports.splitlines()
            if '_ZN4OHOS10AppExecFwk11EventRunner' in line}


def prepare_runtime(work):
    """Work around missing sonames and conflicting EventRunner ABIs in SDK 26.0.0.38."""
    source = COMMON / 'bin'
    if not (source / 'Previewer').is_file() or not COMPILER.is_file():
        raise RuntimeError('缺少 OpenHarmony 26.0.0 的 Previewer 或 es2abc，请检查 .tools/review/sdk')
    for tool in ('node', 'nm', 'patchelf', 'xvfb-run', 'xauth'):
        if not shutil.which(tool):
            raise RuntimeError(f'缺少 {tool}，请按 README.md 安装预览依赖')
    dest = work / 'bin'
    dest.mkdir()
    (work / 'resources').symlink_to(COMMON / 'resources')
    # Previewer uses $ORIGIN to find its libraries and ../resources for system assets.
    shutil.copy(source / 'Previewer', dest)
    system = Path('/usr/lib/x86_64-linux-gnu')
    aliases = {'libcurl_shared.so': system / 'libcurl.so.4',
               'libshared_libz.so': system / 'libz.so.1',
               'libhilog.so': source / 'libhilog_linux.so'}
    renderers = ('librender_service_client.so', 'librender_service_base.so')
    for lib in source.iterdir():
        if lib.name not in aliases and lib.name not in renderers and lib.name != 'Previewer':
            (dest / lib.name).symlink_to(lib)
        if (lib.match('libarkui_*.so') and not lib.name.endswith('.z.so')
                and not lib.with_suffix('.z.so').exists()):
            aliases[lib.stem + '.z.so'] = lib
    for name, target in aliases.items():
        if not target.exists():
            raise RuntimeError(f'找不到动态库 {target}')
        (dest / name).symlink_to(target)

    # The IDE and renderer disagree on the return type of GetMainEventRunner.
    # Give the renderer's shared symbols private names in the temporary copies only.
    ide = event_symbols(source / 'libide_extension.so')
    for name in renderers:
        shared = ide & event_symbols(source / name)
        if shared:
            mapping = work / 'symbols.txt'
            mapping.write_text(''.join(f'{s} {s}_RS\n' for s in sorted(shared)))
            subprocess.run(['patchelf', '--rename-dynamic-symbols', mapping,
                            '--output', dest / name, source / name], check=True)
        else:
            (dest / name).symlink_to(source / name)


def preview_records(text, bundle, module, pages):
    """Linux Previewer resolves page records as bundle/page instead of bundle/module/ets/page."""
    records = {f'{bundle}/{module}/ets/{page}': f'{bundle}/{page}' for page in pages}
    result = []
    for line in text.splitlines():
        fields = line.split(';')
        if len(fields) >= 2 and fields[1] in records:
            fields[1] = records.pop(fields[1])
        result.append(';'.join(fields))
    if records:
        raise ValueError('找不到编译后的页面记录 ' + ', '.join(records))
    return '\n'.join(result) + '\n'


def build(work, app):
    sys.path.insert(0, str(ROOT / 'scripts'))
    from check_openharmony import build_environment, compile_project

    prepare_runtime(work)
    project = work / 'HelloHarmony'
    package = compile_project(project, build_environment())
    app.mkdir()
    with ZipFile(package) as hap:
        for name in hap.namelist():
            if name in ('module.json', 'resources.index') or name.startswith('resources/'):
                hap.extract(name, app)
    manifest = json.loads((app / 'module.json').read_text())
    module = manifest['module']
    profile = module['pages'].split(':')[-1]
    pages = json.loads((app / f'resources/base/profile/{profile}.json').read_text())['src']
    if not pages:
        raise ValueError('页面清单为空')
    # Reuse the ArkTS compiler's transformed sources and resource IDs. The HAP stays intact.
    listing = project / 'entry/build/default/cache/default/default@CompileArkTS/esmodule/debug/filesInfo.txt'
    inputs = work / 'preview.txt'
    inputs.write_text(preview_records(listing.read_text(), manifest['app']['bundleName'],
                                      module['name'], pages))
    (app / 'ets').mkdir()
    subprocess.run([COMPILER, '--merge-abc', '--debug-info', '--target-api-version',
                    str(manifest['app']['minAPIVersion']), '--output', app / 'ets/modules.abc',
                    f'@{inputs}'], check=True)
    (work / 'launch.json').write_text(json.dumps({
        'module': module['name'], 'bundle': manifest['app']['bundleName'],
        'page': pages[0], 'profile': profile,
    }))


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
