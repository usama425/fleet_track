frappe.views.calendar["Fleet Trip"] = {
	field_map: {
		start: "planned_start",
		end: "planned_end",
		id: "name",
		title: "title",
	},
	filters: [
		{ fieldtype: "Link", fieldname: "vehicle", options: "Fleet Vehicle", label: __("Vehicle") },
		{ fieldtype: "Link", fieldname: "driver", options: "Fleet Driver", label: __("Driver") },
		{
			fieldtype: "Select",
			fieldname: "status",
			options: "\nPlanned\nDispatched\nIn Progress\nCompleted\nCancelled",
			label: __("Status"),
		},
	],
	get_events_method: "frappe.desk.calendar.get_events",
};
