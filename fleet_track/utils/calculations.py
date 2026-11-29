"""Pure calculation helpers.

Nothing in here touches the database, so the rules can be unit tested without a site
(see tests/test_calculations.py).
"""

from datetime import date

from frappe.utils import add_days, date_diff, flt, get_datetime, getdate

OK, DUE_SOON, OVERDUE = "OK", "Due Soon", "Overdue"
STATUS_RANK = {OK: 0, DUE_SOON: 1, OVERDUE: 2}

VALID, EXPIRING, EXPIRED = "Valid", "Expiring Soon", "Expired"


# ---------------------------------------------------------------- preventive maintenance
def next_due(
	interval_distance: float,
	interval_days: int,
	last_odometer: float | None,
	last_date: date | str | None,
	baseline_odometer: float = 0,
	baseline_date: date | str | None = None,
) -> tuple[float | None, date | None]:
	"""Next due odometer and date for a service.

	When the service has never been done, the vehicle's starting odometer / acquisition date are used
	as the baseline, so a brand new plan is not immediately overdue.
	"""
	due_odometer = due_date = None
	if flt(interval_distance) > 0:
		start = flt(last_odometer) if last_odometer else flt(baseline_odometer)
		due_odometer = start + flt(interval_distance)
	if int(interval_days or 0) > 0:
		start_date = last_date or baseline_date
		if start_date:
			due_date = getdate(add_days(getdate(start_date), int(interval_days)))
	return due_odometer, due_date


def service_status(
	due_odometer: float | None,
	due_date: date | None,
	current_odometer: float,
	today: date | str,
	soon_distance: float = 500,
	soon_days: int = 7,
) -> str:
	"""Whichever trigger (distance or time) comes first decides the status."""
	today = getdate(today)
	status = OK
	if due_odometer is not None:
		remaining = flt(due_odometer) - flt(current_odometer)
		if remaining <= 0:
			return OVERDUE
		if remaining <= flt(soon_distance):
			status = DUE_SOON
	if due_date is not None:
		days_left = date_diff(getdate(due_date), today)
		if days_left < 0:
			return OVERDUE
		if days_left <= int(soon_days or 0):
			status = DUE_SOON
	return status


def worst_status(statuses) -> str:
	return max(statuses, key=lambda s: STATUS_RANK.get(s, 0), default=OK)


# ---------------------------------------------------------------- fuel
def fuel_efficiency(distance: float, quantity: float) -> float:
	"""Distance per fuel unit. 0 when it cannot be measured."""
	return flt(distance) / flt(quantity) if flt(quantity) > 0 and flt(distance) > 0 else 0.0


def full_tank_efficiency(fills: list[dict], current: dict) -> tuple[float, float, float]:
	"""Full-tank to full-tank efficiency for ``current``.

	``fills`` are the vehicle's earlier fills (any order) as dicts with ``odometer``, ``quantity``,
	``full_tank``. All fuel added after the previous full fill, including the current fill, was burned over
	the distance since that full fill. Returns (distance, fuel, efficiency); zeros when not measurable
	(first fill, or the current fill is a partial top-up).
	"""
	if not current.get("full_tank"):
		return 0.0, 0.0, 0.0
	earlier = sorted(
		(f for f in fills if flt(f["odometer"]) < flt(current["odometer"])), key=lambda f: flt(f["odometer"])
	)
	fuel = flt(current["quantity"])
	for fill in reversed(earlier):
		if fill.get("full_tank"):
			distance = flt(current["odometer"]) - flt(fill["odometer"])
			return distance, fuel, fuel_efficiency(distance, fuel)
		fuel += flt(fill["quantity"])
	return 0.0, 0.0, 0.0


def efficiency_variance(actual: float, target: float) -> float:
	"""Signed deviation from target in percent (negative = worse than target)."""
	if not flt(target) or not flt(actual):
		return 0.0
	return (flt(actual) - flt(target)) / flt(target) * 100


# ---------------------------------------------------------------- compliance
def expiry_status(expiry_date, today, alert_days: int = 30) -> tuple[str, int | None]:
	if not expiry_date:
		return VALID, None
	days_left = date_diff(getdate(expiry_date), getdate(today))
	if days_left < 0:
		return EXPIRED, days_left
	if days_left <= int(alert_days or 0):
		return EXPIRING, days_left
	return VALID, days_left


def should_alert(expiry_date, today, alert_days: int, last_alert_on=None) -> bool:
	"""Decide whether to send an expiry reminder today.

	Reminds once when the document enters the alert window, again 7 days and 1 day before, on the expiry
	day, and then weekly while it stays expired. ``last_alert_on`` prevents duplicates.
	"""
	if not expiry_date:
		return False
	expiry, today = getdate(expiry_date), getdate(today)
	last = getdate(last_alert_on) if last_alert_on else None
	if last == today:
		return False
	days_left = date_diff(expiry, today)
	alert_days = int(alert_days or 0)
	if days_left > alert_days:
		return False
	window_start = getdate(add_days(expiry, -alert_days))
	if last is None or last < window_start:
		return True
	if days_left in (7, 1, 0):
		return True
	return days_left < 0 and date_diff(today, last) >= 7


# ---------------------------------------------------------------- trips
def hours_between(start, end) -> float:
	if not (start and end):
		return 0.0
	delta = get_datetime(end) - get_datetime(start)
	return max(delta.total_seconds() / 3600.0, 0.0)


def trip_distance(start_odometer, end_odometer) -> float:
	if not (flt(start_odometer) and flt(end_odometer)):
		return 0.0
	return max(flt(end_odometer) - flt(start_odometer), 0.0)


# ---------------------------------------------------------------- tyres
def tyre_wear(
	distance_run: float, expected_life: float, tread_now=None, tread_new=None, tread_min=None
) -> float:
	"""Wear in percent. Uses the measured tread depth when available, otherwise distance against expected life."""
	if tread_now not in (None, "") and flt(tread_new) > flt(tread_min):
		used = (flt(tread_new) - flt(tread_now)) / (flt(tread_new) - flt(tread_min)) * 100
		return round(min(max(used, 0.0), 100.0), 1)
	if flt(expected_life) <= 0:
		return 0.0
	return round(min(flt(distance_run) / flt(expected_life) * 100, 100.0), 1)


# ---------------------------------------------------------------- drivers
INCIDENT_PENALTY = {"Minor": 5, "Moderate": 10, "Major": 20, "Critical": 35}
DELAY_PENALTY = 1


def safety_score(at_fault_incidents: list[str], other_incidents: int, delayed_trips: int) -> float:
	"""100 minus penalties: full penalty for at-fault incidents by severity, 2 points for other incidents
	and 1 point per delayed trip. Never below 0."""
	score = 100.0
	score -= sum(INCIDENT_PENALTY.get(sev, 10) for sev in at_fault_incidents)
	score -= 2 * int(other_incidents or 0)
	score -= DELAY_PENALTY * int(delayed_trips or 0)
	return max(round(score, 1), 0.0)
