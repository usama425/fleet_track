# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import date_diff, getdate, nowdate, validate_email_address

from fleet_track.utils.calculations import expiry_status
from fleet_track.utils.settings import setting_int

MIN_DRIVER_AGE = 18


class FleetDriver(Document):
	def validate(self):
		self.full_name = " ".join((self.full_name or "").split())
		if self.email:
			self.email = validate_email_address(self.email.strip(), throw=True)
		self.validate_dates()
		self.license_status = expiry_status(
			self.license_expiry, nowdate(), setting_int("expiry_alert_days", 30)
		)[0]
		if self.status != "Active" and not self.is_new():
			self.validate_no_open_trips()

	def validate_dates(self):
		today = getdate(nowdate())
		if self.date_of_birth:
			if getdate(self.date_of_birth) >= today:
				frappe.throw(_("Date of Birth must be in the past."))
			if date_diff(today, self.date_of_birth) < MIN_DRIVER_AGE * 365:
				frappe.throw(_("Drivers must be at least {0} years old.").format(MIN_DRIVER_AGE))
		if (
			self.license_issue_date
			and self.license_expiry
			and getdate(self.license_expiry) <= getdate(self.license_issue_date)
		):
			frappe.throw(_("Licence Expiry Date must be after the Issue Date."))

	def validate_no_open_trips(self):
		before = self.get_doc_before_save()
		if not before or before.status == self.status:
			return
		trip = frappe.db.get_value("Fleet Trip", {"driver": self.name, "status": "In Progress"}, "name")
		if trip:
			frappe.throw(
				_("{0} is driving trip {1}. Complete it before changing the status.").format(
					self.full_name, trip
				)
			)
		upcoming = frappe.get_all(
			"Fleet Trip",
			filters={"driver": self.name, "status": ("in", ("Planned", "Dispatched"))},
			pluck="name",
		)
		if upcoming:
			frappe.msgprint(
				_("{0} still has planned trips that need another driver: {1}").format(
					self.full_name, ", ".join(upcoming)
				),
				indicator="orange",
				alert=True,
			)

	def on_update(self):
		self.sync_vehicle_assignment()
		before = self.get_doc_before_save()
		if self.user and before and before.full_name != self.full_name:
			first, _sep, last = self.full_name.partition(" ")
			frappe.db.set_value("User", self.user, {"first_name": first, "last_name": last})

	def sync_vehicle_assignment(self):
		before = self.get_doc_before_save()
		previous = before.assigned_vehicle if before else None
		if previous == self.assigned_vehicle:
			if self.assigned_vehicle:
				frappe.db.set_value("Fleet Vehicle", self.assigned_vehicle, "driver_name", self.full_name)
			return
		if previous and frappe.db.get_value("Fleet Vehicle", previous, "assigned_driver") == self.name:
			frappe.db.set_value("Fleet Vehicle", previous, {"assigned_driver": None, "driver_name": None})
		if self.assigned_vehicle:
			old_driver = frappe.db.get_value("Fleet Vehicle", self.assigned_vehicle, "assigned_driver")
			if old_driver and old_driver != self.name:
				frappe.db.set_value("Fleet Driver", old_driver, "assigned_vehicle", None)
			frappe.db.set_value(
				"Fleet Vehicle",
				self.assigned_vehicle,
				{"assigned_driver": self.name, "driver_name": self.full_name},
			)

	def on_trash(self):
		frappe.db.set_value(
			"Fleet Vehicle", {"assigned_driver": self.name}, {"assigned_driver": None, "driver_name": None}
		)

	@frappe.whitelist()
	def invite_to_driver_app(self):
		frappe.has_permission("Fleet Driver", "write", self.name, throw=True)
		from fleet_track.utils.driver_app import invite_driver

		return invite_driver(self)
