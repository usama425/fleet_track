# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime

from fleet_track.utils import odometer
from fleet_track.utils.calculations import hours_between
from fleet_track.utils.fleet import refresh_vehicle_status, update_vehicle_stats


class ServiceRecord(Document):
	def validate(self):
		self.calculate_totals()
		if self.is_new():
			self.status = "Scheduled"
		if self.is_new() or self.has_value_changed("odometer") or self.has_value_changed("service_date"):
			odometer.validate_reading(
				self.vehicle,
				self.odometer,
				self.service_date,
				"Service Record",
				self.name,
				_("Odometer at Service"),
			)
		if self.incident and frappe.db.get_value("Fleet Incident", self.incident, "vehicle") != self.vehicle:
			frappe.throw(_("Incident {0} is for a different vehicle.").format(self.incident))

	def calculate_totals(self):
		self.total_parts = self.total_labour = 0
		for row in self.items:
			if flt(row.parts_cost) < 0 or flt(row.labour_cost) < 0:
				frappe.throw(_("Row {0}: costs cannot be negative.").format(row.idx))
			row.amount = flt(row.parts_cost) + flt(row.labour_cost)
			self.total_parts += flt(row.parts_cost)
			self.total_labour += flt(row.labour_cost)
		self.total_cost = self.total_parts + self.total_labour

	def on_update(self):
		before = self.get_doc_before_save()
		if not before or before.status != self.status or before.vehicle_off_road != self.vehicle_off_road:
			refresh_vehicle_status(self.vehicle)

	def before_submit(self):
		if not self.items:
			frappe.throw(_("Add the work done before completing the service."))
		odometer.validate_reading(
			self.vehicle,
			self.odometer,
			self.service_date,
			"Service Record",
			self.name,
			_("Odometer at Service"),
		)
		self.status = "Completed"
		self.completed_on = self.completed_on or now_datetime()
		if self.started_on:
			self.downtime_hours = flt(hours_between(self.started_on, self.completed_on), 1)

	def on_submit(self):
		self._update_plan(rebuild=False)
		odometer.record_reading(self.vehicle, self.odometer, self.service_date)
		self._after_change()
		if self.incident:
			frappe.db.set_value("Fleet Incident", self.incident, "service_record", self.name)
			if not flt(frappe.db.get_value("Fleet Incident", self.incident, "actual_cost")):
				frappe.db.set_value("Fleet Incident", self.incident, "actual_cost", self.total_cost)

	def before_cancel(self):
		if (
			self.get("journal_entry")
			and frappe.db.get_value("Journal Entry", self.journal_entry, "docstatus") == 1
		):
			frappe.throw(_("Cancel Journal Entry {0} first.").format(self.journal_entry))

	def on_cancel(self):
		self.db_set("status", "Cancelled")
		self._update_plan(rebuild=True)
		odometer.recalculate(self.vehicle)
		self._after_change()
		if (
			self.incident
			and frappe.db.get_value("Fleet Incident", self.incident, "service_record") == self.name
		):
			frappe.db.set_value("Fleet Incident", self.incident, "service_record", None)

	def after_delete(self):
		refresh_vehicle_status(self.vehicle)

	def _update_plan(self, rebuild: bool):
		from fleet_track.fleet_maintenance.doctype.maintenance_plan.maintenance_plan import get_plan

		plan = get_plan(self.vehicle)
		if not plan:
			return
		plan.rebuild_from_history() if rebuild else plan.apply_service(self)
		plan.save_status()

	def _after_change(self):
		update_vehicle_stats(self.vehicle)
		refresh_vehicle_status(self.vehicle)

	@frappe.whitelist()
	def start_work(self):
		self.check_permission("write")
		if self.docstatus != 0 or self.status != "Scheduled":
			frappe.throw(_("Work can only be started on a scheduled service."))
		trip = frappe.db.get_value("Fleet Trip", {"vehicle": self.vehicle, "status": "In Progress"}, "name")
		if trip and self.vehicle_off_road:
			frappe.throw(_("Vehicle is on trip {0}. Complete the trip first.").format(trip))
		self.status = "In Progress"
		self.started_on = now_datetime()
		self.save()

	@frappe.whitelist()
	def book_expense(self):
		"""ERPNext only: draft Journal Entry for the service cost (credits the supplier if one is set)."""
		frappe.has_permission("Journal Entry", "create", throw=True)
		if self.docstatus != 1:
			frappe.throw(_("Complete (submit) the service record first."))
		from fleet_track.utils.accounting import make_expense_journal_entry

		return make_expense_journal_entry(
			self,
			"maintenance_expense_account",
			self.total_cost,
			self.service_date,
			_("{0} service of {1} at {2} ({3})").format(
				_(self.service_category), self.vehicle, self.workshop or "-", self.name
			),
			supplier=self.get("supplier"),
		)


@frappe.whitelist()
def get_service_defaults(vehicle: str, service_types=None) -> dict:
	"""Current odometer and pre-filled work lines for a new Service Record (used by the form buttons)."""
	frappe.has_permission("Service Record", "create", throw=True)
	if isinstance(service_types, str):
		service_types = frappe.parse_json(service_types)
	items = []
	for st in service_types or []:
		info = frappe.db.get_value("Service Type", st, ["estimated_cost"], as_dict=True) or {}
		items.append({"service_type": st, "description": st, "labour_cost": flt(info.get("estimated_cost"))})
	return {
		"odometer": flt(frappe.db.get_value("Fleet Vehicle", vehicle, "current_odometer")),
		"items": items,
	}
