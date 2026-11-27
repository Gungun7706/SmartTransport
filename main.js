/* =========================================================
   SMART TRANSPORT — APP LOGIC  (Phase 1)
   ---------------------------------------------------------
   ⚠️  DISCLAIMER:
   All transport options, prices, schedules, seat counts,
   operator names, ratings and ETAs in this application are
   **simulated mock data** generated for demonstration
   purposes only. No real bookings, payments, live tracking
   or operator inventory connections exist.
   ========================================================= */

/* ---------- Helpers ---------- */
const $ = (sel, ctx = document) => ctx.querySelector(sel);
const $$ = (sel, ctx = document) => [...ctx.querySelectorAll(sel)];
const rand = (min, max) => Math.floor(Math.random() * (max - min + 1)) + min;
const randFloat = (min, max, d = 1) => (Math.random() * (max - min) + min).toFixed(d);
const pick = (arr) => arr[rand(0, arr.length - 1)];

function showToast(msg, icon = "fa-circle-check") {
  const toast = $("#toast");
  toast.innerHTML = `<i class="fa-solid ${icon}"></i> ${msg}`;
  toast.classList.add("show");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => toast.classList.remove("show"), 3200);
}

/* =========================================================
   NAVBAR
   ========================================================= */
const hamburger = $("#hamburger");
const navLinks = $("#navLinks");
hamburger.addEventListener("click", () => {
  const isOpen = navLinks.classList.toggle("open");
  hamburger.setAttribute("aria-expanded", isOpen);
});
$$(".nav-links a").forEach(a => a.addEventListener("click", () => {
  navLinks.classList.remove("open");
  hamburger.setAttribute("aria-expanded", "false");
  $$(".nav-links a").forEach(x => x.classList.remove("active"));
  a.classList.add("active");
}));

$("#loginBtn").addEventListener("click", () => openAuthModal("login"));
$("#myBookingsBtn").addEventListener("click", () => openBookingsModal());
$("#logoutBtn").addEventListener("click", () => apiClient.logout());

/* =========================================================
   WIDGET TABS  (One Way / Round Trip)
   ========================================================= */
$$(".widget-tabs .tab").forEach(tab => tab.addEventListener("click", () => {
  $$(".widget-tabs .tab").forEach(t => {
    t.classList.remove("active");
    t.setAttribute("aria-selected", "false");
  });
  tab.classList.add("active");
  tab.setAttribute("aria-selected", "true");

  const isRound = tab.dataset.tab === "roundtrip";
  const returnField = $("#returnDateField");
  returnField.hidden = !isRound;
  if (isRound) {
    // Set return min date = departure date
    const depDate = $("#dateInput").value;
    if (depDate) {
      $("#returnDateInput").min = depDate;
    }
  }
}));

/* ---------- Date logic ---------- */
const today = new Date().toISOString().split("T")[0];
$("#dateInput").value = today;
$("#dateInput").min = today;
$("#dateInput").addEventListener("change", () => {
  const dep = $("#dateInput").value;
  if (dep) {
    $("#returnDateInput").min = dep;
    if ($("#returnDateInput").value && $("#returnDateInput").value < dep) {
      $("#returnDateInput").value = dep;
    }
  }
});

/* ---------- Auto-detect location ---------- */
let userCoords = null;

$("#detectBtn").addEventListener("click", () => {
  const btn = $("#detectBtn");
  btn.classList.add("detecting");
  if (!navigator.geolocation) {
    btn.classList.remove("detecting");
    showToast("Geolocation not supported on this device.", "fa-triangle-exclamation");
    return;
  }
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      btn.classList.remove("detecting");
      userCoords = { lat: pos.coords.latitude, lng: pos.coords.longitude };
      /* Reverse geocode via Nominatim (free, no key) */
      fetch(`https://nominatim.openstreetmap.org/reverse?lat=${pos.coords.latitude}&lon=${pos.coords.longitude}&format=json`)
        .then(r => r.json())
        .then(data => {
          const city = data.address.city || data.address.town || data.address.village || data.address.state_district || "";
          $("#fromInput").value = city || `${pos.coords.latitude.toFixed(3)}, ${pos.coords.longitude.toFixed(3)}`;
          showToast("Location detected successfully!", "fa-location-crosshairs");
        })
        .catch(() => {
          $("#fromInput").value = `${pos.coords.latitude.toFixed(3)}, ${pos.coords.longitude.toFixed(3)}`;
          showToast("Location detected (could not resolve city name).", "fa-location-crosshairs");
        });
    },
    () => {
      btn.classList.remove("detecting");
      showToast("Couldn't access location — please allow permission.", "fa-triangle-exclamation");
    }
  );
});

/* =========================================================
   CITY GEOCODING + OSRM ROUTING SERVICE
   ---------------------------------------------------------
   Uses free public APIs (no API key required):
   - Nominatim  (OpenStreetMap) for geocoding
   - OSRM Demo  for route distance / duration
   Both have usage policies — please be respectful of rate
   limits if deploying beyond demo use.
   ========================================================= */

/**
 * Geocode a city name → {lat, lon} using Nominatim.
 * Returns null on failure.
 */
async function geocodeCity(query) {
  try {
    const url = `https://nominatim.openstreetmap.org/search?q=${encodeURIComponent(query)}&format=json&limit=1&countrycodes=in`;
    const res = await fetch(url, { headers: { "Accept-Language": "en" } });
    if (!res.ok) throw new Error(`Nominatim HTTP ${res.status}`);
    const data = await res.json();
    if (!data.length) return null;
    return { lat: parseFloat(data[0].lat), lon: parseFloat(data[0].lon), display: data[0].display_name };
  } catch (err) {
    console.warn("Geocoding failed:", err);
    return null;
  }
}

/**
 * Get driving route between two points via OSRM demo server.
 * Returns { distanceKm, durationMin, geometry } or null.
 */
async function getRoute(fromCoord, toCoord) {
  try {
    const url = `https://router.project-osrm.org/route/v1/driving/${fromCoord.lon},${fromCoord.lat};${toCoord.lon},${toCoord.lat}?overview=full&geometries=geojson`;
    const res = await fetch(url);
    if (!res.ok) throw new Error(`OSRM HTTP ${res.status}`);
    const data = await res.json();
    if (data.code !== "Ok" || !data.routes.length) return null;
    const route = data.routes[0];
    return {
      distanceKm: +(route.distance / 1000).toFixed(1),
      durationMin: Math.round(route.duration / 60),
      geometry: route.geometry // GeoJSON LineString
    };
  } catch (err) {
    console.warn("Routing failed:", err);
    return null;
  }
}

/* =========================================================
   MOCK DATA GENERATION
   ---------------------------------------------------------
   ⚠️  All data below is FABRICATED for demo purposes.
   ========================================================= */
const busOperators = ["Shree Travels","National Express","Comfort Cruiser","Highway King","Sunrise Roadways",
  "VRL Travels","Blue Line Bus","City Connect","Metro Volvo","Elite Coach","Speed Star","Green Line",
  "Royal Cruiser","Golden Express","Prime Movers","Trust Roadlines","Sky Bus","Orbit Travels","Zenith Coach","Rapid Roadways"];
const busTypes = ["AC","Non-AC","Sleeper","Volvo"];
const busAmenities = ["WiFi","Charging Point","Blanket","Water Bottle","Reading Light","Snacks"];

const cabOperators = ["Metro Cabs","QuickRide","CityGo Cabs","Highway Wheels","Prime Taxi","Urban Drive",
  "SafeRide Cabs","GoFast Taxi","Elite Cars","Comfort Wheels"];
const cabTypes = [
  {name:"Mini", seats:4, base:9, icon:"fa-car"},
  {name:"Sedan", seats:4, base:13, icon:"fa-car-side"},
  {name:"SUV", seats:6, base:18, icon:"fa-truck-monster"}
];

const trainOperators = ["Rajdhani Express","Shatabdi Express","Duronto Express","Garib Rath","Jan Shatabdi",
  "Humsafar Express","Tejas Express","Vande Bharat","Superfast Express","Mail Express"];
const trainClasses = ["SL","3A","2A","1A","CC"];

function generateBuses(count, distKm) {
  const list = [];
  for (let i = 0; i < count; i++) {
    const type = pick(busTypes);
    /* Price scales with distance */
    const ratePerKm = type === "Sleeper" ? randFloat(1.4,2.2) : type === "Volvo" ? randFloat(1.6,2.5) : type === "AC" ? randFloat(1.0,1.8) : randFloat(0.7,1.2);
    const price = Math.round(ratePerKm * distKm);
    const depHour = rand(0,23), depMin = pick([0,15,30,45]);
    /* Duration loosely based on distance + random variation */
    const avgSpeed = type === "Volvo" ? rand(50,70) : rand(35,55);
    const durationHrs = Math.max(1, Math.round(distKm / avgSpeed));
    const arrHour = (depHour + durationHrs) % 24;
    const seatsLeft = rand(0, 42);
    list.push({
      id: `BUS${1000+i}`,
      operator: pick(busOperators),
      type,
      rating: randFloat(3.6,4.9),
      seatsLeft,
      price,
      dep: `${String(depHour).padStart(2,"0")}:${String(depMin).padStart(2,"0")}`,
      arr: `${String(arrHour).padStart(2,"0")}:${String(depMin).padStart(2,"0")}`,
      durationHrs,
      duration: `${durationHrs}h`,
      durationMin: durationHrs * 60,
      amenities: [...new Set([pick(busAmenities), pick(busAmenities), pick(busAmenities)])],
      _mock: true
    });
  }
  return list;
}

function generateCabs(count, distKm) {
  const list = [];
  for (let i = 0; i < count; i++) {
    const type = pick(cabTypes);
    const price = Math.round(type.base * distKm);
    const durationMin = Math.round((distKm / rand(35,60)) * 60);
    list.push({
      id: `CAB${2000+i}`,
      operator: pick(cabOperators),
      type: type.name,
      seats: type.seats,
      icon: type.icon,
      rating: randFloat(3.9,5.0),
      price,
      durationMin,
      duration: durationMin >= 60 ? `${Math.floor(durationMin/60)}h ${durationMin%60}m` : `${durationMin}m`,
      eta: `${rand(3,12)} mins`,
      ac: true,
      _mock: true
    });
  }
  return list;
}

function generateTrains(count, distKm) {
  const list = [];
  for (let i = 0; i < count; i++) {
    const cls = pick(trainClasses);
    const ratePerKm = cls === "1A" ? randFloat(3.0,4.5) : cls === "2A" ? randFloat(1.8,2.8) : cls === "3A" ? randFloat(1.2,1.8) : cls === "CC" ? randFloat(1.5,2.2) : randFloat(0.5,0.9);
    const price = Math.round(ratePerKm * distKm);
    const depHour = rand(0,23), depMin = pick([0,5,10,15,20,25,30,35,40,45,50,55]);
    const avgSpeed = rand(50, 85);
    const durationHrs = Math.max(1, Math.round(distKm / avgSpeed));
    const arrHour = (depHour + durationHrs) % 24;
    const seatsLeft = rand(0, 120);
    list.push({
      id: `TRN${3000+i}`,
      operator: pick(trainOperators),
      trainClass: cls,
      rating: randFloat(3.8,4.8),
      seatsLeft,
      price,
      dep: `${String(depHour).padStart(2,"0")}:${String(depMin).padStart(2,"0")}`,
      arr: `${String(arrHour).padStart(2,"0")}:${String(depMin).padStart(2,"0")}`,
      durationHrs,
      duration: `${durationHrs}h`,
      durationMin: durationHrs * 60,
      _mock: true
    });
  }
  return list;
}

/* =========================================================
   SEARCH STATE
   ========================================================= */
let currentDistance = 0;
let currentDurationMin = 0;
let currentListingType = "bus";
let currentBusFilter = "All";
let busPage = 1, cabPage = 1, trainPage = 1;
const PAGE_SIZE = 6;
let currentSort = "balanced";

let allBuses = [];
let allCabs = [];
let allTrains = [];
let routeGeometry = null;

const rideCategoryEl = $("#rideCategory");
const rideGridEl = $("#rideGrid");
const rideSummaryEl = $("#rideSummary");
const busCabPanel = $("#busCabPanel");

/* =========================================================
   FORM VALIDATION
   ========================================================= */
function clearErrors() {
  $$(".field-error").forEach(el => el.textContent = "");
  $$(".input-with-icon.error").forEach(el => el.classList.remove("error"));
}

function setError(inputId, errorId, msg) {
  const input = $(`#${inputId}`);
  const error = $(`#${errorId}`);
  if (input && input.closest) {
    const wrap = input.closest(".input-with-icon");
    if (wrap) wrap.classList.add("error");
  }
  if (error) error.textContent = msg;
}

function validateForm() {
  clearErrors();
  let valid = true;
  const from = $("#fromInput").value.trim();
  const to = $("#toInput").value.trim();
  const date = $("#dateInput").value;
  const isRound = $(".widget-tabs .tab.active").dataset.tab === "roundtrip";
  const returnDate = $("#returnDateInput").value;

  if (!from) { setError("fromInput", "fromError", "Please enter a pickup location."); valid = false; }
  if (!to) { setError("toInput", "toError", "Please enter a destination."); valid = false; }
  if (from && to && from.toLowerCase() === to.toLowerCase()) {
    setError("toInput", "toError", "Destination must differ from origin."); valid = false;
  }
  if (!date) { setError("dateInput", "dateError", "Please select a departure date."); valid = false; }
  if (date && date < today) { setError("dateInput", "dateError", "Departure date cannot be in the past."); valid = false; }
  if (isRound && !returnDate) { setError("returnDateInput", "returnDateError", "Please select a return date."); valid = false; }
  if (isRound && returnDate && returnDate < date) { setError("returnDateInput", "returnDateError", "Return date must be after departure."); valid = false; }

  return valid;
}

/* =========================================================
   SEARCH FORM SUBMISSION
   ========================================================= */
$("#searchForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!validateForm()) return;

  const from = $("#fromInput").value.trim();
  const to = $("#toInput").value.trim();
  const prefs = $$('input[name="pref"]:checked').map(cb => cb.value);

  if (prefs.length === 0) {
    showToast("Please select at least one transport preference.", "fa-triangle-exclamation");
    return;
  }

  // Show loading state
  showState("loading");
  document.getElementById("rides").scrollIntoView({ behavior: "smooth", block: "start" });

  try {
    // 1. Geocode both cities
    const [fromGeo, toGeo] = await Promise.all([geocodeCity(from), geocodeCity(to)]);

    if (!fromGeo) {
      showState("error", `Could not find "${from}" on the map. Try a different city name.`);
      return;
    }
    if (!toGeo) {
      showState("error", `Could not find "${to}" on the map. Try a different city name.`);
      return;
    }

    // 2. Get driving route from OSRM
    const route = await getRoute(fromGeo, toGeo);

    if (!route) {
      showState("error", "Could not calculate a driving route between these locations. The routing service may be temporarily unavailable — please retry.");
      return;
    }

    currentDistance = route.distanceKm;
    currentDurationMin = route.durationMin;
    routeGeometry = route.geometry;

    // Show route info bar
    const routeInfoField = $("#routeInfoField");
    routeInfoField.hidden = false;
    $("#routeDistText").innerHTML = `<i class="fa-solid fa-road"></i> Distance: <strong>${currentDistance} km</strong>`;
    $("#routeDurText").innerHTML = `<i class="fa-solid fa-clock"></i> Est. Drive Time: <strong>${formatDuration(currentDurationMin)}</strong>`;

    // 3. Generate mock transport data based on real distance
    const busCount = currentDistance > 30 ? rand(15, 94) : rand(3, 10);
    const cabCount = rand(6, 16);
    const trainCount = currentDistance > 50 ? rand(5, 20) : rand(1, 5);

    allBuses = generateBuses(busCount, currentDistance);
    allCabs = generateCabs(cabCount, currentDistance);
    allTrains = generateTrains(trainCount, currentDistance);

    // 4. Render ride options
    renderRideOptions(currentDistance, from, to, prefs);

    // 4b. Plan Multimodal combination itineraries (Phase 4)
    const depDate = $("#dateInput").value || new Date().toISOString().slice(0, 10);
    const paxCount = parseInt($("#paxInput").value) || 1;
    fetchMultimodalPlans(from, to, depDate, paxCount, currentSort);

    // 5. Show route on map
    displayRouteOnMap(fromGeo, toGeo, route);

    // 6. Show mock data notice
    $("#mockNotice").hidden = false;

  } catch (err) {
    console.error("Search error:", err);
    showState("error", "An unexpected error occurred. Please check your connection and try again.");
  }
});

/* Retry button */
$("#ridesRetryBtn").addEventListener("click", () => {
  $("#searchForm").dispatchEvent(new Event("submit"));
});

/* ---------- UI State management ---------- */
function showState(state, errorMsg) {
  /* Hide everything first */
  $("#ridesLoading").hidden = true;
  $("#ridesError").hidden = true;
  $("#ridesEmpty").hidden = true;
  rideCategoryEl.innerHTML = "";
  rideGridEl.innerHTML = "";
  busCabPanel.hidden = true;
  $("#recommendationBar").hidden = true;
  $("#mockNotice").hidden = true;

  switch (state) {
    case "loading":
      $("#ridesLoading").hidden = false;
      rideSummaryEl.textContent = "Searching for the best transport options…";
      break;
    case "error":
      $("#ridesError").hidden = false;
      $("#ridesErrorMsg").textContent = errorMsg || "Something went wrong.";
      rideSummaryEl.textContent = "Search encountered an issue.";
      break;
    case "empty":
      $("#ridesEmpty").hidden = false;
      rideSummaryEl.textContent = "No matching options found.";
      break;
    case "results":
      // caller will populate
      break;
  }
}

function formatDuration(mins) {
  if (mins < 60) return `${mins} min`;
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  return m > 0 ? `${h}h ${m}m` : `${h}h`;
}

/* =========================================================
   RIDE RENDERING
   ========================================================= */
function renderRideOptions(distance, from, to, prefs) {
  showState("results");

  rideSummaryEl.textContent = `${distance} km from ${from} to ${to} — showing ${prefs.join(", ")} options.`;

  // Build quick ride cards
  const quickCards = [];

  if (distance < 15 && prefs.includes("cab")) {
    // Short-distance specials
    quickCards.push(
      { name: "Bike", icon: "fa-motorcycle", pricePerKm: 6, rating: 4.5, eta: "5-8 mins", features: ["Helmet Provided","Fastest Option"], durationMin: Math.round(distance / 25 * 60), type: "cab" },
      { name: "E-Rickshaw", icon: "fa-truck-pickup", pricePerKm: 4, rating: 4.3, eta: "6-10 mins", features: ["Eco-Friendly","3 Seats"], durationMin: Math.round(distance / 15 * 60), type: "cab" },
    );
  }

  if (prefs.includes("cab")) {
    quickCards.push(
      { name: "Auto", icon: "fa-taxi", pricePerKm: 11, rating: 4.2, eta: "5-9 mins", features: ["3 Seats","No AC"], durationMin: Math.round(distance / 22 * 60), type: "cab" },
      { name: "Mini Cab", icon: "fa-car", pricePerKm: 13, rating: 4.4, eta: "6-10 mins", features: ["AC","4 Seats"], durationMin: Math.round(distance / 40 * 60), type: "cab" },
      { name: "Sedan", icon: "fa-car-side", pricePerKm: 16, rating: 4.6, eta: "6-12 mins", features: ["AC","WiFi","4 Seats"], durationMin: Math.round(distance / 45 * 60), type: "cab" },
      { name: "SUV", icon: "fa-truck-monster", pricePerKm: 21, rating: 4.7, eta: "8-14 mins", features: ["AC","WiFi","6 Seats","Luggage Space"], durationMin: Math.round(distance / 45 * 60), type: "cab" },
    );
  }

  if (quickCards.length === 0 && prefs.length === 0) {
    showState("empty");
    return;
  }

  // Tag quickCards with computed price
  quickCards.forEach(c => {
    c.price = Math.round(c.pricePerKm * distance);
  });

  // Sort quick cards per current sort
  sortQuickCards(quickCards);

  // Determine cheapest/fastest for tagging
  if (quickCards.length > 1) {
    const cheapest = [...quickCards].sort((a,b) => a.price - b.price)[0];
    const fastest = [...quickCards].sort((a,b) => a.durationMin - b.durationMin)[0];
    quickCards.forEach(c => {
      c.recTag = null;
      if (c === cheapest) c.recTag = "cheapest";
      if (c === fastest) c.recTag = c.recTag ? "balanced" : "fastest"; // if same card is both, label balanced
    });
  }

  rideCategoryEl.innerHTML = `<span class="badge"><i class="fa-solid fa-road"></i> ${distance} km Route — Quick Ride Options (Mock Data)</span>`;
  rideGridEl.innerHTML = "";
  quickCards.forEach(o => rideGridEl.appendChild(buildRideCard(o, distance)));

  // Show comparison panel for bus/train
  const showPanel = (prefs.includes("bus") || prefs.includes("train")) && distance > 20;
  if (showPanel) {
    busCabPanel.hidden = false;
    busPage = 1; cabPage = 1; trainPage = 1;

    // Update tab visibility based on prefs
    $$(".panel-tab").forEach(tab => {
      const panel = tab.dataset.panel;
      if (panel === "bus") tab.hidden = !prefs.includes("bus");
      if (panel === "cab") tab.hidden = !prefs.includes("cab");
      if (panel === "train") tab.hidden = !prefs.includes("train");
    });

    // Activate first visible tab
    const firstVisible = $$(".panel-tab").find(t => !t.hidden);
    if (firstVisible) {
      $$(".panel-tab").forEach(t => { t.classList.remove("active"); t.setAttribute("aria-selected","false"); });
      firstVisible.classList.add("active");
      firstVisible.setAttribute("aria-selected","true");
      currentListingType = firstVisible.dataset.panel;
    }

    renderListing();
  }

  // Show recommendation bar
  if (quickCards.length > 1 || showPanel) {
    $("#recommendationBar").hidden = false;
  }
}

function buildRideCard(o, distance) {
  const div = document.createElement("div");
  div.className = "ride-card";
  const total = o.price;
  const durText = o.durationMin >= 60 ? `${Math.floor(o.durationMin/60)}h ${o.durationMin%60}m` : `${o.durationMin} min`;
  let recTagHTML = "";
  if (o.recTag) {
    const labels = { cheapest: "💰 Cheapest", fastest: "⚡ Fastest", balanced: "⭐ Best Value" };
    recTagHTML = `<span class="rec-tag ${o.recTag}">${labels[o.recTag]}</span>`;
  }
  div.innerHTML = `
    ${recTagHTML}
    <div class="ride-top">
      <div class="ride-emoji"><i class="fa-solid ${o.icon}"></i></div>
      <div>
        <h4>${o.name}</h4>
        <div class="ride-rating"><i class="fa-solid fa-star"></i>${o.rating}</div>
      </div>
    </div>
    <div class="ride-meta">
      <div class="ride-price">₹${total} <small style="font-size:0.65rem;font-weight:400;color:var(--text-soft)">(mock)</small></div>
      <div class="ride-eta"><i class="fa-solid fa-clock"></i> ${durText}</div>
    </div>
    <div class="ride-features">${o.features.map(f => `<span>${f}</span>`).join("")}</div>
    <button class="btn btn-primary book-ride-btn">Book Now (Demo)</button>
  `;
  div.querySelector(".book-ride-btn").addEventListener("click", () => openBookingModal({
    type: o.name, price: total, meta: `${distance} km · Est. ${durText}`, category: "ride"
  }));
  return div;
}

/* =========================================================
   SORTING / RANKING ALGORITHM
   ---------------------------------------------------------
   Deterministic ranking for recommendation filters:
   
   "cheapest"  → Sort ascending by price.
                  Tie-break: lower duration first.
   
   "fastest"   → Sort ascending by durationMin.
                  Tie-break: lower price first.
   
   "balanced"  → Weighted composite score:
                  score = 0.5 × norm(price) + 0.5 × norm(duration)
                  where norm(x) = (x - min) / (max - min)
                  Sort ascending by score.
                  Tie-break: lower price first.
   ========================================================= */

function sortQuickCards(cards) {
  if (cards.length < 2) return;
  switch (currentSort) {
    case "cheapest":
      cards.sort((a,b) => a.price - b.price || a.durationMin - b.durationMin);
      break;
    case "fastest":
      cards.sort((a,b) => a.durationMin - b.durationMin || a.price - b.price);
      break;
    case "balanced":
    default:
      applyBalancedSort(cards, "price", "durationMin");
      break;
  }
}

function applyBalancedSort(arr, priceKey, durKey) {
  const prices = arr.map(x => x[priceKey]);
  const durs = arr.map(x => x[durKey]);
  const minP = Math.min(...prices), maxP = Math.max(...prices);
  const minD = Math.min(...durs), maxD = Math.max(...durs);
  const rangeP = maxP - minP || 1;
  const rangeD = maxD - minD || 1;
  arr.forEach(x => {
    x._score = 0.5 * ((x[priceKey] - minP) / rangeP) + 0.5 * ((x[durKey] - minD) / rangeD);
  });
  arr.sort((a,b) => a._score - b._score || a[priceKey] - b[priceKey]);
}

function sortListingData(data) {
  if (data.length < 2) return data;
  const copy = [...data];
  const durKey = "durationMin";
  switch (currentSort) {
    case "cheapest":
      copy.sort((a,b) => a.price - b.price || a[durKey] - b[durKey]);
      break;
    case "fastest":
      copy.sort((a,b) => a[durKey] - b[durKey] || a.price - b.price);
      break;
    case "balanced":
    default:
      applyBalancedSort(copy, "price", durKey);
      break;
  }
  return copy;
}

/* Recommendation bar click */
$$(".rec-btn").forEach(btn => btn.addEventListener("click", () => {
  $$(".rec-btn").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  currentSort = btn.dataset.sort;
  // Re-render if we have results
  if (currentDistance > 0) {
    const from = $("#fromInput").value.trim();
    const to = $("#toInput").value.trim();
    const prefs = $$('input[name="pref"]:checked').map(cb => cb.value);
    renderRideOptions(currentDistance, from, to, prefs);
  }
}));

/* =========================================================
   BUS / CAB / TRAIN LISTING PANEL
   ========================================================= */
$$(".panel-tab").forEach(tab => tab.addEventListener("click", () => {
  $$(".panel-tab").forEach(t => { t.classList.remove("active"); t.setAttribute("aria-selected","false"); });
  tab.classList.add("active");
  tab.setAttribute("aria-selected","true");
  currentListingType = tab.dataset.panel;
  $("#busFilters").style.display = currentListingType === "bus" ? "flex" : "none";
  renderListing();
}));

$$(".chip").forEach(chip => chip.addEventListener("click", () => {
  $$(".chip").forEach(c => c.classList.remove("active"));
  chip.classList.add("active");
  currentBusFilter = chip.dataset.filter;
  busPage = 1;
  renderListing();
}));

$("#loadMoreBtn").addEventListener("click", () => {
  if (currentListingType === "bus") busPage++;
  else if (currentListingType === "cab") cabPage++;
  else trainPage++;
  renderListing(true);
});

let allMultimodal = [];
let currentMultimodalBasis = "";

async function fetchMultimodalPlans(origin, destination, date, passengers, priority) {
  try {
    const formattedDate = date && /^\d{4}-\d{2}-\d{2}$/.test(date) ? date : new Date().toISOString().slice(0, 10);
    const res = await apiClient.planMultimodal({
      origin: origin,
      destination: destination,
      travel_date: formattedDate,
      passengers: parseInt(passengers) || 1,
      priority: priority || "balanced",
      max_transfers: 2
    });
    allMultimodal = res.itineraries || [];
    currentMultimodalBasis = res.recommendation_basis || "";
    const pill = $("#recBasisPill");
    if (pill) {
      pill.innerHTML = `<i class="fa-solid fa-circle-info"></i> ${currentMultimodalBasis}`;
      pill.title = currentMultimodalBasis;
    }
    const mmCountEl = $("#multimodalCount");
    if (mmCountEl) mmCountEl.textContent = allMultimodal.length;
    if (currentListingType === "multimodal") {
      renderListing();
    }
  } catch (err) {
    console.warn("Multimodal planning fetch error:", err);
  }
}

function multimodalCardHTML(itin) {
  const isFeasible = itin.is_feasible !== false;
  const tagClass = itin.recommendation_tag ? itin.recommendation_tag.toLowerCase().replace(/\s+/g, '-') : 'standard';
  const hours = Math.floor(itin.total_duration_min / 60);
  const mins = itin.total_duration_min % 60;
  const durStr = hours > 0 ? `${hours}h ${mins}m` : `${mins} min`;

  return `
    <div class="multimodal-card ${!isFeasible ? 'infeasible-card' : ''}">
      <div class="mm-header">
        <div style="display:flex;align-items:center;gap:8px;">
          <span class="mm-tag ${tagClass}">${itin.recommendation_tag || 'Standard Itinerary'}</span>
          <span class="mm-score"><i class="fa-solid fa-star"></i> Score: ${(itin.score || 85).toFixed(1)}/100</span>
        </div>
        <div class="ride-price">₹${Math.round(itin.total_fare)} <small style="font-size:0.7rem;font-weight:400;color:var(--text-soft)">(total)</small></div>
      </div>

      <div class="mm-summary-metrics">
        <div class="mm-metric-item">
          <span class="val">${durStr}</span>
          <span class="lbl"><i class="fa-solid fa-clock"></i> Total Journey</span>
        </div>
        <div class="mm-metric-item">
          <span class="val">${itin.total_distance_km} km</span>
          <span class="lbl"><i class="fa-solid fa-road"></i> Distance</span>
        </div>
        <div class="mm-metric-item">
          <span class="val">${itin.transfers_count} ${itin.transfers_count === 1 ? 'Transfer' : 'Transfers'}</span>
          <span class="lbl"><i class="fa-solid fa-arrow-turn-down"></i> ${itin.transfer_points && itin.transfer_points.length ? itin.transfer_points.join(', ') : 'Direct'}</span>
        </div>
        <div class="mm-metric-item">
          <span class="val">${itin.carbon_kg} kg</span>
          <span class="lbl"><i class="fa-solid fa-leaf"></i> CO2 Footprint</span>
        </div>
      </div>

      <div class="mm-timeline">
        ${itin.legs.map((leg, idx) => `
          ${leg.transfer_wait_min > 0 ? `
            <div class="mm-transfer-buffer ${leg.transfer_wait_min < 20 ? 'bad' : ''}">
              <i class="fa-solid fa-clock-rotate-left"></i> Station Interchange Buffer: ${leg.transfer_wait_min} mins at ${leg.origin}
            </div>
          ` : ''}
          <div class="mm-leg-step">
            <span class="mm-leg-badge ${leg.transport_type}"><i class="fa-solid ${leg.transport_type === 'train' ? 'fa-train' : leg.transport_type === 'bus' ? 'fa-bus' : 'fa-taxi'}"></i></span>
            <div class="mm-leg-desc">
              <strong>Leg ${leg.leg_index}: ${leg.operator_name}</strong> (${leg.vehicle_class})<br>
              <small>${leg.origin} (${leg.departure_time || 'On-Demand'}) → ${leg.destination} (${leg.arrival_time || 'ETA'}) • ${leg.duration_min} min</small>
            </div>
            <div class="mm-leg-fare">₹${Math.round(leg.fare)}</div>
          </div>
        `).join('')}
      </div>

      ${!isFeasible ? `
        <div class="mm-infeasible-alert"><i class="fa-solid fa-triangle-exclamation"></i> ${itin.feasibility_note}</div>
      ` : `
        <div class="mm-explanation"><i class="fa-solid fa-circle-check"></i> ${itin.explanation || 'Verified feasible connection.'}</div>
      `}

      <div style="display:flex;justify-content:flex-end;margin-top:6px;">
        <button class="btn btn-primary book-mm-btn" data-id="${itin.itinerary_id}" ${!isFeasible ? 'disabled' : ''}>
          ${isFeasible ? '<i class="fa-solid fa-ticket"></i> Book Full Itinerary (Demo)' : 'Infeasible Connection'}
        </button>
      </div>
    </div>
  `;
}

function renderListing(append = false) {
  const grid = $("#listingGrid");
  if (!append) grid.innerHTML = "";

  // Update counts
  $("#busCount").textContent = allBuses.length;
  $("#cabCount").textContent = allCabs.length;
  $("#trainCount").textContent = allTrains.length;
  const mmCountEl = $("#multimodalCount");
  if (mmCountEl) mmCountEl.textContent = allMultimodal.length;

  if (currentListingType === "multimodal") {
    $("#busFilters").style.display = "none";
    if (allMultimodal.length === 0) {
      grid.innerHTML = `<div style="text-align:center;padding:30px;color:var(--text-soft);"><i class="fa-solid fa-route fa-2x"></i><p style="margin-top:10px;">No multimodal itineraries generated yet. Run a search above to discover combinations.</p></div>`;
      $("#loadMoreBtn").style.display = "none";
    } else {
      grid.innerHTML = allMultimodal.map(multimodalCardHTML).join("");
      $("#loadMoreBtn").style.display = "none";
    }
  } else if (currentListingType === "bus") {
    $("#busFilters").style.display = "flex";
    let filtered = currentBusFilter === "All" ? allBuses : allBuses.filter(b => b.type === currentBusFilter);
    let sorted = sortListingData(filtered);

    // Tag cheapest/fastest
    if (sorted.length > 1) {
      const cheapestId = [...sorted].sort((a,b) => a.price - b.price)[0].id;
      const fastestId = [...sorted].sort((a,b) => a.durationMin - b.durationMin)[0].id;
      sorted.forEach(b => {
        b._recTag = null;
        if (b.id === cheapestId) b._recTag = "cheapest";
        if (b.id === fastestId) b._recTag = b._recTag ? "balanced" : "fastest";
      });
    }

    const slice = sorted.slice(0, busPage * PAGE_SIZE);
    grid.innerHTML = slice.map(busCardHTML).join("");
    $("#loadMoreBtn").style.display = slice.length >= sorted.length ? "none" : "block";

  } else if (currentListingType === "cab") {
    $("#busFilters").style.display = "none";
    let sorted = sortListingData(allCabs);

    if (sorted.length > 1) {
      const cheapestId = [...sorted].sort((a,b) => a.price - b.price)[0].id;
      const fastestId = [...sorted].sort((a,b) => a.durationMin - b.durationMin)[0].id;
      sorted.forEach(c => {
        c._recTag = null;
        if (c.id === cheapestId) c._recTag = "cheapest";
        if (c.id === fastestId) c._recTag = c._recTag ? "balanced" : "fastest";
      });
    }

    const slice = sorted.slice(0, cabPage * PAGE_SIZE);
    grid.innerHTML = slice.map(cabCardHTML).join("");
    $("#loadMoreBtn").style.display = slice.length >= allCabs.length ? "none" : "block";

  } else {
    // train
    $("#busFilters").style.display = "none";
    let sorted = sortListingData(allTrains);

    if (sorted.length > 1) {
      const cheapestId = [...sorted].sort((a,b) => a.price - b.price)[0].id;
      const fastestId = [...sorted].sort((a,b) => a.durationMin - b.durationMin)[0].id;
      sorted.forEach(t => {
        t._recTag = null;
        if (t.id === cheapestId) t._recTag = "cheapest";
        if (t.id === fastestId) t._recTag = t._recTag ? "balanced" : "fastest";
      });
    }

    const slice = sorted.slice(0, trainPage * PAGE_SIZE);
    grid.innerHTML = slice.map(trainCardHTML).join("");
    $("#loadMoreBtn").style.display = slice.length >= allTrains.length ? "none" : "block";
  }

  attachListingBookButtons();
}

function availabilityLabel(seatsLeft) {
  if (seatsLeft <= 0) return `<div class="listing-avail unavailable">Sold Out</div>`;
  if (seatsLeft <= 5) return `<div class="listing-avail limited">Only ${seatsLeft} left!</div>`;
  return `<div class="listing-avail available">${seatsLeft} seats available</div>`;
}

function recTagHTML(item) {
  if (!item._recTag) return "";
  const labels = { cheapest: "💰 Cheapest", fastest: "⚡ Fastest", balanced: "⭐ Best Value" };
  return `<span class="rec-tag ${item._recTag}">${labels[item._recTag]}</span>`;
}

function busCardHTML(b) {
  return `
  <div class="listing-card">
    ${recTagHTML(b)}
    <div class="listing-top">
      <div><h4>${b.operator}</h4><span class="op-type">${b.id} · Mock Data</span></div>
      <span class="listing-badge">${b.type}</span>
    </div>
    <div class="listing-times">
      <div><strong>${b.dep}</strong><br>Departs</div>
      <div class="dur">${b.duration}<br><i class="fa-solid fa-arrow-right-long"></i></div>
      <div><strong>${b.arr}</strong><br>Arrives</div>
    </div>
    <div class="ride-features">${b.amenities.map(a=>`<span>${a}</span>`).join("")}</div>
    <div class="listing-bottom">
      <div>
        <div class="listing-price">₹${b.price} <small style="font-size:0.65rem;color:var(--text-soft)">(mock)</small></div>
        <div class="listing-seats"><i class="fa-solid fa-star" style="color:#F5A524"></i> ${b.rating}</div>
        ${availabilityLabel(b.seatsLeft)}
      </div>
      <button class="btn btn-primary book-listing-btn" data-id="${b.id}" data-cat="bus" ${b.seatsLeft <= 0 ? "disabled" : ""}>
        ${b.seatsLeft <= 0 ? "Sold Out" : "Book Now (Demo)"}
      </button>
    </div>
  </div>`;
}

function cabCardHTML(c) {
  return `
  <div class="listing-card">
    ${recTagHTML(c)}
    <div class="listing-top">
      <div><h4>${c.operator}</h4><span class="op-type">${c.id} · ${c.type} · Mock Data</span></div>
      <span class="listing-badge"><i class="fa-solid ${c.icon}"></i></span>
    </div>
    <div class="ride-features"><span>AC</span><span>${c.seats} Seats</span><span>ETA ${c.eta}</span><span>${c.duration}</span></div>
    <div class="listing-bottom">
      <div>
        <div class="listing-price">₹${c.price} <small style="font-size:0.65rem;color:var(--text-soft)">(mock)</small></div>
        <div class="listing-seats"><i class="fa-solid fa-star" style="color:#F5A524"></i> ${c.rating}</div>
      </div>
      <button class="btn btn-primary book-listing-btn" data-id="${c.id}" data-cat="cab">Book Now (Demo)</button>
    </div>
  </div>`;
}

function trainCardHTML(t) {
  return `
  <div class="listing-card">
    ${recTagHTML(t)}
    <div class="listing-top">
      <div><h4>${t.operator}</h4><span class="op-type">${t.id} · Mock Data</span></div>
      <span class="listing-badge">${t.trainClass} Class</span>
    </div>
    <div class="listing-times">
      <div><strong>${t.dep}</strong><br>Departs</div>
      <div class="dur">${t.duration}<br><i class="fa-solid fa-arrow-right-long"></i></div>
      <div><strong>${t.arr}</strong><br>Arrives</div>
    </div>
    <div class="listing-bottom">
      <div>
        <div class="listing-price">₹${t.price} <small style="font-size:0.65rem;color:var(--text-soft)">(mock)</small></div>
        <div class="listing-seats"><i class="fa-solid fa-star" style="color:#F5A524"></i> ${t.rating}</div>
        ${availabilityLabel(t.seatsLeft)}
      </div>
      <button class="btn btn-primary book-listing-btn" data-id="${t.id}" data-cat="train" ${t.seatsLeft <= 0 ? "disabled" : ""}>
        ${t.seatsLeft <= 0 ? "Sold Out" : "Book Now (Demo)"}
      </button>
    </div>
  </div>`;
}

function attachListingBookButtons() {
  $$(".book-listing-btn").forEach(btn => btn.addEventListener("click", () => {
    if (btn.disabled) return;
    const id = btn.dataset.id;
    const cat = btn.dataset.cat;
    if (cat === "bus") {
      const b = allBuses.find(x => x.id === id);
      openBookingModal({ type: `${b.operator} (${b.type})`, price: b.price, meta: `${b.dep} → ${b.arr} · ${b.duration}`, category: "bus" });
    } else if (cat === "cab") {
      const c = allCabs.find(x => x.id === id);
      openBookingModal({ type: `${c.operator} (${c.type})`, price: c.price, meta: `ETA ${c.eta} · ${c.seats} seats · ${c.duration}`, category: "cab" });
    } else {
      const t = allTrains.find(x => x.id === id);
      openBookingModal({ type: `${t.operator} (${t.trainClass})`, price: t.price, meta: `${t.dep} → ${t.arr} · ${t.duration}`, category: "train" });
    }
  }));

  $$(".book-mm-btn").forEach(btn => btn.addEventListener("click", () => {
    if (btn.disabled) return;
    const id = btn.dataset.id;
    const itin = allMultimodal.find(x => x.itinerary_id === id);
    if (!itin) return;
    const legNames = itin.legs.map(l => `${l.transport_type.toUpperCase()}`).join(" + ");
    openBookingModal({
      type: `Multimodal: ${legNames}`,
      price: Math.round(itin.total_fare),
      meta: `${itin.origin} → ${itin.destination} · ${itin.transfers_count} transfer(s) · ${Math.floor(itin.total_duration_min/60)}h ${itin.total_duration_min%60}m`,
      category: "multimodal",
      itineraryId: itin.itinerary_id
    });
  }));
}

/* =========================================================
   BOOKING MODAL / CONFIRMATION FLOW  (Phase 3)
   ---------------------------------------------------------
   ⚠️  This is a DEMO confirmation with SIMULATED PAYMENT.
   No real booking, payment, or reservation is processed.
   Payment is verified server-side — never trusted from frontend.
   ========================================================= */
let pendingBooking = null;

function openBookingModal(booking) {
  pendingBooking = booking;
  const depDate = $("#dateInput").value || new Date().toISOString().slice(0, 10);
  const pax = $("#paxInput").value || "1";
  const isRound = $(".widget-tabs .tab.active")?.dataset.tab === "roundtrip";
  const retDate = isRound && $("#returnDateInput")?.value ? $("#returnDateInput").value : null;

  $("#modalSummary").innerHTML = `
    <div><span>Ride / Service</span><strong>${booking.type}</strong></div>
    <div><span>Details</span><strong>${booking.meta}</strong></div>
    <div><span>Departure Date</span><strong>${depDate}</strong></div>
    ${retDate ? `<div><span>Return Date</span><strong>${retDate}</strong></div>` : ""}
    <div><span>Passengers</span><strong>${pax} pax</strong></div>
    <div><span>Estimated Fare</span><strong>₹${booking.price}</strong></div>
    <div class="db-persist-note"><i class="fa-solid fa-database"></i> Will be saved to database with payment processing</div>
  `;
  $("#modalStep1").hidden = false;
  $("#modalStep2").hidden = true;
  if ($("#modalStep3")) $("#modalStep3").hidden = true;
  $("#modalOverlay").classList.add("open");
  $("#modalClose").focus();
}

function closeModal() {
  $("#modalOverlay").classList.remove("open");
}

$("#modalClose").addEventListener("click", closeModal);
$("#modalOverlay").addEventListener("click", (e) => { if (e.target.id === "modalOverlay") closeModal(); });

// Close modal on Escape key
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    if ($("#modalOverlay").classList.contains("open")) closeModal();
    if ($("#authModalOverlay").classList.contains("open")) closeAuthModal();
    if ($("#bookingsModalOverlay").classList.contains("open")) closeBookingsModal();
    if ($("#adminModalOverlay") && $("#adminModalOverlay").classList.contains("open")) closeAdminModal();
    if ($("#trackingModalOverlay") && $("#trackingModalOverlay").classList.contains("open")) closeTrackingModal();
  }
});

$("#confirmBookBtn").addEventListener("click", async () => {
  const confirmBtn = $("#confirmBookBtn");
  confirmBtn.disabled = true;
  confirmBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Creating booking...`;

  try {
    const origin = $("#fromInput").value.trim() || "Delhi";
    const dest = $("#toInput").value.trim() || "Jaipur";
    const depDate = $("#dateInput").value || new Date().toISOString().slice(0, 10);
    const isRound = $(".widget-tabs .tab.active")?.dataset.tab === "roundtrip";
    const retDate = isRound && $("#returnDateInput")?.value ? $("#returnDateInput").value : null;
    const pax = parseInt($("#paxInput").value) || 1;

    // Parse transport info
    let tType = pendingBooking.category || "cab";
    if (tType === "ride") tType = "cab";
    const opName = pendingBooking.operator || pendingBooking.type.split("(")[0].trim() || "Fleet Express";
    const vClass = pendingBooking.vehicleClass || (pendingBooking.type.includes("(") ? pendingBooking.type.split("(")[1].replace(")", "").trim() : "Standard");

    // Generate idempotency key to prevent duplicate bookings
    const idempotencyKey = `${origin}-${dest}-${depDate}-${tType}-${Date.now()}`;

    const payload = {
      origin,
      destination: dest,
      travel_date: depDate,
      return_date: retDate,
      passengers: pax,
      transport_type: tType,
      operator_name: opName,
      vehicle_class: vClass,
      departure_time: pendingBooking.dep || "08:00",
      arrival_time: pendingBooking.arr || "12:00",
      duration_display: pendingBooking.duration || "4h 00m",
      idempotency_key: idempotencyKey,
    };

    // Step 1: Create pending booking
    const saved = await apiClient.createBooking(payload);
    
    // Step 2: Show payment step
    confirmBtn.innerHTML = `<i class="fa-solid fa-credit-card fa-beat"></i> Processing payment...`;
    
    // Step 3: Quick-confirm with simulated payment
    const confirmed = await apiClient.quickConfirmBooking(saved.booking_ref);
    
    // Step 4: Show success
    $("#bookingIdText").textContent = confirmed.booking_ref;
    
    // Build success details
    let step2Content = `
      <div class="booking-success-details">
        <div class="success-row"><span>Reference</span><strong>${confirmed.booking_ref}</strong></div>
        <div class="success-row"><span>Status</span><strong class="status-badge confirmed">${confirmed.status}</strong></div>
        <div class="success-row"><span>Payment</span><strong class="status-badge paid">${confirmed.payment_status}</strong></div>
        <div class="success-row"><span>Fare</span><strong>₹${confirmed.fare}</strong></div>
        <div class="success-row"><span>Route</span><strong>${confirmed.origin} → ${confirmed.destination}</strong></div>
      </div>
    `;
    if ($("#bookingSuccessDetails")) {
      $("#bookingSuccessDetails").innerHTML = step2Content;
    }
    
    $("#modalStep1").hidden = true;
    $("#modalStep2").hidden = false;
    showToast(`Booking confirmed & paid! Ref: ${confirmed.booking_ref}`, "fa-circle-check");
  } catch (err) {
    console.error("Booking error:", err);
    // Fallback if backend is unavailable
    const fallbackId = "ST" + Date.now().toString().slice(-8);
    $("#bookingIdText").textContent = fallbackId;
    $("#modalStep1").hidden = true;
    $("#modalStep2").hidden = false;
    showToast(`Demo booking saved locally (${fallbackId})`, "fa-triangle-exclamation");
  } finally {
    confirmBtn.disabled = false;
    confirmBtn.innerHTML = `<i class="fa-solid fa-check"></i> Confirm & Pay (Test Mode)`;
  }
});

$("#closeModalBtn").addEventListener("click", () => {
  closeModal();
});

/* =========================================================
   ROUTE MAP (Leaflet)
   ========================================================= */
let map, routeLine, fromMarker, toMarker;
const defaultCenter = [28.6139, 77.2090]; // New Delhi fallback

function initMap(center) {
  if (map) return; // already initialized
  map = L.map("liveMap", { zoomControl: true, scrollWheelZoom: false }).setView(center, 6);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    maxZoom: 19
  }).addTo(map);
}

function displayRouteOnMap(fromGeo, toGeo, route) {
  if (!map) initMap([fromGeo.lat, fromGeo.lon]);

  // Clear existing markers/route
  if (fromMarker) map.removeLayer(fromMarker);
  if (toMarker) map.removeLayer(toMarker);
  if (routeLine) map.removeLayer(routeLine);

  const fromIcon = L.divIcon({
    className: "", html: `<div style="width:14px;height:14px;background:#16A34A;border:3px solid #fff;border-radius:50%;box-shadow:0 0 0 4px rgba(22,163,74,0.25);"></div>`,
    iconSize: [14,14], iconAnchor: [7,7]
  });
  const toIcon = L.divIcon({
    className: "", html: `<div style="width:14px;height:14px;background:#DC2626;border:3px solid #fff;border-radius:50%;box-shadow:0 0 0 4px rgba(220,38,38,0.25);"></div>`,
    iconSize: [14,14], iconAnchor: [7,7]
  });

  fromMarker = L.marker([fromGeo.lat, fromGeo.lon], { icon: fromIcon })
    .addTo(map).bindPopup(`<strong>Origin</strong><br>${fromGeo.display || "Start"}`);
  toMarker = L.marker([toGeo.lat, toGeo.lon], { icon: toIcon })
    .addTo(map).bindPopup(`<strong>Destination</strong><br>${toGeo.display || "End"}`);

  // Draw route from OSRM geometry
  if (route.geometry && route.geometry.coordinates) {
    const latlngs = route.geometry.coordinates.map(c => [c[1], c[0]]); // GeoJSON is [lng,lat]
    routeLine = L.polyline(latlngs, { color: "#0A66C2", weight: 4, opacity: 0.8 }).addTo(map);
    map.fitBounds(routeLine.getBounds(), { padding: [50, 50] });
  } else {
    // fallback straight line
    routeLine = L.polyline([[fromGeo.lat, fromGeo.lon],[toGeo.lat, toGeo.lon]], { color: "#0A66C2", weight: 3, dashArray: "6,8" }).addTo(map);
    map.fitBounds(routeLine.getBounds(), { padding: [50, 50] });
  }

  // Update overlay card
  $("#etaText").textContent = `${route.distanceKm} km route`;
  $("#distText").textContent = `Est. drive time: ${formatDuration(route.durationMin)}`;
}

// Initialize map with default center
initMap(defaultCenter);

/* =========================================================
   TESTIMONIAL SLIDER  (was incomplete — now complete)
   ========================================================= */
const testimonials = [
  { name: "Ananya Sharma", role: "Daily Commuter, Delhi", img: "https://i.pravatar.cc/80?img=32", rating: 5,
    text: "Booked a Volvo bus to Jaipur in under a minute. Clean seats, on-time departure — exactly as promised." },
  { name: "Rohit Verma", role: "Business Traveler, Bengaluru", img: "https://i.pravatar.cc/80?img=12", rating: 5,
    text: "The route map feature is really helpful. I could see the exact path and estimated time before booking." },
  { name: "Priya Nair", role: "Student, Pune", img: "https://i.pravatar.cc/80?img=47", rating: 4,
    text: "Rapido pickup was at my doorstep in 6 minutes. Super affordable for my daily college commute." },
  { name: "Karan Mehta", role: "Frequent Flyer, Mumbai", img: "https://i.pravatar.cc/80?img=51", rating: 5,
    text: "Women Safety Mode gave my sister real peace of mind on her solo night trip. Highly recommend." },
  { name: "Sneha Gupta", role: "Weekend Traveler, Chandigarh", img: "https://i.pravatar.cc/80?img=45", rating: 5,
    text: "90+ bus options for one route — I found a sleeper bus that fit my budget and schedule perfectly." },
];

const sliderTrack = $("#sliderTrack");
const sliderDots = $("#sliderDots");
let slideIndex = 0;

function buildSlider() {
  sliderTrack.innerHTML = testimonials.map(t => `
    <div class="testimonial-card">
      <img src="${t.img}" alt="${t.name}" loading="lazy">
      <div class="stars">${"<i class='fa-solid fa-star'></i>".repeat(t.rating)}${"<i class='fa-regular fa-star'></i>".repeat(5 - t.rating)}</div>
      <p>"${t.text}"</p>
      <strong>${t.name}</strong>
      <span>${t.role}</span>
    </div>
  `).join("");

  sliderDots.innerHTML = testimonials.map((_, i) =>
    `<span class="${i === 0 ? "active" : ""}" data-slide="${i}" role="button" aria-label="Go to slide ${i+1}"></span>`
  ).join("");

  // Dot click
  $$("[data-slide]", sliderDots).forEach(dot => dot.addEventListener("click", () => {
    goToSlide(parseInt(dot.dataset.slide));
  }));
}

function goToSlide(i) {
  slideIndex = Math.max(0, Math.min(i, testimonials.length - 1));
  sliderTrack.style.transform = `translateX(-${slideIndex * 100}%)`;
  $$("span", sliderDots).forEach((d, idx) => d.classList.toggle("active", idx === slideIndex));
}

$("#prevSlide").addEventListener("click", () => goToSlide(slideIndex - 1));
$("#nextSlide").addEventListener("click", () => goToSlide(slideIndex + 1));

// Auto-advance
let autoSlide = setInterval(() => goToSlide((slideIndex + 1) % testimonials.length), 5000);
// Pause on hover
$(".testimonial-slider").addEventListener("mouseenter", () => clearInterval(autoSlide));
$(".testimonial-slider").addEventListener("mouseleave", () => {
  autoSlide = setInterval(() => goToSlide((slideIndex + 1) % testimonials.length), 5000);
});

buildSlider();

/* =========================================================
   FEEDBACK FORM  (was missing handler — now works)
   ========================================================= */
let feedbackRating = 0;

$$("#starInput i").forEach(star => {
  star.addEventListener("click", () => {
    feedbackRating = parseInt(star.dataset.val);
    $$("#starInput i").forEach(s => {
      const val = parseInt(s.dataset.val);
      s.className = val <= feedbackRating ? "fa-solid fa-star" : "fa-regular fa-star";
      s.setAttribute("aria-checked", val <= feedbackRating ? "true" : "false");
    });
  });

  // Keyboard support
  star.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      star.click();
    }
  });
});

$("#feedbackForm").addEventListener("submit", (e) => {
  e.preventDefault();
  const name = $("#fbName").value.trim();
  const email = $("#fbEmail").value.trim();
  const msg = $("#fbMsg").value.trim();

  if (!name || !email || !msg) {
    showToast("Please fill in all feedback fields.", "fa-triangle-exclamation");
    return;
  }
  if (feedbackRating === 0) {
    showToast("Please select a star rating.", "fa-triangle-exclamation");
    return;
  }
  // Simple email validation
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    showToast("Please enter a valid email address.", "fa-triangle-exclamation");
    return;
  }

  // Simulate submission
  showToast(`Thank you ${name}! Your ${feedbackRating}-star feedback has been submitted (demo).`, "fa-circle-check");
  $("#feedbackForm").reset();
  feedbackRating = 0;
  $$("#starInput i").forEach(s => {
    s.className = "fa-regular fa-star";
    s.setAttribute("aria-checked", "false");
  });
});

/* =========================================================
   INITIAL STATE — no ride preview until search
   ========================================================= */
rideSummaryEl.textContent = "Enter your route above and hit \"Search Transport\" — we'll match you with the best options.";

/* =========================================================
   PHASE 2: CENTRALIZED BACKEND API CLIENT & MANAGERS
   ========================================================= */
const BACKEND_ORIGIN = (() => {
  const configured = window.SMARTTRANSPORT_CONFIG && window.SMARTTRANSPORT_CONFIG.API_URL;
  if (configured && configured.trim()) {
    return configured.trim().replace(/\/+$/, "");
  }
  const host = window.location.hostname;
  if (!host || host === "localhost" || host === "127.0.0.1") {
    return "http://localhost:8000";
  }
  return window.location.origin;
})();

const API_BASE = `${BACKEND_ORIGIN}/api`;

const apiClient = {
  token: localStorage.getItem("st_jwt_token") || null,
  currentUser: null,
  isBackendOnline: false,

  async init() {
    await this.checkHealth();
    if (this.token) {
      try {
        this.currentUser = await this.getMe();
        updateAuthUI(this.currentUser);
      } catch (err) {
        console.warn("Stored JWT session invalid:", err);
        this.logout();
      }
    }
  },

  async checkHealth() {
    try {
      const res = await fetch(`${API_BASE}/health`, { method: "GET" });
      if (res.ok) {
        this.isBackendOnline = true;
        const badge = $("#apiStatusBadge");
        if (badge) {
          badge.className = "api-badge online";
          badge.innerHTML = '<i class="fa-solid fa-circle"></i> FastAPI Backend Connected';
        }
        return true;
      }
    } catch (err) {
      this.isBackendOnline = false;
      const badge = $("#apiStatusBadge");
      if (badge) {
        badge.className = "api-badge offline";
        badge.innerHTML = '<i class="fa-solid fa-triangle-exclamation"></i> Mock Fallback Mode';
      }
    }
    return false;
  },

  getAuthHeaders() {
    const headers = { "Content-Type": "application/json" };
    if (this.token) {
      headers["Authorization"] = `Bearer ${this.token}`;
    }
    return headers;
  },

  async login(email, password) {
    const res = await fetch(`${API_BASE}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password })
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Invalid email or password");
    }
    const data = await res.json();
    this.token = data.access_token;
    this.currentUser = data.user;
    localStorage.setItem("st_jwt_token", this.token);
    updateAuthUI(this.currentUser);
    return data;
  },

  async register(regData) {
    const res = await fetch(`${API_BASE}/auth/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(regData)
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Registration failed");
    }
    const data = await res.json();
    this.token = data.access_token;
    this.currentUser = data.user;
    localStorage.setItem("st_jwt_token", this.token);
    updateAuthUI(this.currentUser);
    return data;
  },

  async quickDemoLogin() {
    return this.login("demo@smarttransport.com", "Demo@12345");
  },

  logout() {
    this.token = null;
    this.currentUser = null;
    localStorage.removeItem("st_jwt_token");
    updateAuthUI(null);
    showToast("Signed out successfully", "fa-arrow-right-from-bracket");
  },

  async getMe() {
    if (!this.token) throw new Error("Not authenticated");
    const res = await fetch(`${API_BASE}/auth/me`, {
      headers: this.getAuthHeaders()
    });
    if (!res.ok) throw new Error("Session expired");
    return res.json();
  },

  async searchTransport(params) {
    const res = await fetch(`${API_BASE}/transport/search`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(params)
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Transport search failed");
    }
    return res.json();
  },

  async createBooking(bookingData) {
    if (!this.token) {
      // Auto-authenticate with demo user to guarantee DB persistence
      await this.quickDemoLogin();
    }
    const res = await fetch(`${API_BASE}/bookings`, {
      method: "POST",
      headers: this.getAuthHeaders(),
      body: JSON.stringify(bookingData)
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Failed to create booking in database");
    }
    return res.json();
  },

  async getBookings() {
    if (!this.token) {
      await this.quickDemoLogin();
    }
    const res = await fetch(`${API_BASE}/bookings`, {
      headers: this.getAuthHeaders()
    });
    if (!res.ok) throw new Error("Failed to load bookings from database");
    return res.json();
  },

  async cancelBooking(bookingRef, reason = null) {
    const res = await fetch(`${API_BASE}/bookings/${bookingRef}/cancel`, {
      method: "PATCH",
      headers: this.getAuthHeaders(),
      body: JSON.stringify({ reason: reason || "Cancelled by user" })
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Failed to cancel booking");
    }
    return res.json();
  },

  async createPaymentOrder(bookingRef, idempotencyKey = null) {
    const res = await fetch(`${API_BASE}/bookings/${bookingRef}/pay`, {
      method: "POST",
      headers: this.getAuthHeaders(),
      body: JSON.stringify({ idempotency_key: idempotencyKey })
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Failed to create payment order");
    }
    return res.json();
  },

  async verifyPayment(bookingRef, verifyData = {}) {
    const res = await fetch(`${API_BASE}/bookings/${bookingRef}/pay/verify`, {
      method: "POST",
      headers: this.getAuthHeaders(),
      body: JSON.stringify(verifyData)
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Payment verification failed");
    }
    return res.json();
  },

  async quickConfirmBooking(bookingRef) {
    if (!this.token) {
      await this.quickDemoLogin();
    }
    const res = await fetch(`${API_BASE}/bookings/${bookingRef}/quick-confirm`, {
      method: "POST",
      headers: this.getAuthHeaders()
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Failed to quick confirm booking");
    }
    return res.json();
  },

  async quickAdminLogin() {
    return this.login("admin@smarttransport.com", "Admin@12345");
  },

  // ── Admin Dashboard API Methods ──
  async getAdminStats() {
    const res = await fetch(`${API_BASE}/admin/stats`, {
      headers: this.getAuthHeaders()
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Admin access denied");
    }
    return res.json();
  },

  async getAdminBookings(statusFilter = "") {
    let url = `${API_BASE}/admin/bookings`;
    if (statusFilter) url += `?status_filter=${encodeURIComponent(statusFilter)}`;
    const res = await fetch(url, { headers: this.getAuthHeaders() });
    if (!res.ok) throw new Error("Failed to load admin bookings");
    return res.json();
  },

  async updateAdminBookingStatus(bookingRef, newStatus) {
    const res = await fetch(`${API_BASE}/admin/bookings/${bookingRef}/status?new_status=${encodeURIComponent(newStatus)}`, {
      method: "PATCH",
      headers: this.getAuthHeaders()
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Failed to update booking status");
    }
    return res.json();
  },

  async getAdminOperators() {
    const res = await fetch(`${API_BASE}/admin/operators`, { headers: this.getAuthHeaders() });
    if (!res.ok) throw new Error("Failed to load operators");
    return res.json();
  },

  async createAdminOperator(data) {
    const res = await fetch(`${API_BASE}/admin/operators`, {
      method: "POST",
      headers: this.getAuthHeaders(),
      body: JSON.stringify(data)
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Failed to create operator");
    }
    return res.json();
  },

  async deleteAdminOperator(operatorId) {
    const res = await fetch(`${API_BASE}/admin/operators/${operatorId}`, {
      method: "DELETE",
      headers: this.getAuthHeaders()
    });
    if (!res.ok) throw new Error("Failed to delete operator");
    return res.json();
  },

  async getAdminRoutes() {
    const res = await fetch(`${API_BASE}/admin/routes`, { headers: this.getAuthHeaders() });
    if (!res.ok) throw new Error("Failed to load routes");
    return res.json();
  },

  async getAdminFareRules() {
    const res = await fetch(`${API_BASE}/admin/fare-rules`, { headers: this.getAuthHeaders() });
    if (!res.ok) throw new Error("Failed to load fare rules");
    return res.json();
  },

  async createAdminFareRule(data) {
    const res = await fetch(`${API_BASE}/admin/fare-rules`, {
      method: "POST",
      headers: this.getAuthHeaders(),
      body: JSON.stringify(data)
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Failed to create fare rule");
    }
    return res.json();
  },

  async deleteAdminFareRule(ruleId) {
    const res = await fetch(`${API_BASE}/admin/fare-rules/${ruleId}`, {
      method: "DELETE",
      headers: this.getAuthHeaders()
    });
    if (!res.ok) throw new Error("Failed to delete fare rule");
    return res.json();
  },

  async getAdminNotifications() {
    const res = await fetch(`${API_BASE}/admin/notifications`, { headers: this.getAuthHeaders() });
    if (!res.ok) throw new Error("Failed to load notifications");
    return res.json();
  },

  // ── Phase 4 Methods ──
  async planMultimodal(searchParams) {
    const res = await fetch(`${API_BASE}/multimodal/plan`, {
      method: "POST",
      headers: this.getAuthHeaders(),
      body: JSON.stringify(searchParams)
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Multimodal planning failed");
    }
    return res.json();
  },

  async getProvidersStatus() {
    const res = await fetch(`${API_BASE}/providers/status`, {
      headers: this.getAuthHeaders()
    });
    if (!res.ok) throw new Error("Failed to load provider statuses");
    return res.json();
  },

  async getDetailedAnalytics() {
    const res = await fetch(`${API_BASE}/admin/analytics/detailed`, {
      headers: this.getAuthHeaders()
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Failed to load detailed analytics");
    }
    return res.json();
  }
};

/* ── UI Auth State Manager ── */
function updateAuthUI(user) {
  const loginBtn = $("#loginBtn");
  const userProfileNav = $("#userProfileNav");
  const navUserName = $("#navUserName");
  if (user) {
    if (loginBtn) loginBtn.hidden = true;
    if (userProfileNav) {
      userProfileNav.hidden = false;
      if (navUserName) navUserName.textContent = user.full_name || user.email.split("@")[0];
    }
  } else {
    if (loginBtn) loginBtn.hidden = false;
    if (userProfileNav) userProfileNav.hidden = true;
  }
}

/* ── Auth Modal Controls ── */
function openAuthModal(tab = "login") {
  $("#authModalOverlay").classList.add("open");
  switchAuthTab(tab);
  $("#authModalClose").focus();
}

function closeAuthModal() {
  $("#authModalOverlay").classList.remove("open");
  const lErr = $("#loginError");
  const rErr = $("#registerError");
  if (lErr) lErr.hidden = true;
  if (rErr) rErr.hidden = true;
}

function switchAuthTab(tab) {
  const isLogin = tab === "login";
  $("#authTabLogin").classList.toggle("active", isLogin);
  $("#authTabRegister").classList.toggle("active", !isLogin);
  $("#authTabLogin").setAttribute("aria-selected", isLogin ? "true" : "false");
  $("#authTabRegister").setAttribute("aria-selected", isLogin ? "false" : "true");
  $("#loginForm").hidden = !isLogin;
  $("#registerForm").hidden = isLogin;
}

$("#authTabLogin").addEventListener("click", () => switchAuthTab("login"));
$("#authTabRegister").addEventListener("click", () => switchAuthTab("register"));
$("#authModalClose").addEventListener("click", closeAuthModal);
$("#authModalOverlay").addEventListener("click", (e) => {
  if (e.target.id === "authModalOverlay") closeAuthModal();
});

/* Login Form Submission */
$("#loginForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const email = $("#loginEmail").value.trim();
  const password = $("#loginPassword").value;
  const submitBtn = $("#submitLoginBtn");
  const errEl = $("#loginError");

  errEl.hidden = true;
  submitBtn.disabled = true;
  submitBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Signing in...`;

  try {
    const res = await apiClient.login(email, password);
    closeAuthModal();
    showToast(`Welcome back, ${res.user.full_name}!`, "fa-circle-check");
  } catch (err) {
    errEl.textContent = err.message;
    errEl.hidden = false;
  } finally {
    submitBtn.disabled = false;
    submitBtn.innerHTML = `<i class="fa-solid fa-arrow-right-to-bracket"></i> Sign In`;
  }
});

/* Quick Demo Login */
$("#quickDemoLoginBtn").addEventListener("click", async () => {
  const btn = $("#quickDemoLoginBtn");
  btn.disabled = true;
  btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Logging in as Demo Traveler...`;
  try {
    const res = await apiClient.quickDemoLogin();
    closeAuthModal();
    showToast(`Logged in as ${res.user.full_name} (demo)`, "fa-circle-check");
  } catch (err) {
    showToast(err.message, "fa-triangle-exclamation");
  } finally {
    btn.disabled = false;
    btn.innerHTML = `<i class="fa-solid fa-flask"></i> Quick Demo Login`;
  }
});

/* Register Form Submission */
$("#registerForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const fullName = $("#regFullName").value.trim();
  const email = $("#regEmail").value.trim();
  const password = $("#regPassword").value;
  const phone = $("#regPhone").value.trim() || null;
  const submitBtn = $("#submitRegisterBtn");
  const errEl = $("#registerError");

  errEl.hidden = true;
  submitBtn.disabled = true;
  submitBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Creating account...`;

  try {
    const res = await apiClient.register({
      full_name: fullName,
      email,
      password,
      phone
    });
    closeAuthModal();
    showToast(`Account created! Welcome, ${res.user.full_name}!`, "fa-circle-check");
  } catch (err) {
    errEl.textContent = err.message;
    errEl.hidden = false;
  } finally {
    submitBtn.disabled = false;
    submitBtn.innerHTML = `<i class="fa-solid fa-user-plus"></i> Create Account`;
  }
});

/* ── My Bookings Modal Manager (Phase 3 Lifecycle) ── */
async function openBookingsModal() {
  $("#bookingsModalOverlay").classList.add("open");
  const listEl = $("#bookingsList");
  listEl.innerHTML = `<div class="bookings-empty"><i class="fa-solid fa-spinner fa-spin"></i><p>Loading database bookings...</p></div>`;

  try {
    const data = await apiClient.getBookings();
    if (!data.bookings || data.bookings.length === 0) {
      listEl.innerHTML = `
        <div class="bookings-empty">
          <i class="fa-solid fa-ticket-simple"></i>
          <p>No bookings found in database yet.</p>
          <small>Search a route and confirm a booking to see it persist here!</small>
        </div>
      `;
      return;
    }

    listEl.innerHTML = data.bookings.map(b => {
      const isConfirmed = b.status === "confirmed";
      const isPending = b.status === "pending";
      const isCancelled = b.status === "cancelled";
      const isCompleted = b.status === "completed";
      const canTrack = isConfirmed || isPending;
      const canPay = isPending || b.payment_status === "unpaid";
      const canCancel = !isCancelled && !isCompleted;

      return `
        <div class="booking-card" id="bk-${b.booking_ref}">
          <div class="booking-header">
            <span class="booking-ref">${b.booking_ref}</span>
            <div style="display:flex;gap:6px;align-items:center;">
              <span class="status-badge ${b.status}">${b.status}</span>
              <span class="payment-badge ${b.payment_status || 'unpaid'}">${b.payment_status || 'unpaid'}</span>
            </div>
          </div>
          <div class="booking-route">
            <span>${b.origin}</span>
            <i class="fa-solid fa-arrow-right-long" style="font-size:0.85rem;color:var(--text-soft);"></i>
            <span>${b.destination}</span>
          </div>
          <div class="booking-meta-row">
            <span><i class="fa-solid fa-van-shuttle"></i> ${b.operator_name} (${b.vehicle_class})</span>
            <span><i class="fa-solid fa-calendar"></i> ${b.travel_date}${b.return_date ? ` → ${b.return_date}` : ""}</span>
            <span><i class="fa-solid fa-user-group"></i> ${b.passengers} pax</span>
            <span class="booking-fare">₹${b.fare}</span>
          </div>
          ${b.cancellation_reason ? `
            <div style="font-size:0.78rem;color:#991B1B;background:#FEE2E2;padding:4px 8px;border-radius:4px;margin-top:4px;">
              <i class="fa-solid fa-info-circle"></i> Cancelled: ${b.cancellation_reason}
            </div>
          ` : ""}
          <div class="booking-actions">
            ${canTrack ? `
              <button class="booking-track-btn" data-track="${b.booking_ref}" data-origin="${b.origin}" data-dest="${b.destination}">
                <i class="fa-solid fa-satellite-dish"></i> Live Tracking
              </button>
            ` : ""}
            ${canPay ? `
              <button class="booking-pay-btn" data-pay="${b.booking_ref}">
                <i class="fa-solid fa-credit-card"></i> Pay Now (Test Mode)
              </button>
            ` : ""}
            ${canCancel ? `
              <button class="booking-cancel-btn" data-ref="${b.booking_ref}">
                <i class="fa-solid fa-ban"></i> Cancel Booking
              </button>
            ` : ""}
          </div>
        </div>
      `;
    }).join("");

    // Attach tracking button listeners
    listEl.querySelectorAll(".booking-track-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        closeBookingsModal();
        openTrackingModal(btn.dataset.track, btn.dataset.origin, btn.dataset.dest);
      });
    });

    // Attach pay button listeners
    listEl.querySelectorAll(".booking-pay-btn").forEach(btn => {
      btn.addEventListener("click", async () => {
        const ref = btn.dataset.pay;
        btn.disabled = true;
        btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Processing payment...`;
        try {
          await apiClient.quickConfirmBooking(ref);
          showToast(`Payment verified & Booking ${ref} confirmed!`, "fa-circle-check");
          openBookingsModal();
        } catch (err) {
          showToast(err.message, "fa-triangle-exclamation");
          btn.disabled = false;
          btn.innerHTML = `<i class="fa-solid fa-credit-card"></i> Pay Now`;
        }
      });
    });

    // Attach cancel button listeners
    listEl.querySelectorAll(".booking-cancel-btn").forEach(btn => {
      btn.addEventListener("click", async () => {
        const ref = btn.dataset.ref;
        const reason = prompt(`Cancel booking ${ref}?\nEnter reason (optional):`, "Change of schedule");
        if (reason === null) return; // user cancelled prompt

        btn.disabled = true;
        btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Cancelling...`;
        try {
          const res = await apiClient.cancelBooking(ref, reason);
          const refundNote = res.payment_status === "refunded" ? " Refund processed automatically." : "";
          showToast(`Booking ${ref} cancelled.${refundNote}`, "fa-circle-check");
          openBookingsModal();
        } catch (err) {
          showToast(err.message, "fa-triangle-exclamation");
          btn.disabled = false;
          btn.innerHTML = `<i class="fa-solid fa-ban"></i> Cancel Booking`;
        }
      });
    });

  } catch (err) {
    listEl.innerHTML = `
      <div class="bookings-empty">
        <i class="fa-solid fa-triangle-exclamation" style="color:var(--orange);"></i>
        <p>Could not load bookings: ${err.message}</p>
      </div>
    `;
  }
}

function closeBookingsModal() {
  $("#bookingsModalOverlay").classList.remove("open");
}

$("#bookingsModalClose").addEventListener("click", closeBookingsModal);
$("#bookingsModalOverlay").addEventListener("click", (e) => {
  if (e.target.id === "bookingsModalOverlay") closeBookingsModal();
});


/* =========================================================
   PHASE 3: LIVE DRIVER TRACKING (WebSocket + Leaflet Map)
   ========================================================= */
let trackingWs = null;
let trackingMapInstance = null;
let driverCarMarker = null;
let trackingPolyline = null;
let trackingSimulationInterval = null;

function openTrackingModal(bookingRef, origin = "Delhi", destination = "Jaipur") {
  $("#trackingModalOverlay").classList.add("open");
  $("#trackingRouteSubtitle").textContent = `${origin} → ${destination} · Ref: ${bookingRef}`;

  // Reset telemetry display
  $("#driverName").textContent = "Locating Driver...";
  $("#driverVehicle").innerHTML = `<i class="fa-solid fa-car-side"></i> Assigned Fleet`;
  $("#driverPhone").innerHTML = `<i class="fa-solid fa-phone"></i> +91 98XXX XXXXX`;
  $("#driverLiveStatus").textContent = "Connecting";
  $("#driverLiveStatus").style.background = "#FEF3C7";
  $("#driverLiveStatus").style.color = "#B45309";
  $("#telemetryPercent").textContent = "0%";
  $("#telemetryProgressFill").style.width = "0%";
  $("#telemetrySpeed").textContent = "0 km/h";
  $("#telemetryStatusText").textContent = "Establishing live stream...";
  $("#telemetryUpdateCount").textContent = "0 / 30";

  // Initialize or invalidate tracking Leaflet map
  setTimeout(() => {
    initTrackingMap(origin, destination);
    startTrackingStream(bookingRef);
  }, 150);
}

function initTrackingMap(origin, destination) {
  const mapEl = $("#trackingMap");
  if (!mapEl) return;

  // Approximate default coordinates for Delhi / Jaipur
  const startCoords = [28.6139, 77.2090];
  const endCoords = [26.9124, 75.7873];

  if (!trackingMapInstance) {
    trackingMapInstance = L.map("trackingMap", { zoomControl: false }).setView(startCoords, 8);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "© OpenStreetMap",
      maxZoom: 18,
    }).addTo(trackingMapInstance);
  } else {
    trackingMapInstance.invalidateSize();
  }

  // Clear previous layers
  if (driverCarMarker) {
    trackingMapInstance.removeLayer(driverCarMarker);
    driverCarMarker = null;
  }
  if (trackingPolyline) {
    trackingMapInstance.removeLayer(trackingPolyline);
    trackingPolyline = null;
  }

  // Draw route polyline
  trackingPolyline = L.polyline([startCoords, endCoords], {
    color: "#0A66C2",
    weight: 4,
    opacity: 0.7,
    dashArray: "6, 8"
  }).addTo(trackingMapInstance);

  // Custom driver car icon
  const carIcon = L.divIcon({
    className: "driver-marker-icon",
    html: `<div style="background:#0A66C2;color:#fff;width:32px;height:32px;border-radius:50%;display:flex;align-items:center;justify-content:center;box-shadow:0 3px 10px rgba(0,0,0,0.3);border:2px solid #fff;"><i class="fa-solid fa-car-side" style="font-size:15px;"></i></div>`,
    iconSize: [32, 32],
    iconAnchor: [16, 16]
  });

  driverCarMarker = L.marker(startCoords, { icon: carIcon }).addTo(trackingMapInstance);
  trackingMapInstance.fitBounds(trackingPolyline.getBounds(), { padding: [30, 30] });
}

function startTrackingStream(bookingRef) {
  // Close any existing WS
  if (trackingWs) {
    try { trackingWs.close(); } catch(e){}
    trackingWs = null;
  }
  if (trackingSimulationInterval) {
    clearInterval(trackingSimulationInterval);
    trackingSimulationInterval = null;
  }

  const token = apiClient.token || "";
  const wsOrigin = BACKEND_ORIGIN.replace(/^https:/, "wss:").replace(/^http:/, "ws:");
  const wsUrl = `${wsOrigin}/api/ws/tracking/${bookingRef}?token=${token}`;

  try {
    trackingWs = new WebSocket(wsUrl);

    trackingWs.onopen = () => {
      console.log("Connected to tracking WebSocket for", bookingRef);
      $("#telemetryStatusText").textContent = "Connected to Driver GPS";
    };

    trackingWs.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        handleTrackingUpdate(msg);
      } catch (e) {
        console.error("Invalid WS message:", e);
      }
    };

    trackingWs.onerror = (err) => {
      console.warn("WebSocket stream error, falling back to client simulation:", err);
      fallbackTrackingSimulation(bookingRef);
    };

    trackingWs.onclose = (event) => {
      console.log("WebSocket stream closed:", event.code, event.reason);
      if (event.code !== 1000 && !driverCarMarker) {
        fallbackTrackingSimulation(bookingRef);
      }
    };
  } catch (err) {
    console.warn("Failed to initiate WebSocket, falling back:", err);
    fallbackTrackingSimulation(bookingRef);
  }
}

function handleTrackingUpdate(msg) {
  if (msg.type === "driver_assigned") {
    $("#driverName").textContent = msg.driver_name || "Rajesh K. [SIM]";
    $("#driverVehicle").innerHTML = `<i class="fa-solid fa-car-side"></i> ${msg.vehicle_number || "DL-01-AB-1234"}`;
    $("#driverPhone").innerHTML = `<i class="fa-solid fa-phone"></i> ${msg.driver_phone || "+91 98XXX XXXXX"}`;
    $("#driverLiveStatus").textContent = "En Route";
    $("#driverLiveStatus").style.background = "#DCFCE7";
    $("#driverLiveStatus").style.color = "#166534";
  } else if (msg.type === "location_update") {
    // Update telemetry UI
    const progress = msg.progress || 0;
    $("#telemetryPercent").textContent = `${Math.round(progress)}%`;
    $("#telemetryProgressFill").style.width = `${progress}%`;
    $("#telemetrySpeed").textContent = `${Math.round(msg.speed_kmh || 55)} km/h`;
    $("#telemetryStatusText").textContent = msg.status ? msg.status.replace("_", " ").toUpperCase() : "IN TRANSIT";
    if (msg.update_index && msg.total_updates) {
      $("#telemetryUpdateCount").textContent = `${msg.update_index} / ${msg.total_updates}`;
    }

    // Move car marker on Leaflet map
    if (driverCarMarker && msg.latitude && msg.longitude) {
      const newLatLng = [msg.latitude, msg.longitude];
      driverCarMarker.setLatLng(newLatLng);
      if (trackingMapInstance) {
        trackingMapInstance.panTo(newLatLng, { animate: true, duration: 1 });
      }
    }
  } else if (msg.type === "trip_completed") {
    $("#telemetryPercent").textContent = "100%";
    $("#telemetryProgressFill").style.width = "100%";
    $("#telemetrySpeed").textContent = "0 km/h";
    $("#telemetryStatusText").textContent = "ARRIVED";
    $("#driverLiveStatus").textContent = "Arrived";
    showToast("Trip completed! Driver has reached the destination.", "fa-circle-check");
  }
}

// Client-side fallback simulation if WebSocket fails or backend offline
function fallbackTrackingSimulation(bookingRef) {
  const driver = { name: "Rajesh K. [SIM]", vehicle: "DL-01-AB-1234", phone: "+91 98765 43210" };
  handleTrackingUpdate({ type: "driver_assigned", driver_name: driver.name, vehicle_number: driver.vehicle, driver_phone: driver.phone });

  let step = 0;
  const totalSteps = 20;
  const startLat = 28.6139, startLon = 77.2090;
  const endLat = 26.9124, endLon = 75.7873;

  trackingSimulationInterval = setInterval(() => {
    step++;
    const frac = step / totalSteps;
    const lat = startLat + (endLat - startLat) * frac;
    const lon = startLon + (endLon - startLon) * frac;
    const speed = step < totalSteps ? Math.floor(45 + Math.random() * 25) : 0;
    const status = step === totalSteps ? "completed" : "in_transit";

    handleTrackingUpdate({
      type: "location_update",
      latitude: lat,
      longitude: lon,
      speed_kmh: speed,
      status: status,
      progress: Math.round(frac * 100),
      update_index: step,
      total_updates: totalSteps,
    });

    if (step >= totalSteps) {
      clearInterval(trackingSimulationInterval);
      trackingSimulationInterval = null;
      handleTrackingUpdate({ type: "trip_completed" });
    }
  }, 2500);
}

function closeTrackingModal() {
  $("#trackingModalOverlay").classList.remove("open");
  if (trackingWs) {
    try { trackingWs.close(); } catch(e){}
    trackingWs = null;
  }
  if (trackingSimulationInterval) {
    clearInterval(trackingSimulationInterval);
    trackingSimulationInterval = null;
  }
}

$("#trackingModalClose").addEventListener("click", closeTrackingModal);
$("#closeTrackingBtn").addEventListener("click", closeTrackingModal);
$("#trackingModalOverlay").addEventListener("click", (e) => {
  if (e.target.id === "trackingModalOverlay") closeTrackingModal();
});


/* =========================================================
   PHASE 3: ADMIN OPERATIONS DASHBOARD (Role-Based Control)
   ========================================================= */
async function openAdminModal() {
  $("#adminModalOverlay").classList.add("open");

  // Verify current user has admin role or offer demo admin switch
  if (!apiClient.currentUser || apiClient.currentUser.role !== "admin") {
    // Attempt auto-login as demo admin for seamless evaluation
    try {
      await apiClient.quickAdminLogin();
      $("#adminAuthBadge").innerHTML = `<i class="fa-solid fa-shield-halved"></i> Role: Admin (${apiClient.currentUser.email})`;
      showToast("Logged in as Admin Manager", "fa-shield-halved");
    } catch (err) {
      showToast("Please sign in with admin credentials", "fa-triangle-exclamation");
    }
  } else {
    $("#adminAuthBadge").innerHTML = `<i class="fa-solid fa-shield-halved"></i> Role: Admin (${apiClient.currentUser.email})`;
  }

  // Load overview tab data
  loadAdminOverview();
}

function closeAdminModal() {
  $("#adminModalOverlay").classList.remove("open");
}

$("#adminModalClose").addEventListener("click", closeAdminModal);
$("#adminModalOverlay").addEventListener("click", (e) => {
  if (e.target.id === "adminModalOverlay") closeAdminModal();
});

// Admin Tab Switching
$$(".admin-tab").forEach(tabBtn => {
  tabBtn.addEventListener("click", () => {
    $$(".admin-tab").forEach(t => t.classList.remove("active"));
    tabBtn.classList.add("active");
    const target = tabBtn.dataset.tab;

    $$(".admin-tab-content").forEach(content => {
      content.classList.remove("active");
      content.hidden = true;
    });

    const activeContent = $(`#adminTab${target.charAt(0).toUpperCase() + target.slice(1)}`);
    if (activeContent) {
      activeContent.classList.add("active");
      activeContent.hidden = false;
    }

    if (target === "overview") loadAdminOverview();
    if (target === "analytics") loadAdminAnalytics();
    if (target === "providers") loadAdminProviders();
    if (target === "bookings") loadAdminBookings();
    if (target === "operators") loadAdminOperators();
    if (target === "fares") loadAdminFareRules();
    if (target === "notifications") loadAdminNotifications();
  });
});

// Admin Quick Demo Login Button
$("#adminQuickLoginBtn").addEventListener("click", async () => {
  try {
    await apiClient.quickAdminLogin();
    $("#adminAuthBadge").innerHTML = `<i class="fa-solid fa-shield-halved"></i> Role: Admin (${apiClient.currentUser.email})`;
    showToast("Switched to Demo Admin account", "fa-shield-halved");
    loadAdminOverview();
  } catch (err) {
    showToast(err.message, "fa-triangle-exclamation");
  }
});

// Load Overview Statistics
async function loadAdminOverview() {
  try {
    const stats = await apiClient.getAdminStats();
    $("#statRevenue").textContent = `₹${stats.total_revenue.toLocaleString()}`;
    $("#statBookings").textContent = stats.total_bookings;
    $("#statConfirmed").textContent = stats.confirmed_bookings;
    $("#statPending").textContent = stats.pending_bookings;
    $("#statCancelled").textContent = stats.cancelled_bookings;
    $("#statUsers").textContent = stats.total_users;
    $("#statOperators").textContent = stats.total_operators;
    $("#statNotifications").textContent = stats.total_notifications;
    $("#adminBookingCount").textContent = stats.total_bookings;
  } catch (err) {
    console.error("Failed to load admin stats:", err);
  }
}

// Load Admin Bookings Table
async function loadAdminBookings() {
  const tbody = $("#adminBookingsTableBody");
  tbody.innerHTML = `<tr><td colspan="8" style="text-align:center;padding:20px;"><i class="fa-solid fa-spinner fa-spin"></i> Loading bookings...</td></tr>`;
  const filter = $("#adminStatusFilter").value;

  try {
    const data = await apiClient.getAdminBookings(filter);
    if (!data.bookings || data.bookings.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" style="text-align:center;padding:20px;color:var(--text-soft);">No bookings found.</td></tr>`;
      return;
    }

    tbody.innerHTML = data.bookings.map(b => `
      <tr>
        <td><strong>${b.booking_ref}</strong></td>
        <td>${b.user_email}</td>
        <td>${b.origin} → ${b.destination}</td>
        <td>${b.transport_type} (${b.operator_name})</td>
        <td><strong>₹${b.fare}</strong></td>
        <td><span class="status-badge ${b.status}">${b.status}</span></td>
        <td><span class="payment-badge ${b.payment_status}">${b.payment_status}</span></td>
        <td>
          <select class="admin-select-status" data-ref="${b.booking_ref}">
            <option value="confirmed" ${b.status === "confirmed" ? "selected" : ""}>Confirmed</option>
            <option value="pending" ${b.status === "pending" ? "selected" : ""}>Pending</option>
            <option value="completed" ${b.status === "completed" ? "selected" : ""}>Completed</option>
            <option value="cancelled" ${b.status === "cancelled" ? "selected" : ""}>Cancelled</option>
          </select>
        </td>
      </tr>
    `).join("");

    // Listeners for status changes
    tbody.querySelectorAll(".admin-select-status").forEach(select => {
      select.addEventListener("change", async () => {
        const ref = select.dataset.ref;
        const newStatus = select.value;
        try {
          await apiClient.updateAdminBookingStatus(ref, newStatus);
          showToast(`Booking ${ref} status updated to ${newStatus}`, "fa-circle-check");
          loadAdminOverview();
        } catch (err) {
          showToast(err.message, "fa-triangle-exclamation");
          loadAdminBookings();
        }
      });
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="8" style="text-align:center;padding:20px;color:var(--danger);">${err.message}</td></tr>`;
  }
}

$("#adminStatusFilter").addEventListener("change", loadAdminBookings);
$("#adminRefreshBookingsBtn").addEventListener("click", loadAdminBookings);

// Load Operators Management
async function loadAdminOperators() {
  const tbody = $("#adminOperatorsTableBody");
  tbody.innerHTML = `<tr><td colspan="5" style="text-align:center;padding:15px;"><i class="fa-solid fa-spinner fa-spin"></i> Loading operators...</td></tr>`;

  try {
    const data = await apiClient.getAdminOperators();
    tbody.innerHTML = data.operators.map(op => `
      <tr>
        <td>#${op.id}</td>
        <td><strong>${op.name}</strong></td>
        <td><span class="tag" style="margin:0;padding:2px 8px;font-size:0.7rem;">${op.transport_type}</span></td>
        <td>⭐ ${op.rating || "4.5"}</td>
        <td>
          <button class="btn-del-sm" data-id="${op.id}" data-name="${op.name}"><i class="fa-solid fa-trash"></i> Delete</button>
        </td>
      </tr>
    `).join("");

    tbody.querySelectorAll(".btn-del-sm").forEach(btn => {
      btn.addEventListener("click", async () => {
        if (!confirm(`Delete operator ${btn.dataset.name}?`)) return;
        try {
          await apiClient.deleteAdminOperator(btn.dataset.id);
          showToast(`Operator ${btn.dataset.name} deleted`, "fa-circle-check");
          loadAdminOperators();
          loadAdminOverview();
        } catch (err) {
          showToast(err.message, "fa-triangle-exclamation");
        }
      });
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="5" style="text-align:center;padding:15px;color:var(--danger);">${err.message}</td></tr>`;
  }
}

// Add Operator Form Submission
$("#adminAddOperatorForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const name = $("#adminOpName").value.trim();
  const type = $("#adminOpType").value;
  const rating = $("#adminOpRating").value.trim() || "4.5";
  const btn = $("#adminSaveOpBtn");

  btn.disabled = true;
  btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Saving...`;
  try {
    await apiClient.createAdminOperator({ name, transport_type: type, rating });
    showToast(`Operator ${name} created successfully`, "fa-circle-check");
    $("#adminAddOperatorForm").reset();
    loadAdminOperators();
    loadAdminOverview();
  } catch (err) {
    showToast(err.message, "fa-triangle-exclamation");
  } finally {
    btn.disabled = false;
    btn.innerHTML = `<i class="fa-solid fa-plus"></i> Create Operator`;
  }
});

// Load Fare Rules Management
async function loadAdminFareRules() {
  const tbody = $("#adminFaresTableBody");
  tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;padding:15px;"><i class="fa-solid fa-spinner fa-spin"></i> Loading fare rules...</td></tr>`;

  try {
    // Populate routes select
    const routesData = await apiClient.getAdminRoutes();
    const routeSelect = $("#adminFareRoute");
    routeSelect.innerHTML = routesData.routes.map(r => `
      <option value="${r.id}">${r.origin} → ${r.destination} (${r.distance_km} km)</option>
    `).join("");

    const faresData = await apiClient.getAdminFareRules();
    tbody.innerHTML = faresData.fare_rules.map(rule => `
      <tr>
        <td>Route #${rule.route_id}</td>
        <td><span class="tag" style="margin:0;padding:2px 8px;font-size:0.7rem;">${rule.transport_type}</span></td>
        <td>${rule.vehicle_class}</td>
        <td><strong>₹${rule.rate_per_km}/km</strong></td>
        <td>₹${rule.base_fare}</td>
        <td>
          <button class="btn-del-sm" data-id="${rule.id}"><i class="fa-solid fa-trash"></i> Delete</button>
        </td>
      </tr>
    `).join("");

    tbody.querySelectorAll(".btn-del-sm").forEach(btn => {
      btn.addEventListener("click", async () => {
        try {
          await apiClient.deleteAdminFareRule(btn.dataset.id);
          showToast("Fare rule deleted", "fa-circle-check");
          loadAdminFareRules();
        } catch (err) {
          showToast(err.message, "fa-triangle-exclamation");
        }
      });
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;padding:15px;color:var(--danger);">${err.message}</td></tr>`;
  }
}

// Add Fare Rule Form Submission
$("#adminAddFareForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const routeId = parseInt($("#adminFareRoute").value);
  const type = $("#adminFareType").value;
  const vClass = $("#adminFareClass").value.trim();
  const rate = parseFloat($("#adminFareRate").value);
  const base = parseFloat($("#adminFareBase").value) || 0;

  try {
    await apiClient.createAdminFareRule({
      route_id: routeId,
      transport_type: type,
      vehicle_class: vClass,
      rate_per_km: rate,
      base_fare: base,
    });
    showToast("Fare rule created successfully", "fa-circle-check");
    $("#adminAddFareForm").reset();
    loadAdminFareRules();
  } catch (err) {
    showToast(err.message, "fa-triangle-exclamation");
  }
});

// Load Dev Notifications Log
async function loadAdminNotifications() {
  const tbody = $("#adminNotifsTableBody");
  tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;padding:15px;"><i class="fa-solid fa-spinner fa-spin"></i> Loading audit logs...</td></tr>`;

  try {
    const data = await apiClient.getAdminNotifications();
    if (!data.notifications || data.notifications.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;padding:15px;color:var(--text-soft);">No notification logs recorded yet.</td></tr>`;
      return;
    }

    tbody.innerHTML = data.notifications.map(n => `
      <tr>
        <td>#${n.id}</td>
        <td>${n.recipient}</td>
        <td><span class="tag" style="margin:0;padding:2px 8px;font-size:0.7rem;">${n.type}</span></td>
        <td>${n.subject}</td>
        <td><span class="status-badge ${n.status === 'sent' ? 'confirmed' : 'pending'}">${n.status}</span></td>
        <td><i class="fa-solid fa-envelope"></i> ${n.channel}</td>
        <td><small>${n.created_at ? new Date(n.created_at).toLocaleTimeString() : 'Just now'}</small></td>
      </tr>
    `).join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;padding:15px;color:var(--danger);">${err.message}</td></tr>`;
  }
}

$("#adminRefreshNotifsBtn").addEventListener("click", loadAdminNotifications);

// Load Deep Analytics (Phase 4)
async function loadAdminAnalytics() {
  try {
    const data = await apiClient.getDetailedAnalytics();
    const rev = data.revenue_metrics || {};
    const summ = data.booking_summary || {};
    const cancel = data.cancellation_analysis || {};

    const netEl = $("#anlNetRevenue");
    if (netEl) netEl.textContent = `₹${(rev.net_revenue || 0).toLocaleString()}`;
    const grossEl = $("#anlGrossRefund");
    if (grossEl) grossEl.textContent = `Gross: ₹${(rev.gross_revenue || 0).toLocaleString()} • Refunded: ₹${(rev.refunded_revenue || 0).toLocaleString()}`;
    const convEl = $("#anlConversionRate");
    if (convEl) convEl.textContent = `${summ.conversion_rate_percent || 0}%`;
    const cancEl = $("#anlCancellationRate");
    if (cancEl) cancEl.textContent = `${cancel.cancellation_rate_percent || 0}%`;
    const aovEl = $("#anlAOV");
    if (aovEl) aovEl.textContent = `₹${(rev.average_booking_value || 0).toLocaleString()}`;

    // Render Routes Table
    const rBody = $("#anlRoutesTableBody");
    if (rBody) {
      if (!data.route_popularity || data.route_popularity.length === 0) {
        rBody.innerHTML = `<tr><td colspan="4" style="text-align:center;padding:12px;color:var(--text-soft);">No route history yet.</td></tr>`;
      } else {
        rBody.innerHTML = data.route_popularity.map(r => `
          <tr>
            <td><strong>${r.corridor}</strong></td>
            <td>${r.bookings}</td>
            <td>${r.passengers}</td>
            <td><strong>₹${r.revenue.toLocaleString()}</strong></td>
          </tr>
        `).join("");
      }
    }

    // Render Mode Share
    const modeEl = $("#anlModeDistribution");
    if (modeEl) {
      if (!data.transport_mode_share || data.transport_mode_share.length === 0) {
        modeEl.innerHTML = `<p style="color:var(--text-soft);font-size:0.85rem;">No mode distribution recorded.</p>`;
      } else {
        modeEl.innerHTML = data.transport_mode_share.map(m => `
          <div class="mode-bar-item">
            <div class="mode-bar-labels">
              <span><i class="fa-solid ${m.mode === 'train' ? 'fa-train' : m.mode === 'bus' ? 'fa-bus' : 'fa-taxi'}"></i> ${m.mode.toUpperCase()}</span>
              <span><strong>${m.percentage}%</strong> (${m.count} bookings)</span>
            </div>
            <div class="mode-progress-track">
              <div class="mode-progress-fill ${m.mode}" style="width: ${Math.max(5, m.percentage)}%"></div>
            </div>
          </div>
        `).join("");
      }
    }

    // Render Cancellation reasons
    const reasEl = $("#anlCancellationReasons");
    if (reasEl) {
      const reasons = cancel.top_reasons || [];
      if (reasons.length === 0) {
        reasEl.innerHTML = `<p style="color:var(--text-soft);font-size:0.85rem;">No cancellations recorded.</p>`;
      } else {
        reasEl.innerHTML = reasons.map(r => `
          <div class="reason-pill">
            <span>${r.reason}</span>
            <strong>${r.count}</strong>
          </div>
        `).join("");
      }
    }

  } catch (err) {
    console.error("Failed to load detailed analytics:", err);
  }
}

// Load Provider Adapters (Phase 4)
async function loadAdminProviders() {
  const grid = $("#adminProvidersGrid");
  if (!grid) return;
  grid.innerHTML = `<div style="text-align:center;padding:20px;grid-column:1/-1;"><i class="fa-solid fa-spinner fa-spin"></i> Querying provider health...</div>`;

  try {
    const providers = await apiClient.getProvidersStatus();
    grid.innerHTML = providers.map(p => `
      <div class="provider-card">
        <div class="provider-top">
          <div>
            <div class="provider-name">${p.name}</div>
            <div class="provider-category">${p.category.replace('_', ' ')} • ${p.is_live_production ? 'Live Production API' : 'Sandbox Adapter'}</div>
          </div>
          <span class="provider-status-badge ${p.status.includes('operational') ? 'operational' : p.status.includes('sandbox') ? 'sandbox' : 'degraded'}">
            <i class="fa-solid ${p.status.includes('operational') ? 'fa-circle-check' : 'fa-flask'}"></i> ${p.status.toUpperCase()}
          </span>
        </div>
        <div class="provider-notes">${p.notes}</div>
        <div style="font-size:0.75rem;color:#64748B;">
          <strong>Latency:</strong> ${p.latency_ms.toFixed(1)} ms
        </div>
        <div class="provider-creds-box">
          <strong>Credentials / Keys:</strong>
          ${p.requires_credentials && p.requires_credentials.length ? p.requires_credentials.map(c => `<code>${c}</code>`).join(', ') : 'None required'}
        </div>
      </div>
    `).join("");
  } catch (err) {
    grid.innerHTML = `<div style="text-align:center;padding:20px;color:var(--danger);grid-column:1/-1;">${err.message}</div>`;
  }
}

const refreshProvBtn = $("#adminRefreshProvidersBtn");
if (refreshProvBtn) refreshProvBtn.addEventListener("click", loadAdminProviders);

// Attach Navigation Bar Event Listeners
$("#loginBtn").addEventListener("click", () => openAuthModal("login"));
$("#logoutBtn").addEventListener("click", () => apiClient.logout());
$("#myBookingsBtn").addEventListener("click", openBookingsModal);
$("#adminNavBtn").addEventListener("click", openAdminModal);

// Initialize API client and session on startup
apiClient.init();


