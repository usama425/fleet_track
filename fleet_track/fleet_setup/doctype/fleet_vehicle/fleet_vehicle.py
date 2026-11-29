# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate, nowdate

from fleet_track.utils.fleet import publish_vehicle_update
from fleet_track.utils.settings import setting_int

AUTO_STATUSES = ("On Trip", "In Maintenance")


def normalize_plate(plate: str) -> str:
	return re.sub(r"\s+", " ", (plate or "").strip().upper())


class FleetVehicle(Document):
	def autoname(self):
		self.license_plate = normalize_plate(self.license_plate)
		self.name = self.license_plate

	def validate(self):
		self.license_plate = normalize_plate(self.license_plate)
		if not self.vehicle_name:
			self.vehicle_name = f"{self.make} {self.model}".strip()
		self.validate_numbers()
		self.validate_status_change()
		if not flt(self.current_odometer):
			self.current_odometer = flt(self.initial_odometer)

	def validate_numbers(self):
		if self.model_year and not (1950 <= cint(self.model_year) <= getdate(nowdate()).year + 1):
			frappe.throw(_("Year {0} does not look right.").format(self.model_year))
		for field in (
			"initial_odometer",
			"tank_capacity",
			"target_efficiency",
			"payload_capacity",
			"acquisition_cost",
		):
			if flt(self.get(field)) < 0:
				frappe.throw(_("{0} cannot be negative.").format(_(self.meta.get_label(field))))

	def validate_status_change(self):
		if self.is_new():
			if self.status in AUTO_STATUSES:
				self.status = "Available"
			return
		before = self.get_doc_before_save()
		if not before or before.status == self.status:
			return
		if self.status in AUTO_STATUSES and not self.flags.from_fleet_engine:
			frappe.throw(
				_("{0} is set automatically from trips and service records.").format(
					frappe.bold(_(self.status))
				)
			)
		if before.status == "On Trip":
			trip = frappe.db.get_value("Fleet Trip", {"vehicle": self.name, "status": "In Progress"}, "name")
			if trip:
				frappe.throw(_("Vehicle is on trip {0}. Complete or cancel it first.").format(trip))
		if self.status == "Retired":
			open_trips = frappe.get_all(
				"Fleet Trip",
				filters={"vehicle": self.name, "status": ("in", ("Planned", "Dispatched", "In Progress"))},
				pluck="name",
			)
			if open_trips:
				frappe.throw(_("Reassign or cancel the open trips first: {0}").format(", ".join(open_trips)))

	def on_update(self):
		self.sync_driver_assignment()
		publish_vehicle_update(self.name)

	def after_insert(self):
		if setting_int("auto_create_maintenance_plan"):
			create_maintenance_plan(self.name, silent=True)

	def sync_driver_assignment(self):
		"""Keep Fleet Driver.assigned_vehicle and Fleet Vehicle.assigned_driver pointing at each other."""
		before = self.get_doc_before_save()
		previous = before.assigned_driver if before else None
		if previous == self.assigned_driver:
			return
		if previous and frappe.db.get_value("Fleet Driver", previous, "assigned_vehicle") == self.name:
			frappe.db.set_value("Fleet Driver", previous, "assigned_vehicle", None)
		if self.assigned_driver:
			old_vehicle = frappe.db.get_value("Fleet Driver", self.assigned_driver, "assigned_vehicle")
			if old_vehicle and old_vehicle != self.name:
				frappe.db.set_value(
					"Fleet Vehicle", old_vehicle, {"assigned_driver": None, "driver_name": None}
				)
			frappe.db.set_value("Fleet Driver", self.assigned_driver, "assigned_vehicle", self.name)

	def on_trash(self):
		frappe.db.set_value("Fleet Driver", {"assigned_vehicle": self.name}, "assigned_vehicle", None)
		for plan in frappe.get_all("Maintenance Plan", filters={"vehicle": self.name}, pluck="name"):
			frappe.delete_doc("Maintenance Plan", plan, ignore_permissions=True)


@frappe.whitelist()
def create_maintenance_plan(vehicle: str, silent: bool = False):
	"""Create a plan with every active Service Type that has an interval."""
	if not cint(silent):
		frappe.has_permission("Maintenance Plan", "create", throw=True)
	existing = frappe.db.get_value("Maintenance Plan", {"vehicle": vehicle}, "name")
	if existing:
		return existing
	service_types = frappe.get_all(
		"Service Type",
		filters={"is_active": 1},
		or_filters={"interval_distance": (">", 0), "interval_days": (">", 0)},
		fields=["name", "interval_distance", "interval_days"],
		order_by="interval_distance asc",
	)
	if not service_types:
		if not cint(silent):
			frappe.msgprint(_("Add at least one active Service Type with an interval first."))
		return None
	plan = frappe.new_doc("Maintenance Plan")
	plan.vehicle = vehicle
	for st in service_types:
		plan.append(
			"items",
			{
				"service_type": st.name,
				"interval_distance": st.interval_distance,
				"interval_days": st.interval_days,
			},
		)
	plan.insert(ignore_permissions=True)
	return plan.name


@frappe.whitelist()
def get_vehicle_summary(vehicle: str) -> dict:
	"""Small dashboard shown on the vehicle form."""
	frappe.has_permission("Fleet Vehicle", "read", vehicle, throw=True)
	from fleet_track.utils.dispatch import missing_or_expired_documents

	plan = frappe.db.get_value(
		"Maintenance Plan", {"vehicle": vehicle}, ["name", "plan_status"], as_dict=True
	)
	due_items = []
	if plan:
		due_items = frappe.get_all(
			"Maintenance Plan Item",
			filters={"parent": plan.name, "parenttype": "Maintenance Plan", "status": ("!=", "OK")},
			fields=["service_type", "status", "next_due_odometer", "next_due_date"],
		)
	return {
		"plan": plan,
		"due_items": due_items,
		"document_issues": missing_or_expired_documents(vehicle),
		"open_trip": frappe.db.get_value(
			"Fleet Trip",
			{"vehicle": vehicle, "status": ("in", ("Dispatched", "In Progress"))},
			["name", "status", "destination"],
			as_dict=True,
		),
		"open_incidents": frappe.db.count(
			"Fleet Incident", {"vehicle": vehicle, "status": ("in", ("Reported", "Under Review"))}
		),
		"fitted_tyres": frappe.db.count("Tyre", {"vehicle": vehicle, "status": "Fitted"}),
	}
