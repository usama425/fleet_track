# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, get_datetime, now_datetime, nowdate

from fleet_track.utils.fleet import refresh_vehicle_status, update_driver_stats
from fleet_track.utils.notify import notify_managers

CLOSED = ("Resolved", "Closed")
URGENT_SEVERITIES = ("Major", "Critical")


class FleetIncident(Document):
	def validate(self):
		if get_datetime(self.incident_datetime) > now_datetime():
			frappe.throw(_("Incident date cannot be in the future."))
		if self.trip:
			trip_vehicle, trip_driver = frappe.db.get_value("Fleet Trip", self.trip, ["vehicle", "driver"])
			if trip_vehicle != self.vehicle:
				frappe.throw(_("Trip {0} was made with vehicle {1}.").format(self.trip, trip_vehicle))
			self.driver = self.driver or trip_driver
		for field in ("estimated_cost", "actual_cost", "fine_amount", "claim_amount"):
			if flt(self.get(field)) < 0:
				frappe.throw(_("{0} cannot be negative.").format(_(self.meta.get_label(field))))
		if self.status in CLOSED:
			self.resolved_on = self.resolved_on or nowdate()
			if not self.resolution:
				frappe.throw(_("Describe the resolution before closing the incident."))
		else:
			self.resolved_on = None

	def after_insert(self):
		if self.severity in URGENT_SEVERITIES or self.injuries or not self.vehicle_drivable:
			notify_managers(
				_("{0} {1}: {2} ({3})").format(
					_(self.severity), _(self.incident_type), self.vehicle, self.name
				),
				_("Reported for vehicle {0}{1} at {2}. Injuries: {3}. Vehicle drivable: {4}.").format(
					self.vehicle,
					_(" driven by {0}").format(self.driver) if self.driver else "",
					self.location or _("unknown location"),
					_("Yes") if self.injuries else _("No"),
					_("Yes") if self.vehicle_drivable else _("No"),
				),
				self.doctype,
				self.name,
			)

	def on_update(self):
		before = self.get_doc_before_save()
		changed = not before or any(
			before.get(f) != self.get(f)
			for f in ("status", "vehicle_drivable", "vehicle", "driver_at_fault", "severity")
		)
		if not changed:
			return
		released = (
			before and self.status in CLOSED and before.status not in CLOSED and not self.vehicle_drivable
		)
		frappe.flags.fleet_release_vehicle = bool(
			released or (before and not before.vehicle_drivable and self.vehicle_drivable)
		)
		try:
			refresh_vehicle_status(self.vehicle)
		finally:
			frappe.flags.fleet_release_vehicle = False
		if self.driver:
			update_driver_stats(self.driver)

	def after_delete(self):
		refresh_vehicle_status(self.vehicle)
		if self.driver:
			update_driver_stats(self.driver)
