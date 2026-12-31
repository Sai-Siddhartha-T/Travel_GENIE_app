import { CITIES, getCityById } from "./cities";
import provenance from "../../../assets/cities/provenance.json";
import type { LandmarkStyle } from "../types";

export type SceneImplementationCategory =
  | "licensed_photo_plus_procedural_3d"
  | "procedural_3d_plus_gradient";

export interface CitySceneConfig {
  cityId: string;
  primaryLandmark: string;
  landmarkStyle: LandmarkStyle;
  cameraPosition: [number, number, number];
  ambientTint: string;
  implementationCategory: SceneImplementationCategory;
  assetSource: string;
  license: string;
  artist: string;
}

const heroModules = import.meta.glob<string>("../../../assets/cities/*/hero.{webp,jpg}", {
  import: "default",
});

export async function loadCityHeroImage(cityId: string): Promise<string | null> {
  const city = getCityById(cityId);
  if (!city) return null;
  const webpKey = `../../../assets/cities/${city.heroImage.replace(/\.jpg$/i, ".webp")}`;
  const jpgKey = `../../../assets/cities/${city.heroImage}`;
  const loader = heroModules[webpKey] ?? heroModules[jpgKey];
  if (!loader) return null;
  return loader();
}

const provByCity = new Map(provenance.map((p) => [p.city, p]));

export const CITY_SCENES: Record<string, CitySceneConfig> = Object.fromEntries(
  CITIES.map((city, idx) => {
    const p = provByCity.get(city.id);
    return [
      city.id,
      {
        cityId: city.id,
        primaryLandmark: city.landmarks[0] ?? city.name,
        landmarkStyle: city.landmarkStyle,
        cameraPosition: [idx % 3 === 0 ? 12 : -10, 6, 18],
        ambientTint: city.accentColor,
        implementationCategory: p
          ? "licensed_photo_plus_procedural_3d"
          : "procedural_3d_plus_gradient",
        assetSource: p?.source_url ?? "Internal CSS/procedural 3D artwork",
        license: p?.license ?? "Internal original artwork",
        artist: p?.artist ?? "Travel-Genie",
      },
    ];
  })
);

export function getCitySceneConfig(cityId: string): CitySceneConfig | undefined {
  return CITY_SCENES[cityId];
}
