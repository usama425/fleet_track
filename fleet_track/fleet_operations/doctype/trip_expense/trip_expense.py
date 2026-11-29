# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from fleet_track.utils.notify import notify_driver
from fleet_track.utils.settings import setting_float

APPROVER_ROLES = {"System Manager", "Fleet Manager", "Dispatcher"}


class TripExpense(Document):
	def validate(self):
		if flt(self.amount) <= 0:
			frappe.throw(_("Amount must be greater than zero."))
		trip_status = frappe.db.get_value("Fleet Trip", self.trip, "status")
		if trip_status == "Cancelled" and self.is_new():
			frappe.throw(_("Trip {0} was cancelled.").format(self.trip))
		if (
			not self.is_new()
			and self.status in ("Approved", "Reimbursed")
			and self.has_value_changed("amount")
		):
			frappe.throw(
				_("The amount of an approved expense cannot be changed. Reject it and add a new one.")
			)

	def before_insert(self):
		self.status = "Pending"
		limit = setting_float("expense_approval_limit")
		if limit and flt(self.amount) <= limit:
			self.status = "Approved"
			self.approved_by = "Administrator"

	def on_update(self):
		self._refresh_trip()

	def after_delete(self):
		self._refresh_trip()

	def on_trash(self):
		if self.status == "Reimbursed" or (
			self.get("journal_entry")
			and frappe.db.get_value("Journal Entry", self.journal_entry, "docstatus") == 1
		):
			frappe.throw(_("A reimbursed expense cannot be deleted. Cancel its Journal Entry first."))

	def _refresh_trip(self):
		from fleet_track.fleet_operations.doctype.fleet_trip.fleet_trip import refresh_trip_costs

		refresh_trip_costs(self.trip)

	def _check_approver(self):
		if not (set(frappe.get_roles()) & APPROVER_ROLES):
			frappe.throw(
				_("Only a Fleet Manager or Dispatcher can approve expenses."), frappe.PermissionError
			)

	@frappe.whitelist()
	def approve(self):
		self._check_approver()
		if self.status != "Pending":
			frappe.throw(_("Only pending expenses can be approved."))
		self.status = "Approved"
		self.approved_by = frappe.session.user
		self.rejection_reason = None
		self.save()
		self._tell_driver()

	@frappe.whitelist()
	def reject(self, reason: str):
		self._check_approver()
		if self.status not in ("Pending", "Approved"):
			frappe.throw(_("A reimbursed expense cannot be rejected."))
		if not (reason or "").strip():
			frappe.throw(_("Please give a reason."))
		self.status = "Rejected"
		self.approved_by = frappe.session.user
		self.rejection_reason = reason
		self.save()
		self._tell_driver()

	@frappe.whitelist()
	def mark_reimbursed(self):
		"""For sites without ERPNext: record that the driver has been paid back."""
		self._check_approver()
		if self.status != "Approved":
			frappe.throw(_("Approve the expense first."))
		self.status = "Reimbursed"
		self.save()

	@frappe.whitelist()
	def book_reimbursement(self):
		"""ERPNext only: draft Journal Entry debiting the trip expense account."""
		frappe.has_permission("Journal Entry", "create", throw=True)
		if self.status != "Approved":
			frappe.throw(_("Only approved expenses can be booked."))
		from fleet_track.utils.accounting import make_expense_journal_entry

		return make_expense_journal_entry(
			self,
			"trip_expense_account",
			self.amount,
			self.expense_date,
			_("{0} on trip {1} ({2})").format(_(self.expense_type), self.trip, self.name),
		)

	def _tell_driver(self):
		if not self.driver:
			return
		subject = _("Expense {0} {1}").format(self.name, _(self.status).lower())
		message = _("{0} of {1} on trip {2} was {3}.").format(
			_(self.expense_type), frappe.format(self.amount, "Currency"), self.trip, _(self.status).lower()
		)
		if self.rejection_reason:
			message += " " + _("Reason: {0}").format(self.rejection_reason)
		notify_driver(self.driver, subject, message, self.doctype, self.name)
