<template>
	<section v-if="trip">
		<button class="fd-back" @click="back('/')">‹ {{ __("Trips") }}</button>
		<div class="fd-card">
			<div class="fd-trip__top">
				<span class="fd-pill" :class="'fd-pill--' + slug(trip.status)">{{ __(trip.status) }}</span>
				<span v-if="trip.is_delayed" class="fd-pill fd-pill--danger">{{ __("Late") }}</span>
				<span class="fd-muted fd-trip__id">{{ trip.name }}</span>
			</div>
			<div class="fd-trip__route fd-trip__route--lg">
				<div><span class="fd-dot fd-dot--start"></span>{{ trip.origin }}</div>
				<div><span class="fd-dot fd-dot--end"></span><b>{{ trip.destination }}</b></div>
			</div>
			<dl class="fd-facts">
				<div><dt>{{ __("Vehicle") }}</dt><dd>{{ trip.vehicle }}</dd></div>
				<div><dt>{{ __("Planned") }}</dt><dd>{{ formatDateTime(trip.planned_start) }} – {{ formatDateTime(trip.planned_end) }}</dd></div>
				<div v-if="trip.customer_name"><dt>{{ __("Customer") }}</dt><dd>{{ trip.customer_name }}</dd></div>
				<div v-if="trip.cargo_description"><dt>{{ __("Cargo") }}</dt><dd>{{ trip.cargo_description }}</dd></div>
				<div v-if="trip.start_odometer"><dt>{{ __("Start odometer") }}</dt><dd>{{ formatNumber(trip.start_odometer) }} {{ unit }}</dd></div>
				<div v-if="trip.distance"><dt>{{ __("Distance") }}</dt><dd>{{ formatNumber(trip.distance) }} {{ unit }}</dd></div>
			</dl>
			<p v-if="trip.dispatch_notes" class="fd-note">📝 {{ trip.dispatch_notes }}</p>

			<button v-if="canStart" class="fd-btn fd-btn--primary fd-btn--block fd-btn--lg" @click="dialog = 'start'">
				▶ {{ __("Start Trip") }}
			</button>
			<button v-if="trip.status === 'In Progress'" class="fd-btn fd-btn--success fd-btn--block fd-btn--lg" @click="askComplete">
				✓ {{ __("Complete Trip") }}
			</button>
		</div>

		<h3 class="fd-section" v-if="trip.stops.length">{{ __("Stops") }} · {{ doneCount }}/{{ trip.stops.length }}</h3>
		<div v-for="stop in trip.stops" :key="stop.name" class="fd-card fd-stop" :class="'fd-stop--' + slug(stop.status)">
			<div class="fd-stop__head">
				<span class="fd-stop__index">{{ stop.idx }}</span>
				<div class="fd-stop__title">
					<b>{{ stop.stop_name }}</b>
					<span class="fd-muted">{{ __(stop.stop_type) }} · {{ __(stop.status) }}</span>
				</div>
			</div>
			<p v-if="stop.address" class="fd-muted">{{ stop.address }}</p>
			<p v-if="stop.items_description">📦 {{ stop.items_description }}</p>
			<div class="fd-stop__actions">
				<a v-if="mapLink(stop)" class="fd-btn fd-btn--ghost" :href="mapLink(stop)" target="_blank" rel="noopener">🧭 {{ __("Navigate") }}</a>
				<a v-if="stop.contact_phone" class="fd-btn fd-btn--ghost" :href="'tel:' + stop.contact_phone">📞 {{ stop.contact_name || __("Call") }}</a>
				<template v-if="trip.status === 'In Progress'">
					<button v-if="stop.status === 'Pending'" class="fd-btn" @click="arrive(stop)">{{ __("Arrived") }}</button>
					<button
						v-if="stop.status === 'Pending' || stop.status === 'Arrived'"
						class="fd-btn fd-btn--primary"
						@click="navigate(`/trip/${encodeURIComponent(trip.name)}/stop/${stop.name}`)"
					>
						{{ stop.stop_type === "Pickup" ? __("Confirm Pickup") : __("Deliver") }}
					</button>
				</template>
			</div>
		</div>

		<h3 class="fd-section">{{ __("Expenses and Fuel") }}</h3>
		<div class="fd-card">
			<div v-for="e in trip.expenses" :key="e.name" class="fd-row">
				<span>{{ __(e.expense_type) }}</span>
				<span>{{ formatMoney(e.amount) }} <small class="fd-pill" :class="'fd-pill--' + slug(e.status)">{{ __(e.status) }}</small></span>
			</div>
			<div v-for="f in trip.fuel_logs" :key="f.name" class="fd-row">
				<span>⛽ {{ formatNumber(f.quantity, 1) }} {{ fuelUnit }}</span>
				<span>{{ formatMoney(f.total_amount) }}</span>
			</div>
			<p v-if="!trip.expenses.length && !trip.fuel_logs.length" class="fd-muted">{{ __("Nothing recorded yet.") }}</p>
			<div class="fd-stop__actions" v-if="trip.status !== 'Cancelled'">
				<button class="fd-btn fd-btn--ghost" @click="navigate(`/trip/${encodeURIComponent(trip.name)}/expense`)">＋ {{ __("Expense") }}</button>
				<button class="fd-btn fd-btn--ghost" @click="navigate(`/fuel/${encodeURIComponent(trip.name)}`)">＋ {{ __("Fuel") }}</button>
				<button class="fd-btn fd-btn--ghost" @click="navigate(`/incident/${encodeURIComponent(trip.name)}`)">⚠ {{ __("Incident") }}</button>
			</div>
		</div>

		<PromptDialog
			v-if="dialog === 'start'"
			:title="__('Start Trip')"
			:message="__('Enter the odometer reading shown on the dashboard.')"
			:label="__('Start odometer ({0})', [unit])"
			:confirm-label="__('Start')"
			:initial="trip.vehicle_odometer"
			@close="dialog = null"
			@confirm="start"
		/>
		<PromptDialog
			v-if="dialog === 'complete'"
			:title="__('Complete Trip')"
			:message="pendingMessage"
			:label="__('End odometer ({0})', [unit])"
			:confirm-label="__('Complete')"
			:initial="trip.vehicle_odometer"
			:min="trip.start_odometer"
			with-notes
			tone="success"
			@close="dialog = null"
			@confirm="complete"
		/>
	</section>
	<div v-else class="fd-empty">{{ __("Loading…") }}</div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { get, post } from "../api";
import {
	back, currentPosition, formatDateTime, formatMoney, formatNumber, loadContext, navigate, run, setting, toast,
} from "../store";
import PromptDialog from "../components/PromptDialog.vue";

const props = defineProps({ tripId: String });
const trip = ref(null);
const dialog = ref(null);

const unit = computed(() => setting("distance_unit", "km"));
const fuelUnit = computed(() => setting("fuel_unit", "Litre"));
const canStart = computed(() => ["Planned", "Dispatched"].includes(trip.value.status));
const pending = computed(() => trip.value.stops.filter((s) => ["Pending", "Arrived"].includes(s.status)));
const doneCount = computed(() => trip.value.stops.length - pending.value.length);
const pendingMessage = computed(() =>
	pending.value.length
		? __("{0} stop(s) are not finished and will be marked Skipped.", [pending.value.length])
		: __("All stops are done. Enter the final odometer reading.")
);

const slug = (s) => String(s || "").toLowerCase().replace(/\s+/g, "-");

function mapLink(stop) {
	if (stop.latitude && stop.longitude)
		return `https://www.google.com/maps/dir/?api=1&destination=${stop.latitude},${stop.longitude}`;
	if (stop.address) return `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(stop.address)}`;
	return null;
}

async function load() {
	try {
		trip.value = await get("get_trip", { trip: props.tripId });
	} catch (e) {
		toast(e.message, "error");
		navigate("/");
	}
}

async function start({ value }) {
	const pos = await currentPosition();
	const result = await run(
		() => post("start_trip", { trip: props.tripId, odometer: value, ...(pos || {}) }),
		__("Trip started. Drive safe!")
	);
	if (result) {
		trip.value = result;
		dialog.value = null;
		loadContext();
	}
}

function askComplete() {
	dialog.value = "complete";
}

async function complete({ value, notes }) {
	const result = await run(
		() => post("complete_trip", { trip: props.tripId, odometer: value, notes, skip_pending: pending.value.length ? 1 : 0 }),
		__("Trip completed")
	);
	if (result) {
		trip.value = result;
		dialog.value = null;
		loadContext();
	}
}

async function arrive(stop) {
	const result = await run(() => post("arrive_at_stop", { trip: props.tripId, stop: stop.name }));
	if (result) trip.value = result;
}

onMounted(load);
</script>
