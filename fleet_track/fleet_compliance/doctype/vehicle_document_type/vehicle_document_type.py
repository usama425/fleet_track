# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class VehicleDocumentType(Document):
	def validate(self):
		if (self.renewal_reminder_days or 0) < 0:
			frappe.throw(_("Reminder days cannot be negative."))
