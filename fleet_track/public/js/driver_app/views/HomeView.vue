<template>
	<section>
		<div class="fd-hello">
			<h2>{{ __("Hi {0}", [firstName]) }}</h2>
			<p v-if="vehicle" class="fd-muted">
				{{ vehicle.vehicle_name || vehicle.name }} · {{ vehicle.name }} ·
				{{ formatNumber(vehicle.current_odometer) }} {{ unit }}
			</p>
			<p v-else class="fd-muted">{{ __("No vehicle assigned") }}</p>
		</div>

		<div v-if="warnings.length" class="fd-card fd-card--warning">
			<b>{{ __("Attention") }}</b>
			<ul>
				<li v-for="w in warnings" :key="w">{{ w }}</li>
			</ul>
		</div>

		<h3 class="fd-section">{{ __("Current") }}</h3>
		<div v-if="loading" class="fd-empty">{{ __("Loading…") }}</div>
		<template v-else>
			<TripCard v-for="trip in active" :key="trip.name" :trip="trip" />
			<div v-if="!active.length" class="fd-empty">{{ __("No trip dispatched to you right now.") }}</div>

			<h3 class="fd-section">{{ __("Upcoming") }}</h3>
			<TripCard v-for="trip in upcoming" :key="trip.name" :trip="trip" />
			<div v-if="!upcoming.length" class="fd-empty">{{ __("Nothing planned yet.") }}</div>
		</template>

		<button class="fd-btn fd-btn--ghost fd-btn--block" @click="refresh">↻ {{ __("Refresh") }}</button>
	</section>
</template>

<script>
import { get } from "../api";
import { formatNumber, loadContext, setting, state, toast } from "../store";
import TripCard from "../components/TripCard.vue";

export default {
	name: "HomeView",
	components: { TripCard },
	data() {
		return { active: [], upcoming: [], loading: true };
	},
	computed: {
		driver: () => state.context.driver,
		vehicle: () => state.context.vehicle,
		unit: () => setting("distance_unit", "km"),
		firstName() {
			return (this.driver.full_name || "").split(" ")[0];
		},
		warnings() {
			const list = [];
			if (this.driver.license_status === "Expired") list.push(__("Your driving licence has expired."));
			else if (this.driver.license_status === "Expiring Soon")
				list.push(__("Your driving licence expires on {0}.", [this.driver.license_expiry]));
			if (this.vehicle && this.vehicle.document_issues) list.push(...this.vehicle.document_issues);
			if (state.gps.status === "denied")
				list.push(__("Location is blocked. Allow location access so dispatch can see you."));
			return list;
		},
	},
	mounted() {
		this.load();
	},
	methods: {
		formatNumber,
		async load() {
			this.loading = true;
			try {
				const [a, u] = await Promise.all([
					get("get_my_trips", { scope: "active" }),
					get("get_my_trips", { scope: "upcoming" }),
				]);
				this.active = a || [];
				this.upcoming = u || [];
			} catch (e) {
				toast(e.message, "error");
			} finally {
				this.loading = false;
			}
		},
		async refresh() {
			await Promise.all([loadContext(), this.load()]);
		},
	},
};
</script>
