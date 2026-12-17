"""What only the Google Play build changes in the phone's manifest (PENDIENTES-4.0.md 2.2).

The service that keeps the Telegram connection in the background is declared as
``remoteMessaging`` in every build except Google Play's, which declares it as
``specialUse`` with the explanation Play Console shows. Its function does not
change: KeepAliveService.java starts with the type its manifest declares.
The Gradle project is reused between builds, so each build removes the other one's
declaration and permission.
"""
import re

# PROPERTY_SPECIAL_USE_FGS_SUBTYPE: free text that Google reviews.
KEEP_ALIVE_SUBTYPE = ('Keeps TeleGraph connected to Telegram in the background only while the user turns on '
                      'Settings, Notifications, Keep connected, so that messages and calls arrive at once. '
                      'Its notification stays visible and the user can turn it off at any time.')
PERMISSION = 'android.permission.FOREGROUND_SERVICE_{}'
SERVICE = re.compile(r'[ \t]*<service android:name="org\.tgas\.keepalive\.KeepAliveService"[^>]*?(?:/>|>.*?</service>)\n?',
                     re.S)


def keep_alive_permission(play):
    return PERMISSION.format('SPECIAL_USE' if play else 'REMOTE_MESSAGING')


def keep_alive_source(source, play):
    """If PackageManager cannot find the service, start with the type declared in this build."""
    if not play:
        return source
    return source.replace('ServiceInfo.FOREGROUND_SERVICE_TYPE_REMOTE_MESSAGING',
                          'ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE')


def keep_alive_service(text, play):
    """The manifest with KeepAliveService and its permission declared for this build only."""
    unused = re.escape(PERMISSION.format('REMOTE_MESSAGING' if play else 'SPECIAL_USE'))
    text = re.sub(rf'[ \t]*<uses-permission android:name="{unused}"\s*/>\n?', '', text)
    wanted = keep_alive_permission(play)
    if f'"{wanted}"' not in text:
        text = text.replace('<application', f'<uses-permission android:name="{wanted}" />\n    <application', 1)
    text = SERVICE.sub('', text)
    service = ('    <service android:name="org.tgas.keepalive.KeepAliveService" android:exported="false"'
               f' android:foregroundServiceType="{"specialUse" if play else "remoteMessaging"}"')
    if play:
        service += ('>\n        <property android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE"\n'
                    f'            android:value="{KEEP_ALIVE_SUBTYPE}" />\n    </service>')
    else:
        service += ' />'
    return text.replace('</application>', service + '\n    </application>', 1)
