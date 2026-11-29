# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class ServiceType(Document):
	def validate(self):
		if (self.interval_distance or 0) < 0 or (self.interval_days or 0) < 0:
			frappe.throw(_("Intervals cannot be negative."))
