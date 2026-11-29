<template>
	<section>
		<h2>{{ __("Trip History") }}</h2>
		<div v-if="loading" class="fd-empty">{{ __("Loading…") }}</div>
		<template v-else>
			<TripCard v-for="trip in trips" :key="trip.name" :trip="trip" />
			<div v-if="!trips.length" class="fd-empty">{{ __("No completed trips yet.") }}</div>
		</template>
	</section>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { get } from "../api";
import { toast } from "../store";
import TripCard from "../components/TripCard.vue";

const trips = ref([]);
const loading = ref(true);

onMounted(async () => {
	try {
		trips.value = (await get("get_my_trips", { scope: "history" })) || [];
	} catch (e) {
		toast(e.message, "error");
	} finally {
		loading.value = false;
	}
});
</script>
