# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_days, add_months, flt, getdate, nowdate

from fleet_track.utils.calculations import efficiency_variance
from fleet_track.utils.settings import distance_unit, fuel_unit


def execute(filters=None):
	filters = frappe._dict(filters or {})
	filters.from_date = getdate(filters.from_date or add_months(nowdate(), -3))
	filters.to_date = getdate(filters.to_date or nowdate())
	rows = get_data(filters)
	return get_columns(), rows, None, get_chart(rows), get_summary(rows)


def get_columns():
	d, f = distance_unit(), fuel_unit()
	return [
		{
			"fieldname": "vehicle",
			"label": _("Vehicle"),
			"fieldtype": "Link",
			"options": "Fleet Vehicle",
			"width": 130,
		},
		{"fieldname": "vehicle_name", "label": _("Name"), "fieldtype": "Data", "width": 140},
		{
			"fieldname": "vehicle_type",
			"label": _("Type"),
			"fieldtype": "Link",
			"options": "Vehicle Type",
			"width": 110,
		},
		{"fieldname": "fills", "label": _("Fills"), "fieldtype": "Int", "width": 70},
		{
			"fieldname": "quantity",
			"label": _("Fuel ({0})").format(f),
			"fieldtype": "Float",
			"precision": 1,
			"width": 110,
		},
		{"fieldname": "amount", "label": _("Fuel Cost"), "fieldtype": "Currency", "width": 120},
		{
			"fieldname": "measured_distance",
			"label": _("Measured Distance ({0})").format(d),
			"fieldtype": "Float",
			"precision": 0,
			"width": 150,
		},
		{
			"fieldname": "efficiency",
			"label": _("Efficiency ({0}/{1})").format(d, f),
			"fieldtype": "Float",
			"precision": 2,
			"width": 140,
		},
		{"fieldname": "target", "label": _("Target"), "fieldtype": "Float", "precision": 2, "width": 90},
		{"fieldname": "variance", "label": _("vs Target %"), "fieldtype": "Percent", "width": 105},
		{
			"fieldname": "cost_per_distance",
			"label": _("Cost per {0}").format(d),
			"fieldtype": "Currency",
			"width": 110,
		},
		{"fieldname": "flagged", "label": _("Flagged Fills"), "fieldtype": "Int", "width": 105},
	]


def get_data(filters):
	conditions = ["fl.fill_datetime >= %(from_date)s", "fl.fill_datetime < %(to_date_next)s"]
	values = {"from_date": filters.from_date, "to_date_next": add_days(filters.to_date, 1)}
	if filters.vehicle:
		conditions.append("fl.vehicle = %(vehicle)s")
		values["vehicle"] = filters.vehicle
	if filters.vehicle_type:
		conditions.append("v.vehicle_type = %(vehicle_type)s")
		values["vehicle_type"] = filters.vehicle_type
	if filters.driver:
		conditions.append("fl.driver = %(driver)s")
		values["driver"] = filters.driver

	rows = frappe.db.sql(
		f"""
		select fl.vehicle, v.vehicle_name, v.vehicle_type, v.target_efficiency as target,
			count(*) as fills,
			sum(fl.quantity) as quantity,
			sum(fl.total_amount) as amount,
			sum(case when fl.efficiency > 0 then fl.distance_since_last else 0 end) as measured_distance,
			sum(case when fl.efficiency > 0 then fl.fuel_since_last else 0 end) as measured_fuel,
			sum(case when fl.efficiency > 0 then fl.total_amount else 0 end) as measured_amount,
			sum(fl.is_anomaly) as flagged
		from `tabFuel Log` fl
		join `tabFleet Vehicle` v on v.name = fl.vehicle
		where {" and ".join(conditions)}
		group by fl.vehicle, v.vehicle_name, v.vehicle_type, v.target_efficiency
		order by fl.vehicle
		""",
		values,
		as_dict=True,
	)
	for row in rows:
		row.efficiency = flt(row.measured_distance) / flt(row.measured_fuel) if flt(row.measured_fuel) else 0
		row.variance = flt(efficiency_variance(row.efficiency, row.target), 1)
		row.cost_per_distance = (
			flt(row.measured_amount) / flt(row.measured_distance) if flt(row.measured_distance) else 0
		)
	return rows


def get_chart(rows):
	rows = [r for r in rows if r.efficiency][:20]
	if not rows:
		return None
	return {
		"data": {
			"labels": [r.vehicle for r in rows],
			"datasets": [
				{"name": _("Actual"), "values": [flt(r.efficiency, 2) for r in rows]},
				{"name": _("Target"), "values": [flt(r.target, 2) for r in rows]},
			],
		},
		"type": "bar",
		"colors": ["#2563eb", "#cbd5e1"],
		"barOptions": {"spaceRatio": 0.4},
	}


def get_summary(rows):
	quantity = sum(flt(r.quantity) for r in rows)
	amount = sum(flt(r.amount) for r in rows)
	distance = sum(flt(r.measured_distance) for r in rows)
	fuel = sum(flt(r.measured_fuel) for r in rows)
	flagged = sum(int(r.flagged or 0) for r in rows)
	return [
		{"label": _("Fuel Used"), "value": flt(quantity, 1), "datatype": "Float", "indicator": "Blue"},
		{"label": _("Fuel Spend"), "value": amount, "datatype": "Currency", "indicator": "Blue"},
		{
			"label": _("Fleet Efficiency"),
			"value": flt(distance / fuel, 2) if fuel else 0,
			"datatype": "Float",
			"indicator": "Green",
		},
		{
			"label": _("Fills Flagged"),
			"value": flagged,
			"datatype": "Int",
			"indicator": "Red" if flagged else "Green",
		},
	]
