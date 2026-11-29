"""Endpoints for the FleetTrack driver app (/driver) and the desk Fleet Map.

Drivers are website users with read-only permissions. Every write below first resolves the logged-in
user's Fleet Driver record and checks that the trip / vehicle belongs to them, then saves with
ignore_permissions. Desk users go through normal DocType permissions.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, get_datetime, now_datetime, time_diff_in_seconds

from fleet_track.utils.driver_app import get_session_driver
from fleet_track.utils.settings import get_settings

MIN_PING_SECONDS = 10
TRIP_LIST_FIELDS = [
	"name",
	"title",
	"status",
	"trip_type",
	"vehicle",
	"origin",
	"destination",
	"planned_start",
	"planned_end",
	"actual_start",
	"actual_end",
	"distance",
	"is_delayed",
	"customer_name",
]


# ---------------------------------------------------------------- helpers
def _driver_trip(trip: str):
	driver = get_session_driver()
	doc = frappe.get_doc("Fleet Trip", trip)
	if doc.driver != driver:
		frappe.throw(_("This trip is not assigned to you."), frappe.PermissionError)
	doc.flags.ignore_permissions = True
	return doc


def _options(doctype: str, fieldname: str) -> list[str]:
	options = frappe.get_meta(doctype).get_options(fieldname) or ""
	return [o for o in options.split("\n") if o]


def _attach(file_url: str | None, doctype: str, name: str, fieldname: str):
	"""Link a file the driver uploaded (via /api/method/upload_file) to the record it belongs to."""
	if not file_url:
		return None
	file_name = frappe.db.get_value("File", {"file_url": file_url, "owner": frappe.session.user}, "name")
	if not file_name:
		frappe.throw(_("Uploaded file not found. Please upload it again."))
	frappe.db.set_value(
		"File",
		file_name,
		{"attached_to_doctype": doctype, "attached_to_name": name, "attached_to_field": fieldname},
	)
	return file_url


def _require(value, label):
	if value in (None, "") or (isinstance(value, str) and not value.strip()):
		frappe.throw(_("{0} is required.").format(_(label)))
	return value


# ---------------------------------------------------------------- driver app: read
@frappe.whitelist()
def get_driver_context() -> dict:
	"""Everything the driver app needs on start-up."""
	from fleet_track.utils.dispatch import missing_or_expired_documents

	driver_name = get_session_driver()
	driver = frappe.db.get_value(
		"Fleet Driver",
		driver_name,
		[
			"name",
			"full_name",
			"image",
			"mobile_no",
			"license_number",
			"license_expiry",
			"license_status",
			"assigned_vehicle",
			"safety_score",
			"total_trips",
			"total_distance",
			"on_time_percent",
		],
		as_dict=True,
	)
	vehicle = None
	if driver.assigned_vehicle:
		vehicle = frappe.db.get_value(
			"Fleet Vehicle",
			driver.assigned_vehicle,
			[
				"name",
				"vehicle_name",
				"make",
				"model",
				"status",
				"current_odometer",
				"fuel_type",
				"tank_capacity",
				"image",
			],
			as_dict=True,
		)
		vehicle["documents"] = frappe.get_all(
			"Vehicle Document",
			filters={"vehicle": driver.assigned_vehicle, "status": ("!=", "Renewed")},
			fields=["document_type", "document_number", "expiry_date", "status"],
			order_by="expiry_date asc",
		)
		vehicle["document_issues"] = missing_or_expired_documents(driver.assigned_vehicle)
	settings = get_settings()
	return {
		"driver": driver,
		"vehicle": vehicle,
		"active_trip": frappe.db.get_value(
			"Fleet Trip", {"driver": driver_name, "status": "In Progress"}, "name"
		),
		"settings": {
			"distance_unit": settings.distance_unit or "km",
			"fuel_unit": settings.fuel_unit or "Litre",
			"currency": settings.currency,
			"require_signature": cint(settings.require_signature),
			"require_photo": cint(settings.require_photo),
			"location_ping_seconds": cint(settings.location_ping_seconds) or 60,
		},
		"options": {
			"expense_types": _options("Trip Expense", "expense_type"),
			"incident_types": _options("Fleet Incident", "incident_type"),
			"severities": _options("Fleet Incident", "severity"),
			"failure_reasons": _options("Delivery Proof", "failure_reason"),
			"payment_methods": _options("Fuel Log", "payment_method"),
		},
	}


@frappe.whitelist()
def get_my_trips(scope: str = "active") -> list[dict]:
	driver = get_session_driver()
	filters = {"driver": driver}
	order_by = "planned_start asc"
	limit = 50
	if scope == "active":
		filters["status"] = ("in", ("Dispatched", "In Progress"))
	elif scope == "upcoming":
		filters["status"] = "Planned"
	else:
		filters["status"] = ("in", ("Completed", "Cancelled"))
		order_by = "planned_start desc"
		limit = 30
	trips = frappe.get_all(
		"Fleet Trip", filters=filters, fields=TRIP_LIST_FIELDS, order_by=order_by, limit=limit
	)
	for trip in trips:
		stops = frappe.get_all(
			"Fleet Trip Stop", filters={"parent": trip.name, "parenttype": "Fleet Trip"}, pluck="status"
		)
		trip["stop_count"] = len(stops)
		trip["stops_done"] = sum(1 for s in stops if s in ("Completed", "Failed", "Skipped"))
	return trips


@frappe.whitelist()
def get_trip(trip: str) -> dict:
	doc = _driver_trip(trip)
	data = doc.as_dict()
	data["expenses"] = frappe.get_all(
		"Trip Expense",
		filters={"trip": trip},
		fields=["name", "expense_type", "amount", "status", "expense_date"],
		order_by="creation desc",
	)
	data["fuel_logs"] = frappe.get_all(
		"Fuel Log",
		filters={"trip": trip},
		fields=["name", "fill_datetime", "quantity", "total_amount", "odometer"],
		order_by="fill_datetime desc",
	)
	data["vehicle_odometer"] = frappe.db.get_value("Fleet Vehicle", doc.vehicle, "current_odometer")
	return data


# ---------------------------------------------------------------- driver app: trip actions
@frappe.whitelist(methods=["POST"])
def start_trip(trip: str, odometer, latitude=None, longitude=None):
	doc = _driver_trip(trip)
	doc.start(_require(odometer, "Start Odometer"), latitude, longitude)
	return get_trip(trip)


@frappe.whitelist(methods=["POST"])
def arrive_at_stop(trip: str, stop: str):
	doc = _driver_trip(trip)
	doc.arrive(stop)
	return get_trip(trip)


@frappe.whitelist(methods=["POST"])
def submit_delivery(
	trip: str,
	stop: str,
	status: str = "Delivered",
	recipient_name=None,
	recipient_phone=None,
	failure_reason=None,
	notes=None,
	signature=None,
	photo=None,
	latitude=None,
	longitude=None,
):
	doc = _driver_trip(trip)
	if doc.status != "In Progress":
		frappe.throw(_("Start the trip before recording deliveries."))
	if status not in ("Delivered", "Partially Delivered", "Failed"):
		frappe.throw(_("Invalid delivery outcome."))
	if signature and not str(signature).startswith("data:image/"):
		frappe.throw(_("Invalid signature."))
	proof = frappe.get_doc(
		{
			"doctype": "Delivery Proof",
			"trip": trip,
			"stop_row": stop,
			"status": status,
			"recipient_name": recipient_name,
			"recipient_phone": recipient_phone,
			"failure_reason": failure_reason,
			"notes": notes,
			"signature": signature,
			"latitude": flt(latitude, 6) or None,
			"longitude": flt(longitude, 6) or None,
			"delivered_on": now_datetime(),
		}
	)
	if photo:
		proof.photo = photo
	proof.insert(ignore_permissions=True)
	_attach(photo, "Delivery Proof", proof.name, "photo")
	return get_trip(trip)


@frappe.whitelist(methods=["POST"])
def complete_trip(trip: str, odometer, notes=None, skip_pending=0):
	doc = _driver_trip(trip)
	doc.complete(_require(odometer, "End Odometer"), notes, cint(skip_pending))
	return get_trip(trip)


# ---------------------------------------------------------------- driver app: logs
@frappe.whitelist(methods=["POST"])
def log_fuel(
	odometer,
	quantity,
	price_per_unit,
	trip=None,
	vehicle=None,
	full_tank=1,
	station=None,
	payment_method=None,
	receipt=None,
):
	driver = get_session_driver()
	if trip:
		vehicle = _driver_trip(trip).vehicle
	else:
		from fleet_track.utils.permissions import get_driver_vehicles

		vehicle = vehicle or frappe.db.get_value("Fleet Driver", driver, "assigned_vehicle")
		if not vehicle or vehicle not in get_driver_vehicles(driver):
			frappe.throw(_("Select a trip or ask your manager to assign you a vehicle."))
	log = frappe.get_doc(
		{
			"doctype": "Fuel Log",
			"vehicle": vehicle,
			"driver": driver,
			"trip": trip,
			"fill_datetime": now_datetime(),
			"odometer": flt(_require(odometer, "Odometer")),
			"quantity": flt(_require(quantity, "Quantity")),
			"price_per_unit": flt(_require(price_per_unit, "Price per Unit")),
			"full_tank": cint(full_tank),
			"station": station,
			"payment_method": payment_method or "Fuel Card",
			"receipt": receipt,
		}
	).insert(ignore_permissions=True)
	_attach(receipt, "Fuel Log", log.name, "receipt")
	return {
		"name": log.name,
		"efficiency": log.efficiency,
		"is_anomaly": log.is_anomaly,
		"total_amount": log.total_amount,
	}


@frappe.whitelist(methods=["POST"])
def add_expense(trip: str, expense_type: str, amount, description=None, receipt=None, paid_by_driver=1):
	doc = _driver_trip(trip)
	if doc.status == "Cancelled":
		frappe.throw(_("This trip was cancelled."))
	expense = frappe.get_doc(
		{
			"doctype": "Trip Expense",
			"trip": trip,
			"expense_type": _require(expense_type, "Expense Type"),
			"amount": flt(_require(amount, "Amount")),
			"description": description,
			"receipt": receipt,
			"paid_by_driver": cint(paid_by_driver),
			"expense_date": frappe.utils.nowdate(),
		}
	).insert(ignore_permissions=True)
	_attach(receipt, "Trip Expense", expense.name, "receipt")
	return {"name": expense.name, "status": expense.status}


@frappe.whitelist(methods=["POST"])
def report_incident(
	incident_type: str,
	description: str,
	severity: str = "Minor",
	trip=None,
	location=None,
	latitude=None,
	longitude=None,
	vehicle_drivable=1,
	injuries=0,
	photo=None,
):
	driver = get_session_driver()
	if trip:
		vehicle = _driver_trip(trip).vehicle
	else:
		vehicle = frappe.db.get_value("Fleet Driver", driver, "assigned_vehicle")
		if not vehicle:
			frappe.throw(_("Select the trip this happened on."))
	incident = frappe.get_doc(
		{
			"doctype": "Fleet Incident",
			"incident_type": _require(incident_type, "Incident Type"),
			"severity": severity,
			"incident_datetime": now_datetime(),
			"vehicle": vehicle,
			"driver": driver,
			"trip": trip,
			"location": location,
			"latitude": flt(latitude, 6) or None,
			"longitude": flt(longitude, 6) or None,
			"description": frappe.utils.escape_html(_require(description, "Description")),
			"vehicle_drivable": cint(vehicle_drivable),
			"injuries": cint(injuries),
			"photo": photo,
		}
	).insert(ignore_permissions=True)
	_attach(photo, "Fleet Incident", incident.name, "photo")
	return {"name": incident.name}


@frappe.whitelist(methods=["POST"])
def post_location(latitude, longitude, speed=None, accuracy=None, trip=None):
	"""GPS ping from the driver app while a trip is in progress."""
	from fleet_track.fleet_operations.doctype.fleet_trip.fleet_trip import log_location

	driver = get_session_driver()
	trip = trip or frappe.db.get_value("Fleet Trip", {"driver": driver, "status": "In Progress"}, "name")
	if not trip:
		return {"logged": False, "reason": "no_active_trip"}
	doc = _driver_trip(trip)
	if doc.status != "In Progress":
		return {"logged": False, "reason": "trip_not_in_progress"}
	last = frappe.db.get_value("Fleet Vehicle", doc.vehicle, "last_location_on")
	if last and time_diff_in_seconds(now_datetime(), get_datetime(last)) < MIN_PING_SECONDS:
		return {"logged": False, "reason": "too_soon"}
	name = log_location(doc, latitude, longitude, speed, accuracy)
	return {"logged": bool(name)}


# ---------------------------------------------------------------- desk: fleet map
@frappe.whitelist()
def get_fleet_map_data(status: str | None = None, vehicle_type: str | None = None) -> dict:
	frappe.has_permission("Fleet Vehicle", "read", throw=True)
	filters = {"status": ("!=", "Retired")}
	if status:
		filters["status"] = status
	if vehicle_type:
		filters["vehicle_type"] = vehicle_type
	vehicles = frappe.get_list(
		"Fleet Vehicle",
		filters=filters,
		fields=[
			"name",
			"vehicle_name",
			"vehicle_type",
			"status",
			"driver_name",
			"current_odometer",
			"last_latitude",
			"last_longitude",
			"last_location_on",
			"last_speed",
		],
		order_by="name asc",
		limit_page_length=0,
	)
	trips = {
		t.vehicle: t
		for t in frappe.get_list(
			"Fleet Trip",
			filters={"status": "In Progress"},
			fields=["name", "vehicle", "destination", "planned_end", "is_delayed"],
			limit_page_length=0,
		)
	}
	counts = {}
	for v in vehicles:
		v["trip"] = trips.get(v.name)
		counts[v.status] = counts.get(v.status, 0) + 1
	return {"vehicles": vehicles, "counts": counts}
