export type TravelCategory =
  | "Heritage"
  | "Nature"
  | "Beaches"
  | "Mountains"
  | "Culture"
  | "Food"
  | "Spiritual"
  | "Adventure";

export type LandmarkStyle =
  | "fort"
  | "charminar"
  | "temple-tower"
  | "basilica"
  | "victoria-memorial"
  | "palace"
  | "gateway"
  | "red-fort"
  | "himalaya"
  | "stepwell"
  | "hawa-mahal"
  | "coastal"
  | "taj-mahal"
  | "ghats"
  | "lake-palace"
  | "fishing-nets"
  | "lake-houseboat"
  | "golden-temple";

export interface CityRecord {
  id: string;
  name: string;
  state: string;
  description: string;
  heroImage: string;
  accentColor: string;
  visualTheme: string;
  heroGradient: string;
  landmarks: string[];
  landmarkStyle: LandmarkStyle;
  categories: TravelCategory[];
  languages: string[];
  keywords: string[];
  /** Scenic context layers composed by the shared 3D city renderer. */
  scene?: {
    skyline: "historic" | "coastal" | "himalayan" | "river" | "royal" | "urban";
    atmosphere: "golden-hour" | "blue-hour" | "mist" | "sunrise";
  };
}
