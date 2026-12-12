"""Phase 4c: measure the native interface's preview on a simulator or an emulator.

The preview (tools/native_preview.py with the Compose or SwiftUI interface, no core) shows how the
interface itself starts, scrolls and how much memory it holds; the core, the network and the account
are not in it.

    tools/native_perf.py android startup [--runs 5]       cold starts (am start -W: TotalTime)
    tools/native_perf.py android scroll [--swipes 12]     flings on the screen shown now (gfxinfo)
    tools/native_perf.py android memory                   dumpsys meminfo (PSS)
    tools/native_perf.py android typing [--keys 60]       4.0.1: keys into the composer shown and focused now
    tools/native_perf.py ios startup --device UDID [--runs 5]
    tools/native_perf.py ios frames --device UDID [--seconds 20]   scroll by hand meanwhile
    tools/native_perf.py ios memory --device UDID         footprint of the running preview

Android uses $ANDROID_HOME's adb (--serial for one device); iOS, simctl and footprint. Only the
preview's own process is measured: org.tgas.nativepreview.
"""
import argparse
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys
import tempfile
import time

PACKAGE = 'org.tgas.nativepreview'
ACTIVITY = PACKAGE + '/.TGPreviewActivity'
BUNDLE = PACKAGE


def run(*command, check=True):
    return subprocess.run(command, check=check, capture_output=True, text=True).stdout


def summary(values, unit):
    if not values:
        return 'no data'
    values = sorted(values)
    return (f'median {statistics.median(values):.0f} {unit} · min {values[0]:.0f} · max {values[-1]:.0f} '
            f'({len(values)} runs)')


# ---- Android

class Android:
    def __init__(self, serial=None):
        home = Path(os.environ.get('ANDROID_HOME', Path.home() / 'Developer/tg-ascii/mobile/android-sdk'))
        self.adb = [str(home / 'platform-tools' / 'adb'), *(['-s', serial] if serial else [])]

    def shell(self, *command):
        return run(*self.adb, 'shell', *command)

    def startup(self, runs):
        first, shown = [], []
        for _ in range(runs):
            run(*self.adb, 'logcat', '-c')
            out = self.shell('am', 'start', '-S', '-W', '-n', ACTIVITY)
            found = re.search(r'TotalTime:\s*(\d+)', out)
            if found:
                first.append(int(found.group(1)))
            # TGNativeRoot reports the launch fully drawn once the chats are on screen.
            deadline = time.time() + 15
            while time.time() < deadline:
                drawn = re.search(r'Fully drawn ' + re.escape(ACTIVITY) + r': \+(?:(\d+)s)?(\d+)ms',
                                  run(*self.adb, 'logcat', '-d', '-s', 'ActivityTaskManager:I', 'ActivityManager:I'))
                if drawn:
                    shown.append(int(drawn.group(1) or 0) * 1000 + int(drawn.group(2)))
                    break
                time.sleep(0.25)
            # Android writes the compiled shaders to disk 4 s after the last one: a phone starts with them.
            time.sleep(6)
        return {'cold start to first frame': summary(first, 'ms'),
                'cold start to the chats': summary(shown, 'ms')}

    def size(self):
        out = self.shell('wm', 'size')
        width, height = (int(n) for n in re.findall(r'(\d+)x(\d+)', out)[-1])
        return width, height

    def framestats(self, frames):
        """The last 120 frames' timestamps (gfxinfo framestats), kept by their vsync."""
        out = self.shell('dumpsys', 'gfxinfo', PACKAGE, 'framestats')
        for block in re.findall(r'---PROFILEDATA---\n(.*?)---PROFILEDATA---', out, re.S):
            lines = [line.rstrip(',').split(',') for line in block.strip().splitlines()]
            if not lines:
                continue
            header = lines[0]
            for row in lines[1:]:
                values = dict(zip(header, row))
                if values.get('Flags') == '0':
                    frames[values['IntendedVsync']] = values

    @staticmethod
    def threads(frames):
        """Milliseconds of the UI thread (input, animation, measure, layout, draw: Vsync → SyncQueued) and of
        the render thread until it hands the frame to the GPU (SyncStart → SwapBuffers) per frame, against
        60 Hz and 120 Hz budgets. The GPU's own time is left out: an emulator's is the Mac's, translated."""
        ui, render = [], []
        for values in frames.values():
            try:
                ui.append((int(values['SyncQueued']) - int(values['Vsync'])) / 1e6)
                render.append((int(values['SwapBuffers']) - int(values['SyncStart'])) / 1e6)
            except (KeyError, ValueError):
                continue

        def describe(values):
            if not values:
                return 'no data'
            values = sorted(values)
            pick = lambda share: values[min(len(values) - 1, int(len(values) * share))]
            over = lambda budget: 100 * sum(v > budget for v in values) / len(values)
            return (f'p50 {pick(0.5):.1f} ms · p90 {pick(0.9):.1f} · p99 {pick(0.99):.1f} · '
                    f'over 8.3 ms (120 Hz) {over(1000 / 120):.1f}% · over 16.7 ms (60 Hz) {over(1000 / 60):.1f}% '
                    f'({len(values)} frames)')
        return {'UI thread': describe(ui), 'render thread': describe(render)}

    def scroll(self, swipes):
        width, height = self.size()
        x, low, high = width // 2, int(height * 0.78), int(height * 0.30)
        self.shell('dumpsys', 'gfxinfo', PACKAGE, 'reset')
        frames = {}
        for index in range(swipes):
            start, end = (low, high) if index % 2 == 0 else (high, low)
            self.shell('input', 'swipe', str(x), str(start), str(x), str(end), '120')
            time.sleep(0.9)
            if index % 2 == 1:
                self.framestats(frames)
        out = self.shell('dumpsys', 'gfxinfo', PACKAGE)
        found = {}
        for label, pattern in (
            ('frames', r'Total frames rendered:\s*(\d+)'),
            ('janky', r'Janky frames:\s*(\d+ \([\d.]+%\))'),
            ('p50', r'50th percentile:\s*(\d+ms)'),
            ('p90', r'90th percentile:\s*(\d+ms)'),
            ('p95', r'95th percentile:\s*(\d+ms)'),
            ('p99', r'99th percentile:\s*(\d+ms)'),
            ('missed vsync', r'Number Missed Vsync:\s*(\d+)'),
            ('slow UI thread', r'Number Slow UI thread:\s*(\d+)'),
            ('deadline missed', r'Number Frame deadline missed:\s*(\d+)'),
        ):
            match = re.search(pattern, out)
            found[label] = match.group(1) if match else '?'
        refresh = re.search(r'fps=([\d.]+)', self.shell('dumpsys', 'display'))
        found['display'] = f'{float(refresh.group(1)):.0f} Hz' if refresh else '?'
        found.update(self.threads(frames))
        return found

    def typing(self, keys):
        """4.0.1: one key at a time into the composer that is focused now (open a chat and tap its field
        first), about as fast as a quick typist, and the UI thread's time for the frames it caused."""
        letters = 'holaquetalestoesunapruebadeescrituraenelcompositor'
        self.shell('dumpsys', 'gfxinfo', PACKAGE, 'reset')
        frames, started = {}, time.time()
        for index in range(keys):
            self.shell('input', 'text', letters[index % len(letters)])
            if index % 5 == 4:
                self.framestats(frames)
        self.framestats(frames)
        found = {'keys': keys, 'seconds': f'{time.time() - started:.1f}'}
        found.update(self.threads(frames))
        return found

    def memory(self):
        out = self.shell('dumpsys', 'meminfo', PACKAGE)
        found = {}
        for label in ('Java Heap', 'Native Heap', 'Graphics', 'TOTAL PSS'):
            match = re.search(re.escape(label) + r':\s*(\d+)', out)
            found[label] = f'{int(match.group(1)) / 1024:.1f} MB' if match else '?'
        return found


# ---- iOS (simulator)

class IOS:
    def __init__(self, device):
        self.device = device

    def launch(self, stdout):
        """Starts the preview with its marks on; its output goes to `stdout` while the returned simctl runs."""
        env = {**os.environ, 'SIMCTL_CHILD_TG_PREVIEW_PERF': '1'}
        with open(stdout, 'w') as handle:
            return subprocess.Popen(['xcrun', 'simctl', 'launch', '--console-pty', '--terminate-running-process',
                                     self.device, BUNDLE], stdout=handle, stderr=subprocess.STDOUT, env=env)

    @staticmethod
    def stop(console):
        console.terminate()
        try:
            console.wait(5)
        except subprocess.TimeoutExpired:
            console.kill()

    @staticmethod
    def marks(path):
        text = Path(path).read_text() if Path(path).exists() else ''
        return {name: int(value) for name, value in re.findall(r'^TGPERF (main|first_frame|chats_shown) (\d+)', text, re.M)}

    def startup(self, runs):
        loaded, first, shown = [], [], []
        with tempfile.TemporaryDirectory() as folder:
            for index in range(runs):
                run('xcrun', 'simctl', 'terminate', self.device, BUNDLE, check=False)
                time.sleep(2)
                log = Path(folder) / f'run{index}.txt'
                console = self.launch(log)
                deadline = time.time() + 20
                while time.time() < deadline and 'chats_shown' not in self.marks(log):
                    time.sleep(0.25)
                self.stop(console)
                marks = self.marks(log)
                if {'main', 'first_frame', 'chats_shown'} <= marks.keys():
                    loaded.append(marks['main'])
                    first.append(marks['first_frame'] - marks['main'])
                    shown.append(marks['chats_shown'] - marks['main'])
        # The simulator's loader (dyld_sim) takes most of the time before main: a device's is far shorter.
        return {'process start to main (system loader)': summary(loaded, 'ms'),
                'main to first frame': summary(first, 'ms'),
                'main to the chats': summary(shown, 'ms')}

    def frames(self, seconds):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / 'frames.txt'
            console = self.launch(log)
            # The first seconds are the start, measured apart.
            time.sleep(4)
            start = len(log.read_text().splitlines())
            print(f'Scroll the preview now; measuring for {seconds} s…', file=sys.stderr, flush=True)
            time.sleep(seconds)
            self.stop(console)
            lines = re.findall(r'^TGPERF second frames=(\d+) missed=(\d+) hitch_ms=(\d+) worst_ms=(\d+) hz=(\d+)',
                               '\n'.join(log.read_text().splitlines()[start:]), re.M)
        rows = [tuple(int(n) for n in line) for line in lines]
        if not rows:
            return {'frames': 'no data'}
        total = sum(r[0] for r in rows)
        return {'seconds': len(rows), 'frames': total, 'display': f'{max(r[4] for r in rows)} Hz',
                'missed frames': sum(r[1] for r in rows),
                'hitch time ratio': f'{sum(r[2] for r in rows) / len(rows):.1f} ms/s',
                'worst second': f'{max(r[2] for r in rows)} ms of hitches',
                'longest frame': f'{max(r[3] for r in rows)} ms'}

    def pid(self):
        out = run('xcrun', 'simctl', 'spawn', self.device, 'launchctl', 'list')
        for line in out.splitlines():
            if BUNDLE in line and line.split()[0].isdigit():
                return int(line.split()[0])
        raise SystemExit('The preview is not running on that simulator.')

    def memory(self):
        out = run('footprint', '-p', str(self.pid()))
        match = re.search(r'Footprint:\s*([\d.]+ [KMG]B)', out)
        return {'footprint': match.group(1) if match else '?'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('platform', choices=('android', 'ios'))
    parser.add_argument('measure', choices=('startup', 'scroll', 'frames', 'memory', 'typing'))
    parser.add_argument('--device', help='simulator UDID (iOS)')
    parser.add_argument('--serial', help='adb serial (Android)')
    parser.add_argument('--runs', type=int, default=5)
    parser.add_argument('--swipes', type=int, default=12)
    parser.add_argument('--seconds', type=int, default=20)
    parser.add_argument('--keys', type=int, default=60)
    args = parser.parse_args(argv)
    if args.platform == 'android':
        target = Android(args.serial)
        result = {'startup': lambda: target.startup(args.runs), 'scroll': lambda: target.scroll(args.swipes),
                  'memory': target.memory, 'typing': lambda: target.typing(args.keys)}.get(args.measure)
    else:
        if not args.device:
            parser.error('iOS needs --device UDID')
        target = IOS(args.device)
        result = {'startup': lambda: target.startup(args.runs), 'frames': lambda: target.frames(args.seconds),
                  'memory': target.memory}.get(args.measure)
    if result is None:
        parser.error(f'{args.platform} has no «{args.measure}» measure')
    for key, value in result().items():
        print(f'{key}: {value}')


if __name__ == '__main__':
    main()
