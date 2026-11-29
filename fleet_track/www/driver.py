import frappe
from frappe import _

from fleet_track.utils.permissions import get_driver_for_user

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/driver"
		raise frappe.Redirect

	if not get_driver_for_user():
		frappe.throw(
			_(
				"Your login is not linked to a driver profile. Ask your fleet manager to send you a driver app invite."
			),
			frappe.PermissionError,
		)

	context.no_breadcrumbs = True
	context.show_sidebar = False
	context.title = _("FleetTrack Driver")
	return context
