app_name = "fleet_track"
app_title = "FleetTrack"
app_publisher = "Usama Abdullah"
app_description = "Fleet, trip and vehicle maintenance management: vehicles, drivers, trips with proof of delivery, fuel analytics, preventive maintenance, tyres, compliance and a mobile driver app"
app_email = "uabdullah425@gmail.com"
app_license = "MIT"
# ERPNext is optional. When it is installed, FleetTrack adds accounting fields and can book
# maintenance, fuel and trip expenses as Journal Entries.
required_apps = ["frappe"]

add_to_apps_screen = [
	{
		"name": "fleet_track",
		"logo": "/assets/fleet_track/images/fleettrack-logo.svg",
		"title": "FleetTrack",
		"route": "/desk/fleettrack",
		"has_permission": "fleet_track.utils.permissions.has_app_permission",
	}
]

# Assets
app_include_css = "/assets/fleet_track/css/fleet_track.css"
app_include_js = "/assets/fleet_track/js/fleet_track.js"

boot_session = "fleet_track.utils.boot.boot_session"

# Installation
after_install = "fleet_track.install.after_install"
after_migrate = "fleet_track.install.after_migrate"
before_uninstall = "fleet_track.install.before_uninstall"
before_tests = "fleet_track.install.before_tests"

# Driver app (portal)
portal_menu_items = [
	{"title": "Driver App", "route": "/driver", "role": "Driver"},
]
role_home_page = {"Driver": "driver"}

# Drivers only ever see their own records
permission_query_conditions = {
	"Fleet Trip": "fleet_track.utils.permissions.trip_query",
	"Fleet Driver": "fleet_track.utils.permissions.driver_query",
	"Fleet Vehicle": "fleet_track.utils.permissions.vehicle_query",
	"Fuel Log": "fleet_track.utils.permissions.fuel_log_query",
	"Trip Expense": "fleet_track.utils.permissions.trip_expense_query",
	"Delivery Proof": "fleet_track.utils.permissions.delivery_proof_query",
	"Fleet Incident": "fleet_track.utils.permissions.incident_query",
	"Vehicle Document": "fleet_track.utils.permissions.vehicle_document_query",
	"Vehicle Location Log": "fleet_track.utils.permissions.location_log_query",
}

has_permission = {
	"Fleet Trip": "fleet_track.utils.permissions.has_driver_permission",
	"Fleet Driver": "fleet_track.utils.permissions.has_driver_record_permission",
	"Fleet Vehicle": "fleet_track.utils.permissions.has_vehicle_permission",
	"Fuel Log": "fleet_track.utils.permissions.has_driver_permission",
	"Trip Expense": "fleet_track.utils.permissions.has_driver_permission",
	"Delivery Proof": "fleet_track.utils.permissions.has_driver_permission",
	"Fleet Incident": "fleet_track.utils.permissions.has_driver_permission",
	"Vehicle Document": "fleet_track.utils.permissions.has_vehicle_document_permission",
	"Vehicle Location Log": "fleet_track.utils.permissions.has_driver_permission",
}

# ERPNext Journal Entries booked from FleetTrack (these hooks are inert when ERPNext is not installed)
doc_events = {
	"Journal Entry": {
		"on_submit": "fleet_track.utils.accounting.on_journal_entry_submit",
		"on_cancel": "fleet_track.utils.accounting.on_journal_entry_cancel",
		"on_trash": "fleet_track.utils.accounting.on_journal_entry_trash",
	},
	"User": {
		"on_trash": "fleet_track.utils.permissions.unlink_user_on_delete",
	},
}

scheduler_events = {
	"hourly": [
		"fleet_track.tasks.flag_delayed_trips",
	],
	"daily": [
		"fleet_track.tasks.refresh_maintenance_plans",
		"fleet_track.tasks.refresh_compliance",
		"fleet_track.tasks.update_driver_scores",
		"fleet_track.tasks.purge_location_history",
	],
	"weekly": [
		"fleet_track.tasks.send_weekly_digest",
	],
}

jinja = {
	"methods": [
		"fleet_track.utils.jinja.get_fleet_settings",
		"fleet_track.utils.jinja.format_distance",
	],
}
