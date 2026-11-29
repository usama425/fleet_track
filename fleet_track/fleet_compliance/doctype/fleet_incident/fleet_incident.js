// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Fleet Incident", {
	setup(frm) {
		frm.set_query("trip", () => ({ filters: { vehicle: frm.doc.vehicle } }));
	},

	refresh(frm) {
		if (frm.is_new()) return;
		if (!frm.doc.service_record && ["Reported", "Under Review"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Create Repair Record"), () =>
				fleet_track.new_service_record({ vehicle: frm.doc.vehicle, incident: frm.doc.name, category: "Accident Repair" })
			);
		}
		if (frm.doc.status === "Reported") {
			frm.add_custom_button(__("Start Review"), () => frm.set_value("status", "Under Review").then(() => frm.save()));
		}
		if (!frm.doc.vehicle_drivable && !["Resolved", "Closed"].includes(frm.doc.status)) {
			frm.dashboard.set_headline_alert(
				`<div class="text-danger">${__("Vehicle {0} is off the road until this incident is resolved.", [frm.doc.vehicle])}</div>`
			);
		}
		if (frm.doc.latitude && frm.doc.longitude) {
			frm.add_custom_button(__("Open Location"), () =>
				window.open(`https://www.openstreetmap.org/?mlat=${frm.doc.latitude}&mlon=${frm.doc.longitude}#map=16/${frm.doc.latitude}/${frm.doc.longitude}`)
			);
		}
	},

	trip(frm) {
		if (!frm.doc.trip) return;
		frappe.db.get_value("Fleet Trip", frm.doc.trip, ["vehicle", "driver"]).then(({ message }) => {
			if (!message) return;
			frm.set_value("vehicle", message.vehicle);
			if (!frm.doc.driver) frm.set_value("driver", message.driver);
		});
	},
});
