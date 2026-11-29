<template>
	<section>
		<button v-if="tripId" class="fd-back" @click="back(`/trip/${encodeURIComponent(tripId)}`)">‹ {{ __("Trip") }}</button>
		<h2>{{ __("Report an Incident") }}</h2>
		<p class="fd-muted">{{ __("Accident, breakdown, fine or damage. Your manager is alerted immediately for serious incidents.") }}</p>
		<div v-if="sent" class="fd-card fd-card--success">
			<b>{{ __("Reported as {0}", [sent]) }}</b>
			<p>{{ __("Stay safe. Your fleet manager will contact you.") }}</p>
			<button class="fd-btn" @click="navigate('/')">{{ __("Back to trips") }}</button>
		</div>
		<form v-else class="fd-card fd-form" @submit.prevent="submit">
			<label class="fd-label">{{ __("What happened?") }} *</label>
			<div class="fd-chips">
				<button
					v-for="t in types"
					:key="t"
					type="button"
					class="fd-chip"
					:class="{ active: form.incident_type === t }"
					@click="form.incident_type = t"
				>
					{{ __(t) }}
				</button>
			</div>
			<label class="fd-label">{{ __("Severity") }}</label>
			<select v-model="form.severity" class="fd-input">
				<option v-for="s in severities" :key="s" :value="s">{{ __(s) }}</option>
			</select>
			<label class="fd-label">{{ __("Details") }} *</label>
			<textarea v-model.trim="form.description" class="fd-input" rows="4" required></textarea>
			<label class="fd-label">{{ __("Location") }}</label>
			<input v-model.trim="form.location" class="fd-input" :placeholder="__('Road, landmark or city')" />
			<label class="fd-check"><input v-model="form.vehicle_drivable" type="checkbox" /> {{ __("The vehicle can still be driven") }}</label>
			<label class="fd-check"><input v-model="form.injuries" type="checkbox" /> {{ __("Someone was injured") }}</label>
			<label class="fd-label">{{ __("Photo") }}</label>
			<PhotoInput v-model="form.photo" />
			<button type="submit" class="fd-btn fd-btn--danger fd-btn--block fd-btn--lg">{{ __("Send Report") }}</button>
		</form>
	</section>
</template>

<script>
import { post } from "../api";
import { back, currentPosition, navigate, run, state, toast } from "../store";
import PhotoInput from "../components/PhotoInput.vue";

export default {
	name: "IncidentView",
	components: { PhotoInput },
	props: { tripId: String },
	data() {
		return {
			sent: null,
			form: {
				incident_type: "",
				severity: "Minor",
				description: "",
				location: "",
				vehicle_drivable: true,
				injuries: false,
				photo: "",
			},
		};
	},
	computed: {
		types: () => state.context.options.incident_types || [],
		severities: () => state.context.options.severities || [],
	},
	methods: {
		back,
		navigate,
		async submit() {
			if (!this.form.incident_type) return toast(__("Choose what happened."), "error");
			const pos = await currentPosition(5000);
			const saved = await run(() =>
				post("report_incident", { ...this.form, trip: this.tripId || state.context.active_trip, ...(pos || {}) })
			);
			if (saved) this.sent = saved.name;
		},
	},
};
</script>
