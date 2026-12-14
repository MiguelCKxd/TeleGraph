"""4.0: build the native clients (native/ios, native/android) outside Xcode and Gradle.

Used by tests/test_native_client_40.py to run each client against the real local server, and by
hand to check that they compile:

    python tools/native_clients.py      # type-checks Swift (iOS SDK) and compiles Kotlin

Swift needs Xcode's swiftc. Kotlin needs a JDK and the Kotlin compiler, standard library,
kotlinx.coroutines and org.json already in the Gradle cache (any Android build leaves them there).
Nothing is downloaded. No I/O at import."""
from pathlib import Path
import shutil
import subprocess
import sys


def _run(command):
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f'{command[0]} failed:\n{result.stdout}{result.stderr}')
    return result

ROOT = Path(__file__).resolve().parents[1]
SWIFT_SOURCES = (ROOT / 'native' / 'ios' / 'TGClient.swift', ROOT / 'native' / 'ios' / 'Generated' / 'TGAPI.swift')
KOTLIN_SOURCES = (ROOT / 'native' / 'android' / 'TGClient.kt', ROOT / 'native' / 'android' / 'generated' / 'TGApi.kt')
GRADLE = Path.home() / '.gradle' / 'caches' / 'modules-2' / 'files-2.1'


def _newest(group, artifact, prefix=None):
    folder = GRADLE / group / artifact
    jars = [jar for jar in folder.glob('*/*/*.jar')
            if not jar.name.endswith(('-sources.jar', '-javadoc.jar')) and jar.name.startswith(prefix or artifact)]

    def version(jar):
        return tuple(int(part) if part.isdigit() else 0 for part in jar.parent.parent.name.replace('-', '.').split('.'))
    return max(jars, key=version) if jars else None


def kotlin_toolchain():
    """(java, compiler classpath, library classpath) or None when something is missing."""
    java = shutil.which('java')
    compiler = [_newest('org.jetbrains.kotlin', name) for name in (
        'kotlin-compiler-embeddable', 'kotlin-stdlib', 'kotlin-reflect', 'kotlin-script-runtime',
        'kotlin-daemon-embeddable')]
    compiler += [_newest('org.jetbrains.kotlinx', 'kotlinx-coroutines-core-jvm'), _newest('org.jetbrains', 'annotations')]
    # Kotlin 2's compiler no longer needs trove4j (Gradle stopped fetching it): it is added only when present.
    trove = _newest('org.jetbrains.intellij.deps', 'trove4j')
    if trove is not None:
        compiler.append(trove)
    libraries = [_newest('org.jetbrains.kotlin', 'kotlin-stdlib'), _newest('org.jetbrains.kotlinx', 'kotlinx-coroutines-core-jvm'),
                 _newest('org.json', 'json')]
    if not java or None in compiler or None in libraries:
        return None
    return java, ':'.join(map(str, compiler)), ':'.join(map(str, libraries))


def swift_available():
    return shutil.which('swiftc') is not None and sys.platform == 'darwin'


def build_swift(output, extra=()):
    """A macOS command-line program from the Swift client plus ``extra`` sources (main.swift)."""
    _run(['swiftc', '-swift-version', '6', '-O', '-o', str(output), *map(str, SWIFT_SOURCES), *map(str, extra)])
    return output


def native_app_sources():
    """The SwiftUI interface (4.0) and the preview app that hosts it outside TeleGraph."""
    ios = ROOT / 'native' / 'ios'
    return (*sorted((ios / 'App').glob('*.swift')), *sorted((ios / 'Preview').glob('*.swift')))


def typecheck_swift_ios():
    """The client, the generated API and the whole native interface, against the iOS 17 simulator SDK."""
    sdk = subprocess.run(['xcrun', '--sdk', 'iphonesimulator', '--show-sdk-path'], check=True, capture_output=True,
                         text=True).stdout.strip()
    _run(['swiftc', '-typecheck', '-parse-as-library', '-swift-version', '6', '-target',
          'arm64-apple-ios17.0-simulator', '-sdk', sdk, *map(str, SWIFT_SOURCES), *map(str, native_app_sources())])


def typecheck_swift_ios_release(minimum='15.0'):
    """What the archive builds (no preview app) for a device at TeleGraph's minimum iOS: the interface is iOS 17+
    and every type of it must say so, or the archive stops at the first one that does not."""
    sdk = subprocess.run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], check=True, capture_output=True,
                         text=True).stdout.strip()
    app = sorted((ROOT / 'native' / 'ios' / 'App').glob('*.swift'))
    _run(['swiftc', '-typecheck', '-parse-as-library', '-target', f'arm64-apple-ios{minimum}', '-sdk', sdk,
          *map(str, SWIFT_SOURCES), *map(str, app)])


def build_kotlin(output, extra=()):
    """Class files of the Kotlin client plus ``extra`` sources; returns the run classpath."""
    java, compiler, libraries = kotlin_toolchain()
    _run([java, '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler', '-no-stdlib', '-no-reflect',
          '-nowarn', '-classpath', libraries, '-d', str(output), *map(str, KOTLIN_SOURCES), *map(str, extra)])
    return f'{output}:{libraries}'


if __name__ == '__main__':
    import tempfile
    if swift_available():
        typecheck_swift_ios()
        print('Swift (iOS 17, Swift 6): OK')
        typecheck_swift_ios_release()
        print('Swift (archive, iOS 15): OK')
    else:
        print('Swift: swiftc not found')
    if kotlin_toolchain():
        with tempfile.TemporaryDirectory() as folder:
            build_kotlin(Path(folder))
        print('Kotlin: OK')
    else:
        print('Kotlin: compiler or libraries not in the Gradle cache')
