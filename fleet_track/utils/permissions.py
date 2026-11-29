"""Row-level permissions.

Drivers use the mobile driver app (a portal page). Every write from the app goes through
fleet_track.api, which checks ownership explicitly. These rules make sure that, even through the REST API,
a driver can only read their own trips, fuel logs, expenses, incidents and proofs of delivery, plus the
vehicle they drive and its documents.
"""

import frappe

STAFF_ROLES = {"System Manager", "Fleet Manager", "Dispatcher", "Fleet Mechanic"}


def _roles(user=None) -> set:
	return set(frappe.get_roles(user or frappe.session.user))


def is_staff(user=None) -> bool:
	user = user or frappe.session.user
	return user == "Administrator" or bool(_roles(user) & STAFF_ROLES)


def is_driver_only(user=None) -> bool:
	user = user or frappe.session.user
	return not is_staff(user) and "Driver" in _roles(user)


def has_app_permission() -> bool:
	return is_staff()


def get_driver_for_user(user=None) -> str | None:
	return frappe.db.get_value("Fleet Driver", {"user": user or frappe.session.user}, "name")


def get_driver_vehicles(driver: str | None) -> list[str]:
	"""The driver's assigned vehicle plus vehicles on their open trips."""
	if not driver:
		return []
	vehicles = set(
		frappe.get_all(
			"Fleet Trip",
			filters={"driver": driver, "status": ("in", ("Dispatched", "In Progress"))},
			pluck="vehicle",
		)
	)
	assigned = frappe.db.get_value("Fleet Driver", driver, "assigned_vehicle")
	if assigned:
		vehicles.add(assigned)
	return sorted(vehicles)


def _esc(value) -> str:
	return frappe.db.escape(value or "")


def _in(values) -> str:
	return "({})".format(", ".join(frappe.db.escape(v) for v in values)) if values else "('')"


def _driver_field_condition(doctype: str, user=None) -> str:
	user = user or frappe.session.user
	if not is_driver_only(user):
		return ""
	return f"`tab{doctype}`.`driver` = {_esc(get_driver_for_user(user))}"


def trip_query(user=None, doctype=None):
	return _driver_field_condition("Fleet Trip", user)


def fuel_log_query(user=None, doctype=None):
	return _driver_field_condition("Fuel Log", user)


def trip_expense_query(user=None, doctype=None):
	return _driver_field_condition("Trip Expense", user)


def delivery_proof_query(user=None, doctype=None):
	return _driver_field_condition("Delivery Proof", user)


def incident_query(user=None, doctype=None):
	return _driver_field_condition("Fleet Incident", user)


def location_log_query(user=None, doctype=None):
	return _driver_field_condition("Vehicle Location Log", user)


def driver_query(user=None, doctype=None):
	user = user or frappe.session.user
	if not is_driver_only(user):
		return ""
	return f"`tabFleet Driver`.`user` = {_esc(user)}"


def vehicle_query(user=None, doctype=None):
	user = user or frappe.session.user
	if not is_driver_only(user):
		return ""
	return f"`tabFleet Vehicle`.`name` in {_in(get_driver_vehicles(get_driver_for_user(user)))}"


def vehicle_document_query(user=None, doctype=None):
	user = user or frappe.session.user
	if not is_driver_only(user):
		return ""
	return f"`tabVehicle Document`.`vehicle` in {_in(get_driver_vehicles(get_driver_for_user(user)))}"


def has_driver_permission(doc, ptype=None, user=None):
	"""Documents with a ``driver`` field: a driver may read their own; writes go through the API."""
	user = user or frappe.session.user
	if not is_driver_only(user):
		return True
	return ptype in ("read", "print") and bool(doc.get("driver")) and doc.driver == get_driver_for_user(user)


def has_driver_record_permission(doc, ptype=None, user=None):
	user = user or frappe.session.user
	if not is_driver_only(user):
		return True
	return ptype in ("read", "print") and doc.user == user


def has_vehicle_permission(doc, ptype=None, user=None):
	user = user or frappe.session.user
	if not is_driver_only(user):
		return True
	return ptype in ("read", "print") and doc.name in get_driver_vehicles(get_driver_for_user(user))


def has_vehicle_document_permission(doc, ptype=None, user=None):
	user = user or frappe.session.user
	if not is_driver_only(user):
		return True
	return ptype in ("read", "print") and doc.vehicle in get_driver_vehicles(get_driver_for_user(user))


def unlink_user_on_delete(doc, method=None):
	frappe.db.set_value("Fleet Driver", {"user": doc.name}, "user", None)
