import { useCallback, useEffect, useState } from "react";
import { getCityById } from "../data/cities";
import type { CityRecord } from "../types";

const STORAGE_KEY = "tg_city_selection";

export function useCitySelection() {
  const [originId, setOriginId] = useState<string>(() => {
    try {
      const saved = sessionStorage.getItem(STORAGE_KEY);
      if (saved) {
        const parsed = JSON.parse(saved) as { originId?: string };
        if (parsed.originId && getCityById(parsed.originId)) {
          return parsed.originId;
        }
      }
    } catch {
      // Ignore storage errors
    }
    return "pune";
  });

  const [destinationId, setDestinationId] = useState<string | null>(() => {
    try {
      const saved = sessionStorage.getItem(STORAGE_KEY);
      if (saved) {
        const parsed = JSON.parse(saved) as { destinationId?: string | null };
        if (parsed.destinationId && getCityById(parsed.destinationId)) {
          return parsed.destinationId;
        }
      }
    } catch {
      // Ignore storage errors
    }
    return null;
  });

  useEffect(() => {
    try {
      sessionStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({ originId, destinationId })
      );
    } catch {
      // Ignore storage errors
    }
  }, [originId, destinationId]);

  const selectOrigin = useCallback(
    (id: string) => {
      if (id === destinationId) {
        setDestinationId(originId);
      }
      setOriginId(id);
    },
    [destinationId, originId]
  );

  const selectDestination = useCallback(
    (id: string | null) => {
      if (id && id === originId) {
        return;
      }
      setDestinationId(id);
    },
    [originId]
  );

  const swapCities = useCallback(() => {
    if (!destinationId) return;
    setOriginId(destinationId);
    setDestinationId(originId);
  }, [destinationId, originId]);

  const origin: CityRecord = getCityById(originId)!;
  const destination: CityRecord | undefined = getCityById(destinationId);

  return {
    origin,
    destination,
    originId,
    destinationId,
    selectOrigin,
    selectDestination,
    swapCities,
  };
}
