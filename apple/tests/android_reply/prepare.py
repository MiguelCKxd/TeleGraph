"""Generate an account-free Android fixture. Build with offline Gradle 9.5 and Android SDK 36."""
from pathlib import Path
import shutil
import sys
import subprocess

native = '--native-wear' in sys.argv[2:]
out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True,exist_ok=True)
root = Path(__file__).resolve().parents[2]
src = out / 'src/main/java'
key = out / 'synthetic.p12'
if not key.exists():
    subprocess.run(['keytool','-genkeypair','-keystore',str(key),'-alias','synthetic','-keyalg','RSA',
                    '-storepass','synthetic-only','-keypass','synthetic-only','-dname','CN=Disposable QA',
                    '-validity','2'],check=True)
def source(package, name, text=None):
    target = src / package.replace('.','/') / name
    target.parent.mkdir(parents=True,exist_ok=True)
    if text is not None:
        target.write_text(text)
    else:
        shutil.copyfile(Path(__file__).with_name(name),target)

(out / 'settings.gradle').write_text("""
pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement { repositories { google(); mavenCentral() } }
rootProject.name = 'TeleGraphReplyQA'
""")
(out / 'build.gradle').write_text("""
buildscript {
    repositories { google(); mavenCentral() }
    dependencies { classpath 'com.android.tools.build:gradle:9.3.1' }
}
apply plugin: 'com.android.application'
android {
    namespace 'org.tgas.replyqa'
    compileSdk 36
    signingConfigs {
        debug { storeFile file('synthetic.p12'); storePassword 'synthetic-only'; keyAlias 'synthetic'; keyPassword 'synthetic-only' }
    }
    defaultConfig { applicationId 'org.tgas.replyqa'; minSdk 26; targetSdk 36; versionCode 1; versionName '1' }
}
dependencies {
    implementation 'androidx.work:work-runtime:2.10.5'
    implementation 'androidx.core:core:1.16.0'
    implementation 'androidx.collection:collection:1.4.2'
    implementation 'org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0'
}
""")
(out / 'gradle.properties').write_text('android.useAndroidX=true\norg.gradle.jvmargs=-Xmx1024m\n')
for name in ('TelegraphReplyReceiver','TelegraphReplyWorker','ReplyDelivery','ReplyStore'):
    source('org.tgas.push',name+'.java',(root / 'tools/android' / (name+'.java')).read_text())
if native:
    for name in ('TelegraphReplyWorker','ReplyBoot'):
        source('org.tgas.push',name+'.java',(root/'tools/android/wear_jobs'/(name+'.java')).read_text())
    gradle=out/'build.gradle'
    gradle.write_text(gradle.read_text().split('dependencies {\n    implementation')[0])
source('org.tgas.replyqa','ProbeActivity.java')
source('com.chaquo.python','Python.java')
source('com.chaquo.python.android','AndroidPlatform.java','''package com.chaquo.python.android;
public class AndroidPlatform { public final android.content.Context context;
public AndroidPlatform(android.content.Context ctx){context=ctx;} }''')
(out / 'src/main/AndroidManifest.xml').write_text("""
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
  <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
  <application android:label="TeleGraph QA">
    <activity android:name="org.tgas.replyqa.ProbeActivity" android:exported="true" />
    <receiver android:name="org.tgas.push.TelegraphReplyReceiver" android:exported="false" />
  </application>
</manifest>""")

if native:
    manifest=out/'src/main/AndroidManifest.xml'
    body=manifest.read_text().replace('<application', '<uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED" /><uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" /><application')
    manifest.write_text(body.replace('</application>', '''<service android:name="org.tgas.push.TelegraphReplyWorker" android:permission="android.permission.BIND_JOB_SERVICE" android:exported="true" />
      <receiver android:name="org.tgas.push.ReplyBoot" android:exported="false"><intent-filter><action android:name="android.intent.action.BOOT_COMPLETED"/></intent-filter></receiver></application>'''))
