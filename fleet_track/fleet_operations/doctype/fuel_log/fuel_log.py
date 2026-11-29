# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from fleet_track.utils import odometer
from fleet_track.utils.calculations import efficiency_variance, full_tank_efficiency
from fleet_track.utils.fleet import update_vehicle_stats
from fleet_track.utils.settings import setting_float

TANK_TOLERANCE = 1.05  # allow 5% over the rated tank size (filler neck, rating differences)


class FuelLog(Document):
	def validate(self):
		if flt(self.quantity) <= 0:
			frappe.throw(_("Quantity must be greater than zero."))
		if flt(self.price_per_unit) <= 0:
			frappe.throw(_("Price per Unit must be greater than zero."))
		self.total_amount = flt(self.quantity * self.price_per_unit, self.precision("total_amount"))
		self.set_defaults_from_trip()
		if self.is_new() or self.has_value_changed("odometer") or self.has_value_changed("fill_datetime"):
			odometer.validate_reading(self.vehicle, self.odometer, self.fill_datetime, "Fuel Log", self.name)
		self.calculate_efficiency()

	def set_defaults_from_trip(self):
		if self.trip:
			trip_vehicle, trip_driver = frappe.db.get_value("Fleet Trip", self.trip, ["vehicle", "driver"])
			if trip_vehicle != self.vehicle:
				frappe.throw(
					_("Trip {0} was made with vehicle {1}, not {2}.").format(
						self.trip, trip_vehicle, self.vehicle
					)
				)
			self.driver = self.driver or trip_driver
		if not self.driver:
			self.driver = frappe.db.get_value("Fleet Vehicle", self.vehicle, "assigned_driver")

	def calculate_efficiency(self):
		values = efficiency_values(self)
		self.update(values)
		reasons = []
		tank = flt(frappe.db.get_value("Fleet Vehicle", self.vehicle, "tank_capacity"))
		if tank and flt(self.quantity) > tank * TANK_TOLERANCE:
			reasons.append(
				_("Quantity {0} is more than the tank capacity {1}.").format(flt(self.quantity), tank)
			)
		target = flt(frappe.db.get_value("Fleet Vehicle", self.vehicle, "target_efficiency"))
		threshold = setting_float("fuel_variance_percent", 25)
		variance = efficiency_variance(values["efficiency"], target)
		if threshold and values["efficiency"] and abs(variance) > threshold:
			reasons.append(
				_("Efficiency {0} is {1}% {2} the target {3}.").format(
					flt(values["efficiency"], 2),
					abs(flt(variance, 1)),
					_("below") if variance < 0 else _("above"),
					target,
				)
			)
		self.is_anomaly = int(bool(reasons))
		self.anomaly_reason = "\n".join(reasons) if reasons else None

	def on_update(self):
		odometer.record_reading(self.vehicle, self.odometer, self.fill_datetime)
		refresh_following_fill(self.vehicle, self.odometer, self.name)
		self._refresh_related()

	def after_delete(self):
		odometer.recalculate(self.vehicle)
		refresh_following_fill(self.vehicle, self.odometer)
		self._refresh_related()

	def on_trash(self):
		if (
			self.get("journal_entry")
			and frappe.db.get_value("Journal Entry", self.journal_entry, "docstatus") == 1
		):
			frappe.throw(_("Cancel Journal Entry {0} first.").format(self.journal_entry))

	def _refresh_related(self):
		update_vehicle_stats(self.vehicle)
		if self.trip:
			from fleet_track.fleet_operations.doctype.fleet_trip.fleet_trip import refresh_trip_costs

			refresh_trip_costs(self.trip)
		before = self.get_doc_before_save()
		if before and before.trip and before.trip != self.trip:
			from fleet_track.fleet_operations.doctype.fleet_trip.fleet_trip import refresh_trip_costs

			refresh_trip_costs(before.trip)

	@frappe.whitelist()
	def book_expense(self):
		"""ERPNext only: draft Journal Entry debiting the fuel expense account."""
		frappe.has_permission("Journal Entry", "create", throw=True)
		from fleet_track.utils.accounting import make_expense_journal_entry

		return make_expense_journal_entry(
			self,
			"fuel_expense_account",
			self.total_amount,
			self.fill_datetime,
			_("Fuel for {0}: {1} {2} at {3} ({4})").format(
				self.vehicle,
				flt(self.quantity, 2),
				frappe.db.get_single_value("Fleet Settings", "fuel_unit") or "",
				self.station or "-",
				self.name,
			),
		)


def efficiency_values(doc) -> dict:
	"""Full-tank to full-tank efficiency for a fuel log (dict or document)."""
	earlier = frappe.get_all(
		"Fuel Log",
		filters={
			"vehicle": doc.vehicle,
			"odometer": ("<", flt(doc.odometer)),
			"name": ("!=", doc.name or ""),
		},
		fields=["odometer", "quantity", "full_tank"],
		order_by="odometer desc",
		limit=30,
	)
	distance, fuel, efficiency = full_tank_efficiency(
		earlier, {"odometer": doc.odometer, "quantity": doc.quantity, "full_tank": doc.full_tank}
	)
	return {
		"distance_since_last": flt(distance),
		"fuel_since_last": flt(fuel),
		"efficiency": flt(efficiency, 3),
		"cost_per_distance": flt(doc.total_amount) / flt(distance) if flt(distance) else 0,
	}


def refresh_following_fill(vehicle, reading, exclude=None):
	"""A fill added (or removed) in the past changes the efficiency of the next full fill."""
	filters = {"vehicle": vehicle, "odometer": (">", flt(reading)), "full_tank": 1}
	if exclude:
		filters["name"] = ("!=", exclude)
	following = frappe.get_all("Fuel Log", filters=filters, order_by="odometer asc", limit=1, pluck="name")
	if following:
		doc = frappe.get_doc("Fuel Log", following[0])
		doc.calculate_efficiency()
		doc.db_update()
