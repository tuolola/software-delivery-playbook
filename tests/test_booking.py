"""Real HTTP checks against an extracted local archive. All data is synthetic."""
import hashlib
import secrets
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from studio_lab import MEMBERS, SAMPLE, Visitor, package, runtime, smoke, unpack  # noqa: E402
from rehearse import availability, race  # noqa: E402


def payload(slot="sat-am"):
    return dict(slot=slot, key=secrets.token_hex(16))


class Booking(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        base = Path(scratch.name)
        self.db = base / "isolated.sqlite3"
        self.folder = base / "extracted"
        self.archive = base / "studio.zip"
        self.digest = package(SAMPLE, self.archive)
        unpack(self.archive, self.folder, self.digest)
        self.service = runtime(self.folder, self.db)
        self.port = self.service.__enter__()
        self.addCleanup(self.service.__exit__, None, None, None)
        self.a = Visitor()
        self.b = Visitor()
        self.first = smoke(self.port, self.a, self.folder)
        self.b.expect(self.port)

    def test_a01_inventory_and_full(self):
        self.assertEqual([s["free"] for s in self.first["slots"]], [1, 4, 0, 3])
        full = self.a.expect(self.port, "/api/book", payload("sun-am"), status=409)
        self.assertEqual(full, {"error": "full"})
        self.assertIsNone(self.a.expect(self.port)["mine"])

    def test_a02_refresh_and_one_active(self):
        item = self.a.expect(self.port, "/api/book", payload())
        self.assertEqual(self.a.expect(self.port)["mine"], dict(id=item["id"], slot="sat-am"))
        again = self.a.expect(self.port, "/api/book", payload("sat-pm"), status=409)
        self.assertEqual(again, {"error": "already_booked"})
        self.assertEqual(availability(self.b.expect(self.port), "sat-pm"), 4)

    def test_a03_retry_and_key_mismatch(self):
        data = payload()
        first = self.a.expect(self.port, "/api/book", data)
        self.assertEqual(first, self.a.expect(self.port, "/api/book", data))
        other = self.a.expect(self.port, "/api/book", dict(data, slot="sat-pm"), status=409)
        self.assertEqual(other, {"error": "key_mismatch"})
        self.assertEqual(availability(self.a.expect(self.port)), 0)

    def test_a04_last_seat(self):
        self.assertEqual(race(self.port, 8), dict(visitors=8, accepted=1, full=7, restored=1))

    def test_a05_isolation(self):
        entry = self.a.expect(self.port, "/api/book", payload())
        self.assertIsNone(self.b.expect(self.port)["mine"])
        self.b.expect(self.port, "/api/cancel", {"id": entry["id"]}, status=404)
        self.assertEqual(availability(self.a.expect(self.port)), 0)
        self.assertNotIn(self.a.cookie.split("=")[1].encode(), self.db.read_bytes())

    def test_a06_delayed_cancel_and_replay(self):
        data = payload()
        original = self.a.expect(self.port, "/api/book", data)
        ref = {"id": original["id"]}
        self.a.expect(self.port, "/api/cancel", ref)
        self.assertEqual(availability(self.a.expect(self.port)), 1)
        later = self.a.expect(self.port, "/api/book", payload())
        self.a.expect(self.port, "/api/cancel", ref)
        self.assertFalse(self.a.expect(self.port, "/api/book", data)["active"])
        self.assertEqual(self.a.expect(self.port)["mine"]["id"], later["id"])
        self.assertEqual(availability(self.a.expect(self.port)), 0)

    def test_a07_lost_reply(self):
        data = payload()
        self.a.expect(self.port, "/api/book", data)  # client discards the successful response
        ref = self.a.expect(self.port)["mine"]
        self.assertEqual(self.a.expect(self.port, "/api/book", data)["id"], ref["id"])
        self.assertEqual(availability(self.a.expect(self.port)), 0)

    def test_own_demo_boundaries(self):
        Visitor().expect(self.port, "/api/book", payload(), status=401)
        self.a.expect(self.port, "/api/book", payload(), status=403, headers={"Origin": "https://example.invalid"})
        self.a.expect(self.port, "/api/book", [], status=400)
        self.a.expect(self.port, "/api/book", dict(payload(), extra=True), status=400)
        self.a.expect(self.port, "/api/book", {"key": "x" * 1025}, status=413)
        self.a.expect(self.port, "/api/book", payload(), status=415, headers={"Content-Type": "text/plain"})
        self.a.expect(self.port, "/store.py", status=404)
        self.assertEqual(availability(self.a.expect(self.port)), 1)

    def test_allowlist_and_invalid_package(self):
        with zipfile.ZipFile(self.archive) as z:
            self.assertEqual(tuple(z.namelist()), MEMBERS)
        self.assertEqual(self.digest, hashlib.sha256(self.archive.read_bytes()).hexdigest())
        with self.assertRaises(FileExistsError):
            package(SAMPLE, self.archive)
        with self.assertRaises(RuntimeError):
            unpack(self.archive, self.folder.parent / "wrong", "00")
        self.assertFalse((self.folder.parent / "wrong").exists())

    def test_negative_control_detects_inventory_bug(self):
        # Disable a business check in a disposable copy only. The sold-out test must turn red.
        mutant = self.folder.parent / "mutant"
        shutil.copytree(self.folder, mutant)
        source = mutant / "store.py"
        original = source.read_text("utf8")
        self.assertEqual(original.count("if used >= capacity[0]:"), 1)
        source.write_text(original.replace("if used >= capacity[0]:", "if False:"), encoding="utf8")
        with runtime(mutant, mutant.parent / "mutation.sqlite3") as port:
            client = Visitor()
            client.expect(port)
            with self.assertRaisesRegex(RuntimeError, "409 实际 200"):
                client.expect(port, "/api/book", payload("sun-am"), status=409)
            self.assertEqual(availability(client.expect(port), "sun-am"), -1)
        self.assertEqual(availability(self.a.expect(self.port), "sun-am"), 0)


if __name__ == "__main__":
    unittest.main()
