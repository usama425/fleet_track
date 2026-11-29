# Copyright (c) 2026, Usama Abdullah and contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_to_date, now_datetime

from fleet_track.tests.factories import make_vehicle


def fill(vehicle, odometer, quantity, hours_ago, full_tank=1, price=280):
	return frappe.get_doc(
		{
			"doctype": "Fuel Log",
			"vehicle": vehicle,
			"fill_datetime": add_to_date(now_datetime(), hours=-hours_ago),
			"odometer": odometer,
			"quantity": quantity,
			"price_per_unit": price,
			"full_tank": full_tank,
		}
	).insert()


class TestFuelLog(FrappeTestCase):
	def setUp(self):
		frappe.db.set_single_value("Fleet Settings", "fuel_variance_percent", 25)
		frappe.db.set_single_value("Fleet Settings", "max_odometer_jump", 3000)
		self.vehicle = make_vehicle("FUEL-TEST-1", odometer=5000).name

	def tearDown(self):
		frappe.db.rollback()

	def test_efficiency_and_total(self):
		fill(self.vehicle, 5100, 40, hours_ago=48)
		log = fill(self.vehicle, 5650, 50, hours_ago=1)
		self.assertEqual(log.total_amount, 50 * 280)
		self.assertEqual(log.distance_since_last, 550)
		self.assertAlmostEqual(log.efficiency, 11.0)
		self.assertFalse(log.is_anomaly)
		self.assertEqual(frappe.db.get_value("Fleet Vehicle", self.vehicle, "current_odometer"), 5650)

	def test_poor_efficiency_and_overfill_are_flagged(self):
		fill(self.vehicle, 5100, 40, hours_ago=48)
		log = fill(self.vehicle, 5300, 80, hours_ago=1)  # 2.5 km/l vs target 11, and more than the 70 l tank
		self.assertTrue(log.is_anomaly)
		self.assertIn("tank", log.anomaly_reason)

	def test_out_of_sequence_reading_is_rejected(self):
		fill(self.vehicle, 5600, 40, hours_ago=24)
		with self.assertRaises(frappe.ValidationError):
			fill(self.vehicle, 5500, 30, hours_ago=1)

	def test_backdated_fill_updates_the_next_full_fill(self):
		fill(self.vehicle, 5100, 40, hours_ago=72)
		later = fill(self.vehicle, 5700, 60, hours_ago=1)
		self.assertAlmostEqual(later.efficiency, 10.0)
		fill(self.vehicle, 5400, 20, hours_ago=24, full_tank=0)  # partial top-up recorded late
		later.reload()
		self.assertAlmostEqual(later.efficiency, 600 / 80)
