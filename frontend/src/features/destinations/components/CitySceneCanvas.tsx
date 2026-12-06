import CityLandmarkScene from "./CityLandmarkScene";
import type { CityRecord } from "../types";

interface CitySceneCanvasProps {
  origin: CityRecord;
  destination?: CityRecord;
}

export default function CitySceneCanvas(props: CitySceneCanvasProps) {
  return <CityLandmarkScene {...props} />;
}
