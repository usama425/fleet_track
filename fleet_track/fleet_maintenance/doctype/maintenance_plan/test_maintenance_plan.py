# Copyright (c) 2026, Usama Abdullah and contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate

from fleet_track.tests.factories import make_vehicle
from fleet_track.utils import odometer


class TestMaintenancePlan(FrappeTestCase):
	def setUp(self):
		frappe.db.set_single_value("Fleet Settings", "auto_create_maintenance_plan", 1)
		frappe.db.set_single_value("Fleet Settings", "due_soon_distance", 500)
		frappe.db.set_single_value("Fleet Settings", "max_odometer_jump", 0)
		self.vehicle = make_vehicle("PLAN-TEST-1", odometer=1000).name
		self.plan = frappe.get_doc("Maintenance Plan", {"vehicle": self.vehicle})

	def tearDown(self):
		frappe.db.rollback()

	def oil_change(self, plan):
		return next(i for i in plan.items if i.service_type == "Engine Oil Change")

	def test_plan_created_with_starter_services(self):
		self.assertTrue(self.oil_change(self.plan))
		self.assertEqual(self.oil_change(self.plan).next_due_odometer, 6000)
		self.assertEqual(self.plan.plan_status, "OK")

	def test_odometer_moves_plan_to_due_and_service_resets_it(self):
		odometer.record_reading(self.vehicle, 5700)
		self.plan.reload()
		self.assertEqual(self.oil_change(self.plan).status, "Due Soon")

		odometer.record_reading(self.vehicle, 6100)
		self.plan.reload()
		self.assertEqual(self.oil_change(self.plan).status, "Overdue")
		self.assertEqual(self.plan.plan_status, "Overdue")

		record = frappe.get_doc(
			{
				"doctype": "Service Record",
				"vehicle": self.vehicle,
				"service_date": nowdate(),
				"odometer": 6100,
				"items": [
					{
						"service_type": "Engine Oil Change",
						"description": "Oil and filter",
						"parts_cost": 9000,
						"labour_cost": 1500,
					}
				],
			}
		).insert()
		record.submit()
		self.assertEqual(record.total_cost, 10500)

		self.plan.reload()
		self.assertEqual(self.oil_change(self.plan).last_service_odometer, 6100)
		self.assertEqual(self.oil_change(self.plan).next_due_odometer, 11100)
		self.assertEqual(self.oil_change(self.plan).status, "OK")

		record.cancel()
		self.plan.reload()
		self.assertFalse(self.oil_change(self.plan).last_service_record)
		self.assertEqual(self.oil_change(self.plan).next_due_odometer, 6000)
