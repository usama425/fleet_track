# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class VehicleType(Document):
	def validate(self):
		if (self.target_efficiency or 0) < 0 or (self.payload_capacity or 0) < 0:
			frappe.throw(_("Target efficiency and payload cannot be negative."))
