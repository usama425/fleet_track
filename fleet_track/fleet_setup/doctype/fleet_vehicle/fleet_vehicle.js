// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Fleet Vehicle", {
	refresh(frm) {
		if (frm.is_new()) return;
		const unit = fleet_track.distance_unit();

		frm.add_custom_button(__("New Trip"), () =>
			frappe.new_doc("Fleet Trip", { vehicle: frm.doc.name, driver: frm.doc.assigned_driver })
		, __("Create"));
		frm.add_custom_button(__("Fuel Log"), () =>
			frappe.new_doc("Fuel Log", { vehicle: frm.doc.name, driver: frm.doc.assigned_driver, odometer: frm.doc.current_odometer })
		, __("Create"));
		frm.add_custom_button(__("Service Record"), () => fleet_track.new_service_record({ vehicle: frm.doc.name }), __("Create"));
		frm.add_custom_button(__("Vehicle Document"), () => frappe.new_doc("Vehicle Document", { vehicle: frm.doc.name }), __("Create"));
		frm.add_custom_button(__("Incident"), () =>
			frappe.new_doc("Fleet Incident", { vehicle: frm.doc.name, driver: frm.doc.assigned_driver })
		, __("Create"));

		if (frm.doc.last_latitude && frm.doc.last_longitude) {
			frm.add_custom_button(__("Show on Fleet Map"), () => {
				frappe.route_options = { vehicle: frm.doc.name };
				frappe.set_route("fleet-map");
			});
		}

		frappe
			.xcall("fleet_track.fleet_setup.doctype.fleet_vehicle.fleet_vehicle.get_vehicle_summary", { vehicle: frm.doc.name })
			.then((s) => render_summary(frm, s, unit));
	},

	vehicle_type(frm) {
		if (!frm.doc.vehicle_type) return;
		frappe.db.get_value("Vehicle Type", frm.doc.vehicle_type, ["default_fuel_type", "target_efficiency", "payload_capacity"]).then(({ message }) => {
			if (!message) return;
			if (!frm.doc.fuel_type) frm.set_value("fuel_type", message.default_fuel_type);
			if (!frm.doc.target_efficiency) frm.set_value("target_efficiency", message.target_efficiency);
			if (!frm.doc.payload_capacity) frm.set_value("payload_capacity", message.payload_capacity);
		});
	},
});

function render_summary(frm, s, unit) {
	const items = [
		{ label: __("Odometer"), value: `${format_number(frm.doc.current_odometer || 0, null, 0)} ${unit}` },
		{
			label: __("Maintenance"),
			value: s.plan ? __(s.plan.plan_status) : __("No plan"),
			color: s.plan ? { OK: "green", "Due Soon": "orange", Overdue: "red" }[s.plan.plan_status] : "orange",
		},
		{
			label: __("Documents"),
			value: s.document_issues.length ? __("{0} issue(s)", [s.document_issues.length]) : __("All valid"),
			color: s.document_issues.length ? "red" : "green",
		},
		{ label: __("Open Incidents"), value: s.open_incidents, color: s.open_incidents ? "red" : "" },
		{ label: __("Avg. Efficiency"), value: frm.doc.avg_efficiency ? format_number(frm.doc.avg_efficiency, null, 2) : "-" },
	];
	let html = `<div class="ft-summary">${items
		.map(
			(i) => `<div class="ft-summary__item ${i.color || ""}">
				<div class="label">${i.label}</div><div class="value">${frappe.utils.escape_html(String(i.value))}</div></div>`
		)
		.join("")}</div>`;

	const issues = [...s.document_issues];
	(s.due_items || []).forEach((d) => issues.push(`${d.service_type}: ${__(d.status)}`));
	if (s.open_trip) issues.unshift(__("On trip {0} to {1} ({2})", [s.open_trip.name, s.open_trip.destination, __(s.open_trip.status)]));
	if (issues.length) {
		html += `<ul class="ft-issues">${issues.map((i) => `<li>${frappe.utils.escape_html(i)}</li>`).join("")}</ul>`;
	}
	frm.dashboard.set_headline_alert(html);

	if (!s.plan) {
		frm.add_custom_button(__("Create Maintenance Plan"), () =>
			frappe
				.xcall("fleet_track.fleet_setup.doctype.fleet_vehicle.fleet_vehicle.create_maintenance_plan", { vehicle: frm.doc.name })
				.then((name) => name && frappe.set_route("Form", "Maintenance Plan", name))
		);
	} else if ((s.due_items || []).length) {
		frm.add_custom_button(__("Book Due Services"), () =>
			fleet_track.new_service_record({ vehicle: frm.doc.name, service_types: s.due_items.map((d) => d.service_type) })
		);
	}
}
