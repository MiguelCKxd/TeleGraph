"""4.0: the Compose interface (native/android) inside briefcase's Gradle project of the phone app.

Pure text changes plus one copy step, applied by tools/patch_ids.py on every build:
- the Compose compiler plugin (its version is the Kotlin that AGP 9.3.1 brings, 2.2.10);
- Compose enabled and Java 17 (Compose's libraries need it; the app's Java sources build the same);
- the Compose libraries from native/android/Preview/compose-dependencies.gradle (one list for the
  preview app and TeleGraph);
- the Kotlin sources (client, generated API, App/) in app/src/main/java/org/tgas/nativeui.
The interface shows when «Diseños» holds a native design, «Clásico» or «Moderno» (see app.py)."""
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parents[2]
NATIVE = ROOT / 'native' / 'android'
COMPOSE_PLUGIN = "classpath 'org.jetbrains.kotlin:compose-compiler-gradle-plugin:2.2.10'"
APPLY_PLUGIN = "apply plugin: 'org.jetbrains.kotlin.plugin.compose'"
APPLY_DEPENDENCIES = "apply from: 'compose-dependencies.gradle'"
PACKAGE = Path('src/main/java/org/tgas/nativeui')


def sources():
    """The Kotlin files of the interface, in the app (the preview activity stays out)."""
    return [NATIVE / 'TGClient.kt', NATIVE / 'generated' / 'TGApi.kt', *sorted((NATIVE / 'App').glob('*.kt'))]


def root_gradle(text):
    if COMPOSE_PLUGIN in text:
        return text
    agp = re.search(r"^(\s*)classpath 'com\.android\.tools\.build:gradle:[^']+'\s*$", text, re.M)
    if agp is None:
        raise ValueError('build.gradle: the Android Gradle plugin classpath was not found')
    return text[:agp.end()] + f'\n{agp[1]}{COMPOSE_PLUGIN}' + text[agp.end():]


def app_gradle(text):
    if APPLY_PLUGIN not in text:
        text = text.replace("apply plugin: 'com.android.application'",
                            "apply plugin: 'com.android.application'\n" + APPLY_PLUGIN, 1)
        if APPLY_PLUGIN not in text:
            raise ValueError('app/build.gradle: com.android.application is not applied')
    if 'compose true' not in text:
        text = text.replace('android {', 'android {\n    buildFeatures {\n        compose true\n    }', 1)
    text = text.replace('JavaVersion.VERSION_1_8', 'JavaVersion.VERSION_17')
    if APPLY_DEPENDENCIES not in text:
        text = text.rstrip('\n') + '\n' + APPLY_DEPENDENCIES + '\n'
    return text


def install(app):
    """Copies the sources and the dependency list into briefcase's app/ folder (stale files go)."""
    package = app / PACKAGE
    if package.exists():
        shutil.rmtree(package)
    package.mkdir(parents=True)
    for source in sources():
        shutil.copyfile(source, package / source.name)
    shutil.copyfile(NATIVE / 'Preview' / 'compose-dependencies.gradle', app / 'compose-dependencies.gradle')
