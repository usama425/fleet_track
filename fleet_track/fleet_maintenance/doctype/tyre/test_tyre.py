# Copyright (c) 2026, Usama Abdullah and contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from fleet_track.tests.factories import make_vehicle


class TestTyre(FrappeTestCase):
	def setUp(self):
		self.vehicle = make_vehicle("TYRE-TEST-1", odometer=30000).name

	def tearDown(self):
		frappe.db.rollback()

	def make_tyre(self, serial):
		return frappe.get_doc(
			{
				"doctype": "Tyre",
				"serial_no": serial,
				"brand": "Bridgestone",
				"size": "195 R15C",
				"expected_life": 50000,
				"purchase_cost": 25000,
			}
		).insert()

	def test_fit_rotate_remove_tracks_distance(self):
		tyre = self.make_tyre("tt-001")
		self.assertEqual(tyre.name, "TT-001")
		tyre.fit(self.vehicle, "Front Left", 30000)
		self.assertEqual(tyre.status, "Fitted")

		tyre.rotate("Rear Left Outer", 40000)
		self.assertEqual(tyre.distance_run, 10000)
		self.assertEqual(tyre.position, "Rear Left Outer")

		tyre.remove(45000, tread_depth=9.5)
		self.assertEqual(tyre.distance_run, 15000)
		self.assertEqual(tyre.status, "In Stock")
		self.assertEqual([m.action for m in tyre.movements], ["Fitted", "Rotated", "Removed"])
		self.assertEqual(tyre.wear_percent, 50.0)

	def test_position_cannot_be_double_fitted(self):
		self.make_tyre("tt-002").fit(self.vehicle, "Front Right", 30000)
		with self.assertRaises(frappe.ValidationError):
			self.make_tyre("tt-003").fit(self.vehicle, "Front Right", 30000)
