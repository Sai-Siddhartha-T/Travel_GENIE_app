import { LocateFixed, MapPin } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Card } from "../../../components/ui/Card";
import type { PlannedVisit } from "../../../types/api";

interface MapDestination {
  sequence_order?: number;
  destination_name: string;
  latitude?: number;
  longitude?: number;
  transport_mode_in?: string | null;
  status?: string;
}

interface ItineraryMapProps {
  visits: PlannedVisit[];
  selectedPlaceId: string | null;
  onSelectPlace: (placeId: string) => void;
  hotel?: { name?: string; latitude?: number; longitude?: number } | null;
  destinations?: MapDestination[];
  progressMap?: Record<string, { status?: string; is_pinned?: boolean }>;
  selectedDay?: number;
}

const DAY_COLORS = ["#0f5c4d", "#9a3412", "#1d4ed8", "#7e22ce", "#be185d"];

export function ItineraryMap({
  visits,
  selectedPlaceId,
  onSelectPlace,
  hotel,
  destinations = [],
  progressMap = {},
  selectedDay,
}: ItineraryMapProps) {
  const browserKey = import.meta.env.VITE_GOOGLE_MAPS_BROWSER_API_KEY as string | undefined;
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapInstanceRef = useRef<{ panTo: (pos: { lat: number; lng: number }) => void; setZoom: (z: number) => void } | null>(null);
  const [mapsFailed, setMapsFailed] = useState(false);
  const [deviceGps, setDeviceGps] = useState<{ lat: number; lng: number } | null>(null);
  const [gpsStatus, setGpsStatus] = useState<string>("Location optional — click to share your spot");

  const requestGps = useCallback((centerMap = false) => {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setGpsStatus("Location unavailable in this browser");
      return;
    }
    setGpsStatus("Finding your location...");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const coords = { lat: pos.coords.latitude, lng: pos.coords.longitude };
        setDeviceGps(coords);
        setGpsStatus("Showing your live location");
        if (centerMap && mapInstanceRef.current) {
          mapInstanceRef.current.panTo(coords);
          mapInstanceRef.current.setZoom(14);
        }
      },
      () => {
        setGpsStatus("Location permission not granted");
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  }, []);

  const validVisits = visits.filter(
    (v) => Number.isFinite(v.latitude) && Number.isFinite(v.longitude)
  );
  const validDests = destinations.filter(
    (d) => typeof d.latitude === "number" && Number.isFinite(d.latitude) && typeof d.longitude === "number" && Number.isFinite(d.longitude)
  );

  // Detect Google Maps billing/auth errors so we silently switch to our interactive route map
  useEffect(() => {
    if (!browserKey || !browserKey.trim() || validVisits.length === 0 || mapsFailed) {
      return;
    }
    const win = window as unknown as {
      google?: {
        maps?: {
          Map: new (el: HTMLElement, opts: object) => {
            panTo: (pos: { lat: number; lng: number }) => void;
            setZoom: (z: number) => void;
          };
          Marker: new (opts: object) => { addListener: (ev: string, cb: () => void) => void };
          Polyline?: new (opts: object) => void;
        };
      };
      gm_authFailure?: () => void;
    };
    win.gm_authFailure = () => setMapsFailed(true);

    const origErr = console.error;
    const patchedErr = (...args: unknown[]) => {
      const joined = args.map((a) => String(a ?? "")).join(" ");
      if (joined.includes("BillingNotEnabledMapError") || joined.includes("InvalidKeyMapError") || joined.includes("RefererNotAllowedMapError")) {
        setMapsFailed(true);
      }
      origErr(...args);
    };
    console.error = patchedErr;

    const initMap = () => {
      if (!mapContainerRef.current || !win.google?.maps) return;
      const selected = validVisits.find((v) => v.place_id === selectedPlaceId);
      const center = deviceGps
        ? deviceGps
        : selected
        ? { lat: selected.latitude, lng: selected.longitude }
        : { lat: validVisits[0]!.latitude, lng: validVisits[0]!.longitude };
      const map = new win.google.maps.Map(mapContainerRef.current, {
        center,
        zoom: validDests.length > 1 ? 6 : 12,
      });
      mapInstanceRef.current = map;
      validVisits.forEach((v) => {
        const marker = new win.google!.maps!.Marker({
          position: { lat: v.latitude, lng: v.longitude },
          map,
          title: `Day ${v.day}: ${v.name}`,
        });
        marker.addListener("click", () => onSelectPlace(v.place_id));
      });
      if (win.google.maps.Polyline && validVisits.length > 1) {
        new win.google.maps.Polyline({
          path: validVisits.map((v) => ({ lat: v.latitude, lng: v.longitude })),
          geodesic: validDests.length > 1,
          strokeColor: "#0f5c4d",
          strokeOpacity: 0.8,
          strokeWeight: 3,
          map,
        });
      }
      if (hotel?.latitude != null && hotel?.longitude != null) {
        new win.google.maps.Marker({
          position: { lat: hotel.latitude, lng: hotel.longitude },
          map,
          title: hotel.name ?? "Hotel",
        });
      }
      if (deviceGps) {
        new win.google.maps.Marker({
          position: { lat: deviceGps.lat, lng: deviceGps.lng },
          map,
          title: "Your Location",
        });
      }
    };

    if (win.google?.maps) {
      initMap();
    } else {
      const existing = document.getElementById("tg-google-maps-js");
      if (!existing) {
        const script = document.createElement("script");
        script.id = "tg-google-maps-js";
        script.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(browserKey)}`;
        script.async = true;
        script.onload = initMap;
        script.onerror = () => setMapsFailed(true);
        document.head.appendChild(script);
      }
    }

    return () => {
      console.error = origErr;
    };
  }, [browserKey, deviceGps, hotel, mapsFailed, onSelectPlace, selectedPlaceId, validDests.length, validVisits]);

  useEffect(() => {
    if (!mapInstanceRef.current || !selectedPlaceId) return;
    const target = validVisits.find((v) => v.place_id === selectedPlaceId);
    if (target) {
      mapInstanceRef.current.panTo({ lat: target.latitude, lng: target.longitude });
    }
  }, [selectedPlaceId, validVisits]);

  if (validVisits.length === 0 && validDests.length === 0) {
    return (
      <Card className="flex h-72 flex-col items-center justify-center text-center">
        <MapPin className="h-7 w-7 text-ink-muted" />
        <p className="mt-2 text-sm font-medium text-ink">No map stops yet</p>
        <p className="mt-1 text-xs text-ink-muted">
          Your trip route and stops will appear here once planned.
        </p>
      </Card>
    );
  }

  if (browserKey && browserKey.trim() && !mapsFailed) {
    return (
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="font-display text-base font-semibold text-ink">
              Interactive Route Map
            </h3>
            <p className="text-[11px] text-ink-muted">{gpsStatus}</p>
          </div>
          <button
            type="button"
            onClick={() => requestGps(true)}
            className="inline-flex items-center gap-1 rounded-lg border border-border bg-surface-muted px-2.5 py-1 text-[11px] font-medium text-ink hover:border-accent"
          >
            <LocateFixed className="h-3.5 w-3.5 text-accent" />
            My Location
          </button>
        </div>
        <div
          ref={mapContainerRef}
          className="h-64 w-full overflow-hidden rounded-xl border border-border bg-canvas"
          aria-label="Interactive route map"
        />
      </Card>
    );
  }

  const allPoints = [
    ...validVisits.map((v) => ({ lat: v.latitude, lon: v.longitude })),
    ...validDests.map((d) => ({ lat: d.latitude!, lon: d.longitude! })),
    ...(hotel?.latitude != null && hotel?.longitude != null
      ? [{ lat: hotel.latitude, lon: hotel.longitude }]
      : []),
    ...(deviceGps ? [{ lat: deviceGps.lat, lon: deviceGps.lng }] : []),
  ];

  const minLat = Math.min(...allPoints.map((p) => p.lat));
  const maxLat = Math.max(...allPoints.map((p) => p.lat));
  const minLon = Math.min(...allPoints.map((p) => p.lon));
  const maxLon = Math.max(...allPoints.map((p) => p.lon));

  const pad = 42;
  const width = 560;
  const height = 296;

  const project = (lat: number, lon: number) => {
    const x =
      maxLon === minLon
        ? width / 2
        : pad + ((lon - minLon) / (maxLon - minLon)) * (width - pad * 2);
    const y =
      maxLat === minLat
        ? height / 2
        : height - pad - ((lat - minLat) / (maxLat - minLat)) * (height - pad * 2);
    return { x, y };
  };

  // Group visits by day for per-day sightseeing polylines
  const visitsByDay = new Map<number, PlannedVisit[]>();
  validVisits.forEach((v) => {
    const arr = visitsByDay.get(v.day) ?? [];
    arr.push(v);
    visitsByDay.set(v.day, arr);
  });

  const isMultiCity = validDests.length > 1;

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-display text-base font-semibold text-ink">
            {isMultiCity ? "Multi-City Journey Map" : "Trip Route Map"}
          </h3>
          <p className="text-[11px] text-ink-muted">
            {isMultiCity
              ? `${validDests.map((d) => d.destination_name).join(" → ")} • Dotted lines show travel legs`
              : `${validVisits.length} stops connected by day • Click any pin to inspect`}
          </p>
        </div>
        <button
          type="button"
          onClick={() => requestGps(false)}
          className="inline-flex items-center gap-1 rounded-lg border border-border bg-surface-muted px-2.5 py-1 text-[11px] font-medium text-ink hover:border-accent"
        >
          <LocateFixed className="h-3.5 w-3.5 text-accent" />
          {deviceGps ? "Location On" : "My Location"}
        </button>
      </div>

      <div className="overflow-hidden rounded-xl border border-border bg-white/40 backdrop-blur-sm">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="h-64 w-full"
          role="img"
          aria-label={isMultiCity ? "Multi-city route map" : "Trip route map"}
        >
          {/* Sequential Multi-City Journey Arcs (Destination N-1 -> N) */}
          {isMultiCity &&
            validDests.slice(1).map((d, i) => {
              const prev = validDests[i]!;
              const p1 = project(prev.latitude!, prev.longitude!);
              const p2 = project(d.latitude!, d.longitude!);
              const mx = (p1.x + p2.x) / 2;
              const my = (p1.y + p2.y) / 2 - 18;
              return (
                <g key={`leg-${i}`}>
                  <path
                    d={`M ${p1.x} ${p1.y} Q ${mx} ${my} ${p2.x} ${p2.y}`}
                    fill="none"
                    stroke="#0f5c4d"
                    strokeWidth={2.5}
                    strokeDasharray="6 4"
                    opacity={0.85}
                  />
                  {d.transport_mode_in && (
                    <g transform={`translate(${mx}, ${my})`}>
                      <rect x={-22} y={-8} width={44} height={16} rx={8} fill="#064e3b" />
                      <text y={3.5} textAnchor="middle" className="fill-white text-[8px] font-bold">
                        {d.transport_mode_in}
                      </text>
                    </g>
                  )}
                </g>
              );
            })}

          {/* Single-City Day-by-Day Route Polylines */}
          {!isMultiCity &&
            Array.from(visitsByDay.entries()).map(([dayNum, list]) => {
              if (list.length < 2) return null;
              const pts = list.map((v) => {
                const p = project(v.latitude, v.longitude);
                return `${p.x},${p.y}`;
              });
              const color = DAY_COLORS[(dayNum - 1) % DAY_COLORS.length]!;
              const dimmed = selectedDay != null && selectedDay !== dayNum;
              return (
                <polyline
                  key={`day-line-${dayNum}`}
                  points={pts.join(" ")}
                  fill="none"
                  stroke={color}
                  strokeWidth={dimmed ? 1.5 : 3}
                  strokeDasharray="5 4"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  opacity={dimmed ? 0.35 : 0.9}
                />
              );
            })}

          {/* Hotel Marker */}
          {hotel?.latitude != null && hotel?.longitude != null && (() => {
            const { x, y } = project(hotel.latitude, hotel.longitude);
            return (
              <g transform={`translate(${x}, ${y})`}>
                <rect x={-7} y={-7} width={14} height={14} rx={3} fill="#0f172a" stroke="#fff" strokeWidth={1.5} />
                <text y={-11} textAnchor="middle" className="fill-slate-900 text-[9px] font-bold">
                  {hotel.name ?? "Stay"}
                </text>
              </g>
            );
          })()}

          {/* Multi-City Destination Nodes */}
          {isMultiCity &&
            validDests.map((d, idx) => {
              const { x, y } = project(d.latitude!, d.longitude!);
              return (
                <g key={`city-${idx}`} transform={`translate(${x}, ${y})`}>
                  <circle r={12} fill="#065f46" stroke="#ffffff" strokeWidth={2.5} />
                  <text y={3.5} textAnchor="middle" className="fill-white text-[10px] font-bold">
                    {idx + 1}
                  </text>
                  <text y={24} textAnchor="middle" className="fill-slate-950 text-[10px] font-bold">
                    {d.destination_name}
                  </text>
                </g>
              );
            })}

          {/* Individual Stop Markers with Progress States */}
          {!isMultiCity &&
            validVisits.map((v, idx) => {
              const { x, y } = project(v.latitude, v.longitude);
              const isSelected = v.place_id === selectedPlaceId;
              const prog = progressMap[v.place_id];
              const isDone = prog?.status === "COMPLETED";
              const isInProg = prog?.status === "IN_PROGRESS";
              const isPinned = Boolean(prog?.is_pinned);
              const color = isDone
                ? "#047857"
                : isInProg
                ? "#d97706"
                : DAY_COLORS[(v.day - 1) % DAY_COLORS.length]!;
              return (
                <g
                  key={`${v.day}-${v.place_id}`}
                  transform={`translate(${x}, ${y})`}
                  onClick={() => onSelectPlace(v.place_id)}
                  className="cursor-pointer"
                >
                  {isInProg && (
                    <circle r={14} fill="#f59e0b" opacity={0.28} />
                  )}
                  <circle
                    r={isSelected ? 11 : 8.5}
                    fill={color}
                    stroke={isPinned ? "#facc15" : "#ffffff"}
                    strokeWidth={isSelected || isPinned ? 3 : 2}
                  />
                  <text y={3} textAnchor="middle" className="fill-white text-[9px] font-bold">
                    {isDone ? "✓" : idx + 1}
                  </text>
                  <title>{`Day ${v.day}: ${v.name}${isDone ? " (Done)" : isPinned ? " (Pinned)" : ""}`}</title>
                </g>
              );
            })}

          {/* Optional Device Location Marker */}
          {deviceGps && (() => {
            const { x, y } = project(deviceGps.lat, deviceGps.lng);
            return (
              <g transform={`translate(${x}, ${y})`}>
                <circle r={10} fill="#2563eb" opacity={0.25} />
                <circle r={5} fill="#1d4ed8" stroke="#ffffff" strokeWidth={2} />
                <title>Your current location</title>
              </g>
            );
          })()}
        </svg>
      </div>

      {/* Compact Legend */}
      <div className="flex flex-wrap items-center gap-3 text-[11px] font-semibold text-ink-muted">
        <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-emerald-700" /> Done</span>
        <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-amber-600" /> Active</span>
        <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full border-2 border-yellow-400 bg-slate-700" /> Pinned</span>
        <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-blue-700" /> You</span>
      </div>
    </Card>
  );
}
