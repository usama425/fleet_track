# Copyright (c) 2026, Usama Abdullah and contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from fleet_track.tests.factories import make_driver, make_trip, make_valid_documents, make_vehicle


class TestFleetTrip(FrappeTestCase):
	def setUp(self):
		frappe.db.set_single_value("Fleet Settings", "max_odometer_jump", 3000)
		self.vehicle = make_vehicle("TRIP-TEST-1", odometer=20000).name
		self.driver = make_driver("Trip Test Driver").name
		make_valid_documents(self.vehicle)

	def tearDown(self):
		frappe.db.rollback()

	def test_double_booking_is_blocked(self):
		make_trip(self.vehicle, self.driver, start_in_hours=1, hours=4)
		with self.assertRaises(frappe.ValidationError):
			make_trip(self.vehicle, self.driver, start_in_hours=2, hours=2)

	def test_full_trip_lifecycle(self):
		trip = make_trip(self.vehicle, self.driver, start_in_hours=0, hours=6, stops=1)
		trip.dispatch()
		self.assertEqual(trip.status, "Dispatched")

		trip.start(20010)
		self.assertEqual(frappe.db.get_value("Fleet Vehicle", self.vehicle, "status"), "On Trip")
		self.assertEqual(frappe.db.get_value("Fleet Vehicle", self.vehicle, "current_odometer"), 20010)

		proof = frappe.get_doc(
			{
				"doctype": "Delivery Proof",
				"trip": trip.name,
				"stop_row": trip.stops[0].name,
				"status": "Delivered",
				"recipient_name": "Ali",
				"signature": "data:image/png;base64,iVBORw0KGgo=",
			}
		).insert()
		trip.reload()
		self.assertEqual(trip.stops[0].status, "Completed")
		self.assertEqual(trip.stops[0].delivery_proof, proof.name)

		trip.complete(20135)
		self.assertEqual(trip.status, "Completed")
		self.assertEqual(trip.distance, 125)
		self.assertEqual(frappe.db.get_value("Fleet Vehicle", self.vehicle, "status"), "Available")
		self.assertEqual(frappe.db.get_value("Fleet Vehicle", self.vehicle, "current_odometer"), 20135)
		self.assertEqual(frappe.db.get_value("Fleet Driver", self.driver, "total_trips"), 1)

	def test_lower_odometer_is_rejected(self):
		trip = make_trip(self.vehicle, self.driver, start_in_hours=0, hours=6, stops=0)
		trip.start(20050)
		with self.assertRaises(frappe.ValidationError):
			trip.complete(20040)

	def test_pending_stops_block_completion_unless_skipped(self):
		trip = make_trip(self.vehicle, self.driver, start_in_hours=0, hours=6, stops=2)
		trip.start(20010)
		with self.assertRaises(frappe.ValidationError):
			trip.complete(20100)
		trip.reload()
		trip.complete(20100, skip_pending=True)
		self.assertTrue(all(s.status == "Skipped" for s in trip.stops))
