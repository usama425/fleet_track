// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Maintenance Plan", {
	refresh(frm) {
		if (frm.is_new()) return;
		const due = (frm.doc.items || []).filter((i) => i.status !== "OK");
		if (due.length) {
			frm.add_custom_button(__("Book Due Services"), () =>
				fleet_track.new_service_record({ vehicle: frm.doc.vehicle, service_types: due.map((i) => i.service_type) })
			).addClass("btn-primary");
		}
		frm.add_custom_button(__("Service History"), () => frappe.set_route("List", "Service Record", { vehicle: frm.doc.vehicle }));
		const colors = { OK: "green", "Due Soon": "orange", Overdue: "red" };
		frm.dashboard.add_indicator(__("Plan: {0}", [__(frm.doc.plan_status)]), colors[frm.doc.plan_status]);
		frm.dashboard.add_indicator(
			__("Odometer: {0} {1}", [format_number(frm.doc.current_odometer || 0, null, 0), fleet_track.distance_unit()]),
			"blue"
		);
	},
});

frappe.ui.form.on("Maintenance Plan Item", {
	service_type(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.service_type) return;
		frappe.db.get_value("Service Type", row.service_type, ["interval_distance", "interval_days"]).then(({ message }) => {
			if (!message) return;
			frappe.model.set_value(cdt, cdn, "interval_distance", message.interval_distance);
			frappe.model.set_value(cdt, cdn, "interval_days", message.interval_days);
		});
	},
});
