// Shared desk helpers for FleetTrack.
frappe.provide("fleet_track");

fleet_track.STATUS_COLORS = {
	// vehicles
	Available: "green",
	"On Trip": "blue",
	"In Maintenance": "orange",
	"Out of Service": "red",
	Retired: "gray",
	// trips and stops
	Planned: "gray",
	Dispatched: "yellow",
	"In Progress": "blue",
	Completed: "green",
	Cancelled: "red",
	Pending: "orange",
	Arrived: "blue",
	Failed: "red",
	Skipped: "gray",
	// maintenance / compliance
	OK: "green",
	"Due Soon": "orange",
	Overdue: "red",
	Valid: "green",
	"Expiring Soon": "orange",
	Expired: "red",
	Renewed: "gray",
	Scheduled: "gray",
	// expenses / incidents
	Approved: "green",
	Rejected: "red",
	Reimbursed: "blue",
	Reported: "red",
	"Under Review": "orange",
	Resolved: "green",
	Closed: "gray",
	Delivered: "green",
	"Partially Delivered": "orange",
	// people / tyres
	Active: "green",
	"On Leave": "orange",
	Suspended: "red",
	Inactive: "gray",
	"In Stock": "blue",
	Fitted: "green",
	Scrapped: "gray",
};

fleet_track.indicator = function (status) {
	return [__(status), fleet_track.STATUS_COLORS[status] || "gray", "status,=," + status];
};

fleet_track.status_badge = function (status) {
	const color = fleet_track.STATUS_COLORS[status] || "gray";
	return `<span class="indicator-pill ${color}">${frappe.utils.escape_html(__(status || ""))}</span>`;
};

// Leaflet ships in every desk page up to Frappe 15; Frappe 16 loads it on demand
fleet_track.load_leaflet = () => (window.L ? Promise.resolve() : frappe.require(["leaflet.bundle.js", "leaflet.bundle.css"]));

// Frappe 15 and later have doctype_subscribe on frappe.realtime; Frappe 14 has it on frappe.socketio
fleet_track.realtime_doctype = (action, doctype) => {
	const client = frappe.realtime.doctype_subscribe ? frappe.realtime : frappe.socketio;
	if (client && client.socket && client[`doctype_${action}`]) client[`doctype_${action}`](doctype);
};

fleet_track.distance_unit = function () {
	return (frappe.boot.fleet_track && frappe.boot.fleet_track.distance_unit) || "km";
};

fleet_track.erpnext_installed = function () {
	return !!(frappe.boot.versions && frappe.boot.versions.erpnext);
};

// Open a new Service Record pre-filled for a vehicle and (optionally) the services that are due.
fleet_track.new_service_record = function ({ vehicle, service_types = [], incident = null, category = null }) {
	frappe
		.xcall("fleet_track.fleet_maintenance.doctype.service_record.service_record.get_service_defaults", {
			vehicle,
			service_types,
		})
		.then((defaults) => {
			frappe.model.with_doctype("Service Record", () => {
				const doc = frappe.model.get_new_doc("Service Record");
				doc.vehicle = vehicle;
				doc.odometer = defaults.odometer;
				if (incident) doc.incident = incident;
				doc.service_category = category || (incident ? "Accident Repair" : "Preventive");
				(defaults.items || []).forEach((item) => {
					const row = frappe.model.add_child(doc, "items");
					Object.assign(row, item);
				});
				frappe.set_route("Form", "Service Record", doc.name);
			});
		});
};

// Book an ERPNext Journal Entry from a FleetTrack document, then open it.
fleet_track.book_expense = function (frm, method) {
	frappe.confirm(__("Create a draft Journal Entry for this expense?"), () => {
		frm.call(method).then((r) => {
			if (r.message) {
				frm.reload_doc();
				frappe.show_alert({ message: __("Journal Entry {0} created", [r.message]), indicator: "green" });
				frappe.set_route("Form", "Journal Entry", r.message);
			}
		});
	});
};
