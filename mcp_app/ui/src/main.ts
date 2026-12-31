import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps";

interface DestinationItem {
  id: string;
  name: string;
  state: string;
  region: string;
  destination_type: string;
  landmarks?: Array<{ name: string; category: string }>;
}

interface CompanionPayload {
  count?: number;
  total_registry_count?: number;
  backend_online?: boolean;
  coverage_counts?: Record<string, number>;
  leg_preview?: {
    origin_name?: string;
    destination_name?: string;
    distance_km?: number;
    suggested_mode?: string;
  } | null;
  destinations?: DestinationItem[];
}

const app = new App({ name: "Travel-Genie Companion", version: "1.0.0" }, {});

const subtitleEl = document.getElementById("subtitle")!;
const badgeEl = document.getElementById("status-badge")!;
const gridEl = document.getElementById("grid")!;
const detailEl = document.getElementById("detail")!;
const searchEl = document.getElementById("search") as HTMLInputElement;
const routeInputEl = document.getElementById("route-input") as HTMLInputElement;
const routeOutputEl = document.getElementById("route-output")!;
const planRouteBtn = document.getElementById("plan-route-btn") as HTMLButtonElement;

let allItems: DestinationItem[] = [];

function renderGrid() {
  const q = searchEl.value.trim().toLowerCase();
  const filtered = allItems.filter(
    (d) =>
      !q ||
      d.name.toLowerCase().includes(q) ||
      d.state.toLowerCase().includes(q) ||
      d.region.toLowerCase().includes(q)
  );
  gridEl.innerHTML = "";
  for (const item of filtered) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "card";
    const t = document.createElement("p");
    t.className = "card-title";
    t.textContent = item.name;
    const s = document.createElement("p");
    s.className = "card-sub";
    s.textContent = `${item.state} • ${item.region}`;
    btn.append(t, s);
    btn.addEventListener("click", () => void openDetail(item.id));
    gridEl.appendChild(btn);
  }
}

async function openDetail(id: string) {
  detailEl.style.display = "block";
  detailEl.textContent = "Loading highlights...";
  try {
    const res = await app.callServerTool({
      name: "app_lookup_destination",
      arguments: { destination_id: id },
    });
    const d = (res.structuredContent ?? {}) as {
      found?: boolean;
      name?: string;
      state?: string;
      region?: string;
      description?: string;
      landmarks?: Array<{ name: string; category: string }>;
    };
    if (!d.found) {
      detailEl.textContent = "Destination details unavailable.";
      return;
    }
    detailEl.innerHTML = "";
    const h = document.createElement("div");
    h.style.display = "flex";
    h.style.justifyContent = "space-between";
    h.style.alignItems = "center";
    const title = document.createElement("strong");
    title.textContent = `${d.name} (${d.state} • ${d.region})`;
    const askBtn = document.createElement("button");
    askBtn.type = "button";
    askBtn.className = "ghost";
    askBtn.textContent = "Plan in Chat";
    if (!app.getHostCapabilities()?.message) {
      askBtn.style.display = "none";
    }
    askBtn.addEventListener("click", () => {
      void app.sendMessage({
        role: "user",
        content: [{ type: "text", text: `Explore ${d.name} for 3 days sightseeing` }],
      });
    });
    h.append(title, askBtn);
    const desc = document.createElement("p");
    desc.className = "muted";
    desc.textContent = d.description ?? "";
    const ul = document.createElement("ul");
    for (const lm of (d.landmarks ?? []).slice(0, 6)) {
      const li = document.createElement("li");
      li.textContent = `${lm.name} (${lm.category})`;
      ul.appendChild(li);
    }
    detailEl.append(h, desc, ul);
  } catch {
    detailEl.textContent = "Could not load destination details right now.";
  }
}

function renderPayload(data: CompanionPayload) {
  allItems = data.destinations ?? [];
  const total = data.total_registry_count ?? allItems.length;
  subtitleEl.textContent = `${allItems.length} of ${total} destinations • Reference landmarks verified`;
  badgeEl.textContent = data.backend_online ? "Live Backend" : "Registry Mode";
  badgeEl.className = data.backend_online ? "badge ok" : "badge";
  if (data.leg_preview) {
    routeOutputEl.textContent = `Preview leg: ${data.leg_preview.origin_name} → ${data.leg_preview.destination_name} (${data.leg_preview.distance_km} km • ${data.leg_preview.suggested_mode})`;
  }
  renderGrid();
}

searchEl.addEventListener("input", renderGrid);
planRouteBtn.addEventListener("click", async () => {
  const stops = routeInputEl.value
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  if (stops.length < 2) {
    routeOutputEl.textContent = "Enter at least two destinations separated by commas.";
    return;
  }
  routeOutputEl.textContent = "Estimating sequential legs...";
  try {
    const res = await app.callServerTool({
      name: "estimate_multi_city_route",
      arguments: { destinations: stops },
    });
    const out = (res.structuredContent ?? {}) as {
      valid?: boolean;
      route_label?: string;
      missing?: string[];
      legs?: Array<{ origin_name: string; destination_name: string; distance_km: number; suggested_mode: string }>;
    };
    if (!out.legs?.length) {
      routeOutputEl.textContent = `Could not resolve stops: ${(out.missing ?? []).join(", ")}`;
      return;
    }
    routeOutputEl.textContent = out.legs
      .map((l) => `${l.origin_name} → ${l.destination_name} (${l.distance_km} km, ${l.suggested_mode})`)
      .join("  |  ");
  } catch {
    routeOutputEl.textContent = "Route estimate unavailable.";
  }
});

// Register handlers BEFORE connect() so no host notification is missed
app.ontoolinput = () => {
  subtitleEl.textContent = "Loading destinations...";
};
app.ontoolresult = (result) => {
  renderPayload((result.structuredContent ?? {}) as CompanionPayload);
};
app.onhostcontextchanged = (ctx) => {
  if (ctx.theme) applyDocumentTheme(ctx.theme);
  if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
};

async function boot() {
  await app.connect();
  const ctx = app.getHostContext();
  if (ctx?.theme) applyDocumentTheme(ctx.theme);
  if (ctx?.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
}

void boot();
