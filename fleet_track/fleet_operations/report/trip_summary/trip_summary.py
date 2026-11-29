# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_days, add_months, flt, getdate, nowdate

from fleet_track.utils.settings import distance_unit


def execute(filters=None):
	filters = frappe._dict(filters or {})
	filters.from_date = getdate(filters.from_date or add_months(nowdate(), -1))
	filters.to_date = getdate(filters.to_date or nowdate())
	rows = get_data(filters)
	return get_columns(), rows, None, get_chart(rows), get_summary(rows)


def get_columns():
	d = distance_unit()
	return [
		{"fieldname": "name", "label": _("Trip"), "fieldtype": "Link", "options": "Fleet Trip", "width": 150},
		{"fieldname": "planned_start", "label": _("Planned Start"), "fieldtype": "Datetime", "width": 150},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 100},
		{
			"fieldname": "vehicle",
			"label": _("Vehicle"),
			"fieldtype": "Link",
			"options": "Fleet Vehicle",
			"width": 110,
		},
		{"fieldname": "driver_name", "label": _("Driver"), "fieldtype": "Data", "width": 130},
		{"fieldname": "destination", "label": _("Destination"), "fieldtype": "Data", "width": 140},
		{"fieldname": "stops", "label": _("Stops Done"), "fieldtype": "Data", "width": 95},
		{
			"fieldname": "distance",
			"label": _("Distance ({0})").format(d),
			"fieldtype": "Float",
			"precision": 0,
			"width": 110,
		},
		{
			"fieldname": "duration_hours",
			"label": _("Hours"),
			"fieldtype": "Float",
			"precision": 1,
			"width": 75,
		},
		{"fieldname": "on_time", "label": _("On Time"), "fieldtype": "Data", "width": 80},
		{"fieldname": "trip_charge", "label": _("Revenue"), "fieldtype": "Currency", "width": 110},
		{"fieldname": "total_cost", "label": _("Cost"), "fieldtype": "Currency", "width": 110},
		{"fieldname": "profit", "label": _("Profit"), "fieldtype": "Currency", "width": 110},
	]


def get_data(filters):
	conditions = ["t.planned_start >= %(from_date)s", "t.planned_start < %(to_date_next)s"]
	values = {"from_date": filters.from_date, "to_date_next": add_days(filters.to_date, 1)}
	for field in ("vehicle", "driver", "status", "trip_type"):
		if filters.get(field):
			conditions.append(f"t.{field} = %({field})s")
			values[field] = filters.get(field)
	rows = frappe.db.sql(
		f"""
		select t.name, t.planned_start, t.status, t.vehicle, t.driver_name, t.destination, t.distance,
			t.duration_hours, t.is_delayed, t.trip_charge, t.total_cost, t.profit,
			(select count(*) from `tabFleet Trip Stop` s where s.parent = t.name and s.parenttype = 'Fleet Trip') as stop_count,
			(select count(*) from `tabFleet Trip Stop` s where s.parent = t.name and s.parenttype = 'Fleet Trip'
				and s.status = 'Completed') as stops_completed
		from `tabFleet Trip` t
		where {" and ".join(conditions)}
		order by t.planned_start desc
		""",
		values,
		as_dict=True,
	)
	for row in rows:
		row.stops = f"{row.stops_completed}/{row.stop_count}" if row.stop_count else "-"
		row.on_time = (_("No") if row.is_delayed else _("Yes")) if row.status == "Completed" else ""
	return rows


def get_chart(rows):
	per_day = {}
	for row in rows:
		if row.status != "Completed":
			continue
		day = getdate(row.planned_start).isoformat()
		per_day.setdefault(day, [0, 0])
		per_day[day][0] += 1
		per_day[day][1] += 1 if row.is_delayed else 0
	if not per_day:
		return None
	days = sorted(per_day)
	return {
		"data": {
			"labels": days,
			"datasets": [
				{"name": _("Completed"), "values": [per_day[d][0] for d in days]},
				{"name": _("Late"), "values": [per_day[d][1] for d in days]},
			],
		},
		"type": "bar",
		"colors": ["#16a34a", "#dc2626"],
	}


def get_summary(rows):
	completed = [r for r in rows if r.status == "Completed"]
	late = sum(1 for r in completed if r.is_delayed)
	on_time = (len(completed) - late) / len(completed) * 100 if completed else 0
	return [
		{"label": _("Trips"), "value": len(rows), "datatype": "Int", "indicator": "Blue"},
		{"label": _("Completed"), "value": len(completed), "datatype": "Int", "indicator": "Green"},
		{
			"label": _("On Time"),
			"value": flt(on_time, 1),
			"datatype": "Percent",
			"indicator": "Green" if on_time >= 90 else "Orange",
		},
		{
			"label": _("Distance"),
			"value": sum(flt(r.distance) for r in completed),
			"datatype": "Float",
			"indicator": "Blue",
		},
		{
			"label": _("Revenue"),
			"value": sum(flt(r.trip_charge) for r in completed),
			"datatype": "Currency",
			"indicator": "Blue",
		},
		{
			"label": _("Profit"),
			"value": sum(flt(r.profit) for r in completed),
			"datatype": "Currency",
			"indicator": "Green",
		},
	]
