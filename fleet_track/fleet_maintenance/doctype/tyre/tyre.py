# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, nowdate

from fleet_track.utils.calculations import tyre_wear


class Tyre(Document):
	def autoname(self):
		self.serial_no = (self.serial_no or "").strip().upper()
		self.name = self.serial_no

	def validate(self):
		if flt(self.expected_life) < 0 or flt(self.purchase_cost) < 0:
			frappe.throw(_("Expected life and cost cannot be negative."))
		if flt(self.min_tread_depth) >= flt(self.new_tread_depth) and flt(self.new_tread_depth):
			frappe.throw(_("Replace At Tread Depth must be lower than the New Tread Depth."))
		self.update_wear()

	def live_distance(self) -> float:
		"""Distance including the current fitment, up to the vehicle's latest odometer."""
		distance = flt(self.distance_run)
		if self.status == "Fitted" and self.vehicle:
			current = flt(frappe.db.get_value("Fleet Vehicle", self.vehicle, "current_odometer"))
			distance += max(current - flt(self.fitted_odometer), 0)
		return distance

	def update_wear(self):
		distance = self.live_distance()
		self.wear_percent = tyre_wear(
			distance, self.expected_life, self.current_tread_depth, self.new_tread_depth, self.min_tread_depth
		)
		self.cost_per_distance = flt(self.purchase_cost) / distance if distance else 0

	# ------------------------------------------------------------ actions
	def _reading(self, value):
		value = flt(value)
		if value <= 0 and self.vehicle:
			value = flt(frappe.db.get_value("Fleet Vehicle", self.vehicle, "current_odometer"))
		if self.status == "Fitted" and value < flt(self.fitted_odometer):
			frappe.throw(
				_("Odometer {0} is lower than when the tyre was fitted ({1}).").format(
					value, self.fitted_odometer
				)
			)
		return value

	def _close_fitment(self, reading) -> float:
		run = max(flt(reading) - flt(self.fitted_odometer), 0)
		self.distance_run = flt(self.distance_run) + run
		return run

	def _log(self, action, reading, run=0, tread=None, remarks=None, position=None, vehicle=None):
		self.append(
			"movements",
			{
				"movement_date": nowdate(),
				"action": action,
				"vehicle": vehicle or self.vehicle,
				"position": position or self.position,
				"odometer": reading,
				"distance_run": run,
				"tread_depth": tread,
				"remarks": remarks,
			},
		)
		if tread not in (None, ""):
			self.current_tread_depth = flt(tread)

	@frappe.whitelist()
	def fit(self, vehicle, position, odometer=None, remarks=None):
		self.check_permission("write")
		if self.status != "In Stock":
			frappe.throw(_("Only tyres in stock can be fitted. This tyre is {0}.").format(_(self.status)))
		occupied = frappe.db.get_value(
			"Tyre",
			{"vehicle": vehicle, "position": position, "status": "Fitted", "name": ("!=", self.name)},
			"name",
		)
		if occupied and position != "Spare":
			frappe.throw(
				_("Tyre {0} is already fitted at {1} on {2}. Remove it first.").format(
					occupied, position, vehicle
				)
			)
		self.vehicle, self.position, self.status = vehicle, position, "Fitted"
		reading = self._reading(odometer)
		self.fitted_odometer = reading
		self._log("Fitted", reading, remarks=remarks)
		self.save()

	@frappe.whitelist()
	def remove(self, odometer=None, tread_depth=None, remarks=None):
		self.check_permission("write")
		if self.status != "Fitted":
			frappe.throw(_("This tyre is not fitted to a vehicle."))
		reading = self._reading(odometer)
		run = self._close_fitment(reading)
		self._log("Removed", reading, run, tread_depth, remarks)
		self.vehicle = self.position = None
		self.fitted_odometer = 0
		self.status = "In Stock"
		self.save()

	@frappe.whitelist()
	def rotate(self, new_position, odometer=None, remarks=None):
		self.check_permission("write")
		if self.status != "Fitted":
			frappe.throw(_("This tyre is not fitted to a vehicle."))
		if new_position == self.position:
			frappe.throw(_("The tyre is already at {0}.").format(new_position))
		occupied = frappe.db.get_value(
			"Tyre",
			{
				"vehicle": self.vehicle,
				"position": new_position,
				"status": "Fitted",
				"name": ("!=", self.name),
			},
			"name",
		)
		if occupied and new_position != "Spare":
			frappe.throw(
				_("Position {0} is taken by tyre {1}. Move that tyre first.").format(new_position, occupied)
			)
		reading = self._reading(odometer)
		run = self._close_fitment(reading)
		self._log(
			"Rotated",
			reading,
			run,
			remarks=_("{0} → {1}. {2}").format(self.position, new_position, remarks or ""),
			position=new_position,
		)
		self.position = new_position
		self.fitted_odometer = reading
		self.save()

	@frappe.whitelist()
	def inspect(self, tread_depth, odometer=None, remarks=None):
		self.check_permission("write")
		reading = self._reading(odometer) if self.status == "Fitted" else flt(odometer)
		self._log("Inspected", reading, tread=tread_depth, remarks=remarks)
		self.save()
		if flt(tread_depth) <= flt(self.min_tread_depth):
			frappe.msgprint(
				_("Tread depth {0} mm is at or below the replacement limit of {1} mm.").format(
					flt(tread_depth), flt(self.min_tread_depth)
				),
				indicator="red",
				title=_("Replace Tyre"),
			)

	@frappe.whitelist()
	def scrap(self, odometer=None, remarks=None):
		self.check_permission("write")
		if self.status == "Scrapped":
			frappe.throw(_("Tyre is already scrapped."))
		reading = flt(odometer)
		run = 0
		if self.status == "Fitted":
			reading = self._reading(odometer)
			run = self._close_fitment(reading)
		self._log("Scrapped", reading, run, remarks=remarks)
		self.vehicle = self.position = None
		self.fitted_odometer = 0
		self.status = "Scrapped"
		self.save()
