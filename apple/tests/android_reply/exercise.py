"""Run on an explicitly named, disposable emulator with the synthetic QA APK installed."""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess as sp
import time
import uuid
import xml.etree.ElementTree as ET

parser = argparse.ArgumentParser()
parser.add_argument('adb')
parser.add_argument('serial')
parser.add_argument('receipt', type=Path)
parser.add_argument('--reboot',action='store_true')
opts = parser.parse_args()
assert opts.serial.startswith('emulator-')
pkg = 'org.tgas.replyqa'
def adb(*args, check=True):
    return sp.run([opts.adb, '-s', opts.serial, *args],capture_output=True,check=check).stdout.decode(errors='replace').strip()
def shell(*args,check=True):
    return adb('shell',shlex.join([str(arg) for arg in args]),check=check)
assert shell('getprop','ro.kernel.qemu') == '1'
def submit(message,text):
    shell('am','start','-n',pkg+'/.ProbeActivity','--ei','message',message,'--es','text',text)
def result():
    xml=shell('run-as',pkg,'cat','shared_prefs/qa.xml',check=False)
    if not xml.startswith('<?xml'): return {}
    return {entry.get('name'):entry.get('value',entry.text) for entry in ET.fromstring(xml)}
def until(predicate, seconds=100):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        found=predicate()
        if found: return found
        time.sleep(.5)
    raise RuntimeError('Expected synthetic state was not observed')

rows = {}
def outcome(message,wanted):
    return until(lambda: result().get('outcome-'+str(message))==wanted)
def capture(message):
    info=result()
    action=info['id-'+str(message)]
    rows[str(message)]=dict(attempts=int(info[action]),route_checked=info['route-'+str(message)]=='true',
                            unicode_survived=info['unicode-'+str(message)]=='true',
                            result=info['outcome-'+str(message)],action_digest=hashlib.sha256(action.encode()).hexdigest())
shell('wm','dismiss-keyguard')
shell('settings','put','system','screen_off_timeout','600000')
submit(151, 'QA á中🙂')
outcome(151,'sent')
capture(151)
assert rows['151']['route_checked'] and rows['151']['unicode_survived']
submit(152,'QA unavailable')
outcome(152,'unavailable')
capture(152)
submit(153,'QA offline')
outcome(153,'offline')
action=result()['id-153']
encrypted=adb('exec-out','run-as',pkg,'cat','no_backup/notification-replies/'+action)
assert 'QA offline' not in encrypted
# The previous attempt has settled in WorkManager, so the PID can be killed, as happens under OS pressure.
shell('input','keyevent','KEYCODE_HOME')
shell('am','kill',pkg)
shell('am','start','-n',pkg+'/.ProbeActivity','-a','recover')
shell('am','start','-n',pkg+'/.ProbeActivity','-a','post','--ei','message',253)
def card_id(number):
    raw=hashlib.md5(f'telegraph-reply-v1/111/-1000000000222/{number}'.encode()).digest()
    return str(uuid.UUID(bytes=raw,version=3))
def inspect_card(number):
    shell('am','start','-n',pkg+'/.ProbeActivity','-a','inspect')
    return until(lambda: result().get('card')==card_id(number) and result().get('replyable')=='true', 8)
outcome(153,'sent')
capture(153)
assert rows['153']['attempts']==2 and result()['id-153']==action
assert inspect_card(253)
submit(154,'QA locked')
outcome(154,'locked')
outcome(154,'sent')
capture(154)
assert rows['154']['attempts']==2
submit(155, '   ')
time.sleep(1)
assert inspect_card(155) and 'id-155' not in result()
if opts.reboot:
    submit(156,'QA offline')
    outcome(156,'offline')
    before=result()['id-156']
    adb('reboot')
    adb('wait-for-device')
    until(lambda:shell('getprop','sys.boot_completed',check=False)=='1',180)
    shell('input','keyevent','KEYCODE_WAKEUP')
    shell('wm','dismiss-keyguard')
    outcome(156,'sent')
    capture(156)
    assert rows['156']['attempts']==2 and result()['id-156']==before
opts.receipt.write_text(json.dumps({'sdk':shell('getprop','ro.build.version.sdk'),'hardware':shell('getprop','ro.build.characteristics'),
    'package':pkg,'synthetic':True,'checks':rows,'encrypted_pending':True,'newer_card_retained':True,'rejected_input_retains_action':True,'reboot_recovered':opts.reboot},indent=2)+'\n')
print(f'{opts.serial}: verified {len(rows)} synthetic actions')
