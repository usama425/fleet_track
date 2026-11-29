# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt


class FleetSettings(Document):
	def validate(self):
		for field in (
			"due_soon_distance",
			"due_soon_days",
			"expiry_alert_days",
			"max_odometer_jump",
			"location_retention_days",
			"expense_approval_limit",
			"fuel_variance_percent",
		):
			if flt(self.get(field)) < 0:
				frappe.throw(_("{0} cannot be negative.").format(_(self.meta.get_label(field))))
		if cint(self.location_ping_seconds) and cint(self.location_ping_seconds) < 15:
			frappe.throw(
				_("Location Update Interval must be at least 15 seconds to protect phone batteries.")
			)
		self.validate_accounts()

	def validate_accounts(self):
		"""Only present when ERPNext is installed (custom fields)."""
		company = self.get("company")
		if not company:
			return
		for field in (
			"maintenance_expense_account",
			"fuel_expense_account",
			"trip_expense_account",
			"payment_account",
		):
			account = self.get(field)
			if not account:
				continue
			account_company, is_group = frappe.db.get_value("Account", account, ["company", "is_group"]) or (
				None,
				0,
			)
			if account_company != company:
				frappe.throw(_("Account {0} does not belong to company {1}.").format(account, company))
			if is_group:
				frappe.throw(_("Account {0} is a group account. Select a ledger.").format(account))
