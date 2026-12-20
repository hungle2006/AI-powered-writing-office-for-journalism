import unittest
from unittest.mock import patch
from services.search_engine.fetch import resolve_public, FetchError

# Every resolved address must be publicly routable. Deprecated IPv6 site-local
# space (fec0::/10, RFC 3879) is still used for internal routing and DNS on some
# networks, and ipaddress reports it as is_global, so it needs an explicit check.
class NativeSearchSsrfTests(unittest.TestCase):
    def resolve(self, *addresses):
        rows = [(10 if ":" in a else 2, 1, 6, "", (a, 443, 0, 0) if ":" in a else (a, 443)) for a in addresses]
        with patch("services.search_engine.fetch.socket.getaddrinfo", return_value=rows):
            return resolve_public("example.org")

    def test_site_local_ipv6_is_denied(self):
        for address in ("fec0::1", "feff:ffff::1", "fec0:0:0:ffff::1"):
            with self.subTest(address):
                with self.assertRaises(FetchError) as denied:
                    self.resolve(address)
                self.assertEqual(denied.exception.code, "dns_address_denied")
                with self.assertRaises(FetchError):
                    self.resolve("93.184.215.14", address)

    def test_other_private_forms_stay_denied_and_public_allowed(self):
        for address in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "::1", "fe80::1", "fc00::1", "::ffff:127.0.0.1", "2002:7f00:1::1", "64:ff9b::7f00:1"):
            with self.subTest(address):
                with self.assertRaises(FetchError):
                    self.resolve(address)
        self.assertEqual(self.resolve("93.184.215.14", "2606:2800:21f:cb07:6820:80da:af6b:8b2c"), ["93.184.215.14", "2606:2800:21f:cb07:6820:80da:af6b:8b2c"])


if __name__ == "__main__":
    unittest.main()
