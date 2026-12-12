import unittest
from types import SimpleNamespace
from tools.resolve_stable import resolve

def response(code,stdout):
    return SimpleNamespace(returncode=code,stdout=stdout)

class ResolveStableTests(unittest.TestCase):
    def test_release(self):
        self.assertEqual(resolve("app",lambda *a,**k:response(0,'HTTP/2 200 OK\n\n{"tag_name":"v1.2.3"}')),"v1.2.3")
    def test_absence(self):
        results=iter([response(1,"HTTP/2 404 Not Found\n\n{}"),response(0,"ferrynl/app\n")])
        self.assertIsNone(resolve("app",lambda *a,**k:next(results)))
    def test_permission(self):
        results=iter([response(1,"HTTP/2 404 Not Found"),response(1,"")])
        with self.assertRaises(RuntimeError):
            resolve("app",lambda *a,**k:next(results))
    def test_other_failure(self):
        with self.assertRaises(RuntimeError):
            resolve("app",lambda *a,**k:response(1,"HTTP/2 429 Too Many Requests"))
