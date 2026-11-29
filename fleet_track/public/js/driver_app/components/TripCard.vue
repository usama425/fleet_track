<template>
	<a class="fd-card fd-trip" :href="'#/trip/' + encodeURIComponent(trip.name)">
		<div class="fd-trip__top">
			<span class="fd-pill" :class="'fd-pill--' + slug(trip.status)">{{ __(trip.status) }}</span>
			<span v-if="trip.is_delayed" class="fd-pill fd-pill--danger">{{ __("Late") }}</span>
			<span class="fd-muted fd-trip__id">{{ trip.name }}</span>
		</div>
		<div class="fd-trip__route">
			<div><span class="fd-dot fd-dot--start"></span>{{ trip.origin }}</div>
			<div><span class="fd-dot fd-dot--end"></span><b>{{ trip.destination }}</b></div>
		</div>
		<div class="fd-trip__meta">
			<span>🕒 {{ formatDateTime(trip.actual_start || trip.planned_start) }}</span>
			<span>🚚 {{ trip.vehicle }}</span>
			<span v-if="trip.stop_count">📍 {{ trip.stops_done }}/{{ trip.stop_count }}</span>
			<span v-if="trip.distance">🛣 {{ formatNumber(trip.distance) }} {{ unit }}</span>
		</div>
	</a>
</template>

<script>
import { formatDateTime, formatNumber, setting } from "../store";

export default {
	name: "TripCard",
	props: { trip: { type: Object, required: true } },
	computed: {
		unit: () => setting("distance_unit", "km"),
	},
	methods: {
		formatDateTime,
		formatNumber,
		slug: (s) => String(s || "").toLowerCase().replace(/\s+/g, "-"),
	},
};
</script>
