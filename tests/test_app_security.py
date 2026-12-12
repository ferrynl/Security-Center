import unittest
from security_center.app_security import application_security
from security_center.apps import collect_apps

class AppSecurityTests(unittest.TestCase):
    def test_inventory_fields_and_unknown_checks(self):
        def read(path,token):
            return {"addons":[{"slug":"example","name":"Example","state":"stopped","version":"1.0.0","version_latest":"1.0.1","update_available":True,"protected":False,"secret":"never export"}]}
        result=collect_apps("token",read)
        result["sampled_at"]=100
        row=application_security(result,now=101)["apps"][0]
        self.assertEqual(row["update_status"],"warning")
        self.assertEqual(row["protection_status"],"warning")
        self.assertEqual(row["cve_status"],"unknown")
        self.assertEqual(row["internal_checks"],"unknown")
        self.assertNotIn("never export",str(row))
        self.assertEqual(application_security(result,now=401)["status"],"unavailable")
    def test_absence_is_not_pass(self):
        result=application_security({"sampled_at":100,"apps":[{"slug":"a","name":"A"}]},now=101)
        self.assertEqual(result["apps"][0]["protection_status"],"unknown")
        self.assertEqual(result["apps"][0]["update_status"],"unknown")
