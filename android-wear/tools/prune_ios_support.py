"""Remove regression fixtures and known host-only launchers from iOS staging."""
import json
from pathlib import Path
import shutil

from app_names import IOS_SOURCES


# pip's console launchers point to the Mac build interpreter. The app imports
# these libraries directly; none of these shell entry points runs on iOS.
CONSOLE_SCRIPTS = ('fonttools', 'pyftmerge', 'pyftsubset', 'ttx', 'qr',
                   'pyrsa-decrypt', 'pyrsa-encrypt', 'pyrsa-keygen',
                   'pyrsa-priv2pub', 'pyrsa-sign', 'pyrsa-verify')


# CPython 3.12 regression extensions and limited-API samples. Interpreter
# and channel APIs (_xxsubinterpreters, _xxinterpchannels) stay available.
NATIVE_TEST_MODULES = (
    '_ctypes_test', '_testbuffer', '_testcapi', '_testclinic', '_testimportmultiple',
    '_testinternalcapi', '_testmultiphase', '_testsinglephase', '_xxtestfuzz',
    'xxlimited', 'xxlimited_35', 'xxsubtype',
)


# Standard-library packages the phone never imports: the test suite and installers, and (4.2) Tk, which has no
# _tkinter on iOS, the turtle demos, the removed 2to3 converter and the help topics of pydoc.
DEVELOPMENT_PACKAGES = ('test', 'ensurepip', 'idlelib', 'tkinter', 'turtledemo', 'lib2to3', 'pydoc_data')


def prune_native_test_slices(project, support):
    files = []
    for folder in support.glob('ios-*/lib-*/python3.12/lib-dynload'):
        if folder.is_symlink() or not folder.resolve().is_relative_to(project):
            raise ValueError('Refusing to edit linked iOS native modules')
        sdk = 'iphonesimulator' if folder.parents[2].name.endswith('-simulator') else 'iphoneos'
        for name in NATIVE_TEST_MODULES:
            path = folder / f'{name}.cpython-312-{sdk}.so'
            if path.is_symlink():
                raise ValueError('Refusing to remove a linked iOS native module')
            if path.is_file():
                files.append((path, path.stat().st_size))
    for path, _size in files:
        path.unlink()
    return len(files), sum(size for _, size in files)


def clean_incremental_frameworks(project_text):
    # Python-Apple-support regenerates lib-dynload but keeps old signed
    # frameworks in an incremental Xcode product. Only remove matching origins.
    marker = 'install_python Support/Python.xcframework app app_packages'
    cleanup = ('if [ -d "$PROJECT_DIR/Support/Python.xcframework/lib/python3.12" ]; then\n'
               f'    for module in {" ".join(NATIVE_TEST_MODULES)}; do\n'
               '        framework="${CODESIGNING_FOLDER_PATH:?}/Frameworks/$module.framework"\n'
               '        pointer="python/lib/python3.12/lib-dynload/$module.cpython-312-$PLATFORM_NAME.fwork"\n'
               '        if [ -f "$framework/$module.origin" ] && [ "$(cat "$framework/$module.origin")" = "$pointer" ]; then\n'
               '            rm -rf "$framework"\n'
               '        fi\n'
               '    done\n'
               'fi\n')
    escaped = json.dumps(cleanup)[1:-1]
    if escaped in project_text:
        return project_text
    if project_text.count(marker) != 1:
        raise ValueError('Unexpected iOS Python install phase')
    return project_text.replace(marker, escaped + marker)


def prune_console_scripts(project):
    removed = []
    for platform in ('iphoneos', 'iphonesimulator'):
        folder = project / IOS_SOURCES / ('app_packages.' + platform) / 'bin'
        if not folder.exists():
            continue
        if folder.is_symlink() or not folder.resolve().is_relative_to(project):
            raise ValueError('Refusing to modify linked iOS console scripts')
        for name in CONSOLE_SCRIPTS:
            file = folder / name
            if file.is_symlink():
                raise ValueError('Refusing to remove a linked iOS console script')
            if file.is_file():
                if not file.read_bytes().startswith(b'#!'):
                    raise ValueError('An iOS console launcher has unexpected content')
                removed.append((file, file.stat().st_size))
    # Validate every candidate before removing anything from app_packages.
    for file, _size in removed:
        file.unlink()
    return len(removed), sum(size for _file, size in removed)


def prune_staged_directory(project, folder):
    if folder.is_symlink() or not folder.resolve().is_relative_to(project):
        raise ValueError(f'Refusing to remove a linked dependency directory: {folder.name}')
    if not folder.exists():
        return 0, 0
    sizes = [item.stat().st_size for item in folder.rglob('*') if not item.is_symlink() and item.is_file()]
    shutil.rmtree(folder)
    return len(sizes), sum(sizes)


def prune_ios_support(project):
    project = Path(project).resolve()
    support = project / 'Support' / 'Python.xcframework' / 'lib'
    roots = list(support.glob('python3.*'))
    if not roots:
        raise ValueError('The staged iOS Python standard library is missing')
    count = size = 0
    for root in roots:
        if not root.resolve().is_relative_to(project):
            raise ValueError('Refusing to modify Python support outside the generated project')
        for name in DEVELOPMENT_PACKAGES:
            files, size_bytes = prune_staged_directory(project, root / name)
            count += files
            size += size_bytes
    for platform in ('iphoneos', 'iphonesimulator'):
        fixtures = project / IOS_SOURCES / ('app_packages.' + platform) / 'qrcode' / 'tests'
        files, size_bytes = prune_staged_directory(project, fixtures)
        count += files
        size += size_bytes
    files, size_bytes = prune_native_test_slices(project, support.parent)
    count += files
    size += size_bytes
    scripts, script_size = prune_console_scripts(project)
    count += scripts
    size += script_size
    return {'removed_files': count, 'removed_bytes': size}
