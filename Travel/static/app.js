const map = L.map("map", {
  zoomControl: true
}).setView([-28.5, 146.8], 5);

L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 18,
  attribution: "&copy; OpenStreetMap contributors"
}).addTo(map);

const legendControl = L.control({ position: "topright" });

legendControl.onAdd = function onAdd() {
  const container = L.DomUtil.create("div", "map-legend");
  container.innerHTML = `
    <h3>Map Legend</h3>
    <div class="map-legend__item">
      <span class="map-legend__symbol map-legend__symbol--hike"></span>
      <span>Multi-day hike</span>
    </div>
    <div class="map-legend__item">
      <span class="map-legend__symbol map-legend__symbol--long-hike"></span>
      <span>Long hike</span>
    </div>
    <div class="map-legend__item">
      <span class="map-legend__symbol map-legend__symbol--park">
        <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
          <path d="M12 2 6.6 9h3L5.7 14h4.1L7.9 18H11v4h2v-4h3.1l-1.9-4h4.1l-3.9-5h3L12 2Z"></path>
        </svg>
      </span>
      <span>National park</span>
    </div>
  `;
  L.DomEvent.disableClickPropagation(container);
  return container;
};

legendControl.addTo(map);

const stateFilter = document.getElementById("stateFilter");
const dayFilter = document.getElementById("dayFilter");
const searchInput = document.getElementById("searchInput");
const hikeList = document.getElementById("hikeList");
const detailsPanel = document.getElementById("detailsPanel");
const resultCount = document.getElementById("resultCount");
const PARKS_SOURCE_URL = "https://gis.environment.gov.au/gispubmap/rest/services/ogc_services/CAPAD/FeatureServer/0/query?where=STATE%20IN%20(%27NSW%27%2C%27VIC%27%2C%27QLD%27)%20AND%20TYPE%20LIKE%20%27National%20Park%25%27&returnGeometry=false&outFields=NAME%2CTYPE%2CSTATE%2CLATITUDE%2CLONGITUDE%2CAUTHORITY%2CGAZ_DATE%2CLATEST_GAZ&orderByFields=STATE%2CNAME&f=pjson";

let allHikes = [];
let allParks = [];
let hikeMarkers = [];
let parkMarkers = [];
let activeSelection = null;
let activeRouteLine = null;
const ROUTE_POINT_SPACING_KM = 0.5;

function toRadians(value) {
  return value * (Math.PI / 180);
}

function getDistanceKm(a, b) {
  const earthRadiusKm = 6371;
  const dLat = toRadians(b[0] - a[0]);
  const dLng = toRadians(b[1] - a[1]);
  const lat1 = toRadians(a[0]);
  const lat2 = toRadians(b[0]);
  const haversine =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos(lat1) * Math.cos(lat2) *
    Math.sin(dLng / 2) * Math.sin(dLng / 2);

  return 2 * earthRadiusKm * Math.atan2(Math.sqrt(haversine), Math.sqrt(1 - haversine));
}

function interpolatePoint(a, b, ratio) {
  return [
    a[0] + ((b[0] - a[0]) * ratio),
    a[1] + ((b[1] - a[1]) * ratio)
  ];
}

function densifyRoute(route, hike) {
  if (!route || route.length < 2) {
    return route;
  }

  const measuredDistance = route.slice(1).reduce((sum, point, index) => {
    return sum + getDistanceKm(route[index], point);
  }, 0);

  if (measuredDistance === 0) {
    return route;
  }

  const targetDistance = hike.distance_km ?? measuredDistance;
  const targetPointCount = Math.max(route.length, Math.ceil(targetDistance / ROUTE_POINT_SPACING_KM));
  const stepDistance = measuredDistance / Math.max(1, targetPointCount - 1);
  const denseRoute = [route[0]];

  let carry = 0;

  for (let i = 1; i < route.length; i += 1) {
    const start = route[i - 1];
    const end = route[i];
    const segmentDistance = getDistanceKm(start, end);

    if (segmentDistance === 0) {
      continue;
    }

    let distanceAlongSegment = stepDistance - carry;
    while (distanceAlongSegment < segmentDistance) {
      denseRoute.push(interpolatePoint(start, end, distanceAlongSegment / segmentDistance));
      distanceAlongSegment += stepDistance;
    }

    carry = segmentDistance - (distanceAlongSegment - stepDistance);
  }

  const lastPoint = route[route.length - 1];
  const denseLastPoint = denseRoute[denseRoute.length - 1];
  if (denseLastPoint[0] !== lastPoint[0] || denseLastPoint[1] !== lastPoint[1]) {
    denseRoute.push(lastPoint);
  }

  return denseRoute;
}

function getRoutePoints(hike) {
  if (!Array.isArray(hike.route) || hike.route.length < 2) {
    return null;
  }

  return densifyRoute(hike.route, hike);
}

function getMarkerSize() {
  const zoom = map.getZoom();
  return Math.max(20, Math.min(36, 15 + zoom));
}

function getParkMarkerSize() {
  const zoom = map.getZoom();
  return Math.max(14, Math.min(22, 8 + zoom));
}

function createPinIcon(hike, size = getMarkerSize()) {
  const isLong = isLongHike(hike);
  const color = isLong ? "#8b5cf6" : "#3c8dde";
  const border = isLong ? "#6f42c1" : "#2f78c4";
  const innerSize = Math.max(5, Math.round(size * 0.33));
  const innerOffset = Math.round((size - innerSize) / 2.8);

  return L.divIcon({
    className: "",
    html: `
      <div style="
        width: ${size}px;
        height: ${size}px;
        background: ${color};
        border: 2px solid ${border};
        border-radius: 50% 50% 50% 0;
        transform: rotate(-45deg);
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.22);
      ">
        <div style="
          width: ${innerSize}px;
          height: ${innerSize}px;
          background: white;
          border-radius: 50%;
          position: relative;
          top: ${innerOffset}px;
          left: ${innerOffset}px;
        "></div>
      </div>
    `,
    iconSize: [size, size],
    iconAnchor: [Math.round(size / 2), size],
    popupAnchor: [0, -size]
  });
}

function createParkIcon(size = getParkMarkerSize()) {
  const treeSize = Math.max(14, Math.round(size * 0.5));

  return L.divIcon({
    className: "",
    html: `
      <div class="park-pin" style="width:${size}px;height:${size}px;">
        <div class="park-pin__tree" style="width:${treeSize}px;height:${treeSize}px;">
          <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
            <path d="M12 2 6.6 9h3L5.7 14h4.1L7.9 18H11v4h2v-4h3.1l-1.9-4h4.1l-3.9-5h3L12 2Z"></path>
          </svg>
        </div>
      </div>
    `,
    iconSize: [size, size],
    iconAnchor: [Math.round(size / 2), size],
    popupAnchor: [0, -size]
  });
}

function formatDays(hike) {
  return hike.days_min === hike.days_max
    ? `${hike.days_min} days`
    : `${hike.days_min}-${hike.days_max} days`;
}

function formatDistance(hike) {
  return hike.distance_km == null ? "Distance varies" : `${hike.distance_km} km`;
}

function isLongHike(hike) {
  return hike.days_max > 7;
}

function matchesDayFilter(hike, dayValue) {
  if (dayValue === "ALL") {
    return true;
  }

  if (dayValue === "LONG") {
    return isLongHike(hike);
  }

  const day = Number(dayValue);
  return hike.days_min <= day && hike.days_max >= day;
}

function matchesSearch(hike, query) {
  if (!query) {
    return true;
  }

  const haystack = [
    hike.name,
    hike.state,
    hike.location,
    hike.region,
    hike.description
  ].join(" ").toLowerCase();

  return haystack.includes(query.toLowerCase());
}

function getFilteredHikes() {
  return allHikes.filter((hike) => {
    const stateOk = stateFilter.value === "ALL" || hike.state === stateFilter.value;
    const dayOk = matchesDayFilter(hike, dayFilter.value);
    const searchOk = matchesSearch(hike, searchInput.value.trim());
    return stateOk && dayOk && searchOk;
  });
}

function getVisibleParks() {
  return allParks.filter((park) => {
    return stateFilter.value === "ALL" || park.state === stateFilter.value;
  });
}

function renderEmptyDetails(message = "Choose a hike or park marker to inspect the details.") {
  detailsPanel.innerHTML = `
    <h2>Select a place</h2>
    <p>${message}</p>
  `;
}

function formatDate(value) {
  if (!value) {
    return "Not listed";
  }

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "Not listed";
  }

  return date.toLocaleDateString("en-AU", {
    day: "numeric",
    month: "short",
    year: "numeric"
  });
}

function renderDetails(hike) {
  const routeNote = hike.route_quality
    ? `<p>Route quality: ${hike.route_quality}.</p>`
    : "<p>No stored route quality is available for this walk.</p>";
  const routeSource = hike.route_source
    ? `<p><a href="${hike.route_source}" target="_blank" rel="noreferrer">Open route source</a></p>`
    : "";
  detailsPanel.innerHTML = `
    <h2>${hike.name}</h2>
    <p>${hike.description}</p>
    <div class="details-grid">
      <div class="detail-box">
        <strong>Duration</strong>
        <span>${formatDays(hike)}</span>
      </div>
      <div class="detail-box">
        <strong>State</strong>
        <span>${hike.state}</span>
      </div>
      <div class="detail-box">
        <strong>Distance</strong>
        <span>${formatDistance(hike)}</span>
      </div>
      <div class="detail-box">
        <strong>Location</strong>
        <span>${hike.location}</span>
      </div>
        <div class="detail-box">
          <strong>Region</strong>
          <span>${hike.region}</span>
        </div>
        <div class="detail-box">
          <strong>Map point</strong>
          <span>${hike.lat.toFixed(3)}, ${hike.lng.toFixed(3)}</span>
        </div>
      </div>
    ${routeNote}
    ${routeSource}
    <p><a href="${hike.source}" target="_blank" rel="noreferrer">Open official source page</a></p>
  `;
}

function renderParkDetails(park) {
  detailsPanel.innerHTML = `
    <h2>${park.name}</h2>
    <p>${park.type} in ${park.state}. This marker comes from the Australian Government CAPAD protected areas dataset.</p>
    <div class="details-grid">
      <div class="detail-box">
        <strong>Type</strong>
        <span>${park.type}</span>
      </div>
      <div class="detail-box">
        <strong>State</strong>
        <span>${park.state}</span>
      </div>
      <div class="detail-box">
        <strong>Managing Authority</strong>
        <span>${park.authority || "Not listed"}</span>
      </div>
      <div class="detail-box">
        <strong>Map Point</strong>
        <span>${park.lat.toFixed(3)}, ${park.lng.toFixed(3)}</span>
      </div>
      <div class="detail-box">
        <strong>First Gazetted</strong>
        <span>${formatDate(park.gazetted)}</span>
      </div>
      <div class="detail-box">
        <strong>Latest Gazette</strong>
        <span>${formatDate(park.latestGazette)}</span>
      </div>
    </div>
    <p><a href="https://www.dcceew.gov.au/environment/land/nrs/science/capad" target="_blank" rel="noreferrer">Open CAPAD dataset details</a></p>
  `;
}

function clearRouteLine() {
  if (activeRouteLine) {
    map.removeLayer(activeRouteLine);
    activeRouteLine = null;
  }
}

function showRouteLine(hike) {
  clearRouteLine();

  const route = getRoutePoints(hike);
  if (!route) {
    return;
  }

  activeRouteLine = L.polyline(route, {
    color: isLongHike(hike) ? "#8b5cf6" : "#1f6b4f",
    weight: 5,
    opacity: 0.82,
    lineCap: "round",
    lineJoin: "round"
  }).addTo(map);
}

function focusHike(hike) {
  activeSelection = { kind: "hike", id: hike.id };
  renderList();
  renderDetails(hike);
  showRouteLine(hike);

  if (activeRouteLine) {
    map.flyToBounds(activeRouteLine.getBounds(), {
      padding: [40, 40],
      duration: 0.8
    });
  } else {
    map.flyTo([hike.lat, hike.lng], 8, { duration: 0.8 });
  }

  const marker = hikeMarkers.find((item) => item.hike.id === hike.id);
  if (marker) {
    marker.instance.openPopup();
  }
}

function focusPark(park) {
  activeSelection = { kind: "park", id: park.id };
  renderList();
  renderParkDetails(park);
  clearRouteLine();
  map.flyTo([park.lat, park.lng], 8, { duration: 0.8 });

  const marker = parkMarkers.find((item) => item.park.id === park.id);
  if (marker) {
    marker.instance.openPopup();
  }
}

function renderList() {
  const hikes = getFilteredHikes();
  resultCount.textContent = `${hikes.length} hikes shown`;

  if (!hikes.length) {
    hikeList.innerHTML = `<div class="empty-state">No hikes match the current filters.</div>`;
    return;
  }

  hikeList.innerHTML = hikes.map((hike) => `
    <article class="hike-card ${activeSelection?.kind === "hike" && hike.id === activeSelection.id ? "active" : ""}" data-id="${hike.id}">
      <h3>${hike.name}</h3>
      <div class="meta">
        <span class="pill">${hike.state}</span>
        <span class="pill">${formatDays(hike)}</span>
        <span class="pill">${formatDistance(hike)}</span>
      </div>
      <p>${hike.location}</p>
    </article>
  `).join("");

  document.querySelectorAll(".hike-card").forEach((card) => {
    card.addEventListener("click", () => {
      const hike = allHikes.find((item) => item.id === card.dataset.id);
      focusHike(hike);
    });
  });
}

function renderHikeMarkers() {
  hikeMarkers.forEach((marker) => map.removeLayer(marker.instance));
  hikeMarkers = [];

  const hikes = getFilteredHikes();

  hikes.forEach((hike) => {
    const marker = L.marker([hike.lat, hike.lng], {
      icon: createPinIcon(hike),
      zIndexOffset: 1000
    })
      .addTo(map)
      .bindPopup(`<strong>${hike.name}</strong><br>${formatDays(hike)}<br>${hike.location}`);

    marker.on("click", () => {
      focusHike(hike);
    });

    hikeMarkers.push({ hike, instance: marker });
  });
}

function renderParkMarkers() {
  parkMarkers.forEach((marker) => map.removeLayer(marker.instance));
  parkMarkers = [];

  getVisibleParks().forEach((park) => {
    const marker = L.marker([park.lat, park.lng], {
      icon: createParkIcon(),
      zIndexOffset: 100
    })
      .addTo(map)
      .bindPopup(`<strong>${park.name}</strong><br>${park.type}<br>${park.state}`);

    marker.on("click", () => {
      focusPark(park);
    });

    parkMarkers.push({ park, instance: marker });
  });
}

function fitMapToVisibleContent() {
  const bounds = [];

  hikeMarkers.forEach((marker) => {
    bounds.push(marker.instance.getLatLng());
  });
  parkMarkers.forEach((marker) => {
    bounds.push(marker.instance.getLatLng());
  });

  if (bounds.length) {
    map.fitBounds(bounds, { padding: [30, 30] });
  }
}

function updateMarkerSizes() {
  const hikeSize = getMarkerSize();
  const parkSize = getParkMarkerSize();

  hikeMarkers.forEach((marker) => {
    marker.instance.setIcon(createPinIcon(marker.hike, hikeSize));
  });
  parkMarkers.forEach((marker) => {
    marker.instance.setIcon(createParkIcon(parkSize));
  });
}

function refresh() {
  const visible = getFilteredHikes();
  const visibleParks = getVisibleParks();

  if (activeSelection?.kind === "hike" && !visible.some((hike) => hike.id === activeSelection.id)) {
    activeSelection = null;
    clearRouteLine();
    renderEmptyDetails();
  }

  if (activeSelection?.kind === "park" && !visibleParks.some((park) => park.id === activeSelection.id)) {
    activeSelection = null;
    clearRouteLine();
    renderEmptyDetails();
  }

  renderList();
  renderHikeMarkers();
  renderParkMarkers();

  if (!activeSelection) {
    clearRouteLine();
    fitMapToVisibleContent();
  }
}

function loadParks() {
  return fetch(PARKS_SOURCE_URL)
    .then((response) => {
      if (!response.ok) {
        throw new Error("Could not load parks");
      }

      return response.json();
    })
    .then((payload) => {
      const features = Array.isArray(payload.features) ? payload.features : [];
      return features
        .map((feature) => feature.attributes ?? {})
        .filter((park) => Number.isFinite(park.LATITUDE) && Number.isFinite(park.LONGITUDE))
        .map((park) => ({
          id: `${park.STATE}-${park.NAME}`.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, ""),
          name: park.NAME,
          type: park.TYPE,
          state: park.STATE,
          authority: park.AUTHORITY,
          lat: park.LATITUDE,
          lng: park.LONGITUDE,
          gazetted: park.GAZ_DATE,
          latestGazette: park.LATEST_GAZ
        }))
        .sort((a, b) => a.name.localeCompare(b.name));
    });
}

Promise.allSettled([
  fetch("hikes.json").then((response) => response.json()),
  fetch("routes.json").then((response) => response.json()),
  loadParks()
])
  .then(([hikesResult, routesResult, parksResult]) => {
    if (hikesResult.status !== "fulfilled" || routesResult.status !== "fulfilled") {
      throw new Error("Could not load hikes");
    }

    const routeLookup = new Map(routesResult.value.map((route) => [route.id, route]));
    allHikes = hikesResult.value
      .map((hike) => ({ ...hike, ...(routeLookup.get(hike.id) ?? {}) }))
      .sort((a, b) => a.name.localeCompare(b.name));

    if (parksResult.status === "fulfilled") {
      allParks = parksResult.value;
    }

    refresh();
  })
  .catch(() => {
    hikeList.innerHTML = `<div class="empty-state">Could not load the hike dataset.</div>`;
    resultCount.textContent = "0 hikes shown";
    renderEmptyDetails("The hike data could not be loaded.");
  });

[stateFilter, dayFilter].forEach((element) => {
  element.addEventListener("change", refresh);
});

searchInput.addEventListener("input", refresh);
map.on("zoomend", updateMarkerSizes);
