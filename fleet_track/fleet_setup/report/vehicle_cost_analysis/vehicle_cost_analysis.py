# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_days, add_months, flt, getdate, nowdate

from fleet_track.utils.settings import distance_unit

COST_BUCKETS = ("fuel_cost", "maintenance_cost", "trip_expenses", "incident_cost")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	filters.from_date = getdate(filters.from_date or add_months(nowdate(), -6))
	filters.to_date = getdate(filters.to_date or nowdate())
	rows = get_data(filters)
	return get_columns(), rows, None, get_chart(rows), get_summary(rows)


def get_columns():
	d = distance_unit()
	return [
		{
			"fieldname": "vehicle",
			"label": _("Vehicle"),
			"fieldtype": "Link",
			"options": "Fleet Vehicle",
			"width": 120,
		},
		{"fieldname": "vehicle_name", "label": _("Name"), "fieldtype": "Data", "width": 130},
		{
			"fieldname": "vehicle_type",
			"label": _("Type"),
			"fieldtype": "Link",
			"options": "Vehicle Type",
			"width": 100,
		},
		{
			"fieldname": "distance",
			"label": _("Distance ({0})").format(d),
			"fieldtype": "Float",
			"precision": 0,
			"width": 110,
		},
		{"fieldname": "fuel_cost", "label": _("Fuel"), "fieldtype": "Currency", "width": 110},
		{"fieldname": "maintenance_cost", "label": _("Maintenance"), "fieldtype": "Currency", "width": 115},
		{"fieldname": "trip_expenses", "label": _("Trip Expenses"), "fieldtype": "Currency", "width": 115},
		{"fieldname": "incident_cost", "label": _("Incidents (net)"), "fieldtype": "Currency", "width": 115},
		{"fieldname": "total_cost", "label": _("Total Cost"), "fieldtype": "Currency", "width": 120},
		{
			"fieldname": "cost_per_distance",
			"label": _("Cost per {0}").format(d),
			"fieldtype": "Currency",
			"width": 105,
		},
		{"fieldname": "revenue", "label": _("Revenue"), "fieldtype": "Currency", "width": 115},
		{"fieldname": "profit", "label": _("Profit"), "fieldtype": "Currency", "width": 115},
	]


def _sum_by_vehicle(query, values) -> dict:
	return {row[0]: flt(row[1]) for row in frappe.db.sql(query, values)}


def get_data(filters):
	values = {
		"from_date": filters.from_date,
		"to_date": filters.to_date,
		"to_date_next": add_days(filters.to_date, 1),
	}
	vehicle_filters = {}
	if filters.vehicle:
		vehicle_filters["name"] = filters.vehicle
	if filters.vehicle_type:
		vehicle_filters["vehicle_type"] = filters.vehicle_type
	vehicles = frappe.get_all(
		"Fleet Vehicle",
		filters=vehicle_filters,
		fields=["name", "vehicle_name", "vehicle_type"],
		order_by="name",
	)

	fuel = _sum_by_vehicle(
		"""select vehicle, sum(total_amount) from `tabFuel Log`
		where fill_datetime >= %(from_date)s and fill_datetime < %(to_date_next)s group by vehicle""",
		values,
	)
	maintenance = _sum_by_vehicle(
		"""select vehicle, sum(total_cost) from `tabService Record`
		where docstatus = 1 and service_date between %(from_date)s and %(to_date)s group by vehicle""",
		values,
	)
	expenses = _sum_by_vehicle(
		"""select vehicle, sum(amount) from `tabTrip Expense`
		where status in ('Approved', 'Reimbursed') and expense_date between %(from_date)s and %(to_date)s
		group by vehicle""",
		values,
	)
	# Repairs are already counted through their Service Record, so only fines and unrecovered damage count here.
	incidents = _sum_by_vehicle(
		"""select vehicle, sum(
				coalesce(fine_amount, 0)
				+ case when service_record is null or service_record = '' then coalesce(actual_cost, 0) else 0 end
				- coalesce(claim_amount, 0))
		from `tabFleet Incident`
		where incident_datetime >= %(from_date)s and incident_datetime < %(to_date_next)s group by vehicle""",
		values,
	)
	trips = {
		row.vehicle: row
		for row in frappe.db.sql(
			"""select vehicle, sum(distance) as distance, sum(trip_charge) as revenue from `tabFleet Trip`
			where status = 'Completed' and actual_end >= %(from_date)s and actual_end < %(to_date_next)s
			group by vehicle""",
			values,
			as_dict=True,
		)
	}

	rows = []
	for v in vehicles:
		row = frappe._dict(
			vehicle=v.name,
			vehicle_name=v.vehicle_name,
			vehicle_type=v.vehicle_type,
			fuel_cost=fuel.get(v.name, 0),
			maintenance_cost=maintenance.get(v.name, 0),
			trip_expenses=expenses.get(v.name, 0),
			incident_cost=incidents.get(v.name, 0),
			distance=flt(trips.get(v.name, {}).get("distance")),
			revenue=flt(trips.get(v.name, {}).get("revenue")),
		)
		row.total_cost = sum(flt(row[b]) for b in COST_BUCKETS)
		if not (row.total_cost or row.distance or row.revenue) and not filters.show_idle:
			continue
		row.cost_per_distance = row.total_cost / row.distance if row.distance else 0
		row.profit = row.revenue - row.total_cost
		rows.append(row)
	rows.sort(key=lambda r: r.total_cost, reverse=True)
	return rows


def get_chart(rows):
	rows = rows[:15]
	if not rows:
		return None
	labels = {
		"fuel_cost": _("Fuel"),
		"maintenance_cost": _("Maintenance"),
		"trip_expenses": _("Trip Expenses"),
		"incident_cost": _("Incidents"),
	}
	return {
		"data": {
			"labels": [r.vehicle for r in rows],
			"datasets": [{"name": labels[b], "values": [flt(r[b], 2) for r in rows]} for b in COST_BUCKETS],
		},
		"type": "bar",
		"barOptions": {"stacked": 1},
		"colors": ["#2563eb", "#ea580c", "#16a34a", "#dc2626"],
		"fieldtype": "Currency",
	}


def get_summary(rows):
	total = sum(r.total_cost for r in rows)
	distance = sum(r.distance for r in rows)
	return [
		{"label": _("Total Fleet Cost"), "value": total, "datatype": "Currency", "indicator": "Red"},
		{
			"label": _("Fuel Share"),
			"value": flt(sum(r.fuel_cost for r in rows) / total * 100, 1) if total else 0,
			"datatype": "Percent",
			"indicator": "Blue",
		},
		{
			"label": _("Cost per {0}").format(distance_unit()),
			"value": total / distance if distance else 0,
			"datatype": "Currency",
			"indicator": "Orange",
		},
		{
			"label": _("Profit"),
			"value": sum(r.profit for r in rows),
			"datatype": "Currency",
			"indicator": "Green",
		},
	]
