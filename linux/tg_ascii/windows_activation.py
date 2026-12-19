"""3.5, Windows: COM activator for app notifications (INotificationActivationCallback), in ctypes.

A toast's WinRT Activated handler lives in the process that showed it. When the user replies on a
card after TeleGraph quit, Windows instead starts the program registered as the app's notification
activator and calls Activate with the text typed into the card. TeleGraph registers itself, per user
and without administrator rights:

    HKCU\\Software\\Classes\\CLSID\\{CLSID}\\LocalServer32 = "<this TeleGraph.exe>"
    HKCU\\Software\\Classes\\AppUserModelId\\<AUMID>    CustomActivator = {CLSID}

Windows appends -Embedding when it starts the program for COM. The class object is registered first
thing in main(), before Tk, so Activate can arrive while the app starts. Each reply is handed on as
(token, text), where the token is the opaque one in the card's arguments; the notification center
then routes it through the reply store and every usual check (lock, account, message, permission).
A running TeleGraph is called in place; Windows starts no second process.
"""
import ctypes
from ctypes import POINTER, Structure, byref, c_long, c_ulong, c_void_p, c_wchar_p
import sys
import threading

CLSID = '{1CB125E9-67B5-4D07-BF80-AEE48129FAD2}'
IID_IUNKNOWN = '{00000000-0000-0000-C000-000000000046}'
IID_ICLASSFACTORY = '{00000001-0000-0000-C000-000000000046}'
IID_ACTIVATION_CALLBACK = '{53E31837-6600-4A81-9395-75CFFE746F94}'
EMBEDDING = '-Embedding'
S_OK, E_NOINTERFACE, CLASS_E_NOAGGREGATION = 0, 0x80004002 - (1 << 32), 0x80040110 - (1 << 32)


def reply_of(arguments, inputs):
    """(token, text) for a reply activation, None for anything else (a click on the card body)."""
    arguments = arguments or ''
    if not arguments.startswith('reply'):
        return None
    token = arguments[len('reply'):].lstrip(':') or None
    text = inputs.get('reply')
    if not isinstance(text, str) or not text.strip():
        return None
    return token, text


def registry_values(executable, app_id):
    """The per-user keys that name this executable as the app's notification activator."""
    return [(f'Software\\Classes\\CLSID\\{CLSID}', None, 'TeleGraph notification activator'),
            (f'Software\\Classes\\CLSID\\{CLSID}\\LocalServer32', None, f'"{executable}"'),
            (f'Software\\Classes\\AppUserModelId\\{app_id}', 'CustomActivator', CLSID)]



def register(app_id):
    """Write the per-user registration for the running executable. Frozen builds only: a source
    run would name python.exe as the activator."""
    if sys.platform != 'win32' or not getattr(sys, 'frozen', False):
        return False
    import winreg
    for path, name, value in registry_values(sys.executable, app_id):
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
    return True


class _GUID(Structure):
    _fields_ = [('Data1', c_ulong), ('Data2', ctypes.c_ushort), ('Data3', ctypes.c_ushort),
                ('Data4', ctypes.c_ubyte * 8)]


class _InputData(Structure):
    _fields_ = [('Key', c_wchar_p), ('Value', c_wchar_p)]


_state = {'serving': False, 'keep': None, 'error': None}


def serve(deliver):
    """Register the class object (frozen Windows builds only). deliver(token, text) is called on a
    COM thread for each reply typed on a card of this app. Returns True once registered."""
    if sys.platform != 'win32' or not getattr(sys, 'frozen', False) or _state['serving']:
        return _state['serving']
    ready, outcome = threading.Event(), {}
    thread = threading.Thread(target=_run, args=(deliver, ready, outcome), name='notification-activator', daemon=True)
    thread.start()
    ready.wait(5)
    _state['serving'] = outcome.get('ok', False)
    return _state['serving']


def _run(deliver, ready, outcome):
    try:
        _serve(deliver, ready, outcome)
    except Exception as error:  # the app then withdraws its cards on quit, as without an activator
        _state['error'] = repr(error)
        outcome['ok'] = False
    finally:
        ready.set()


def _serve(deliver, ready, outcome):
    ole32 = ctypes.OleDLL('ole32')
    try:
        ole32.CoInitializeEx(None, 0)  # COINIT_MULTITHREADED: calls arrive on COM's own threads
    except OSError:
        pass

    def guid(text):
        value = _GUID()
        ole32.CLSIDFromString(c_wchar_p(text), byref(value))
        return bytes(value)

    iid_unknown, iid_factory, iid_callback = guid(IID_IUNKNOWN), guid(IID_ICLASSFACTORY), guid(IID_ACTIVATION_CALLBACK)
    QueryInterface = ctypes.WINFUNCTYPE(c_long, c_void_p, POINTER(_GUID), POINTER(c_void_p))
    Count = ctypes.WINFUNCTYPE(c_ulong, c_void_p)
    Activate = ctypes.WINFUNCTYPE(c_long, c_void_p, c_wchar_p, c_wchar_p, POINTER(_InputData), c_ulong)
    CreateInstance = ctypes.WINFUNCTYPE(c_long, c_void_p, c_void_p, POINTER(_GUID), POINTER(c_void_p))
    LockServer = ctypes.WINFUNCTYPE(c_long, c_void_p, ctypes.c_int)

    def make(vtable_type, methods):
        vtable = vtable_type(*methods)
        obj = (c_void_p * 1)(ctypes.cast(ctypes.pointer(vtable), c_void_p))
        return obj, vtable

    def query(accepted):
        def method(this, riid, out):
            if bytes(riid.contents) in accepted:
                out[0] = this
                return S_OK
            out[0] = None
            return E_NOINTERFACE
        return QueryInterface(method)

    def activate(this, app_id, arguments, data, count):
        try:
            inputs = {data[i].Key: data[i].Value for i in range(count)} if data else {}
            reply = reply_of(arguments, inputs)
            if reply is not None:
                deliver(*reply)
        except Exception:
            pass
        return S_OK

    one = Count(lambda this: 1)  # both objects live as long as the process
    class CallbackVtbl(Structure):
        _fields_ = [('QueryInterface', QueryInterface), ('AddRef', Count), ('Release', Count), ('Activate', Activate)]
    class FactoryVtbl(Structure):
        _fields_ = [('QueryInterface', QueryInterface), ('AddRef', Count), ('Release', Count),
                    ('CreateInstance', CreateInstance), ('LockServer', LockServer)]
    callback, callback_vtable = make(CallbackVtbl, [query({iid_unknown, iid_callback}), one, one, Activate(activate)])

    def create(this, outer, riid, out):
        if outer:
            out[0] = None
            return CLASS_E_NOAGGREGATION
        return callback_vtable.QueryInterface(c_void_p(ctypes.addressof(callback)), riid, out)
    factory, factory_vtable = make(FactoryVtbl, [query({iid_unknown, iid_factory}), one, one, CreateInstance(create),
                                                 LockServer(lambda this, lock: S_OK)])
    cookie = c_ulong()
    try:
        clsid = _GUID.from_buffer_copy(guid(CLSID))
        # CLSCTX_LOCAL_SERVER = 4, REGCLS_MULTIPLEUSE = 1
        ole32.CoRegisterClassObject(byref(clsid), c_void_p(ctypes.addressof(factory)), 4, 1, byref(cookie))
        outcome['ok'] = True
    except OSError as error:
        _state['error'] = repr(error)
        outcome['ok'] = False
    _state['keep'] = (callback, callback_vtable, factory, factory_vtable, activate, create)
    ready.set()
    if outcome['ok']:
        threading.Event().wait()  # an MTA needs no message loop; the thread only keeps the objects
