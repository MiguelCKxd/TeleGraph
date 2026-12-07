"""Zero-copy C / CommonCrypto AES-IGE acceleration for Telethon.

Telethon's bundled ``libssl.py`` fails to find OpenSSL on Android Chaquopy
(``libcrypto_python.so``), Windows PyInstaller (``libcrypto-3.dll``) and iOS
(``_ssl.framework``), silently falling back to pure-Python ``pyaes`` (~0.5–1
MiB/s on the asyncio thread). Even when ``libssl.py`` loads, unpacking buffers
with ``(*cipher_text)`` allocates a tuple per byte.

This module binds either our iOS CommonCrypto symbol (``tg_aes_ige_crypt``) or
the process's already-loaded OpenSSL ``libcrypto`` ``AES_ige_encrypt`` using
zero-copy ctypes buffers, and verifies a known round-trip before activating.
"""
import ctypes
import ctypes.util
import os
from pathlib import Path
import ssl  # Ensure Python's linked OpenSSL / BoringSSL is loaded in memory.
import sys

_INSTALLED = False
_BACKEND = 'none'


class _AESKey(ctypes.Structure):
    _fields_ = [('rd_key', ctypes.c_uint32 * 60), ('rounds', ctypes.c_uint)]


def _candidate_libraries():
    yield None  # Current process symbol table (iOS, Android, macOS, Linux).
    roots = set()
    ssl_file = getattr(getattr(ssl, '_ssl', None), '__file__', None)
    if ssl_file:
        p = Path(ssl_file).resolve().parent
        roots.update((p, p.parent, p.parent / 'lib'))
    exe_dir = Path(sys.executable).resolve().parent
    roots.update((exe_dir, exe_dir / '_internal', exe_dir / 'DLLs', exe_dir.parent / 'Frameworks'))
    meipass = getattr(sys, '_MEIPASS', None)
    if meipass:
        roots.add(Path(meipass))
    patterns = (
        'libcrypto_python.so',
        'libcrypto-3-x64.dll', 'libcrypto-3.dll', 'libcrypto-3-arm64.dll',
        'libcrypto-1_1-x64.dll', 'libcrypto-1_1.dll',
        'libcrypto.3.dylib', 'libcrypto.1.1.dylib',
        'libcrypto.so.3', 'libcrypto.so.1.1', 'libcrypto.so',
    )
    for root in roots:
        if not root.is_dir():
            continue
        for name in patterns:
            candidate = root / name
            if candidate.is_file():
                yield str(candidate)
    for name in ('libcrypto_python.so', 'libcrypto.so.3', 'libcrypto.so.1.1'):
        yield name
    found = ctypes.util.find_library('crypto')
    if found:
        yield found


def _bind_apple_helper():
    # The CommonCrypto helper is only linked into the Apple app. On Windows
    # ctypes.CDLL(None) raises TypeError, so never look it up elsewhere.
    if sys.platform not in ('darwin', 'ios'):
        return None
    try:
        lib = ctypes.CDLL(None)
        fn = lib.tg_aes_ige_crypt
    except (OSError, AttributeError, TypeError, ValueError):
        return None
    fn.argtypes = [
        ctypes.c_char_p, ctypes.c_char_p, ctypes.c_size_t,
        ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_int32,
    ]
    fn.restype = ctypes.c_int32

    def decrypt_ige(cipher_text, key, iv):
        raw = bytes(cipher_text)
        n = len(raw)
        if n == 0:
            return b''
        key_b, iv_b = bytes(key), bytes(iv)
        if n % 16 or len(iv_b) != 32:
            raise ValueError('Invalid AES-IGE buffer size')
        out = ctypes.create_string_buffer(n)
        if fn(raw, out, n, key_b, len(key_b), iv_b, 0) != 0:
            raise RuntimeError('tg_aes_ige_crypt decrypt failed')
        return out.raw

    def encrypt_ige(plain_text, key, iv):
        raw = bytes(plain_text)
        pad = len(raw) % 16
        if pad:
            raw += os.urandom(16 - pad)
        n = len(raw)
        if n == 0:
            return b''
        key_b, iv_b = bytes(key), bytes(iv)
        if len(iv_b) != 32:
            raise ValueError('Invalid AES-IGE IV size')
        out = ctypes.create_string_buffer(n)
        if fn(raw, out, n, key_b, len(key_b), iv_b, 1) != 0:
            raise RuntimeError('tg_aes_ige_crypt encrypt failed')
        return out.raw

    return 'commoncrypto', encrypt_ige, decrypt_ige


def _bind_openssl():
    for target in _candidate_libraries():
        try:
            lib = ctypes.CDLL(target)
            set_dec = lib.AES_set_decrypt_key
            set_enc = lib.AES_set_encrypt_key
            ige = lib.AES_ige_encrypt
        except (OSError, AttributeError, TypeError):
            continue
        set_dec.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.POINTER(_AESKey)]
        set_dec.restype = ctypes.c_int
        set_enc.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.POINTER(_AESKey)]
        set_enc.restype = ctypes.c_int
        ige.argtypes = [
            ctypes.c_char_p, ctypes.c_char_p, ctypes.c_size_t,
            ctypes.POINTER(_AESKey), ctypes.c_void_p, ctypes.c_int,
        ]
        ige.restype = None

        def decrypt_ige(cipher_text, key, iv, _set_dec=set_dec, _ige=ige):
            raw = bytes(cipher_text)
            n = len(raw)
            if n == 0:
                return b''
            key_b, iv_b = bytes(key), bytes(iv)
            if n % 16 or len(iv_b) != 32 or len(key_b) not in (16, 24, 32):
                raise ValueError('Invalid AES-IGE parameters')
            aes_key = _AESKey()
            if _set_dec(key_b, len(key_b) * 8, ctypes.byref(aes_key)) < 0:
                raise RuntimeError('AES_set_decrypt_key failed')
            iv_buf = ctypes.create_string_buffer(iv_b, 32)
            out = ctypes.create_string_buffer(n)
            _ige(raw, out, n, ctypes.byref(aes_key), iv_buf, 0)
            return out.raw

        def encrypt_ige(plain_text, key, iv, _set_enc=set_enc, _ige=ige):
            raw = bytes(plain_text)
            pad = len(raw) % 16
            if pad:
                raw += os.urandom(16 - pad)
            n = len(raw)
            if n == 0:
                return b''
            key_b, iv_b = bytes(key), bytes(iv)
            if len(iv_b) != 32 or len(key_b) not in (16, 24, 32):
                raise ValueError('Invalid AES-IGE parameters')
            aes_key = _AESKey()
            if _set_enc(key_b, len(key_b) * 8, ctypes.byref(aes_key)) < 0:
                raise RuntimeError('AES_set_encrypt_key failed')
            iv_buf = ctypes.create_string_buffer(iv_b, 32)
            out = ctypes.create_string_buffer(n)
            _ige(raw, out, n, ctypes.byref(aes_key), iv_buf, 1)
            return out.raw

        return f'openssl:{target or "process"}', encrypt_ige, decrypt_ige
    return None


def install():
    """Patch Telethon's AES.encrypt_ige / decrypt_ige once if verified."""
    global _INSTALLED, _BACKEND
    if _INSTALLED:
        return _BACKEND
    _INSTALLED = True
    try:
        from telethon.crypto import aes as telethon_aes
        import pyaes
    except ImportError:
        return _BACKEND
    if getattr(telethon_aes, 'cryptg', None) is not None:
        _BACKEND = 'cryptg'
        return _BACKEND
    # This runs while tg_ascii.telegram_features is imported: a failure to find
    # or bind a native library must leave Telethon's own AES, never stop startup.
    try:
        bound = _bind_apple_helper() or _bind_openssl()
    except Exception:
        bound = None
    if bound is None:
        _BACKEND = 'pyaes'
        return _BACKEND
    name, enc_fn, dec_fn = bound
    # Mandatory self-test against reference pure-Python AES-IGE before live use.
    key = bytes(range(32))
    iv = bytes(range(32, 64))
    sample = bytes((i * 7 + 3) & 0xFF for i in range(64))
    iv1, iv2 = list(iv[:16]), list(iv[16:])
    ref = pyaes.AES(key)
    expected_ct = bytearray()
    for off in range(0, 64, 16):
        blk = [sample[off + i] ^ iv1[i] for i in range(16)]
        enc_blk = ref.encrypt(blk)
        c_blk = [enc_blk[i] ^ iv2[i] for i in range(16)]
        expected_ct.extend(c_blk)
        iv1, iv2 = c_blk, list(sample[off:off + 16])
    try:
        ct = enc_fn(sample, key, iv)
        pt = dec_fn(ct, key, iv)
    except Exception:
        _BACKEND = 'pyaes'
        return _BACKEND
    if ct != bytes(expected_ct) or pt != sample:
        _BACKEND = 'pyaes'
        return _BACKEND
    telethon_aes.AES.encrypt_ige = staticmethod(enc_fn)
    telethon_aes.AES.decrypt_ige = staticmethod(dec_fn)
    _BACKEND = name
    return _BACKEND


def active_backend():
    return _BACKEND
