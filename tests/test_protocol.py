import unittest
from datetime import timedelta

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from bifrost.protocol import Request, now, new_id, sign, verify, decode


class ProtocolTest(unittest.TestCase):
    def test_signature_and_wrong_role(self):
        key = Ed25519PrivateKey.generate()
        request = Request(request_id=new_id(), client_id="tester", created_at=now(),
                          expires_at=now()+timedelta(minutes=1), operation="tools/call",
                          server="demo", tool="echo", arguments={"text":"synthetic"})
        raw = sign(request, "request", key)
        self.assertEqual(request, verify(raw, "request", key.public_key(), Request))
        with self.assertRaises(ValueError):
            verify(raw, "response", key.public_key(), Request)
        with self.assertRaises(Exception):
            verify(raw, "request", Ed25519PrivateKey.generate().public_key(), Request)

    def test_duplicate_and_nonfinite_json(self):
        for bad in [b'{"a":1,"a":2}', b'{"a":NaN}']:
            with self.assertRaises(ValueError):
                decode(bad, 1024)
