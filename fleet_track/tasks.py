"""Scheduled jobs. Each record is processed and committed on its own so one bad record never stops the run."""

import frappe
from frappe import _
from frappe.utils import add_days, getdate, now_datetime, nowdate

from fleet_track.utils.calculations import expiry_status, should_alert
from fleet_track.utils.notify import notify_driver, notify_managers
from fleet_track.utils.settings import setting, setting_int


def _run_safely(title, fn, *args):
	try:
		fn(*args)
		frappe.db.commit()
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title=f"FleetTrack: {title}")


# ---------------------------------------------------------------- hourly
def flag_delayed_trips():
	"""Trips still running (or not started) after their planned end are flagged and the dispatcher told once."""
	now = now_datetime()
	trips = frappe.get_all(
		"Fleet Trip",
		filters={"status": ("in", ("Dispatched", "In Progress")), "planned_end": ("<", now), "is_delayed": 0},
		fields=["name", "vehicle", "driver_name", "destination", "status", "planned_end"],
	)
	for trip in trips:
		_run_safely("flag delayed trip", _flag_delayed, trip)


def _flag_delayed(trip):
	frappe.db.set_value("Fleet Trip", trip.name, "is_delayed", 1, update_modified=False)
	notify_managers(
		_("Trip {0} is running late").format(trip.name),
		_("{0} ({1}) to {2} was due by {3} and is still {4}.").format(
			trip.vehicle,
			trip.driver_name,
			trip.destination,
			frappe.format(trip.planned_end, "Datetime"),
			_(trip.status),
		),
		"Fleet Trip",
		trip.name,
	)


# ---------------------------------------------------------------- daily
def refresh_maintenance_plans():
	for name in frappe.get_all("Maintenance Plan", filters={"is_active": 1}, pluck="name"):
		_run_safely("maintenance plan", _refresh_plan, name)
	for name in frappe.get_all("Tyre", filters={"status": "Fitted"}, pluck="name"):
		_run_safely("tyre wear", _refresh_tyre, name)


def _refresh_plan(name):
	plan = frappe.get_doc("Maintenance Plan", name)
	plan.save_status()
	due = [i for i in plan.items if i.status != "OK"]
	if not due or (plan.last_alert_on and getdate(plan.last_alert_on) == getdate(nowdate())):
		return
	# Alert when something is overdue (daily is fine), or weekly while services are only due soon
	if (
		plan.plan_status == "Due Soon"
		and plan.last_alert_on
		and getdate(plan.last_alert_on) > getdate(add_days(nowdate(), -7))
	):
		return
	lines = "".join(
		"<li>{}: <b>{}</b> (due at {} / {})</li>".format(
			i.service_type,
			_(i.status),
			frappe.format(i.next_due_odometer, "Float") if i.next_due_odometer else "-",
			frappe.format(i.next_due_date, "Date") if i.next_due_date else "-",
		)
		for i in due
	)
	notify_managers(
		_("Service {0} for {1}").format(_(plan.plan_status).lower(), plan.vehicle),
		_("Odometer {0}.<ul>{1}</ul>").format(frappe.format(plan.current_odometer, "Float"), lines),
		"Maintenance Plan",
		plan.name,
	)
	plan.db_set("last_alert_on", nowdate(), update_modified=False)


def _refresh_tyre(name):
	tyre = frappe.get_doc("Tyre", name)
	tyre.update_wear()
	tyre.db_set(
		{"wear_percent": tyre.wear_percent, "cost_per_distance": tyre.cost_per_distance},
		update_modified=False,
	)


def refresh_compliance():
	"""Update vehicle document and driver licence statuses and send expiry reminders."""
	from fleet_track.fleet_compliance.doctype.vehicle_document.vehicle_document import alert_days_for

	today = nowdate()
	docs = frappe.get_all(
		"Vehicle Document",
		filters={"status": ("!=", "Renewed")},
		fields=[
			"name",
			"vehicle",
			"document_type",
			"document_number",
			"expiry_date",
			"status",
			"alert_sent_on",
		],
	)
	for doc in docs:
		_run_safely("vehicle document", _refresh_document, doc, alert_days_for(doc.document_type), today)

	alert_days = setting_int("expiry_alert_days", 30)
	drivers = frappe.get_all(
		"Fleet Driver",
		filters={"status": ("!=", "Inactive")},
		fields=[
			"name",
			"full_name",
			"license_number",
			"license_expiry",
			"license_status",
			"license_alert_sent_on",
		],
	)
	for driver in drivers:
		_run_safely("driver licence", _refresh_licence, driver, alert_days, today)


def _refresh_document(doc, alert_days, today):
	status, days_left = expiry_status(doc.expiry_date, today, alert_days)
	values = {"days_to_expiry": days_left}
	if status != doc.status:
		values["status"] = status
	alert = should_alert(doc.expiry_date, today, alert_days, doc.alert_sent_on)
	if alert:
		values["alert_sent_on"] = today
	frappe.db.set_value("Vehicle Document", doc.name, values, update_modified=False)
	if alert:
		when = (
			_("expired {0} days ago").format(-days_left)
			if days_left < 0
			else _("expires today")
			if days_left == 0
			else _("expires in {0} days").format(days_left)
		)
		notify_managers(
			_("{0} for {1} {2}").format(_(doc.document_type), doc.vehicle, when),
			_("{0} {1} for vehicle {2} {3} ({4}). Renew it to keep the vehicle on the road.").format(
				_(doc.document_type),
				doc.document_number,
				doc.vehicle,
				when,
				frappe.format(doc.expiry_date, "Date"),
			),
			"Vehicle Document",
			doc.name,
		)


def _refresh_licence(driver, alert_days, today):
	status, days_left = expiry_status(driver.license_expiry, today, alert_days)
	values = {}
	if status != driver.license_status:
		values["license_status"] = status
	alert = should_alert(driver.license_expiry, today, alert_days, driver.license_alert_sent_on)
	if alert:
		values["license_alert_sent_on"] = today
	if values:
		frappe.db.set_value("Fleet Driver", driver.name, values, update_modified=False)
	if alert:
		when = _("expired") if days_left < 0 else _("expires in {0} days").format(days_left)
		subject = _("Driving licence of {0} {1}").format(driver.full_name, when)
		message = _("Licence {0} {1} ({2}).").format(
			driver.license_number, when, frappe.format(driver.license_expiry, "Date")
		)
		notify_managers(subject, message, "Fleet Driver", driver.name)
		notify_driver(driver.name, subject, message, "Fleet Driver", driver.name)


def update_driver_scores():
	from fleet_track.utils.fleet import update_driver_stats

	for name in frappe.get_all("Fleet Driver", filters={"status": ("!=", "Inactive")}, pluck="name"):
		_run_safely("driver score", update_driver_stats, name)


def purge_location_history():
	days = setting_int("location_retention_days", 90)
	if days <= 0:
		return
	cutoff = add_days(nowdate(), -days)
	frappe.db.delete("Vehicle Location Log", {"recorded_on": ("<", cutoff)})
	frappe.db.commit()


# ---------------------------------------------------------------- weekly
def send_weekly_digest():
	recipient = setting("fleet_manager_email")
	if not recipient:
		return
	since = add_days(nowdate(), -7)
	stats = {
		"trips": frappe.db.count("Fleet Trip", {"status": "Completed", "actual_end": (">=", since)}),
		"delayed": frappe.db.count(
			"Fleet Trip", {"status": "Completed", "actual_end": (">=", since), "is_delayed": 1}
		),
		"distance": frappe.db.sql(
			"select coalesce(sum(distance), 0) from `tabFleet Trip` where status = 'Completed' and actual_end >= %s",
			since,
		)[0][0],
		"fuel_cost": frappe.db.sql(
			"select coalesce(sum(total_amount), 0) from `tabFuel Log` where fill_datetime >= %s", since
		)[0][0],
		"fuel_flags": frappe.db.count("Fuel Log", {"fill_datetime": (">=", since), "is_anomaly": 1}),
		"maintenance_cost": frappe.db.sql(
			"select coalesce(sum(total_cost), 0) from `tabService Record` where docstatus = 1 and service_date >= %s",
			since,
		)[0][0],
		"incidents": frappe.db.count("Fleet Incident", {"incident_datetime": (">=", since)}),
		"overdue_services": frappe.db.count("Maintenance Plan", {"plan_status": "Overdue", "is_active": 1}),
		"expiring_documents": frappe.db.count(
			"Vehicle Document", {"status": ("in", ("Expiring Soon", "Expired"))}
		),
		"pending_expenses": frappe.db.count("Trip Expense", {"status": "Pending"}),
	}
	_send_digest(recipient, stats)


def _send_digest(recipient, stats):
	from fleet_track.utils.notify import can_send_email
	from fleet_track.utils.settings import distance_unit

	if not can_send_email():
		return
	try:
		frappe.sendmail(
			recipients=[recipient],
			subject=_("FleetTrack weekly summary"),
			template="fleet_weekly_digest",
			args={"stats": stats, "unit": distance_unit(), "link": frappe.utils.get_url("/desk/fleettrack")},
		)
	except Exception:
		frappe.log_error(title="FleetTrack: weekly digest failed")
