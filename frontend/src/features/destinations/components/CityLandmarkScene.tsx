import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Float, MeshReflectorMaterial, Sparkles } from "@react-three/drei";
import gsap from "gsap";
import { useReducedMotion } from "framer-motion";
import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import type { Group } from "three";
import type { CityRecord, LandmarkStyle } from "../types";

interface CityLandmarkSceneProps {
  origin: CityRecord;
  destination?: CityRecord;
}

/** Smooth Mughal / Indo-Saracenic onion dome profile via LatheGeometry. */
function OnionDome({
  position,
  scale = 1,
  color = "#f2e9d8",
  finialColor = "#e4be5c",
  metalness = 0.08,
  roughness = 0.38,
}: {
  position: [number, number, number];
  scale?: number;
  color?: string;
  finialColor?: string;
  metalness?: number;
  roughness?: number;
}) {
  const geometry = useMemo(() => {
    const pts = [
      new THREE.Vector2(0.0, 0.0),
      new THREE.Vector2(0.62, 0.02),
      new THREE.Vector2(0.76, 0.25),
      new THREE.Vector2(0.74, 0.52),
      new THREE.Vector2(0.55, 0.8),
      new THREE.Vector2(0.28, 1.04),
      new THREE.Vector2(0.08, 1.22),
      new THREE.Vector2(0.0, 1.32),
    ];
    return new THREE.LatheGeometry(pts, 32);
  }, []);

  return (
    <group position={position} scale={scale}>
      <mesh geometry={geometry} castShadow receiveShadow>
        <meshStandardMaterial color={color} metalness={metalness} roughness={roughness} />
      </mesh>
      <mesh position={[0, 1.48, 0]} castShadow>
        <cylinderGeometry args={[0.02, 0.045, 0.36, 10]} />
        <meshStandardMaterial color={finialColor} metalness={0.65} roughness={0.25} />
      </mesh>
      <mesh position={[0, 1.38, 0]}>
        <sphereGeometry args={[0.065, 12, 10]} />
        <meshStandardMaterial color={finialColor} metalness={0.65} roughness={0.25} />
      </mesh>
    </group>
  );
}

/** Octagonal minaret with tiered balconies and chhatri cupola. */
function Minaret({
  x,
  z = 0,
  height = 2.6,
  radius = 0.22,
  color = "#eadcc2",
  domeColor = "#d9b46c",
  gold = false,
}: {
  x: number;
  z?: number;
  height?: number;
  radius?: number;
  color?: string;
  domeColor?: string;
  gold?: boolean;
}) {
  const stone = gold ? "#d8b452" : color;
  const tiers = [0.35, 0.68];
  return (
    <group position={[x, 0, z]}>
      <mesh position={[0, height / 2, 0]} castShadow receiveShadow>
        <cylinderGeometry args={[radius * 0.78, radius, height, 8]} />
        <meshStandardMaterial color={stone} roughness={gold ? 0.32 : 0.68} metalness={gold ? 0.55 : 0.04} />
      </mesh>
      {tiers.map((t) => (
        <mesh key={t} position={[0, height * t, 0]} castShadow>
          <cylinderGeometry args={[radius * 1.15, radius * 1.05, 0.1, 8]} />
          <meshStandardMaterial color={gold ? "#f0cf6b" : "#c7a372"} roughness={0.55} />
        </mesh>
      ))}
      <OnionDome
        position={[0, height, 0]}
        scale={radius * 1.65}
        color={gold ? "#f3d46d" : domeColor}
        metalness={gold ? 0.6 : 0.12}
        roughness={gold ? 0.24 : 0.42}
      />
    </group>
  );
}

function Arch({
  x,
  y,
  z,
  radius,
  color,
  glow = false,
}: {
  x: number;
  y: number;
  z: number;
  radius: number;
  color: string;
  glow?: boolean;
}) {
  return (
    <group position={[x, y, z]}>
      <mesh rotation={[0, 0, Math.PI]}>
        <torusGeometry args={[radius, 0.085, 12, 32, Math.PI]} />
        <meshStandardMaterial color={color} roughness={0.62} />
      </mesh>
      {glow && (
        <mesh position={[0, -radius * 0.35, -0.05]}>
          <planeGeometry args={[radius * 1.4, radius * 1.5]} />
          <meshBasicMaterial color="#ffb966" transparent opacity={0.35} />
        </mesh>
      )}
    </group>
  );
}

function Landmark({ style, accent }: { style: LandmarkStyle; accent: string }) {
  const sandstone = "#bf8350";
  const redSandstone = "#a64530";
  const paleStone = "#ece0ca";
  const marble = "#f3ede0";
  const gold = "#dfbb55";

  switch (style) {
    case "charminar":
      return (
        <group>
          <mesh position={[0, 0.12, 0]} receiveShadow>
            <boxGeometry args={[3.9, 0.24, 2.2]} />
            <meshStandardMaterial color="#8f6b4a" roughness={0.85} />
          </mesh>
          <mesh position={[0, 1.25, 0]} castShadow receiveShadow>
            <boxGeometry args={[2.75, 2.15, 1.5]} />
            <meshStandardMaterial color={paleStone} roughness={0.65} />
          </mesh>
          {/* Upper mosque arcade cornice */}
          <mesh position={[0, 2.38, 0]} castShadow>
            <boxGeometry args={[2.95, 0.22, 1.68]} />
            <meshStandardMaterial color="#d8c39f" roughness={0.6} />
          </mesh>
          {[-0.95, -0.32, 0.32, 0.95].map((x) => (
            <Arch key={x} x={x} y={2.05} z={0.78} radius={0.22} color="#b58d5e" />
          ))}
          {[-1, 1].map((x) =>
            [-0.58, 0.58].map((z) => (
              <Minaret key={`${x}-${z}`} x={x * 1.25} z={z} height={3.55} radius={0.24} color={paleStone} />
            ))
          )}
          <Arch x={0} y={0.95} z={0.78} radius={0.62} color="#8f674b" glow />
        </group>
      );

    case "taj-mahal":
      return (
        <group>
          <mesh position={[0, 0.2, 0]} receiveShadow>
            <boxGeometry args={[4.8, 0.4, 3.0]} />
            <meshStandardMaterial color="#e7dfd0" roughness={0.38} />
          </mesh>
          {/* Reflecting pool */}
          <mesh position={[0, 0.04, 2.1]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[1.6, 2.4]} />
            <meshStandardMaterial color="#3c7382" metalness={0.55} roughness={0.14} />
          </mesh>
          <mesh position={[0, 1.18, 0]} castShadow receiveShadow>
            <boxGeometry args={[2.7, 1.56, 1.85]} />
            <meshStandardMaterial color={marble} roughness={0.36} />
          </mesh>
          {/* Central Pishtaq iwan */}
          <mesh position={[0, 1.32, 0.96]} castShadow>
            <boxGeometry args={[1.22, 1.82, 0.16]} />
            <meshStandardMaterial color="#faf5ea" roughness={0.32} />
          </mesh>
          <Arch x={0} y={1.08} z={1.05} radius={0.48} color="#c8b08a" glow />
          <OnionDome position={[0, 1.96, 0]} scale={1.15} color={marble} />
          {[-0.82, 0.82].map((x) => (
            <OnionDome key={x} position={[x, 1.96, 0.35]} scale={0.42} color={marble} />
          ))}
          {[-1.95, 1.95].map((x) =>
            [-0.95, 0.95].map((z) => (
              <Minaret key={`${x}-${z}`} x={x} z={z} height={2.55} radius={0.16} color={marble} domeColor={marble} />
            ))
          )}
        </group>
      );

    case "gateway":
      return (
        <group>
          <mesh position={[0, 0.12, 0]} receiveShadow>
            <boxGeometry args={[4.4, 0.24, 1.7]} />
            <meshStandardMaterial color="#8f7254" roughness={0.8} />
          </mesh>
          <mesh position={[-1.05, 1.28, 0]} castShadow>
            <boxGeometry args={[0.92, 2.35, 0.92]} />
            <meshStandardMaterial color={sandstone} roughness={0.7} />
          </mesh>
          <mesh position={[1.05, 1.28, 0]} castShadow>
            <boxGeometry args={[0.92, 2.35, 0.92]} />
            <meshStandardMaterial color={sandstone} roughness={0.7} />
          </mesh>
          <mesh position={[0, 2.55, 0]} castShadow>
            <boxGeometry args={[3.15, 0.42, 1.05]} />
            <meshStandardMaterial color="#d2a472" roughness={0.65} />
          </mesh>
          <Arch x={0} y={1.45} z={0.48} radius={0.72} color="#d9b282" glow />
          <OnionDome position={[0, 2.76, 0]} scale={0.62} color="#d7ad78" />
          {[-1.32, 1.32].map((x) => (
            <Minaret key={x} x={x} z={0.32} height={2.85} radius={0.17} color={sandstone} />
          ))}
        </group>
      );

    case "red-fort":
    case "fort":
      return (
        <group>
          <mesh position={[0, 1.02, 0]} castShadow receiveShadow>
            <boxGeometry args={[4.4, 2.04, 1.05]} />
            <meshStandardMaterial color={style === "red-fort" ? redSandstone : "#ab6a42"} roughness={0.78} />
          </mesh>
          {/* Kangura battlements */}
          {[-1.7, -1.15, -0.6, 0.6, 1.15, 1.7].map((x) => (
            <mesh key={x} position={[x, 2.18, 0.45]}>
              <boxGeometry args={[0.32, 0.32, 0.22]} />
              <meshStandardMaterial color="#c98856" roughness={0.75} />
            </mesh>
          ))}
          {[-1.9, 1.9].map((x) => (
            <Minaret
              key={x}
              x={x}
              z={0.25}
              height={3.0}
              radius={0.42}
              color={style === "red-fort" ? "#b4533a" : "#bd7a4a"}
              domeColor="#e2c89f"
            />
          ))}
          <OnionDome position={[0, 2.15, 0]} scale={0.55} color="#e7d9bf" />
          <Arch x={0} y={0.76} z={0.55} radius={0.48} color="#683d2c" glow />
        </group>
      );

    case "hawa-mahal":
      return (
        <group>
          {[0, 1, 2, 3, 4].map((tier) => {
            const width = 3.6 - tier * 0.48;
            const y = 0.45 + tier * 0.56;
            const cols = Math.max(2, 6 - tier);
            return (
              <group key={tier} position={[0, y, 0]}>
                <mesh castShadow receiveShadow>
                  <boxGeometry args={[width, 0.52, 0.72 - tier * 0.06]} />
                  <meshStandardMaterial color={tier % 2 ? "#d77c66" : "#c96a56"} roughness={0.68} />
                </mesh>
                {Array.from({ length: cols }, (_, c) => {
                  const x = (c - (cols - 1) / 2) * 0.54;
                  return (
                    <group key={c} position={[x, 0.02, 0.38 - tier * 0.03]}>
                      <mesh>
                        <boxGeometry args={[0.26, 0.3, 0.12]} />
                        <meshStandardMaterial color="#f6c7a8" roughness={0.55} />
                      </mesh>
                      <mesh position={[0, 0.02, 0.07]}>
                        <planeGeometry args={[0.14, 0.18]} />
                        <meshBasicMaterial color="#ffbe6e" transparent opacity={0.65} />
                      </mesh>
                    </group>
                  );
                })}
              </group>
            );
          })}
          <OnionDome position={[0, 3.05, 0]} scale={0.65} color="#df8a70" />
        </group>
      );

    case "temple-tower":
      return (
        <group>
          <mesh position={[0, 0.55, 0]} castShadow receiveShadow>
            <boxGeometry args={[2.55, 1.1, 1.4]} />
            <meshStandardMaterial color="#b96d3f" roughness={0.78} />
          </mesh>
          {[0, 1, 2, 3, 4].map((tier) => (
            <mesh key={tier} position={[0, 1.24 + tier * 0.48, 0]} castShadow>
              <boxGeometry args={[2.35 - tier * 0.34, 0.43, 1.24 - tier * 0.16]} />
              <meshStandardMaterial color={tier % 2 ? "#da9d4d" : "#c15f3d"} roughness={0.74} />
            </mesh>
          ))}
          <mesh position={[0, 3.62, 0]} rotation={[0, 0, Math.PI / 2]} castShadow>
            <cylinderGeometry args={[0.26, 0.26, 0.95, 14]} />
            <meshStandardMaterial color="#e0b354" metalness={0.35} roughness={0.35} />
          </mesh>
          {[-0.28, 0, 0.28].map((x) => (
            <mesh key={x} position={[x, 3.96, 0]}>
              <coneGeometry args={[0.07, 0.24, 8]} />
              <meshStandardMaterial color={gold} metalness={0.6} roughness={0.25} />
            </mesh>
          ))}
        </group>
      );

    case "golden-temple":
      return (
        <group>
          <mesh position={[0, 0.06, 0.6]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[5.4, 3.4]} />
            <meshStandardMaterial color="#2a5d73" metalness={0.65} roughness={0.14} />
          </mesh>
          {/* Causeway bridge */}
          <mesh position={[0, 0.14, 1.45]} receiveShadow>
            <boxGeometry args={[0.56, 0.1, 1.8]} />
            <meshStandardMaterial color={marble} roughness={0.35} />
          </mesh>
          <mesh position={[0, 0.78, 0]} castShadow>
            <boxGeometry args={[2.75, 1.32, 1.45]} />
            <meshStandardMaterial color={gold} metalness={0.72} roughness={0.22} />
          </mesh>
          <OnionDome position={[0, 1.44, 0]} scale={0.95} color="#f5d56b" metalness={0.78} roughness={0.18} />
          {[-1.12, 1.12].map((x) => (
            <Minaret key={x} x={x} z={0.3} height={1.65} radius={0.18} gold />
          ))}
        </group>
      );

    case "basilica":
    case "victoria-memorial":
    case "palace":
      return (
        <group>
          <mesh position={[0, 0.12, 0]} receiveShadow>
            <boxGeometry args={[4.2, 0.24, 2.0]} />
            <meshStandardMaterial color="#917962" roughness={0.8} />
          </mesh>
          <mesh position={[0, 0.92, 0]} castShadow receiveShadow>
            <boxGeometry args={[3.5, 1.55, 1.5]} />
            <meshStandardMaterial
              color={style === "basilica" ? "#dfd0b6" : style === "victoria-memorial" ? marble : "#d4af81"}
              roughness={0.52}
            />
          </mesh>
          {[-1.15, -0.45, 0.45, 1.15].map((x) => (
            <mesh key={x} position={[x, 0.92, 0.78]} castShadow>
              <cylinderGeometry args={[0.075, 0.1, 1.38, 12]} />
              <meshStandardMaterial color={marble} roughness={0.42} />
            </mesh>
          ))}
          <OnionDome
            position={[0, 1.7, 0]}
            scale={0.92}
            color={style === "victoria-memorial" ? marble : "#dec083"}
          />
          {[-1.4, 1.4].map((x) => (
            <Minaret key={x} x={x} z={0.25} height={2.25} radius={0.2} color={paleStone} />
          ))}
        </group>
      );

    case "lake-palace":
      return (
        <group>
          <mesh position={[0, 0.06, 0.35]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[5.4, 3.2]} />
            <meshStandardMaterial color="#2f5f75" metalness={0.6} roughness={0.16} />
          </mesh>
          <mesh position={[0, 0.85, 0]} castShadow>
            <boxGeometry args={[3.25, 1.55, 1.5]} />
            <meshStandardMaterial color={marble} roughness={0.38} />
          </mesh>
          {[-1.1, -0.36, 0.36, 1.1].map((x) => (
            <mesh key={x} position={[x, 1.15, 0.78]}>
              <planeGeometry args={[0.28, 0.62]} />
              <meshBasicMaterial color="#ffd58b" transparent opacity={0.45} />
            </mesh>
          ))}
          <OnionDome position={[0, 1.65, 0]} scale={0.78} color={marble} />
          {[-1.25, 1.25].map((x) => (
            <OnionDome key={x} position={[x, 1.65, 0.3]} scale={0.44} color={marble} />
          ))}
        </group>
      );

    case "ghats":
      return (
        <group>
          <mesh position={[0, 0.06, 1.15]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[5.6, 2.2]} />
            <meshStandardMaterial color="#31616b" metalness={0.58} roughness={0.18} />
          </mesh>
          {[0, 1, 2, 3, 4].map((step) => (
            <mesh key={step} position={[0, 0.14 + step * 0.25, -step * 0.26]} receiveShadow>
              <boxGeometry args={[4.8, 0.22, 0.72]} />
              <meshStandardMaterial color={step % 2 ? "#ba7b52" : "#cc9365"} roughness={0.85} />
            </mesh>
          ))}
          {[-1.45, 0, 1.45].map((x, idx) => (
            <group key={x} position={[x, 1.35, -0.5]}>
              <mesh castShadow>
                <boxGeometry args={[0.78, 1.1, 0.72]} />
                <meshStandardMaterial color="#d4a471" roughness={0.78} />
              </mesh>
              <mesh position={[0, 1.0, 0]} castShadow>
                <coneGeometry args={[0.52, 1.1 + (idx === 1 ? 0.35 : 0), 8]} />
                <meshStandardMaterial color="#de9f58" roughness={0.68} />
              </mesh>
            </group>
          ))}
          {/* Floating diya lamps */}
          {[-1.3, -0.45, 0.35, 1.25].map((x, i) => (
            <mesh key={x} position={[x, 0.11, 0.9 + (i % 2) * 0.45]}>
              <sphereGeometry args={[0.065, 8, 8]} />
              <meshBasicMaterial color="#ffbe55" />
            </mesh>
          ))}
        </group>
      );

    case "himalaya":
      return (
        <group>
          {[-2.4, -0.9, 0.7, 2.2].map((x, idx) => (
            <group key={x} position={[x, 1.55 + (idx % 2) * 0.55, -0.7 - idx * 0.15]}>
              <mesh castShadow>
                <coneGeometry args={[1.45, 3.6 + (idx % 2) * 1.1, 6]} />
                <meshStandardMaterial color={idx % 2 ? "#4a6c70" : "#5e8387"} roughness={0.88} />
              </mesh>
              <mesh position={[0, 1.15 + (idx % 2) * 0.32, 0]}>
                <coneGeometry args={[0.58, 1.45, 6]} />
                <meshStandardMaterial color="#eef5f7" roughness={0.62} />
              </mesh>
            </group>
          ))}
          {/* Himalayan kath-kuni chalet */}
          <mesh position={[0, 0.48, 0.65]} castShadow>
            <boxGeometry args={[1.35, 0.92, 0.85]} />
            <meshStandardMaterial color="#87523a" roughness={0.78} />
          </mesh>
          <mesh position={[0, 1.14, 0.65]} castShadow>
            <coneGeometry args={[0.98, 0.62, 4]} />
            <meshStandardMaterial color="#4e4034" roughness={0.82} />
          </mesh>
          <mesh position={[0, 0.52, 1.09]}>
            <planeGeometry args={[0.45, 0.34]} />
            <meshBasicMaterial color="#ffcc7a" />
          </mesh>
        </group>
      );

    case "lake-houseboat":
      return (
        <group>
          <mesh position={[0, 0.05, 0.3]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[5.4, 3.0]} />
            <meshStandardMaterial color="#346c80" metalness={0.62} roughness={0.16} />
          </mesh>
          <mesh position={[0, 0.32, 0]} castShadow>
            <boxGeometry args={[3.35, 0.46, 1.15]} />
            <meshStandardMaterial color="#6e4934" roughness={0.7} />
          </mesh>
          <mesh position={[0, 0.94, 0]} castShadow>
            <boxGeometry args={[2.35, 0.82, 0.98]} />
            <meshStandardMaterial color="#be8755" roughness={0.68} />
          </mesh>
          <mesh position={[0, 0.94, 0.51]}>
            <planeGeometry args={[1.45, 0.36]} />
            <meshBasicMaterial color="#ffd080" transparent opacity={0.75} />
          </mesh>
          <mesh position={[0, 1.54, 0]} castShadow>
            <coneGeometry args={[1.55, 0.64, 4]} />
            <meshStandardMaterial color="#524338" roughness={0.76} />
          </mesh>
        </group>
      );

    case "fishing-nets":
      return (
        <group>
          <mesh position={[0, 0.06, 0.2]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[5.4, 3.0]} />
            <meshStandardMaterial color="#356e75" metalness={0.58} roughness={0.18} />
          </mesh>
          {[-1.55, 1.55].map((x) => (
            <mesh key={x} position={[x, 1.48, 0]} rotation={[0, 0, x < 0 ? -0.18 : 0.18]} castShadow>
              <cylinderGeometry args={[0.055, 0.08, 3.3, 8]} />
              <meshStandardMaterial color="#8d6846" roughness={0.82} />
            </mesh>
          ))}
          {[-1, 1].map((side) => (
            <group key={side} position={[side * 0.82, 0.65, 0]}>
              {[0, 1, 2, 3].map((line) => (
                <mesh key={line} position={[side * 0.32, line * 0.22, 0]} rotation={[0, 0, side * -0.38]}>
                  <cylinderGeometry args={[0.018, 0.018, 1.65, 6]} />
                  <meshStandardMaterial color="#e0cda9" roughness={0.65} />
                </mesh>
              ))}
            </group>
          ))}
        </group>
      );

    case "stepwell":
      return (
        <group>
          {[0, 1, 2, 3].map((tier) => (
            <mesh key={tier} position={[0, 0.22 + tier * 0.38, 0]} castShadow receiveShadow>
              <boxGeometry args={[3.6 - tier * 0.64, 0.3, 2.8 - tier * 0.48]} />
              <meshStandardMaterial color={tier % 2 ? "#be8855" : "#d4aa7c"} roughness={0.78} />
            </mesh>
          ))}
          {[-1.35, 1.35].map((x) => (
            <Minaret key={x} x={x} z={0.8} height={2.1} radius={0.18} color="#9b704c" />
          ))}
          <mesh position={[0, 0.16, 0]}>
            <boxGeometry args={[1.3, 0.1, 0.82]} />
            <meshStandardMaterial color="#3c7378" metalness={0.55} roughness={0.18} />
          </mesh>
        </group>
      );

    case "coastal":
      return (
        <group>
          <mesh position={[0, 0.65, 0]} castShadow>
            <boxGeometry args={[3.6, 1.3, 1.2]} />
            <meshStandardMaterial color="#e0be8b" roughness={0.74} />
          </mesh>
          {[-1.1, -0.35, 0.4, 1.15].map((x) => (
            <mesh key={x} position={[x, 0.72, 0.62]}>
              <boxGeometry args={[0.42, 0.72, 0.06]} />
              <meshStandardMaterial color="#8bc0c4" roughness={0.32} />
            </mesh>
          ))}
          <mesh position={[0, 1.44, 0]}>
            <boxGeometry args={[3.85, 0.16, 1.4]} />
            <meshStandardMaterial color="#b96a4a" roughness={0.78} />
          </mesh>
          {[-2.45, 2.45].map((x) => (
            <group key={x} position={[x, 0, -0.15]}>
              <mesh position={[0, 1.35, 0]} castShadow>
                <cylinderGeometry args={[0.08, 0.13, 2.7, 8]} />
                <meshStandardMaterial color="#7a513a" roughness={0.82} />
              </mesh>
              <mesh position={[0, 2.55, 0]}>
                <sphereGeometry args={[0.66, 14, 10]} />
                <meshStandardMaterial color="#437d57" roughness={0.82} />
              </mesh>
            </group>
          ))}
        </group>
      );
  }

  return (
    <mesh position={[0, 1, 0]}>
      <boxGeometry args={[2.5, 2, 1.2]} />
      <meshStandardMaterial color={accent} roughness={0.7} />
    </mesh>
  );
}

/** Smooth GSAP + frame-driven camera rig for full-bleed motion graphics. */
function CameraRig({ paired, animate }: { paired: boolean; animate: boolean }) {
  const { camera } = useThree();
  const targetZ = paired ? 14.5 : 11.8;
  const targetY = paired ? 2.1 : 1.75;

  useEffect(() => {
    if (!animate) {
      camera.position.set(0, targetY, targetZ);
      camera.lookAt(0, 0.5, 0);
      return;
    }
    const tween = gsap.to(camera.position, {
      y: targetY,
      z: targetZ,
      duration: 1.3,
      ease: "power3.out",
    });
    return () => {
      tween.kill();
    };
  }, [animate, camera, targetY, targetZ]);

  useFrame(({ clock }) => {
    if (!animate) return;
    const t = clock.getElapsedTime();
    camera.position.x = Math.sin(t * 0.22) * 0.95;
    camera.lookAt(0, 0.55, 0);
  });

  return null;
}

/** Glowing 3D journey arc connecting Origin landmark to Destination landmark. */
function JourneyArc({ accent }: { accent: string }) {
  const arcGeom = useMemo(() => {
    const curve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(-3.3, 1.1, 0.2),
      new THREE.Vector3(-1.4, 3.1, 0.9),
      new THREE.Vector3(1.4, 3.1, 0.9),
      new THREE.Vector3(3.3, 1.1, 0.2),
    ]);
    return new THREE.TubeGeometry(curve, 48, 0.032, 8, false);
  }, []);

  return (
    <mesh geometry={arcGeom}>
      <meshBasicMaterial color={accent} transparent opacity={0.75} />
    </mesh>
  );
}

function AnimatedLandmark({
  city,
  x,
  scale,
  animate,
}: {
  city: CityRecord;
  x: number;
  scale: number;
  animate: boolean;
}) {
  const groupRef = useRef<Group>(null);

  useEffect(() => {
    const group = groupRef.current;
    if (!group) return;
    gsap.set(group.position, { x, y: animate ? -2.2 : -1.0, z: 0 });
    if (!animate) return;

    const entrance = gsap.to(group.position, {
      y: -1.0,
      z: 0.2,
      duration: 1.2,
      ease: "power3.out",
    });
    const float = gsap.to(group.position, {
      y: -0.84,
      duration: 3.6,
      delay: 1.2,
      repeat: -1,
      yoyo: true,
      ease: "sine.inOut",
    });
    const sway = gsap.to(group.rotation, {
      y: 0.11,
      duration: 5.5,
      repeat: -1,
      yoyo: true,
      ease: "sine.inOut",
    });
    return () => {
      entrance.kill();
      float.kill();
      sway.kill();
    };
  }, [animate, city.id, x]);

  return (
    <group ref={groupRef} scale={scale}>
      <group position={[0, 0.72, 0]}>
        <Landmark style={city.landmarkStyle} accent={city.accentColor} />
      </group>
      <mesh position={[0, -0.78, -0.1]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[3.1, 48]} />
        <meshBasicMaterial color={city.accentColor} transparent opacity={0.22} />
      </mesh>
      <pointLight position={[0, 2.6, 2.5]} color={city.accentColor} intensity={4.2} distance={10} />
    </group>
  );
}

function CityAtmosphere({ city, paired }: { city: CityRecord; paired: boolean }) {
  const scene = city.scene ?? { skyline: "historic" as const, atmosphere: "golden-hour" as const };
  const reflective = scene.skyline === "coastal" || scene.skyline === "river";
  const mist = scene.atmosphere === "mist";
  const rows = Array.from({ length: 15 }, (_, i) => i);

  return (
    <group>
      <mesh position={[0, -1.78, -0.8]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[42, 32]} />
        {reflective ? (
          <MeshReflectorMaterial
            color={scene.skyline === "coastal" ? "#113745" : "#253e46"}
            roughness={0.2}
            metalness={0.35}
            mirror={0.58}
            blur={[260, 90]}
            resolution={256}
          />
        ) : (
          <meshStandardMaterial color="#121717" roughness={0.85} metalness={0.12} />
        )}
      </mesh>

      {/* Atmospheric city skyline silhouettes */}
      <group position={[0, -1.78, -5.2]}>
        {rows.map((i) => {
          const x = (i - 7) * 1.65;
          const height = 1.4 + ((i * 37) % 13) * 0.24;
          return (
            <group key={i} position={[x, height / 2, -((i * 7) % 5) * 0.55]}>
              <mesh>
                <boxGeometry args={[0.98, height, 0.78]} />
                <meshStandardMaterial
                  color={scene.skyline === "himalayan" ? "#213838" : "#252624"}
                  roughness={0.92}
                />
              </mesh>
              {i % 3 === 0 && (
                <mesh position={[0, 0.15, 0.4]}>
                  <boxGeometry args={[0.08, 0.24, 0.02]} />
                  <meshBasicMaterial color={city.accentColor} />
                </mesh>
              )}
            </group>
          );
        })}
      </group>

      {/* Atmospheric sun / moon orb */}
      <Float speed={mist ? 0.25 : 0.5} floatIntensity={0.18} rotationIntensity={0.02}>
        <mesh position={[paired ? 0 : 4.2, 2.2, -6.5]}>
          <sphereGeometry args={[mist ? 3.2 : 1.4, 28, 20]} />
          <meshBasicMaterial
            color={scene.atmosphere === "blue-hour" ? "#9dc2e6" : "#ffcb7c"}
            transparent
            opacity={mist ? 0.08 : 0.22}
          />
        </mesh>
      </Float>
    </group>
  );
}

export default function CityLandmarkScene({ origin, destination }: CityLandmarkSceneProps) {
  const reducedMotion = useReducedMotion();
  const [webglAvailable, setWebglAvailable] = useState(true);

  useEffect(() => {
    const probe = document.createElement("canvas");
    try {
      setWebglAvailable(Boolean(probe.getContext("webgl2") || probe.getContext("webgl")));
    } catch {
      setWebglAvailable(false);
    }
  }, []);

  if (!webglAvailable || reducedMotion) {
    return (
      <div
        className={`pointer-events-none absolute inset-0 z-[1] bg-gradient-to-br ${
          destination ? destination.heroGradient : origin.heroGradient
        } opacity-35 transition-colors duration-700`}
        aria-hidden="true"
      />
    );
  }

  const paired = Boolean(destination);
  const activeCity = destination ?? origin;
  const sceneCategory = paired
    ? `${origin.landmarkStyle}+${destination?.landmarkStyle}`
    : origin.landmarkStyle;

  return (
    <div
      className="pointer-events-none absolute inset-0 z-[1] overflow-hidden"
      aria-hidden="true"
      data-scene-category="licensed-photo-plus-procedural-3d"
      data-landmarks={sceneCategory}
    >
      <Canvas
        shadows
        camera={{ position: [0, 1.75, 11.8], fov: 42 }}
        dpr={[1, 1.75]}
        gl={{ alpha: true, antialias: true, powerPreference: "high-performance" }}
        className="h-full w-full"
      >
        <fogExp2 attach="fog" args={["#0c0a09", 0.032]} />
        <hemisphereLight args={["#ffe6bd", "#1c1917", 1.15]} />
        <ambientLight intensity={0.85} />
        <directionalLight position={[5, 10, 8]} intensity={2.4} color="#fff0d4" castShadow />
        <directionalLight position={[-6, 4, -4]} intensity={1.1} color={activeCity.accentColor} />
        <pointLight position={[-6, 1.5, 5]} intensity={2.0} color={origin.accentColor} />
        {destination && (
          <pointLight position={[6, 1.5, 5]} intensity={2.0} color={destination.accentColor} />
        )}

        <CameraRig paired={paired} animate={!reducedMotion} />

        <Sparkles
          count={paired ? 75 : 55}
          scale={[18, 9, 7]}
          size={2.1}
          speed={0.2}
          color={activeCity.accentColor}
        />

        <CityAtmosphere city={activeCity} paired={paired} />

        <AnimatedLandmark
          key={`origin-${origin.id}`}
          city={origin}
          x={destination ? -3.45 : 0.85}
          scale={destination ? 0.76 : 1.05}
          animate={!reducedMotion}
        />
        {destination && (
          <>
            <AnimatedLandmark
              key={`destination-${destination.id}`}
              city={destination}
              x={3.45}
              scale={0.76}
              animate={!reducedMotion}
            />
            <JourneyArc accent={destination.accentColor} />
          </>
        )}
      </Canvas>
    </div>
  );
}
