"""5.1: the service that lets voice messages and songs go on after leaving the app (TGAudioService.kt).

It is a ``mediaPlayback`` foreground service, started only while a voice message or a song plays
and stopped a minute after it is paused or when it ends. It uses the FOREGROUND_SERVICE and
FOREGROUND_SERVICE_MEDIA_PLAYBACK permissions the phone already declares for calls; this adds
only the service. Every phone build declares it the same way, Google Play's included.
"""
import re

NAME = 'org.tgas.nativeui.TGAudioService'
PERMISSIONS = ('android.permission.FOREGROUND_SERVICE', 'android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK')
SERVICE = re.compile(r'[ \t]*<service android:name="org\.tgas\.nativeui\.TGAudioService"[^>]*?(?:/>|>.*?</service>)\n?', re.S)


def audio_service(text):
    """The manifest with the audio service and its two permissions declared once."""
    for permission in PERMISSIONS:
        if f'"{permission}"' not in text:
            text = text.replace('<application', f'<uses-permission android:name="{permission}" />\n    <application', 1)
    text = SERVICE.sub('', text)
    service = f'    <service android:name="{NAME}" android:exported="false" android:foregroundServiceType="mediaPlayback" />'
    return text.replace('</application>', service + '\n    </application>', 1)
