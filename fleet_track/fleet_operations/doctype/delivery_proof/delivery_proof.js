// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Delivery Proof", {
	setup(frm) {
		frm.set_query("trip", () => ({ filters: { status: "In Progress" } }));
	},

	refresh(frm) {
		frm.set_df_property("stop_row", "hidden", 1);
		if (frm.is_new() && frm.doc.trip) set_stop_options(frm);
		if (frm.doc.latitude && frm.doc.longitude) {
			frm.add_custom_button(__("Open Location"), () =>
				window.open(`https://www.openstreetmap.org/?mlat=${frm.doc.latitude}&mlon=${frm.doc.longitude}#map=17/${frm.doc.latitude}/${frm.doc.longitude}`)
			);
		}
	},

	trip(frm) {
		set_stop_options(frm);
	},
});

// Let desk users pick the stop by name; the row ID is stored behind the scenes.
function set_stop_options(frm) {
	if (!frm.doc.trip || !frm.is_new() || frm.doc.stop_row || frm._stop_prompt_for === frm.doc.trip) return;
	frm._stop_prompt_for = frm.doc.trip;
	frappe.db.get_doc("Fleet Trip", frm.doc.trip).then((trip) => {
		const open = (trip.stops || []).filter((s) => ["Pending", "Arrived"].includes(s.status));
		if (!open.length) {
			frappe.show_alert({ message: __("All stops on this trip are already done."), indicator: "orange" });
			return;
		}
		frappe.prompt(
			{
				fieldname: "stop",
				fieldtype: "Select",
				label: __("Stop"),
				reqd: 1,
				options: open.map((s) => ({ label: `${s.idx}. ${s.stop_name}`, value: s.name })),
			},
			({ stop }) => {
				const row = open.find((s) => s.name === stop);
				frm.set_value("stop_row", stop);
				frm.set_value("stop_name", row.stop_name);
				if (!frm.doc.recipient_phone && row.contact_phone) frm.set_value("recipient_phone", row.contact_phone);
			},
			__("Which stop is this for?")
		);
	});
}
