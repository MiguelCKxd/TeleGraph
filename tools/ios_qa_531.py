"""Reproduce the 5.3.1 XCTest regression checks on isolated iPhone or iPad simulators.

Run from desarrollo-4.0 with ../beeware-venv/bin/python tools/ios_qa_531.py
Add --ipad to exercise the four split-view checks on an iPad Air.
A fresh, local PreviewCore, simulator and result bundle are used on every pass.
Only simulator code is compiled. No developer account or real session is used.
The supervisor uses monotonic time. System sleep may extend wall time.
"""
import argparse
import asyncio
import json
from pathlib import Path
import platform
import plistlib
import re
import secrets
import signal
import sys
import tempfile
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'tests' / 'ios_ui_531'
BUNDLE = 'org.tgas.synthetic.qa.preview'
IPAD = ['Checks/testAdminAndStats()', 'Checks/testCalendarReturn()', 'Checks/testMentionAndIdentity()',
        'Checks/testPublicSearchCancel()']
EXPECTED = sorted([*IPAD, 'Checks/testAddressLimit()', 'Checks/testPrivacyAndBusiness()', 'Checks/testTopicDraft()'])


async def run(*command, log=None, timeout=60):
    """Bound even teardown and build phases outside individual XCTest timeouts."""
    output = log.open('wb') if log else None
    try:
        job = await asyncio.create_subprocess_exec(*command, stdout=output or asyncio.subprocess.PIPE,
                                                   stderr=asyncio.subprocess.STDOUT, start_new_session=True)
        try:
            result, _ = await asyncio.wait_for(job.communicate(), timeout)
        except (TimeoutError, asyncio.CancelledError) as error:
            if job.returncode is None:
                job.send_signal(signal.SIGINT)
                try:
                    await asyncio.wait_for(job.wait(), 6)
                except TimeoutError:
                    job.kill()
                    await job.wait()
            if log:
                output.write(b'\nQA interrupted or timed out. Result is NOT a pass.\n')
            if isinstance(error, TimeoutError):
                raise TimeoutError(f'{command[0]} exceeded {timeout}s. See {log or command[0]}') from error
            raise
        if job.returncode:
            detail = str(log) if log else result.decode(errors='replace')[-1000:]
            raise RuntimeError(f'{command[0]} exited {job.returncode}. {detail}')
        return result.decode() if result else ''
    finally:
        if output:
            output.close()


def verify(summary, tree, expected=EXPECTED):
    """Require the intended cases, each run once and passing, on the simulator."""
    def cases(nodes):
        for node in nodes:
            if node.get('nodeType') == 'Test Case':
                if node.get('result') != 'Passed':
                    raise RuntimeError('A test did not pass.')
                yield node['nodeIdentifier']
            yield from cases(node.get('children', []))
    devices = tree.get('devices', [])
    if (summary.get('result') != 'Passed' or summary.get('passedTests') != len(expected)
            or summary.get('totalTestCount') != len(expected)
            or any(summary.get(name) != 0 for name in ('failedTests', 'skippedTests', 'expectedFailures'))
            or summary.get('testFailures') or summary.get('runtimeWarnings')
            or len(devices) != 1 or devices[0].get('platform') != 'iOS Simulator'
            or sorted(cases(tree.get('testNodes', []))) != expected):
        raise RuntimeError('Unexpected XCTest results. Inspect the result bundle.')


def synthetic(token):
    from native_preview import PreviewCore, FORUM
    from tg_ascii_mobile import strings
    from tg_ascii.i18n import set_language

    class Fixture(PreviewCore):
        async def call(self, name, params):
            if name == 'telegram_panel':
                page = params['page']
                args = params.get('args', {})
                if page == 'calendar' and params['peer'] == 900:
                    return dict(title='Calendario multimedia', month='2025-08',
                                fields=[dict(key='date', label='Ir a fecha', value='2025-08-08', kind='date')],
                                submit=dict(title='Ver día', page='day'),
                                rows=[dict(title='2025-08-08', detail='2', day=8,
                                           action=dict(page='day', title='Ver día', args=dict(date='2025-08-08')))])
                if page == 'day' and params['peer'] == 900 and args['date'] == '2025-08-08':
                    return dict(title=args['date'], rows=[dict(title='Playa de prueba'), dict(title='Ciudad de prueba')])
                if page == 'posts' and not args:
                    return dict(title='Publicaciones', fields=[dict(key='query', label='Consulta')],
                                submit=dict(title='Buscar gratis', page='post_results'))
                if page == 'post_results' and args == {'query': 'viajes'}:
                    return dict(title='Publicaciones', info='Cuota de prueba agotada',
                                buttons=[dict(title='Buscar por 5 ⭐', page='post_paid', confirm='Confirmar búsqueda de viajes')])
                if page == 'identity' and params['peer'] == -1001000000301:
                    return dict(title='Remitente', rows=[dict(title='Perfil de prueba', selected=True, avatar=900)])
                if page == 'privacy':
                    return dict(title='Privacidad', rows=[dict(title='Sitios conectados',
                                action=dict(title='Abrir', page='websites'))])
                if page == 'websites':
                    return dict(title='Sitios conectados', rows=[dict(title='example.invalid', action=dict(
                        title='Desconectar', page='revoke_site', confirm='Desconectar example.invalid', danger=True))])
                if page == 'business':
                    return dict(title='Business', rows=[dict(title='Atajos de prueba')])
                if page == 'stories':
                    return dict(title='Historias', rows=[dict(title='Álbum de prueba')])
                if page == 'admin':
                    return dict(title='Administración', rows=[dict(title='Solicitudes de prueba',
                                action=dict(title='Solicitudes', page='requests'))])
                if page == 'requests':
                    return dict(title='Solicitudes', info='Sin solicitudes')
                if page == 'stats':
                    return dict(title='Estadísticas', rows=[dict(title='Resumen de prueba', value=0.85)])
                raise ValueError('Unexpected simulator operation')
            if name == 'mentions' and params['peer'] == -1001000000301:
                return dict(count=0 if params['action'] == 'all' else 1)
            result = await super().call(name, params)
            if name == 'profile' and result.get('is_self'):
                result['premium'] = True
            if name == 'profile' and params['peer'] == -1001000000301:
                result['rights']['can_view_stats'] = True
            return result

        def draft_record(self, peer, thread=None):
            record = super().draft_record(peer, thread)
            if peer == FORUM and (thread == 2 or thread == 1 and record['text'] == 'local'):
                record['unsupported'] = True
            return record

        def forum_call(self, name, peer, params):
            result = super().forum_call(name, peer, params)
            if peer == FORUM and name == 'forum_topics':
                for row in result['topics']:
                    row['has_draft'] = bool(row.get('draft') or row['id'] == 2)
            return result

    strings.install()
    set_language('es')
    preview = Fixture(token)
    for command in ('ready', 'modern', 'forum'):
        preview.command(command)
    group = next(row for row in preview.chats if row['id'] == -1001000000301)
    group.update(mentions=1, can_send_as=True, can_admin=True, can_view_stats=True)
    return preview


async def compile_preview(temp, output):
    from native_clients import SWIFT_SOURCES, native_app_sources
    app = temp / 'TeleGraphQA.app'
    app.mkdir()
    info = dict(CFBundleExecutable='TeleGraphQA', CFBundleName='TeleGraphQA', CFBundleIdentifier=BUNDLE,
                CFBundlePackageType='APPL', CFBundleVersion='1', UIDeviceFamily=[1, 2], UILaunchScreen={},
                CFBundleShortVersionString='1.0', CFBundleSupportedPlatforms=['iPhoneSimulator'], MinimumOSVersion='17.0',
                UIApplicationSceneManifest={'UIApplicationSupportsMultipleScenes': True})
    (app / 'Info.plist').write_bytes(plistlib.dumps(info))
    sdk = (await run('xcrun', '--sdk', 'iphonesimulator', '--show-sdk-path')).strip()
    await run('xcrun', '--sdk', 'iphonesimulator', 'swiftc', '-j', '4', '-parse-as-library',
              '-swift-version', '6', '-target', f'{platform.machine()}-apple-ios17.0-simulator', '-sdk', sdk,
              *SWIFT_SOURCES, *native_app_sources(), '-o', app / 'TeleGraphQA', log=output / 'swift.log', timeout=360)
    await run('codesign', '--force', '--sign', '-', app)
    return app


async def install(device, app):
    try:
        await run('xcrun', 'simctl', 'install', device, app)
    except RuntimeError as error:
        # A fresh simulator may lose the installer connection or discard
        # its pending asset. Retry once, never for a bundle or signing error.
        detail = str(error)
        lost_helper = 'domain=NSCocoaErrorDomain, code=4097' in detail
        lost_asset = ('domain=IXErrorDomain, code=3)' in detail and
                      'Failed to locate app asset data promise' in detail)
        if not (lost_helper or lost_asset):
            raise
        print('Simulator installation interrupted, retrying once.', file=sys.stderr, flush=True)
        await asyncio.sleep(2)
        await run('xcrun', 'simctl', 'install', device, app)


async def one_pass(app, temp, output, runtime, timeout, *, ipad=False):
    from tg_ascii_mobile.server import Server
    output.mkdir()
    project = temp / 'QA.xcodeproj'
    project.mkdir(exist_ok=True)
    (project / 'project.pbxproj').write_bytes((FIXTURES / 'Runner.pbxproj').read_bytes())
    token = secrets.token_hex(18)
    server = Server(synthetic(token))
    port = await server.start(0)
    config = f'let previewBundle = "{BUNDLE}"\nlet previewArguments = ["{port}", "{token}"]\n'
    (temp / 'QA.swift').write_text(config + (FIXTURES / 'Checks.swift').read_text())
    expected = IPAD if ipad else EXPECTED
    model = 'iPad-Air-11-inch-M4' if ipad else 'iPhone-17-Pro'
    options = ['TARGETED_DEVICE_FAMILY=1,2', *['-only-testing:QA/' + case.removesuffix('()') for case in IPAD]] if ipad else []
    device = None
    try:
        device = str(UUID((await run('xcrun', 'simctl', 'create', 'TeleGraph 531 QA ' + secrets.token_hex(4),
                                     f'com.apple.CoreSimulator.SimDeviceType.{model}', runtime)).strip())).upper()
        await run('xcrun', 'simctl', 'bootstatus', device, '-b', log=output / 'boot.log', timeout=180)
        await install(device, app)
        result = output / 'Checks.xcresult'
        await run('xcodebuild', 'test', '-project', project, '-scheme', 'QA',
                  '-destination', f'platform=iOS Simulator,id={device}', '-derivedDataPath', temp / 'DerivedData',
                  '-parallel-testing-enabled', 'NO', '-test-timeouts-enabled', 'YES',
                  '-default-test-execution-time-allowance', '90', '-maximum-test-execution-time-allowance', '120',
                  '-collect-test-diagnostics', 'on-failure', '-resultBundlePath', result, *options,
                  timeout=timeout, log=output / 'xcodebuild.log')
        reports = {}
        for name in ('summary', 'tests'):
            raw = await run('xcrun', 'xcresulttool', 'get', 'test-results', name, '--path', result, '--compact')
            (output / (name + '.json')).write_text(raw)
            reports[name] = json.loads(raw)
        verify(reports['summary'], reports['tests'], expected)
        for line in (output / 'xcodebuild.log').read_text(errors='replace').splitlines():
            if 'notification not received' in line:
                print(f'XCTest wait warning in {output.name}: {line.strip()}', file=sys.stderr, flush=True)
    finally:
        try:
            if device:
                try:
                    await run('xcrun', 'simctl', 'shutdown', device)
                finally:
                    await run('xcrun', 'simctl', 'delete', device)
        finally:
            # Event streams outlive the app connection until the next heartbeat.
            # Signal each synthetic stream and bound the listener's teardown too.
            server.server.close()
            for queue in tuple(server.core.subscribers):
                queue.clear()
                queue.put_nowait(None)
            await asyncio.wait_for(server.server.wait_closed(), 25)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ipad', action='store_true', help='Run split-view checks on iPad Air (11-inch M4)')
    parser.add_argument('--runs', type=int, default=2)
    parser.add_argument('--timeout', type=int, default=240, help='External deadline per xcodebuild run, in seconds')
    parser.add_argument('--output', type=Path, help='New results directory. Defaults to a temporary directory.')
    args = parser.parse_args()
    expected = IPAD if args.ipad else EXPECTED
    if args.runs < 1 or args.timeout < 1:
        parser.error('Both runs and timeout must be positive.')
    if sys.platform != 'darwin':
        parser.error('Requires macOS, Xcode, and a compatible iOS simulator runtime.')
    output = args.output.resolve() if args.output else Path(tempfile.mkdtemp(prefix='telegraph-ios-qa-'))
    if args.output:
        output.mkdir(parents=True, exist_ok=False)
    print(f'QA results {output}', flush=True)
    sys.path[:0] = [str(ROOT / 'build/test-packages'), str(ROOT / 'src'), str(ROOT / 'tools')]
    versions = json.loads(await run('xcrun', 'simctl', 'list', 'runtimes', '-j'))['runtimes']
    available = [item for item in versions if item['isAvailable'] and
                 re.fullmatch(r'com\.apple\.CoreSimulator\.SimRuntime\.iOS-[0-9-]+', item['identifier'])]
    runtime = max(available, key=lambda row: tuple(map(int, row['version'].split('.'))))['identifier']
    (output / 'version.txt').write_text((await run('xcodebuild', '-version')) + runtime + '\n')
    with tempfile.TemporaryDirectory(prefix='telegraph-ios-runner-') as folder:
        temp = Path(folder)
        app = await compile_preview(temp, output)
        for index in range(1, args.runs + 1):
            print(f'XCTest {index}/{args.runs}', flush=True)
            await one_pass(app, temp, output / f'run-{index}', runtime, args.timeout, ipad=args.ipad)
            print(f'Verified {len(expected)} tests, no failures or skips.', flush=True)


if __name__ == '__main__':
    asyncio.run(main())
