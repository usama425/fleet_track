// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

const TYRE_POSITIONS = ["Front Left", "Front Right", "Rear Left Outer", "Rear Left Inner", "Rear Right Outer", "Rear Right Inner", "Spare"];

frappe.ui.form.on("Tyre", {
	refresh(frm) {
		if (frm.is_new()) return;
		const odometer_field = (vehicle) => ({
			fieldname: "odometer",
			fieldtype: "Float",
			label: __("Odometer"),
			description: vehicle ? __("Leave empty to use the vehicle's current odometer") : "",
		});
		const action = (label, method, fields, primary) => {
			const btn = frm.add_custom_button(label, () =>
				frappe.prompt(fields, (values) => frm.call(method, values).then(() => frm.reload_doc()), label, label)
			, primary ? null : __("Actions"));
			if (primary) btn.addClass("btn-primary");
		};

		if (frm.doc.status === "In Stock") {
			action(__("Fit to Vehicle"), "fit", [
				{ fieldname: "vehicle", fieldtype: "Link", options: "Fleet Vehicle", label: __("Vehicle"), reqd: 1 },
				{ fieldname: "position", fieldtype: "Select", options: TYRE_POSITIONS.join("\n"), label: __("Position"), reqd: 1 },
				odometer_field(true),
				{ fieldname: "remarks", fieldtype: "Data", label: __("Remarks") },
			], true);
		}
		if (frm.doc.status === "Fitted") {
			action(__("Rotate"), "rotate", [
				{
					fieldname: "new_position", fieldtype: "Select", label: __("New Position"), reqd: 1,
					options: TYRE_POSITIONS.filter((p) => p !== frm.doc.position).join("\n"),
				},
				odometer_field(true),
				{ fieldname: "remarks", fieldtype: "Data", label: __("Remarks") },
			]);
			action(__("Remove"), "remove", [
				odometer_field(true),
				{ fieldname: "tread_depth", fieldtype: "Float", label: __("Tread Depth (mm)") },
				{ fieldname: "remarks", fieldtype: "Data", label: __("Remarks") },
			]);
		}
		if (frm.doc.status !== "Scrapped") {
			action(__("Record Inspection"), "inspect", [
				{ fieldname: "tread_depth", fieldtype: "Float", label: __("Tread Depth (mm)"), reqd: 1 },
				odometer_field(frm.doc.status === "Fitted"),
				{ fieldname: "remarks", fieldtype: "Data", label: __("Remarks") },
			]);
			action(__("Scrap"), "scrap", [
				odometer_field(frm.doc.status === "Fitted"),
				{ fieldname: "remarks", fieldtype: "Data", label: __("Reason"), reqd: 1 },
			]);
		}

		const wear = frm.doc.wear_percent || 0;
		frm.dashboard.add_progress(__("Wear"), wear, __("{0}% worn", [format_number(wear, null, 0)]));
	},
});
