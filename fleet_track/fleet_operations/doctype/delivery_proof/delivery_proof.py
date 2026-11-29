# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from fleet_track.utils.settings import setting_int


class DeliveryProof(Document):
	def validate(self):
		trip = frappe.get_doc("Fleet Trip", self.trip) if self.is_new() else None
		if trip:
			if trip.status != "In Progress":
				frappe.throw(_("Proof of delivery can only be recorded while the trip is in progress."))
			stop = next((s for s in trip.stops if s.name == self.stop_row), None)
			if self.stop_row and not stop:
				frappe.throw(_("The selected stop does not belong to trip {0}.").format(self.trip))
			if stop:
				self.stop_name = stop.stop_name
				if stop.delivery_proof:
					frappe.throw(
						_("Stop {0} already has proof of delivery {1}.").format(
							stop.stop_name, stop.delivery_proof
						)
					)
			self.driver, self.vehicle = trip.driver, trip.vehicle
		if not self.stop_name:
			self.stop_name = _("Delivery")

		if self.status == "Failed":
			if not self.failure_reason:
				frappe.throw(_("Select why the delivery failed."))
		else:
			if not self.recipient_name:
				frappe.throw(_("Enter the name of the person who received the goods."))
			if self.is_new() and setting_int("require_signature") and not self.signature:
				frappe.throw(_("The recipient's signature is required."))
			if self.is_new() and setting_int("require_photo") and not self.photo:
				frappe.throw(_("A photo of the delivered goods is required."))

	def after_insert(self):
		if not self.stop_row:
			return
		trip = frappe.get_doc("Fleet Trip", self.trip)
		trip.flags.ignore_permissions = True
		trip.mark_stop_done(self.stop_row, self.status, self.name)

	def on_trash(self):
		trip_status = frappe.db.get_value("Fleet Trip", self.trip, "status")
		if trip_status == "Completed" and not frappe.has_permission("Fleet Trip", "write", self.trip):
			frappe.throw(_("Proof of delivery of a completed trip cannot be deleted."))
		if self.stop_row:
			frappe.db.set_value(
				"Fleet Trip Stop",
				self.stop_row,
				{"delivery_proof": None, "status": "Arrived", "completed_on": None},
			)
