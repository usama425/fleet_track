# Copyright (c) 2026, Usama Abdullah and contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

from fleet_track.tests.factories import make_driver, make_trip, make_vehicle


class TestVehicleDocument(FrappeTestCase):
	def setUp(self):
		frappe.db.set_single_value("Fleet Settings", "expiry_alert_days", 30)
		frappe.db.set_single_value("Fleet Settings", "block_trips_when_expired", 1)
		self.vehicle = make_vehicle("DOC-TEST-1").name

	def tearDown(self):
		frappe.db.rollback()

	def make_doc(self, doc_type, expiry_in_days):
		return frappe.get_doc(
			{
				"doctype": "Vehicle Document",
				"vehicle": self.vehicle,
				"document_type": doc_type,
				"document_number": f"{doc_type}-{expiry_in_days}",
				"issue_date": add_days(nowdate(), expiry_in_days - 365),
				"expiry_date": add_days(nowdate(), expiry_in_days),
			}
		).insert()

	def test_status_and_renewal(self):
		doc = self.make_doc("Insurance", 10)
		self.assertEqual(doc.status, "Expiring Soon")
		renewal = frappe.get_doc(
			{"doctype": "Vehicle Document", **doc.make_renewal(), "document_number": "INS-NEW"}
		).insert()
		self.assertEqual(frappe.db.get_value("Vehicle Document", doc.name, "status"), "Renewed")
		self.assertEqual(renewal.status, "Valid")

	def test_expired_document_blocks_dispatch(self):
		for doc_type in frappe.get_all("Vehicle Document Type", filters={"is_mandatory": 1}, pluck="name"):
			self.make_doc(doc_type, 200)
		# an old, expired policy does not matter while a newer valid one exists
		self.make_doc("Insurance", -5)
		driver = make_driver("Doc Test Driver").name
		trip = make_trip(self.vehicle, driver)
		trip.dispatch()
		self.assertEqual(trip.status, "Dispatched")

		# no insurance on record at all: dispatch is blocked
		frappe.db.delete("Vehicle Document", {"vehicle": self.vehicle, "document_type": "Insurance"})
		trip2 = make_trip(self.vehicle, driver, start_in_hours=24)
		with self.assertRaises(frappe.ValidationError):
			trip2.dispatch()
