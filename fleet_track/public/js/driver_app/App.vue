<template>
	<div class="fd-app">
		<header class="fd-header">
			<div class="fd-header__brand" @click="navigate('/')">
				<img src="/assets/fleet_track/images/fleettrack-logo.svg" alt="" width="28" height="28" />
				<span>FleetTrack</span>
			</div>
			<div class="fd-header__right">
				<span v-if="state.gps.status !== 'off'" class="fd-gps" :class="'fd-gps--' + state.gps.status" :title="gpsTitle">
					<span class="fd-gps__dot"></span>{{ gpsLabel }}
				</span>
				<a class="fd-header__logout" href="#/" :title="__('Log out')" @click.prevent="logout">⎋</a>
			</div>
		</header>

		<main class="fd-main">
			<div v-if="!state.ready" class="fd-empty">{{ __("Loading…") }}</div>
			<div v-else-if="state.error" class="fd-card fd-card--danger">
				<h3>{{ __("Cannot open the driver app") }}</h3>
				<p>{{ state.error }}</p>
				<button class="fd-btn" @click="reload">{{ __("Try again") }}</button>
			</div>
			<component v-else :is="view" :key="routeKey" v-bind="state.route.params" />
		</main>

		<nav v-if="state.ready && !state.error" class="fd-nav">
			<a :class="{ active: state.route.name === 'home' || state.route.name === 'trip' }" href="#/">
				<span class="fd-nav__icon">🚚</span>{{ __("Trips") }}
			</a>
			<a :class="{ active: state.route.name === 'fuel' }" href="#/fuel">
				<span class="fd-nav__icon">⛽</span>{{ __("Fuel") }}
			</a>
			<a :class="{ active: state.route.name === 'incident' }" href="#/incident">
				<span class="fd-nav__icon">⚠️</span>{{ __("Report") }}
			</a>
			<a :class="{ active: state.route.name === 'history' }" href="#/history">
				<span class="fd-nav__icon">🕘</span>{{ __("History") }}
			</a>
			<a :class="{ active: state.route.name === 'profile' }" href="#/profile">
				<span class="fd-nav__icon">👤</span>{{ __("Me") }}
			</a>
		</nav>

		<transition name="fd-fade">
			<div v-if="state.toast" class="fd-toast" :class="'fd-toast--' + state.toast.kind" @click="state.toast = null">
				{{ state.toast.message }}
			</div>
		</transition>
		<div v-if="state.busy" class="fd-busy"><div class="fd-spinner"></div></div>
	</div>
</template>

<script setup>
import { computed, onMounted } from "vue";
import { logout } from "./api";
import { state, init, loadContext, navigate } from "./store";
import HomeView from "./views/HomeView.vue";
import TripView from "./views/TripView.vue";
import DeliveryView from "./views/DeliveryView.vue";
import FuelView from "./views/FuelView.vue";
import ExpenseView from "./views/ExpenseView.vue";
import IncidentView from "./views/IncidentView.vue";
import HistoryView from "./views/HistoryView.vue";
import ProfileView from "./views/ProfileView.vue";

const VIEWS = {
	home: HomeView,
	trip: TripView,
	delivery: DeliveryView,
	fuel: FuelView,
	expense: ExpenseView,
	incident: IncidentView,
	history: HistoryView,
	profile: ProfileView,
};

const view = computed(() => VIEWS[state.route.name] || HomeView);
const routeKey = computed(() => state.route.name + JSON.stringify(state.route.params));

const gpsLabel = computed(
	() =>
		({
			on: __("GPS on"),
			starting: __("GPS…"),
			denied: __("GPS off"),
			unsupported: __("No GPS"),
		})[state.gps.status] || ""
);
const gpsTitle = computed(() =>
	state.gps.error
		? state.gps.error
		: state.gps.lastSent
		? __("Last location sent at {0}", [state.gps.lastSent.toLocaleTimeString()])
		: ""
);

function reload() {
	state.ready = false;
	loadContext();
}

onMounted(init);
</script>
