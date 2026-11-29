"""Odometer readings come from trips, fuel logs and service records.

Every reading is checked against the readings recorded before and after it, so a typo
(an extra zero, or a reading lower than last week's) is caught at entry time.
"""

import frappe
from frappe import _
from frappe.utils import flt, format_datetime, get_datetime, now_datetime

from fleet_track.utils.settings import setting_float

# (doctype, datetime expression, reading column, extra condition)
SOURCES = (
	("Fuel Log", "fill_datetime", "odometer", "1=1"),
	("Fleet Trip", "actual_start", "start_odometer", "status in ('In Progress', 'Completed')"),
	("Fleet Trip", "actual_end", "end_odometer", "status = 'Completed'"),
	("Service Record", "service_date", "odometer", "docstatus = 1"),
)


def _neighbour(vehicle, at, before: bool, exclude_doctype=None, exclude_name=None):
	"""Closest reading before (or after) ``at`` across all sources: (reading, datetime, doctype, name)."""
	best = None
	op, order = ("<=", "desc") if before else (">", "asc")
	for doctype, dt_expr, column, condition in SOURCES:
		exclude = ""
		values = {"vehicle": vehicle, "at": at}
		if exclude_doctype == doctype and exclude_name:
			exclude = "and name != %(exclude)s"
			values["exclude"] = exclude_name
		row = frappe.db.sql(
			f"""select `{column}` as reading, {dt_expr} as at, name
			from `tab{doctype}`
			where vehicle = %(vehicle)s and coalesce(`{column}`, 0) > 0 and {dt_expr} is not null
				and {dt_expr} {op} %(at)s and {condition} {exclude}
			order by `{column}` {order} limit 1""",
			values,
			as_dict=True,
		)
		if not row:
			continue
		row = row[0]
		if best is None or (before and row.reading > best[0]) or (not before and row.reading < best[0]):
			best = (flt(row.reading), row.at, doctype, row.name)
	return best


def validate_reading(vehicle, reading, at=None, exclude_doctype=None, exclude_name=None, label=None):
	"""Throw if ``reading`` is out of sequence with the vehicle's other readings."""
	reading = flt(reading)
	label = label or _("Odometer")
	if reading <= 0:
		frappe.throw(_("{0} must be greater than zero.").format(label))
	at = get_datetime(at or now_datetime())

	initial = flt(frappe.db.get_value("Fleet Vehicle", vehicle, "initial_odometer"))
	if initial and reading < initial:
		frappe.throw(
			_("{0} {1} is lower than the vehicle's initial odometer {2}.").format(label, reading, initial)
		)

	previous = _neighbour(vehicle, at, True, exclude_doctype, exclude_name)
	if previous and reading < previous[0]:
		frappe.throw(
			_("{0} {1} is lower than the reading {2} recorded on {3} in {4} {5}.").format(
				label, reading, previous[0], format_datetime(previous[1]), _(previous[2]), previous[3]
			),
			title=_("Odometer Out of Sequence"),
		)

	following = _neighbour(vehicle, at, False, exclude_doctype, exclude_name)
	if following and reading > following[0]:
		frappe.throw(
			_("{0} {1} is higher than the later reading {2} recorded on {3} in {4} {5}.").format(
				label, reading, following[0], format_datetime(following[1]), _(following[2]), following[3]
			),
			title=_("Odometer Out of Sequence"),
		)

	max_jump = setting_float("max_odometer_jump")
	base = previous[0] if previous else initial
	if max_jump and base and reading - base > max_jump:
		frappe.throw(
			_(
				"{0} {1} is {2} more than the previous reading {3}. If this is correct, raise the limit in Fleet Settings."
			).format(label, reading, flt(reading - base, 1), base),
			title=_("Unusual Odometer Jump"),
		)


def record_reading(vehicle, reading, at=None):
	"""Move the vehicle's odometer forward (never backwards) and re-check its maintenance plan."""
	reading = flt(reading)
	if not (vehicle and reading):
		return
	current = flt(frappe.db.get_value("Fleet Vehicle", vehicle, "current_odometer"))
	if reading > current:
		frappe.db.set_value(
			"Fleet Vehicle",
			vehicle,
			{"current_odometer": reading, "odometer_updated_on": get_datetime(at or now_datetime())},
			update_modified=False,
		)
		from fleet_track.fleet_maintenance.doctype.maintenance_plan.maintenance_plan import (
			refresh_vehicle_plan,
		)

		refresh_vehicle_plan(vehicle)


def recalculate(vehicle):
	"""Recompute the odometer from scratch, e.g. after a reading was deleted or cancelled."""
	if not vehicle:
		return
	latest = _neighbour(vehicle, get_datetime("9999-12-31 23:59:59"), True)
	initial = flt(frappe.db.get_value("Fleet Vehicle", vehicle, "initial_odometer"))
	reading = max(latest[0] if latest else 0, initial)
	frappe.db.set_value(
		"Fleet Vehicle",
		vehicle,
		{"current_odometer": reading, "odometer_updated_on": latest[1] if latest else None},
		update_modified=False,
	)
	from fleet_track.fleet_maintenance.doctype.maintenance_plan.maintenance_plan import refresh_vehicle_plan

	refresh_vehicle_plan(vehicle)
