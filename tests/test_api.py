"""Run with python -m unittest discover -s tests -v."""
import unittest
from datetime import date, timedelta

from fastapi.testclient import TestClient
from app import create_app, load_data


class AccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = load_data()

    def setUp(self):
        self.today = date(2026, 12, 15)
        self.client = TestClient(create_app(today_provider=lambda: self.today))
        self.addCleanup(self.client.close)

    def get(self, code, phone=None):
        headers = {} if phone is None else {"X-Phone": phone}
        return self.client.get(f"/growers/{code}/bills", headers=headers)

    def find_role(self, role, condition=lambda p: True):
        for phone, permissions in self.store.access.items():
            for p in permissions:
                if p.role == role and condition(p):
                    return phone, p
        self.fail(f"No fixture with role {role}")

    def test_own_bills(self):
        phone, p = self.find_role("grower")
        response = self.get(p.target, phone)
        self.assertEqual(response.status_code, 200)
        items = response.json()["bills"]
        self.assertTrue(items)
        self.assertTrue(all(b["grower_code"] == p.target for b in items))
        self.assertEqual(items, self.store.bills[p.target])
        self.assertEqual(response.headers["Cache-Control"], "private, no-store")

    def test_other_growers_bills(self):
        phone, p = self.find_role("grower")
        granted = {a.target for a in self.store.access[phone]}
        other = next(code for code in self.store.growers if code not in granted)
        response = self.get(other, phone)
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("bills", response.json())

    def test_no_header(self):
        _, p = self.find_role("grower")
        self.assertEqual(self.get(p.target).status_code, 401)

    def test_unknown_grower(self):
        phone, _ = self.find_role("grower")
        self.assertEqual(self.get("NONEXISTENT", phone).status_code, 404)

    def test_expired_access(self):
        # A helper who has no separate grant for this grower.
        phone, target = next(
            (phone, p.target)
            for phone, permissions in self.store.access.items()
            for p in permissions
            if p.role == "helper" and p.valid_until < self.today
            and all(not other.active(self.today) or other.target != p.target
                    for other in permissions)
        )
        response = self.get(target, phone)
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("bills", response.json())

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_unknown_phone(self):
        _, p = self.find_role("grower")
        self.assertEqual(self.get(p.target, "not-registered").status_code, 401)

    def test_helper_expiry_boundary(self):
        phone, p = self.find_role("helper", lambda p: p.valid_until == self.today)
        self.assertEqual(self.get(p.target, phone).status_code, 200)
        self.today += timedelta(days=1)
        self.assertEqual(self.get(p.target, phone).status_code, 403)

    def test_clerk_centre_and_cycles(self):
        phone, p = self.find_role("clerk")
        inside = next(code for code, grower in self.store.growers.items()
                      if grower["centre_id"] == p.target and
                      any(b["cycle"] in self.store.clerk_cycles for b in self.store.bills[code]))
        outside = next(code for code, grower in self.store.growers.items()
                       if grower["centre_id"] != p.target)
        response = self.get(inside, phone)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["bills"])
        self.assertTrue(all(b["grower_code"] == inside and b["cycle"] in self.store.clerk_cycles
                            for b in response.json()["bills"]))
        self.assertEqual(self.get(outside, phone).status_code, 403)

    def test_latest_bill_versions(self):
        import csv
        from app import DATA
        highest = {}
        with (DATA / "bills.csv").open(newline="", encoding="utf-8-sig") as source:
            for row in csv.DictReader(source):
                key = (row["grower_code"], row["cycle"])
                highest[key] = max(highest.get(key, 0), int(row["version"]))
        actual = {(code, b["cycle"]): b["version"]
                  for code, bills in self.store.bills.items() for b in bills}
        self.assertEqual(actual, highest)
        self.assertEqual(sum(map(len, self.store.bills.values())), len(highest))

    def test_multiple_grants(self):
        phone, roles = next((phone, roles) for phone, roles in self.store.access.items()
                            if any(p.role == "grower" for p in roles)
                            and any(p.role == "helper" for p in roles))
        own = next(p for p in roles if p.role == "grower")
        helper = next(p for p in roles if p.role == "helper")
        self.today = helper.valid_until + timedelta(days=1)
        self.assertEqual(self.get(own.target, phone).status_code, 200)
        self.assertEqual(self.get(helper.target, phone).status_code, 403)


if __name__ == "__main__":
    unittest.main()
