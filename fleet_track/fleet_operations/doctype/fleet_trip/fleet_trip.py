# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, get_datetime, now_datetime

from fleet_track.utils import odometer
from fleet_track.utils.calculations import hours_between, trip_distance
from fleet_track.utils.dispatch import check_trip
from fleet_track.utils.fleet import refresh_vehicle_status, update_driver_stats, update_vehicle_stats
from fleet_track.utils.notify import notify_driver

OPEN = ("Planned", "Dispatched", "In Progress")
STOP_DONE = ("Completed", "Failed", "Skipped")


class FleetTrip(Document):
	def validate(self):
		self.title = f"{self.vehicle} → {self.destination}" if self.destination else self.vehicle
		if get_datetime(self.planned_end) <= get_datetime(self.planned_start):
			frappe.throw(_("Planned End must be after Planned Start."))
		if flt(self.cargo_weight) < 0 or flt(self.trip_charge) < 0:
			frappe.throw(_("Cargo weight and trip charge cannot be negative."))
		self.validate_locked_fields()
		self.validate_stops()
		self.validate_assignment()
		self.set_progress_values()
		self.calculate_costs()

	def validate_locked_fields(self):
		"""Once a trip is moving, the vehicle and driver cannot be swapped."""
		before = self.get_doc_before_save()
		if not before:
			return
		if before.status in ("In Progress", "Completed", "Cancelled"):
			for field in ("vehicle", "driver"):
				if before.get(field) != self.get(field):
					frappe.throw(
						_("{0} cannot be changed once the trip is {1}.").format(
							_(self.meta.get_label(field)), _(before.status)
						)
					)

	def validate_stops(self):
		for stop in self.stops:
			if stop.planned_arrival and not (
				get_datetime(self.planned_start)
				<= get_datetime(stop.planned_arrival)
				<= get_datetime(self.planned_end)
			):
				frappe.msgprint(
					_("Row {0}: planned arrival at {1} is outside the trip window.").format(
						stop.idx, stop.stop_name
					),
					indicator="orange",
					alert=True,
				)

	def validate_assignment(self):
		if self.status not in ("Planned", "Dispatched"):
			return
		result = check_trip(self, strict=self.status == "Dispatched")
		if result["blocking"]:
			frappe.throw("<br>".join(result["blocking"]), title=_("Cannot Schedule Trip"))
		if result["warnings"] and not self.flags.silent:
			frappe.msgprint("<br>".join(result["warnings"]), title=_("Please Check"), indicator="orange")

	def set_progress_values(self):
		if (
			flt(self.end_odometer)
			and flt(self.start_odometer)
			and flt(self.end_odometer) < flt(self.start_odometer)
		):
			frappe.throw(_("End Odometer cannot be lower than Start Odometer."))
		self.distance = trip_distance(self.start_odometer, self.end_odometer)
		self.duration_hours = flt(hours_between(self.actual_start, self.actual_end), 2)
		if self.status == "Completed" and self.actual_end:
			self.is_delayed = int(get_datetime(self.actual_end) > get_datetime(self.planned_end))

	def calculate_costs(self):
		if not self.is_new():
			self.update(trip_cost_values(self.name, self.trip_charge))

	def on_update(self):
		before = self.get_doc_before_save()
		if not before or before.status != self.status:
			refresh_vehicle_status(self.vehicle)
		if before and before.vehicle != self.vehicle:
			refresh_vehicle_status(before.vehicle)

	def on_trash(self):
		if self.status not in ("Planned", "Cancelled"):
			frappe.throw(_("Only planned or cancelled trips can be deleted. Cancel the trip instead."))
		frappe.db.delete("Vehicle Location Log", {"trip": self.name})

	# ------------------------------------------------------------ lifecycle (shared by desk and driver app)
	def dispatch(self):
		self._expect("Planned")
		self.status = "Dispatched"
		self.save()
		notify_driver(
			self.driver,
			_("New trip {0}: {1} to {2}").format(self.name, self.origin, self.destination),
			_("Starts {0}. Vehicle {1}. {2}").format(
				frappe.format(self.planned_start, "Datetime"), self.vehicle, self.dispatch_notes or ""
			),
			self.doctype,
			self.name,
		)

	def start(self, start_odometer, latitude=None, longitude=None):
		self._expect("Planned", "Dispatched")
		started = now_datetime()
		check = check_trip(self, strict=True)
		for field in ("vehicle", "driver"):
			busy = frappe.db.get_value(
				"Fleet Trip",
				{field: self.get(field), "status": "In Progress", "name": ("!=", self.name)},
				"name",
			)
			if busy:
				check["blocking"].append(
					_("{0} is still on trip {1}.").format(_(self.meta.get_label(field)), busy)
				)
		if check["blocking"]:
			frappe.throw("<br>".join(check["blocking"]), title=_("Cannot Start Trip"))
		odometer.validate_reading(
			self.vehicle, start_odometer, started, "Fleet Trip", self.name, _("Start Odometer")
		)
		self.status = "In Progress"
		self.actual_start = started
		self.start_odometer = flt(start_odometer)
		self.flags.silent = True
		self.save()
		odometer.record_reading(self.vehicle, self.start_odometer, started)
		if latitude and longitude:
			log_location(self, latitude, longitude)

	def arrive(self, stop_row: str):
		self._expect("In Progress")
		stop = self._stop(stop_row)
		if stop.status == "Pending":
			stop.status = "Arrived"
			stop.actual_arrival = now_datetime()
			self.save()
		return stop

	def complete(self, end_odometer, notes=None, skip_pending: bool = False):
		self._expect("In Progress")
		ended = now_datetime()
		pending = [s for s in self.stops if s.status not in STOP_DONE]
		if pending and not cint(skip_pending):
			frappe.throw(
				_("These stops are not finished yet: {0}").format(", ".join(s.stop_name for s in pending)),
				title=_("Stops Pending"),
			)
		for stop in pending:
			stop.status = "Skipped"
			stop.completed_on = ended
		if flt(end_odometer) < flt(self.start_odometer):
			frappe.throw(
				_("End Odometer cannot be lower than the Start Odometer {0}.").format(self.start_odometer)
			)
		odometer.validate_reading(
			self.vehicle, end_odometer, ended, "Fleet Trip", self.name, _("End Odometer")
		)
		self.status = "Completed"
		self.actual_end = ended
		self.end_odometer = flt(end_odometer)
		if notes:
			self.completion_notes = notes
		self.save()
		odometer.record_reading(self.vehicle, self.end_odometer, ended)
		update_vehicle_stats(self.vehicle)
		update_driver_stats(self.driver)

	def cancel_trip(self, reason: str):
		self._expect(*OPEN)
		if not (reason or "").strip():
			frappe.throw(_("Please give a reason for cancelling."))
		if self.status == "In Progress" and not frappe.has_permission(self.doctype, "write", self.name):
			frappe.throw(
				_("A trip in progress can only be cancelled by the dispatcher."), frappe.PermissionError
			)
		self.status = "Cancelled"
		self.cancellation_reason = reason
		self.save()

	def mark_stop_done(self, stop_row: str, outcome: str, delivery_proof: str | None = None):
		stop = self._stop(stop_row)
		stop.status = "Completed" if outcome in ("Delivered", "Partially Delivered") else "Failed"
		stop.actual_arrival = stop.actual_arrival or now_datetime()
		stop.completed_on = now_datetime()
		if delivery_proof:
			stop.delivery_proof = delivery_proof
		self.flags.silent = True
		self.save()

	def _expect(self, *statuses):
		if self.status not in statuses:
			frappe.throw(
				_("Trip {0} is {1}. This action needs it to be {2}.").format(
					self.name, _(self.status), " / ".join(_(s) for s in statuses)
				),
				title=_("Not Allowed"),
			)

	def _stop(self, stop_row: str):
		for stop in self.stops:
			if stop.name == stop_row:
				return stop
		frappe.throw(_("Stop not found on trip {0}.").format(self.name))

	# ------------------------------------------------------------ desk buttons
	@frappe.whitelist()
	def dispatch_trip(self):
		self.check_permission("write")
		self.dispatch()

	@frappe.whitelist()
	def start_trip(self, start_odometer):
		self.check_permission("write")
		self.start(start_odometer)

	@frappe.whitelist()
	def complete_trip(self, end_odometer, notes=None, skip_pending=0):
		self.check_permission("write")
		self.complete(end_odometer, notes, skip_pending)

	@frappe.whitelist()
	def cancel_with_reason(self, reason):
		self.check_permission("write")
		self.cancel_trip(reason)

	@frappe.whitelist()
	def get_readiness(self):
		self.check_permission("read")
		return check_trip(self, strict=True)


def trip_cost_values(trip: str, trip_charge=0) -> dict:
	fuel = frappe.db.sql(
		"select coalesce(sum(quantity), 0), coalesce(sum(total_amount), 0) from `tabFuel Log` where trip = %s",
		trip,
	)[0]
	expenses = frappe.db.sql(
		"""select coalesce(sum(amount), 0) from `tabTrip Expense`
		where trip = %s and status in ('Approved', 'Reimbursed')""",
		trip,
	)[0][0]
	total_cost = flt(fuel[1]) + flt(expenses)
	return {
		"fuel_quantity": flt(fuel[0]),
		"fuel_cost": flt(fuel[1]),
		"expense_total": flt(expenses),
		"total_cost": total_cost,
		"profit": flt(trip_charge) - total_cost,
	}


def refresh_trip_costs(trip: str | None):
	"""Called when a fuel log or expense linked to the trip changes."""
	if not trip or not frappe.db.exists("Fleet Trip", trip):
		return
	charge = frappe.db.get_value("Fleet Trip", trip, "trip_charge")
	frappe.db.set_value("Fleet Trip", trip, trip_cost_values(trip, charge), update_modified=False)


def log_location(trip, latitude, longitude, speed=None, accuracy=None, source="Driver App"):
	"""Store a GPS point and move the vehicle's last known position."""
	from fleet_track.utils.fleet import publish_vehicle_update

	latitude, longitude = flt(latitude, 6), flt(longitude, 6)
	if not (-90 <= latitude <= 90 and -180 <= longitude <= 180) or (latitude == 0 and longitude == 0):
		return None
	recorded = now_datetime()
	log = frappe.get_doc(
		{
			"doctype": "Vehicle Location Log",
			"vehicle": trip.vehicle,
			"trip": trip.name,
			"driver": trip.driver,
			"recorded_on": recorded,
			"latitude": latitude,
			"longitude": longitude,
			"speed": flt(speed, 1) if speed is not None else None,
			"accuracy": flt(accuracy, 1) if accuracy is not None else None,
			"source": source,
		}
	).insert(ignore_permissions=True)
	frappe.db.set_value(
		"Fleet Vehicle",
		trip.vehicle,
		{
			"last_latitude": latitude,
			"last_longitude": longitude,
			"last_location_on": recorded,
			"last_speed": flt(speed, 1) if speed is not None else 0,
		},
		update_modified=False,
	)
	publish_vehicle_update(trip.vehicle)
	return log.name


@frappe.whitelist()
def get_trip_route(trip: str) -> dict:
	"""GPS breadcrumbs and stops for drawing a trip on the map."""
	frappe.has_permission("Fleet Trip", "read", trip, throw=True)
	doc = frappe.get_doc("Fleet Trip", trip)
	points = frappe.get_all(
		"Vehicle Location Log",
		filters={"trip": trip},
		fields=["latitude", "longitude", "recorded_on", "speed"],
		order_by="recorded_on asc",
		limit=5000,
	)
	stops = [
		{"name": s.stop_name, "status": s.status, "lat": s.latitude, "lng": s.longitude, "type": s.stop_type}
		for s in doc.stops
		if s.latitude and s.longitude
	]
	return {"points": points, "stops": stops, "status": doc.status, "vehicle": doc.vehicle}
