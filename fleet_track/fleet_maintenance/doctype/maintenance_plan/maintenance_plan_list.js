frappe.listview_settings["Maintenance Plan"] = {
	add_fields: ["plan_status", "is_active"],
	get_indicator(doc) {
		if (!doc.is_active) return [__("Inactive"), "gray", "is_active,=,0"];
		return [__(doc.plan_status), fleet_track.STATUS_COLORS[doc.plan_status] || "gray", "plan_status,=," + doc.plan_status];
	},
};
