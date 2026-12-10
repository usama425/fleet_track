"""Pure-logic tests: no database needed.

Run on a site with:  bench --site <site> run-tests --app fleet_track --module fleet_track.tests.test_calculations
"""

try:
	from frappe.tests import UnitTestCase
except ImportError:  # Frappe 14 and 15
	from frappe.tests.utils import FrappeTestCase as UnitTestCase

from fleet_track.utils.calculations import (
	DUE_SOON,
	EXPIRED,
	EXPIRING,
	OK,
	OVERDUE,
	VALID,
	efficiency_variance,
	expiry_status,
	fuel_efficiency,
	full_tank_efficiency,
	hours_between,
	next_due,
	safety_score,
	service_status,
	should_alert,
	trip_distance,
	tyre_wear,
	worst_status,
)


class TestPreventiveMaintenance(UnitTestCase):
	def test_next_due_uses_last_service(self):
		odo, date = next_due(5000, 180, 42000, "2026-01-10")
		self.assertEqual(odo, 47000)
		self.assertEqual(str(date), "2026-07-09")

	def test_next_due_falls_back_to_baseline_for_new_plans(self):
		odo, date = next_due(10000, 365, None, None, baseline_odometer=1200, baseline_date="2026-03-01")
		self.assertEqual(odo, 11200)
		self.assertEqual(str(date), "2027-03-01")

	def test_distance_only_and_time_only_services(self):
		self.assertEqual(next_due(10000, 0, 5000, "2026-01-01"), (15000, None))
		odo, date = next_due(0, 30, 5000, "2026-01-01")
		self.assertIsNone(odo)
		self.assertEqual(str(date), "2026-01-31")

	def test_status_by_distance(self):
		self.assertEqual(service_status(47000, None, 45000, "2026-05-01"), OK)
		self.assertEqual(service_status(47000, None, 46600, "2026-05-01", soon_distance=500), DUE_SOON)
		self.assertEqual(service_status(47000, None, 47000, "2026-05-01"), OVERDUE)

	def test_status_by_date_and_first_trigger_wins(self):
		self.assertEqual(service_status(None, "2026-05-05", 0, "2026-05-01", soon_days=7), DUE_SOON)
		self.assertEqual(service_status(None, "2026-04-30", 0, "2026-05-01"), OVERDUE)
		# far from the distance limit, but the date has passed
		self.assertEqual(service_status(90000, "2026-04-01", 10000, "2026-05-01"), OVERDUE)

	def test_worst_status(self):
		self.assertEqual(worst_status([OK, DUE_SOON, OK]), DUE_SOON)
		self.assertEqual(worst_status([DUE_SOON, OVERDUE]), OVERDUE)
		self.assertEqual(worst_status([]), OK)


class TestFuel(UnitTestCase):
	def test_full_to_full_includes_partial_top_ups(self):
		fills = [
			{"odometer": 1000, "quantity": 50, "full_tank": 1},
			{"odometer": 1200, "quantity": 10, "full_tank": 0},
		]
		distance, fuel, efficiency = full_tank_efficiency(
			fills, {"odometer": 1500, "quantity": 30, "full_tank": 1}
		)
		self.assertEqual(distance, 500)
		self.assertEqual(fuel, 40)
		self.assertAlmostEqual(efficiency, 12.5)

	def test_first_fill_and_partial_fill_are_not_measured(self):
		self.assertEqual(
			full_tank_efficiency([], {"odometer": 1000, "quantity": 50, "full_tank": 1}), (0.0, 0.0, 0.0)
		)
		fills = [{"odometer": 1000, "quantity": 50, "full_tank": 1}]
		self.assertEqual(
			full_tank_efficiency(fills, {"odometer": 1300, "quantity": 20, "full_tank": 0}), (0.0, 0.0, 0.0)
		)

	def test_later_fills_are_ignored(self):
		fills = [
			{"odometer": 1000, "quantity": 50, "full_tank": 1},
			{"odometer": 2000, "quantity": 45, "full_tank": 1},
		]
		self.assertEqual(
			full_tank_efficiency(fills, {"odometer": 1400, "quantity": 40, "full_tank": 1})[0], 400
		)

	def test_variance(self):
		self.assertAlmostEqual(efficiency_variance(9, 12), -25)
		self.assertAlmostEqual(efficiency_variance(15, 12), 25)
		self.assertEqual(efficiency_variance(10, 0), 0)


class TestCompliance(UnitTestCase):
	def test_expiry_status(self):
		self.assertEqual(expiry_status("2026-12-31", "2026-11-01", 30), (VALID, 60))
		self.assertEqual(expiry_status("2026-11-20", "2026-11-01", 30), (EXPIRING, 19))
		self.assertEqual(expiry_status("2026-10-30", "2026-11-01", 30), (EXPIRED, -2))
		self.assertEqual(expiry_status(None, "2026-11-01"), (VALID, None))

	def test_alert_schedule(self):
		expiry = "2026-12-31"
		# outside the window: no alert
		self.assertFalse(should_alert(expiry, "2026-11-15", 30))
		# first day inside the window
		self.assertTrue(should_alert(expiry, "2026-12-01", 30))
		# already alerted inside this window: wait for the 7-day reminder
		self.assertFalse(should_alert(expiry, "2026-12-10", 30, "2026-12-01"))
		self.assertTrue(should_alert(expiry, "2026-12-24", 30, "2026-12-01"))
		# never twice on the same day
		self.assertFalse(should_alert(expiry, "2026-12-24", 30, "2026-12-24"))
		# weekly once expired
		self.assertTrue(should_alert(expiry, "2027-01-07", 30, "2026-12-31"))
		self.assertFalse(should_alert(expiry, "2027-01-03", 30, "2026-12-31"))


class TestTripsTyresDrivers(UnitTestCase):
	def test_trip_distance_and_hours(self):
		self.assertEqual(trip_distance(1000, 1250), 250)
		self.assertEqual(trip_distance(0, 1250), 0)
		self.assertEqual(hours_between("2026-05-01 08:00:00", "2026-05-01 12:30:00"), 4.5)

	def test_tyre_wear_prefers_tread_depth(self):
		self.assertEqual(tyre_wear(30000, 60000), 50.0)
		self.assertEqual(tyre_wear(90000, 60000), 100.0)
		# 16 mm new, 3 mm limit, 9.5 mm now -> half used
		self.assertEqual(tyre_wear(10000, 60000, 9.5, 16, 3), 50.0)

	def test_safety_score(self):
		self.assertEqual(safety_score([], 0, 0), 100)
		self.assertEqual(safety_score(["Major"], 1, 3), 100 - 20 - 2 - 3)
		self.assertEqual(safety_score(["Critical"] * 4, 0, 0), 0)


class TestFuelEfficiency(UnitTestCase):
	def test_distance_per_unit(self):
		self.assertEqual(fuel_efficiency(500, 40), 12.5)

	def test_cannot_be_measured(self):
		self.assertEqual(fuel_efficiency(500, 0), 0)
		self.assertEqual(fuel_efficiency(0, 40), 0)
		self.assertEqual(fuel_efficiency(None, None), 0)
