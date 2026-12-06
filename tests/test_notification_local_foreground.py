"""Exercise the actual Python foreground delegate with a synthetic Objective-C bridge."""
import ast
import ctypes
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from tg_ascii_mobile import notify_native


class LocalForegroundTests(unittest.TestCase):
    def test_native_passive_replacement_without_banner_and_ordinary_local(self):
        tree = ast.parse(Path(notify_native.__file__).read_text())
        name = 'userNotificationCenter_willPresentNotification_withCompletionHandler_'
        method = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == name)
        method.decorator_list = []
        unit = compile(ast.Module(body=[method], type_ignores=[]), notify_native.__file__, 'exec')
        for result, expected in ((8, 8), (0, 0), (-1, 26), (RuntimeError('absent bridge'), 26)):
            with self.subTest(result=result):
                classifier = Mock()
                if isinstance(result, Exception):
                    classifier.side_effect = result
                else:
                    classifier.return_value = result
                objective = SimpleNamespace(foregroundOptionsForRepeat_=classifier)
                namespace = {'ObjCClass': lambda _: objective, 'ObjCBlock': lambda fn, *args: fn, 'ctypes': ctypes}
                exec(unit, namespace)
                request = SimpleNamespace(trigger=None)
                callback = Mock()
                namespace[name](None, None, SimpleNamespace(request=request), callback)
                classifier.assert_called_once_with(request)
                callback.assert_called_once_with(expected)
