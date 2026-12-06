"""One private snapshot for the current iOS push-registration cycle."""
from datetime import datetime, timezone
import json
import os
import tempfile

RPC_CODES = {
    'APP_PUSH_APIKEY_MISSING', 'TOKEN_EMPTY', 'TOKEN_INVALID',
    'TOKEN_TYPE_INVALID', 'TOKEN_WAS_INVALIDATED',
}
ERROR_CODES = {
    'permission_denied', 'permission_not_requested', 'permission_query_failed', 'privacy_registration',
    'registration_rejected', 'registration_error', 'TimeoutError', 'OSError', 'ConnectionError',
    'ConnectionResetError', 'ConnectionAbortedError', 'BrokenPipeError', 'TypeError', 'ValueError',
    'RuntimeError', 'RPCError', 'BadRequestError', 'ServerError', 'RpcCallFailError', 'FloodWaitError',
    'FloodPremiumWaitError', 'TokenInvalidError', 'TokenEmptyError', 'TokenTypeInvalidError',
    'TokenWasInvalidatedError', 'AppPushApiKeyMissingError', 'AuthKeyUnregisteredError',
    'AuthKeyInvalidError', 'AuthKeyDuplicatedError', 'SessionRevokedError', 'SessionExpiredError',
}


class APNSRegistrationReceipt:
    def __init__(self, root):
        self.path = root / 'apns-registration.json'
        self.started = None
        self.last = None

    def begin(self):
        self.started = datetime.now(timezone.utc).isoformat()
        self.last = None

    def write(self, environment, accepted, pending, failures, errors, warnings):
        # Numeric APNs errors on the UI may include arbitrary values. Persist
        # only named categories and known OS codes, never an exception message.
        def allowed(code):
            if code in ERROR_CODES or code in RPC_CODES or code in {'APNs_3000', 'APNs_3010'}:
                return code
            return 'registration_error'

        snapshot = {
            'environment': environment,
            'accepted_accounts': accepted,
            'pending_accounts': pending,
            'failed_accounts': failures,
            'error_codes': sorted({allowed(code) for code in errors if code}),
            'privacy_warning_accounts': len(warnings),
            'privacy_warning_codes': sorted({allowed(code) for code in warnings}),
        }
        if snapshot == self.last:
            return
        if self.started is None:
            self.begin()
        snapshot_with_dates = dict(snapshot, cycle_started_at=self.started,
                                   updated_at=datetime.now(timezone.utc).isoformat())
        temporary = None
        try:
            # mkstemp uses 0600. A completed file is visible in one rename.
            fd, temporary = tempfile.mkstemp(dir=self.path.parent, prefix='.apns-registration-')
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                json.dump(snapshot_with_dates, stream, separators=(',', ':'))
            os.replace(temporary, self.path)
            self.last = snapshot
        except OSError:
            # Diagnostics must not change token registration, retries, or delivery.
            pass
        finally:
            if temporary is not None:
                try:
                    os.unlink(temporary)
                except OSError:
                    pass
