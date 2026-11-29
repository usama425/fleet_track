# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, cint, getdate, nowdate

from fleet_track.utils.calculations import expiry_status
from fleet_track.utils.settings import setting_int


def alert_days_for(document_type: str | None) -> int:
	days = (
		cint(frappe.db.get_value("Vehicle Document Type", document_type, "renewal_reminder_days"))
		if document_type
		else 0
	)
	return days or setting_int("expiry_alert_days", 30)


class VehicleDocument(Document):
	def validate(self):
		if self.issue_date and getdate(self.expiry_date) <= getdate(self.issue_date):
			frappe.throw(_("Expiry Date must be after the Issue Date."))
		duplicate = frappe.db.get_value(
			"Vehicle Document",
			{
				"vehicle": self.vehicle,
				"document_type": self.document_type,
				"document_number": self.document_number,
				"expiry_date": self.expiry_date,
				"name": ("!=", self.name),
			},
		)
		if duplicate:
			frappe.throw(_("This document is already recorded as {0}.").format(duplicate))
		self.update_status()

	def update_status(self, today=None):
		status, days_left = expiry_status(
			self.expiry_date, today or nowdate(), alert_days_for(self.document_type)
		)
		self.days_to_expiry = days_left
		if self.status != "Renewed" or not self.renewed_by:
			self.status = status

	def after_insert(self):
		if self.renewal_of:
			frappe.db.set_value(
				"Vehicle Document", self.renewal_of, {"status": "Renewed", "renewed_by": self.name}
			)

	def on_trash(self):
		if (
			self.renewal_of
			and frappe.db.get_value("Vehicle Document", self.renewal_of, "renewed_by") == self.name
		):
			old = frappe.get_doc("Vehicle Document", self.renewal_of)
			old.renewed_by = None
			old.status = "Valid"
			old.update_status()
			old.db_update()

	@frappe.whitelist()
	def make_renewal(self):
		"""Return a pre-filled draft for the renewed document (same length of validity)."""
		frappe.has_permission("Vehicle Document", "create", throw=True)
		if self.renewed_by:
			frappe.throw(_("Already renewed by {0}.").format(self.renewed_by))
		start = add_days(self.expiry_date, 1)
		validity = (getdate(self.expiry_date) - getdate(self.issue_date)).days if self.issue_date else 364
		return {
			"vehicle": self.vehicle,
			"document_type": self.document_type,
			"issuer": self.issuer,
			"issue_date": start,
			"expiry_date": add_days(start, validity),
			"cost": self.cost,
			"coverage_amount": self.coverage_amount,
			"renewal_of": self.name,
		}
