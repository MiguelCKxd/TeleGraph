"""Phase 4a: TeleGraph's activity keeps running when the screen's shape changes.

Turning the phone, folding or unfolding it and a tablet's split screen change the
window's size and, the last two, its smallest width. The activity takes those
changes itself and the interface lays itself out again (the wide view) instead of
the system starting it over, which would start the core and its connection again.
"""
import re

# 5.1: dark mode, display size, font size and text direction also restarted the activity, which rebuilt
# the native interface's store and its connection; Compose follows those changes itself (LocalDensity,
# LocalConfiguration) and the palette comes from the core's look, not from the configuration.
CHANGES = ('orientation', 'screenSize', 'screenLayout', 'smallestScreenSize', 'keyboardHidden',
           'uiMode', 'density', 'fontScale', 'layoutDirection')
MAIN = re.compile(r'<activity\b[^>]*android:name="org\.beeware\.android\.MainActivity"[^>]*>')


def keep_running_on_fold(text):
    """The manifest with every change of `CHANGES` in MainActivity's configChanges."""
    def patch(match):
        tag = match.group(0)
        found = re.search(r'android:configChanges="([^"]*)"', tag)
        if not found:
            return tag.replace('<activity', '<activity android:configChanges="' + '|'.join(CHANGES) + '"', 1)
        have = [part for part in found.group(1).split('|') if part]
        wanted = have + [change for change in CHANGES if change not in have]
        return tag[:found.start(1)] + '|'.join(wanted) + tag[found.end(1):]
    return MAIN.sub(patch, text, count=1)
