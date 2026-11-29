# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_days, add_months, flt, getdate, nowdate

from fleet_track.utils.calculations import INCIDENT_PENALTY
from fleet_track.utils.settings import distance_unit


def execute(filters=None):
	filters = frappe._dict(filters or {})
	filters.from_date = getdate(filters.from_date or add_months(nowdate(), -3))
	filters.to_date = getdate(filters.to_date or nowdate())
	rows = get_data(filters)
	return get_columns(), rows, None, get_chart(rows), get_summary(rows)


def get_columns():
	d = distance_unit()
	return [
		{
			"fieldname": "driver",
			"label": _("Driver"),
			"fieldtype": "Link",
			"options": "Fleet Driver",
			"width": 110,
		},
		{"fieldname": "full_name", "label": _("Name"), "fieldtype": "Data", "width": 150},
		{"fieldname": "trips", "label": _("Trips"), "fieldtype": "Int", "width": 70},
		{
			"fieldname": "distance",
			"label": _("Distance ({0})").format(d),
			"fieldtype": "Float",
			"precision": 0,
			"width": 110,
		},
		{"fieldname": "hours", "label": _("Hours"), "fieldtype": "Float", "precision": 1, "width": 80},
		{"fieldname": "on_time", "label": _("On Time %"), "fieldtype": "Percent", "width": 95},
		{"fieldname": "deliveries", "label": _("Deliveries"), "fieldtype": "Int", "width": 90},
		{
			"fieldname": "delivery_success",
			"label": _("Delivery Success %"),
			"fieldtype": "Percent",
			"width": 130,
		},
		{
			"fieldname": "efficiency",
			"label": _("Fuel Efficiency"),
			"fieldtype": "Float",
			"precision": 2,
			"width": 115,
		},
		{"fieldname": "incidents", "label": _("Incidents"), "fieldtype": "Int", "width": 85},
		{"fieldname": "at_fault", "label": _("At Fault"), "fieldtype": "Int", "width": 80},
		{"fieldname": "expenses", "label": _("Expenses Claimed"), "fieldtype": "Currency", "width": 125},
		{
			"fieldname": "period_score",
			"label": _("Period Score"),
			"fieldtype": "Float",
			"precision": 0,
			"width": 100,
		},
	]


def _by_driver(query, values, as_dict=True):
	return {row.driver: row for row in frappe.db.sql(query, values, as_dict=as_dict)}


def get_data(filters):
	values = {
		"from_date": filters.from_date,
		"to_date": filters.to_date,
		"to_date_next": add_days(filters.to_date, 1),
	}
	driver_filters = {"status": ("!=", "Inactive")} if not filters.include_inactive else {}
	if filters.driver:
		driver_filters["name"] = filters.driver
	drivers = frappe.get_all(
		"Fleet Driver", filters=driver_filters, fields=["name", "full_name"], order_by="full_name"
	)

	trips = _by_driver(
		"""select driver, count(*) as trips, sum(distance) as distance, sum(duration_hours) as hours,
			sum(is_delayed) as delayed
		from `tabFleet Trip` where status = 'Completed' and actual_end >= %(from_date)s and actual_end < %(to_date_next)s
		group by driver""",
		values,
	)
	proofs = _by_driver(
		"""select driver, count(*) as total, sum(case when status = 'Delivered' then 1 else 0 end) as delivered
		from `tabDelivery Proof` where delivered_on >= %(from_date)s and delivered_on < %(to_date_next)s
		group by driver""",
		values,
	)
	fuel = _by_driver(
		"""select driver, sum(case when efficiency > 0 then distance_since_last else 0 end) as distance,
			sum(case when efficiency > 0 then fuel_since_last else 0 end) as fuel
		from `tabFuel Log` where fill_datetime >= %(from_date)s and fill_datetime < %(to_date_next)s and driver is not null
		group by driver""",
		values,
	)
	expenses = _by_driver(
		"""select driver, sum(amount) as amount from `tabTrip Expense`
		where status != 'Rejected' and expense_date between %(from_date)s and %(to_date)s group by driver""",
		values,
	)
	incident_rows = frappe.db.sql(
		"""select driver, severity, driver_at_fault from `tabFleet Incident`
		where incident_datetime >= %(from_date)s and incident_datetime < %(to_date_next)s and driver is not null""",
		values,
		as_dict=True,
	)

	rows = []
	for d in drivers:
		t = trips.get(d.name) or frappe._dict()
		p = proofs.get(d.name) or frappe._dict()
		f = fuel.get(d.name) or frappe._dict()
		mine = [i for i in incident_rows if i.driver == d.name]
		at_fault = [i for i in mine if i.driver_at_fault]
		trip_count = int(t.trips or 0)
		if not (trip_count or mine or p.total) and not filters.include_idle:
			continue
		penalty = (
			sum(INCIDENT_PENALTY.get(i.severity, 10) for i in at_fault)
			+ 2 * (len(mine) - len(at_fault))
			+ int(t.delayed or 0)
		)
		rows.append(
			frappe._dict(
				driver=d.name,
				full_name=d.full_name,
				trips=trip_count,
				distance=flt(t.distance),
				hours=flt(t.hours),
				on_time=flt((trip_count - int(t.delayed or 0)) / trip_count * 100, 1) if trip_count else 0,
				deliveries=int(p.total or 0),
				delivery_success=flt(flt(p.delivered) / p.total * 100, 1) if p.total else 0,
				efficiency=flt(f.distance) / flt(f.fuel) if flt(f.fuel) else 0,
				incidents=len(mine),
				at_fault=len(at_fault),
				expenses=flt((expenses.get(d.name) or {}).get("amount")),
				period_score=max(100 - penalty, 0),
			)
		)
	rows.sort(key=lambda r: (-r.period_score, -r.trips))
	return rows


def get_chart(rows):
	rows = rows[:20]
	if not rows:
		return None
	return {
		"data": {
			"labels": [r.full_name for r in rows],
			"datasets": [
				{"name": _("Period Score"), "values": [r.period_score for r in rows]},
				{"name": _("On Time %"), "values": [r.on_time for r in rows]},
			],
		},
		"type": "bar",
		"colors": ["#16a34a", "#2563eb"],
	}


def get_summary(rows):
	trips = sum(r.trips for r in rows)
	delayed = sum(r.trips * (100 - r.on_time) / 100 for r in rows)
	return [
		{"label": _("Drivers"), "value": len(rows), "datatype": "Int", "indicator": "Blue"},
		{"label": _("Trips"), "value": trips, "datatype": "Int", "indicator": "Blue"},
		{
			"label": _("Fleet On-Time"),
			"value": flt((trips - delayed) / trips * 100, 1) if trips else 0,
			"datatype": "Percent",
			"indicator": "Green",
		},
		{
			"label": _("At-Fault Incidents"),
			"value": sum(r.at_fault for r in rows),
			"datatype": "Int",
			"indicator": "Red",
		},
	]
