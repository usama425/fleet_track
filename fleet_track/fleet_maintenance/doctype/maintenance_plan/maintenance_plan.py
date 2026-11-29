# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate, nowdate

from fleet_track.utils.calculations import next_due, service_status, worst_status
from fleet_track.utils.settings import setting_float, setting_int


class MaintenancePlan(Document):
	def validate(self):
		seen = set()
		for item in self.items:
			if item.service_type in seen:
				frappe.throw(_("Row {0}: {1} is listed twice.").format(item.idx, item.service_type))
			seen.add(item.service_type)
			if not (flt(item.interval_distance) > 0 or (item.interval_days or 0) > 0):
				frappe.throw(
					_("Row {0}: set a distance or a day interval for {1}.").format(
						item.idx, item.service_type
					)
				)
		self.refresh_status()

	def refresh_status(self):
		"""Recalculate next due odometer / date and status of every service."""
		vehicle = frappe.db.get_value(
			"Fleet Vehicle",
			self.vehicle,
			["current_odometer", "initial_odometer", "acquisition_date", "creation"],
			as_dict=True,
		)
		if not vehicle:
			return
		self.current_odometer = flt(vehicle.current_odometer)
		soon_distance, soon_days = setting_float("due_soon_distance", 500), setting_int("due_soon_days", 7)
		baseline_date = vehicle.acquisition_date or getdate(vehicle.creation)
		statuses = []
		for item in self.items:
			item.next_due_odometer, item.next_due_date = next_due(
				item.interval_distance,
				item.interval_days,
				item.last_service_odometer,
				item.last_service_date,
				baseline_odometer=flt(vehicle.initial_odometer),
				baseline_date=baseline_date,
			)
			item.status = service_status(
				item.next_due_odometer,
				item.next_due_date,
				flt(vehicle.current_odometer),
				nowdate(),
				soon_distance,
				soon_days,
			)
			statuses.append(item.status)
		self.plan_status = worst_status(statuses) if self.is_active else "OK"

	def save_status(self):
		"""Persist recalculated values without bumping ``modified`` on every odometer update."""
		self.refresh_status()
		for item in self.items:
			item.db_update()
		self.db_set(
			{"plan_status": self.plan_status, "current_odometer": self.current_odometer},
			update_modified=False,
		)

	def apply_service(self, record):
		"""A completed Service Record resets the services it covered."""
		done = {row.service_type for row in record.items if row.service_type}
		for item in self.items:
			if item.service_type not in done:
				continue
			newer = not item.last_service_date or getdate(record.service_date) >= getdate(
				item.last_service_date
			)
			if newer:
				item.last_service_date = record.service_date
				item.last_service_odometer = record.odometer
				item.last_service_record = record.name

	def rebuild_from_history(self):
		"""After a Service Record is cancelled, fall back to the latest remaining one for each service."""
		for item in self.items:
			last = frappe.db.sql(
				"""select sr.name, sr.service_date, sr.odometer
				from `tabService Record` sr
				join `tabService Record Item` sri on sri.parent = sr.name and sri.parenttype = 'Service Record'
				where sr.vehicle = %s and sr.docstatus = 1 and sri.service_type = %s
				order by sr.service_date desc, sr.odometer desc limit 1""",
				(self.vehicle, item.service_type),
				as_dict=True,
			)
			if last:
				item.last_service_date, item.last_service_odometer, item.last_service_record = (
					last[0].service_date,
					last[0].odometer,
					last[0].name,
				)
			else:
				item.last_service_date = item.last_service_odometer = item.last_service_record = None


def get_plan(vehicle):
	name = frappe.db.get_value("Maintenance Plan", {"vehicle": vehicle}, "name")
	return frappe.get_doc("Maintenance Plan", name) if name else None


def refresh_vehicle_plan(vehicle):
	plan = get_plan(vehicle)
	if plan:
		plan.save_status()
	return plan
