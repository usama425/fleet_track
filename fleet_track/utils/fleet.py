"""Vehicle status and lifetime statistics, derived from trips, service records and incidents."""

import frappe
from frappe.utils import flt

MANUAL_STATUSES = ("Out of Service", "Retired")


def refresh_vehicle_status(vehicle):
	"""Work out the vehicle's status from what is happening to it right now.

	Priority: In Maintenance (an open service with the vehicle off road) > On Trip (a trip in progress) >
	Out of Service / Retired (set by hand or by an incident) > Available.
	"""
	if not vehicle or not frappe.db.exists("Fleet Vehicle", vehicle):
		return
	current = frappe.db.get_value("Fleet Vehicle", vehicle, "status")
	if current == "Retired":
		return

	in_service = frappe.db.exists(
		"Service Record",
		{"vehicle": vehicle, "docstatus": 0, "status": "In Progress", "vehicle_off_road": 1},
	)
	on_trip = frappe.db.exists("Fleet Trip", {"vehicle": vehicle, "status": "In Progress"})
	grounded = frappe.db.exists(
		"Fleet Incident",
		{"vehicle": vehicle, "vehicle_drivable": 0, "status": ("in", ("Reported", "Under Review"))},
	)

	if in_service:
		status = "In Maintenance"
	elif on_trip:
		status = "On Trip"
	elif grounded:
		status = "Out of Service"
	elif current == "Out of Service" and not frappe.flags.fleet_release_vehicle:
		# set by hand: keep it until someone changes it
		status = current
	else:
		status = "Available"

	if status != current:
		frappe.db.set_value("Fleet Vehicle", vehicle, "status", status)
		publish_vehicle_update(vehicle)


def update_vehicle_stats(vehicle):
	if not vehicle:
		return
	trips = frappe.db.sql(
		"""select count(*) as trips, coalesce(sum(distance), 0) as distance
		from `tabFleet Trip` where vehicle = %s and status = 'Completed'""",
		vehicle,
		as_dict=True,
	)[0]
	fuel = frappe.db.sql(
		"""select coalesce(sum(quantity), 0) as qty, coalesce(sum(total_amount), 0) as cost,
			coalesce(sum(case when efficiency > 0 then distance_since_last else 0 end), 0) as measured_distance,
			coalesce(sum(case when efficiency > 0 then fuel_since_last else 0 end), 0) as measured_fuel
		from `tabFuel Log` where vehicle = %s""",
		vehicle,
		as_dict=True,
	)[0]
	maintenance = frappe.db.sql(
		"""select coalesce(sum(total_cost), 0) from `tabService Record` where vehicle = %s and docstatus = 1""",
		vehicle,
	)[0][0]
	frappe.db.set_value(
		"Fleet Vehicle",
		vehicle,
		{
			"total_trips": trips.trips,
			"total_distance": flt(trips.distance),
			"total_fuel": flt(fuel.qty),
			"total_fuel_cost": flt(fuel.cost),
			"avg_efficiency": flt(fuel.measured_distance) / flt(fuel.measured_fuel)
			if flt(fuel.measured_fuel)
			else 0,
			"total_maintenance_cost": flt(maintenance),
		},
		update_modified=False,
	)


def publish_vehicle_update(vehicle):
	"""Push the vehicle's latest position / status to desk users who have the Fleet Map open."""
	data = frappe.db.get_value(
		"Fleet Vehicle",
		vehicle,
		[
			"name",
			"vehicle_name",
			"status",
			"driver_name",
			"last_latitude",
			"last_longitude",
			"last_location_on",
			"last_speed",
		],
		as_dict=True,
	)
	if not data:
		return
	try:
		from frappe.realtime import get_doctype_room

		room = get_doctype_room("Fleet Vehicle")
	except ImportError:
		room = "doctype:Fleet Vehicle"
	frappe.publish_realtime("fleet_vehicle_update", data, room=room, after_commit=True)


def update_driver_stats(driver):
	"""Lifetime totals plus a 12-month safety score and on-time rate."""
	from frappe.utils import add_months, nowdate

	from fleet_track.utils.calculations import safety_score

	if not driver:
		return
	since = add_months(nowdate(), -12)
	totals = frappe.db.sql(
		"""select count(*) as trips, coalesce(sum(distance), 0) as distance
		from `tabFleet Trip` where driver = %s and status = 'Completed'""",
		driver,
		as_dict=True,
	)[0]
	recent = frappe.db.sql(
		"""select count(*) as trips, coalesce(sum(is_delayed), 0) as delayed
		from `tabFleet Trip` where driver = %s and status = 'Completed' and actual_end >= %s""",
		(driver, since),
		as_dict=True,
	)[0]
	incidents = frappe.get_all(
		"Fleet Incident",
		filters={"driver": driver, "incident_datetime": (">=", since)},
		fields=["severity", "driver_at_fault"],
	)
	at_fault = [i.severity for i in incidents if i.driver_at_fault]
	on_time = (recent.trips - recent.delayed) / recent.trips * 100 if recent.trips else 100
	frappe.db.set_value(
		"Fleet Driver",
		driver,
		{
			"total_trips": totals.trips,
			"total_distance": flt(totals.distance),
			"on_time_percent": flt(on_time, 1),
			"incident_count": len(incidents),
			"safety_score": safety_score(at_fault, len(incidents) - len(at_fault), int(recent.delayed)),
		},
		update_modified=False,
	)
