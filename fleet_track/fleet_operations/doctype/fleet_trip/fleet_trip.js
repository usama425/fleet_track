// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Fleet Trip", {
	setup(frm) {
		frm.set_query("vehicle", () => ({ filters: { status: ["not in", ["Retired"]] } }));
		frm.set_query("driver", () => ({ filters: { status: "Active" } }));
	},

	refresh(frm) {
		frm.set_df_property("stops", "read_only", ["Completed", "Cancelled"].includes(frm.doc.status) ? 1 : 0);
		if (frm.is_new()) return;
		const unit = fleet_track.distance_unit();
		const status = frm.doc.status;

		if (status === "Planned") {
			frm.add_custom_button(__("Dispatch"), () =>
				frm.call("dispatch_trip").then(() => {
					frm.reload_doc();
					frappe.show_alert({ message: __("Trip dispatched and driver notified"), indicator: "green" });
				})
			).addClass("btn-primary");
		}
		if (["Planned", "Dispatched"].includes(status)) {
			const btn = frm.add_custom_button(__("Start Trip"), () => prompt_odometer(frm, "start"));
			if (status === "Dispatched") btn.addClass("btn-primary");
		}
		if (status === "In Progress") {
			frm.add_custom_button(__("Complete Trip"), () => prompt_odometer(frm, "complete")).addClass("btn-primary");
		}
		if (["Planned", "Dispatched", "In Progress"].includes(status)) {
			frm.add_custom_button(__("Cancel Trip"), () => {
				frappe.prompt(
					{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
					({ reason }) => frm.call("cancel_with_reason", { reason }).then(() => frm.reload_doc()),
					__("Cancel Trip"),
					__("Cancel Trip")
				);
			}, __("Actions"));
		}
		if (status !== "Cancelled") {
			frm.add_custom_button(__("Trip Expense"), () => frappe.new_doc("Trip Expense", { trip: frm.doc.name }), __("Create"));
			frm.add_custom_button(__("Fuel Log"), () =>
				frappe.new_doc("Fuel Log", { vehicle: frm.doc.vehicle, driver: frm.doc.driver, trip: frm.doc.name })
			, __("Create"));
			frm.add_custom_button(__("Incident"), () =>
				frappe.new_doc("Fleet Incident", { vehicle: frm.doc.vehicle, driver: frm.doc.driver, trip: frm.doc.name })
			, __("Create"));
		}
		if (["In Progress", "Completed"].includes(status)) {
			frm.add_custom_button(__("Show Route"), () => {
				frappe.route_options = { trip: frm.doc.name };
				frappe.set_route("fleet-map");
			});
		}

		show_progress(frm, unit);
		if (["Planned", "Dispatched"].includes(status)) show_readiness(frm);
	},

	vehicle(frm) {
		if (!frm.doc.vehicle || frm.doc.driver) return;
		frappe.db.get_value("Fleet Vehicle", frm.doc.vehicle, "assigned_driver").then(({ message }) => {
			if (message && message.assigned_driver) frm.set_value("driver", message.assigned_driver);
		});
	},

	planned_start(frm) {
		if (frm.doc.planned_start && !frm.doc.planned_end) {
			// default to an 8-hour window
			frm.set_value("planned_end", moment(frm.doc.planned_start).add(8, "hours").format("YYYY-MM-DD HH:mm:ss"));
		}
	},
});

function prompt_odometer(frm, action) {
	frappe.db.get_value("Fleet Vehicle", frm.doc.vehicle, "current_odometer").then(({ message }) => {
		const current = (message && message.current_odometer) || 0;
		const pending = (frm.doc.stops || []).filter((s) => ["Pending", "Arrived"].includes(s.status));
		const fields = [
			{
				fieldname: "odometer",
				fieldtype: "Float",
				label: action === "start" ? __("Start Odometer") : __("End Odometer"),
				reqd: 1,
				default: current,
				description: __("Vehicle odometer is currently {0} {1}", [format_number(current, null, 0), fleet_track.distance_unit()]),
			},
		];
		if (action === "complete") {
			fields.push({ fieldname: "notes", fieldtype: "Small Text", label: __("Notes") });
			if (pending.length) {
				fields.push({
					fieldname: "skip_pending",
					fieldtype: "Check",
					label: __("Mark {0} unfinished stop(s) as Skipped", [pending.length]),
					reqd: 0,
				});
			}
		}
		frappe.prompt(
			fields,
			(values) => {
				const method = action === "start" ? "start_trip" : "complete_trip";
				const args = action === "start"
					? { start_odometer: values.odometer }
					: { end_odometer: values.odometer, notes: values.notes, skip_pending: values.skip_pending ? 1 : 0 };
				frm.call(method, args).then(() => frm.reload_doc());
			},
			action === "start" ? __("Start Trip") : __("Complete Trip"),
			action === "start" ? __("Start") : __("Complete")
		);
	});
}

function show_progress(frm, unit) {
	const stops = frm.doc.stops || [];
	const done = stops.filter((s) => ["Completed", "Failed", "Skipped"].includes(s.status)).length;
	if (stops.length) {
		frm.dashboard.add_progress(__("Stops"), (done / stops.length) * 100, __("{0} of {1} stops done", [done, stops.length]));
	}
	if (frm.doc.distance) frm.dashboard.add_indicator(__("Distance: {0} {1}", [format_number(frm.doc.distance, null, 0), unit]), "blue");
	if (frm.doc.is_delayed) frm.dashboard.add_indicator(__("Delayed"), "red");
	if (frm.doc.trip_charge || frm.doc.total_cost) {
		frm.dashboard.add_indicator(
			__("Profit: {0}", [format_currency(frm.doc.profit || 0)]),
			(frm.doc.profit || 0) >= 0 ? "green" : "red"
		);
	}
}

function show_readiness(frm) {
	frm.call("get_readiness").then(({ message }) => {
		if (!message) return;
		const { blocking, warnings } = message;
		if (!blocking.length && !warnings.length) {
			frm.dashboard.set_headline_alert(`<div class="text-success">✔ ${__("Vehicle and driver are ready for dispatch.")}</div>`);
			return;
		}
		const list = (items, cls) => items.map((i) => `<li class="${cls}">${frappe.utils.escape_html(i)}</li>`).join("");
		frm.dashboard.set_headline_alert(
			`<b>${blocking.length ? __("Cannot dispatch yet") : __("Check before dispatch")}</b>
			<ul class="ft-issues">${list(blocking, "text-danger")}${list(warnings, "text-warning")}</ul>`
		);
	});
}

frappe.ui.form.on("Fleet Trip Stop", {
	stops_add(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.planned_arrival && frm.doc.planned_start) frappe.model.set_value(cdt, cdn, "planned_arrival", frm.doc.planned_start);
	},
});
