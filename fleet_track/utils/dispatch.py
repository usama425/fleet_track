"""Can this vehicle and driver take this trip? Used when saving and dispatching trips and by the trip form."""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

from fleet_track.utils.settings import setting_int

OPEN_TRIP_STATUSES = ("Planned", "Dispatched", "In Progress")


def overlapping_trips(field: str, value: str, start, end, exclude=None) -> list[str]:
	"""Open trips of a vehicle / driver whose planned window overlaps [start, end]."""
	if not (value and start and end):
		return []
	filters = {
		field: value,
		"status": ("in", OPEN_TRIP_STATUSES),
		"planned_start": ("<", end),
		"planned_end": (">", start),
	}
	if exclude:
		filters["name"] = ("!=", exclude)
	return frappe.get_all("Fleet Trip", filters=filters, pluck="name", order_by="planned_start")


def missing_or_expired_documents(vehicle: str, on_date=None) -> list[str]:
	on_date = getdate(on_date or nowdate())
	problems = []
	for doc_type in frappe.get_all("Vehicle Document Type", filters={"is_mandatory": 1}, pluck="name"):
		latest = frappe.get_all(
			"Vehicle Document",
			filters={"vehicle": vehicle, "document_type": doc_type},
			fields=["name", "expiry_date"],
			order_by="expiry_date desc",
			limit=1,
		)
		if not latest:
			problems.append(_("{0} is missing").format(_(doc_type)))
		elif getdate(latest[0].expiry_date) < on_date:
			problems.append(
				_("{0} expired on {1}").format(_(doc_type), frappe.format(latest[0].expiry_date, "Date"))
			)
	return problems


def check_trip(trip, strict: bool = True) -> dict:
	"""Return {"blocking": [...], "warnings": [...]} for a Fleet Trip document.

	Double bookings always block. With ``strict`` (at dispatch time) the vehicle's condition, documents,
	maintenance and the driver's status and licence block too; when a trip is only being planned they are
	reported as warnings, because they may be fixed before the trip starts.
	"""
	blocking, warnings = [], []
	soft = blocking if strict else warnings
	on_date = getdate(trip.planned_start) if trip.planned_start else getdate(nowdate())

	vehicle = (
		frappe.db.get_value(
			"Fleet Vehicle", trip.vehicle, ["status", "payload_capacity", "vehicle_name"], as_dict=True
		)
		if trip.vehicle
		else None
	)
	if vehicle:
		if vehicle.status in ("Retired", "Out of Service", "In Maintenance"):
			soft.append(_("Vehicle {0} is {1}.").format(trip.vehicle, _(vehicle.status)))
		if (
			flt(trip.cargo_weight)
			and flt(vehicle.payload_capacity)
			and flt(trip.cargo_weight) > flt(vehicle.payload_capacity)
		):
			warnings.append(
				_("Cargo weight {0} kg exceeds the vehicle payload of {1} kg.").format(
					flt(trip.cargo_weight), flt(vehicle.payload_capacity)
				)
			)
		for other in overlapping_trips(
			"vehicle", trip.vehicle, trip.planned_start, trip.planned_end, trip.name
		):
			blocking.append(
				_("Vehicle {0} is already booked on trip {1} at this time.").format(trip.vehicle, other)
			)

		docs = missing_or_expired_documents(trip.vehicle, on_date)
		if docs:
			msg = _("Vehicle documents: {0}.").format(", ".join(docs))
			(soft if setting_int("block_trips_when_expired") else warnings).append(msg)

		plan_status = frappe.db.get_value(
			"Maintenance Plan", {"vehicle": trip.vehicle, "is_active": 1}, "plan_status"
		)
		if plan_status == "Overdue":
			msg = _("Vehicle {0} has overdue preventive maintenance.").format(trip.vehicle)
			(soft if setting_int("block_trips_when_overdue") else warnings).append(msg)
		elif plan_status == "Due Soon":
			warnings.append(_("Vehicle {0} has a service due soon.").format(trip.vehicle))

	driver = (
		frappe.db.get_value(
			"Fleet Driver", trip.driver, ["status", "license_expiry", "full_name"], as_dict=True
		)
		if trip.driver
		else None
	)
	if driver:
		if driver.status != "Active":
			soft.append(_("Driver {0} is {1}.").format(driver.full_name, _(driver.status)))
		if driver.license_expiry and getdate(driver.license_expiry) < on_date:
			msg = _("Driver {0}'s licence expired on {1}.").format(
				driver.full_name, frappe.format(driver.license_expiry, "Date")
			)
			(soft if setting_int("block_trips_when_expired") else warnings).append(msg)
		for other in overlapping_trips(
			"driver", trip.driver, trip.planned_start, trip.planned_end, trip.name
		):
			blocking.append(
				_("Driver {0} is already on trip {1} at this time.").format(driver.full_name, other)
			)

	return {"blocking": blocking, "warnings": warnings}
