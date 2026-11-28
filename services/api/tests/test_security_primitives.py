import unittest,uuid
from app.core.security import hash_password,verify_password,issue_token,verify_token

class SecurityTests(unittest.TestCase):
    def test_password_hash_and_invalid_legacy(self):
        h=hash_password('correct horse battery staple')
        self.assertTrue(verify_password('correct horse battery staple',h)); self.assertFalse(verify_password('wrong',h)); self.assertFalse(verify_password('anything','legacy sha256'))
    def test_tokens_reject_invalid_secret_and_tamper(self):
        uid=uuid.uuid4(); secret='random-test-secret-with-at-least-32-bytes'
        token=issue_token(uid,secret); self.assertEqual(verify_token(token,secret),uid)
        with self.assertRaises(ValueError): verify_token(token,secret+'different')
        with self.assertRaises(ValueError): issue_token(uid,'change-me-in-production')
