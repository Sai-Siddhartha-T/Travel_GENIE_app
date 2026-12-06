import { LocateFixed, MapPin } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Card } from "../../../components/ui/Card";
import type { PlannedVisit } from "../../../types/api";

interface ItineraryMapProps {
  visits: PlannedVisit[];
  selectedPlaceId: string | null;
  onSelectPlace: (placeId: string) => void;
  hotel?: { name?: string; latitude?: number; longitude?: number } | null;
}

const DAY_COLORS = ["#0f5c4d", "#9a3412", "#1d4ed8", "#7e22ce", "#be185d"];

export function ItineraryMap({
  visits,
  selectedPlaceId,
  onSelectPlace,
  hotel,
}: ItineraryMapProps) {
  const browserKey = import.meta.env.VITE_GOOGLE_MAPS_BROWSER_API_KEY as string | undefined;
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapInstanceRef = useRef<{ panTo: (pos: { lat: number; lng: number }) => void; setZoom: (z: number) => void } | null>(null);
  const [mapsFailed, setMapsFailed] = useState(false);
  const [deviceGps, setDeviceGps] = useState<{ lat: number; lng: number } | null>(null);
  const [gpsStatus, setGpsStatus] = useState<string>("Detecting device GPS...");

  const requestGps = useCallback((centerMap = false) => {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setGpsStatus("Device GPS unavailable in this browser");
      return;
    }
    setGpsStatus("Locating device...");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const coords = { lat: pos.coords.latitude, lng: pos.coords.longitude };
        setDeviceGps(coords);
        setGpsStatus(`Live GPS: ${coords.lat.toFixed(4)}, ${coords.lng.toFixed(4)}`);
        if (centerMap && mapInstanceRef.current) {
          mapInstanceRef.current.panTo(coords);
          mapInstanceRef.current.setZoom(14);
        }
      },
      () => {
        setGpsStatus("GPS permission denied or unavailable");
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  }, []);

  useEffect(() => {
    requestGps(true);
  }, [requestGps]);

  const validVisits = visits.filter(
    (v) => Number.isFinite(v.latitude) && Number.isFinite(v.longitude)
  );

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
        };
      };
      gm_authFailure?: () => void;
    };
    win.gm_authFailure = () => setMapsFailed(true);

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
        zoom: deviceGps ? 13 : 12,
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
          title: "Your Device (Live GPS)",
        });
      }
    };

    if (win.google?.maps) {
      initMap();
      return;
    }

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
  }, [browserKey, deviceGps, hotel, mapsFailed, onSelectPlace, selectedPlaceId, validVisits]);

  useEffect(() => {
    if (!mapInstanceRef.current || !selectedPlaceId) return;
    const target = validVisits.find((v) => v.place_id === selectedPlaceId);
    if (target) {
      mapInstanceRef.current.panTo({ lat: target.latitude, lng: target.longitude });
    }
  }, [selectedPlaceId, validVisits]);

  if (validVisits.length === 0) {
    return (
      <Card className="flex h-72 flex-col items-center justify-center text-center">
        <MapPin className="h-7 w-7 text-ink-muted" />
        <p className="mt-2 text-sm font-medium text-ink">No coordinates available</p>
        <p className="mt-1 text-xs text-ink-muted">
          Attraction coordinates will appear here once discovery completes.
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
              Interactive Google Map
            </h3>
            <p className="text-[11px] text-ink-muted">{gpsStatus}</p>
          </div>
          <button
            type="button"
            onClick={() => requestGps(true)}
            className="inline-flex items-center gap-1 rounded-lg border border-border bg-surface-muted px-2.5 py-1 text-[11px] font-medium text-ink hover:border-accent"
          >
            <LocateFixed className="h-3.5 w-3.5 text-accent" />
            My GPS Location
          </button>
        </div>
        <div
          ref={mapContainerRef}
          className="h-64 w-full overflow-hidden rounded-xl border border-border bg-canvas"
          aria-label="Google Maps itinerary view"
        />
      </Card>
    );
  }

  const allPoints = [
    ...validVisits.map((v) => ({ lat: v.latitude, lon: v.longitude })),
    ...(hotel?.latitude != null && hotel?.longitude != null
      ? [{ lat: hotel.latitude, lon: hotel.longitude }]
      : []),
  ];

  const minLat = Math.min(...allPoints.map((p) => p.lat));
  const maxLat = Math.max(...allPoints.map((p) => p.lat));
  const minLon = Math.min(...allPoints.map((p) => p.lon));
  const maxLon = Math.max(...allPoints.map((p) => p.lon));

  const pad = 40;
  const width = 520;
  const height = 280;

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

  return (
    <Card className="space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="font-display text-base font-semibold text-ink">
          Destination Coordinate Map (SVG Fallback)
        </h3>
        <span className="text-[11px] text-ink-muted">
          Markers by day • Matrix distances only (no road polyline geometry)
        </span>
      </div>

      <div className="overflow-hidden rounded-xl border border-border bg-canvas">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="h-64 w-full"
          role="img"
          aria-label="Itinerary attraction coordinates map"
        >
          {hotel?.latitude != null && hotel?.longitude != null && (() => {
            const { x, y } = project(hotel.latitude, hotel.longitude);
            return (
              <g transform={`translate(${x}, ${y})`}>
                <rect x={-7} y={-7} width={14} height={14} rx={3} fill="#17191c" />
                <text y={-12} textAnchor="middle" className="fill-ink text-[10px] font-semibold">
                  {hotel.name ?? "Hotel"}
                </text>
              </g>
            );
          })()}

          {validVisits.map((v, idx) => {
            const { x, y } = project(v.latitude, v.longitude);
            const isSelected = v.place_id === selectedPlaceId;
            const color = DAY_COLORS[(v.day - 1) % DAY_COLORS.length];
            return (
              <g
                key={`${v.day}-${v.place_id}`}
                transform={`translate(${x}, ${y})`}
                onClick={() => onSelectPlace(v.place_id)}
                className="cursor-pointer"
              >
                <circle
                  r={isSelected ? 11 : 8}
                  fill={color}
                  stroke="#ffffff"
                  strokeWidth={isSelected ? 3 : 2}
                />
                <text
                  y={3}
                  textAnchor="middle"
                  className="fill-white text-[9px] font-bold"
                >
                  {idx + 1}
                </text>
                <title>{`Day ${v.day}: ${v.name}`}</title>
              </g>
            );
          })}
        </svg>
      </div>
    </Card>
  );
}
