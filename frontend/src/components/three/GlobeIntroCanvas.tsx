import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { VERIFIED_REGIONS } from "../../config/regions";

interface GlobeIntroCanvasProps {
  onWebGLFallback: () => void;
}

function latLonToVector3(lat: number, lon: number, radius: number): THREE.Vector3 {
  const phi = (90 - lat) * (Math.PI / 180);
  const theta = (lon + 180) * (Math.PI / 180);
  return new THREE.Vector3(
    -radius * Math.sin(phi) * Math.cos(theta),
    radius * Math.cos(phi),
    radius * Math.sin(phi) * Math.sin(theta),
  );
}

export function GlobeIntroCanvas({ onWebGLFallback }: GlobeIntroCanvasProps) {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const container = mountRef.current;
    if (!container) return;

    let renderer: THREE.WebGLRenderer | null = null;
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: true,
        powerPreference: "high-performance",
      });
    } catch {
      setFailed(true);
      onWebGLFallback();
      return;
    }

    const width = container.clientWidth || window.innerWidth;
    const height = container.clientHeight || window.innerHeight;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height);
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 100);

    // Start far out looking toward Eastern Hemisphere, then glide toward Turkey/Syria (36.5°N, 36.5°E)
    const targetVec = latLonToVector3(36.5, 36.5, 1.0).normalize();
    const startCam = targetVec.clone().multiplyScalar(4.4).add(new THREE.Vector3(-1.4, 0.9, 0.7));
    const endCam = targetVec.clone().multiplyScalar(2.35).add(new THREE.Vector3(0.08, 0.12, 0.08));
    camera.position.copy(startCam);
    camera.lookAt(0, 0, 0);

    const globeGroup = new THREE.Group();
    scene.add(globeGroup);

    // Core obsidian globe
    const sphereGeo = new THREE.SphereGeometry(1, 56, 56);
    const sphereMat = new THREE.MeshPhongMaterial({
      color: 0x071326,
      emissive: 0x030914,
      specular: 0x164e63,
      shininess: 18,
    });
    const earthMesh = new THREE.Mesh(sphereGeo, sphereMat);
    globeGroup.add(earthMesh);

    // Atmospheric Fresnel rim
    const atmosGeo = new THREE.SphereGeometry(1.065, 48, 48);
    const atmosMat = new THREE.ShaderMaterial({
      transparent: true,
      side: THREE.BackSide,
      uniforms: {
        glowColor: { value: new THREE.Color(0x22d3ee) },
      },
      vertexShader: `
        varying vec3 vNormal;
        void main() {
          vNormal = normalize(normalMatrix * normal);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform vec3 glowColor;
        varying vec3 vNormal;
        void main() {
          float intensity = pow(0.62 - dot(vNormal, vec3(0.0, 0.0, 1.0)), 3.2);
          gl_FragColor = vec4(glowColor, intensity * 0.48);
        }
      `,
    });
    const atmosMesh = new THREE.Mesh(atmosGeo, atmosMat);
    globeGroup.add(atmosMesh);

    // Latitude / longitude coordinate graticule lines
    const lineMat = new THREE.LineBasicMaterial({
      color: 0x1e3a5f,
      transparent: true,
      opacity: 0.45,
    });
    const gratGeos: THREE.BufferGeometry[] = [];
    for (let lat = -60; lat <= 60; lat += 20) {
      const pts: THREE.Vector3[] = [];
      for (let lon = -180; lon <= 180; lon += 6) {
        pts.push(latLonToVector3(lat, lon, 1.003));
      }
      const g = new THREE.BufferGeometry().setFromPoints(pts);
      gratGeos.push(g);
      globeGroup.add(new THREE.Line(g, lineMat));
    }
    for (let lon = -180; lon < 180; lon += 20) {
      const pts: THREE.Vector3[] = [];
      for (let lat = -84; lat <= 84; lat += 6) {
        pts.push(latLonToVector3(lat, lon, 1.003));
      }
      const g = new THREE.BufferGeometry().setFromPoints(pts);
      gratGeos.push(g);
      globeGroup.add(new THREE.Line(g, lineMat));
    }

    // Verified regional coordinate beacons (Antakya, Jindires, Nurdagi)
    const beaconGeo = new THREE.SphereGeometry(0.018, 16, 16);
    const beaconMat = new THREE.MeshBasicMaterial({ color: 0x22d3ee });
    const ringGeo = new THREE.RingGeometry(0.025, 0.036, 32);
    const ringMat = new THREE.MeshBasicMaterial({
      color: 0xf59e0b,
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 0.8,
    });

    const pulseRings: THREE.Mesh[] = [];
    Object.values(VERIFIED_REGIONS).forEach((meta) => {
      const pos = latLonToVector3(meta.centroidLat, meta.centroidLon, 1.012);
      const dot = new THREE.Mesh(beaconGeo, beaconMat);
      dot.position.copy(pos);
      globeGroup.add(dot);

      const ring = new THREE.Mesh(ringGeo, ringMat);
      ring.position.copy(pos);
      ring.lookAt(pos.clone().multiplyScalar(2));
      globeGroup.add(ring);
      pulseRings.push(ring);
    });

    // Subtle directional + ambient lighting
    scene.add(new THREE.AmbientLight(0x94a3b8, 0.9));
    const keyLight = new THREE.DirectionalLight(0xe0f2fe, 1.6);
    keyLight.position.set(4, 3, 4);
    scene.add(keyLight);

    const startTime = performance.now();
    let rafId = 0;

    const renderFrame = (now: number) => {
      const elapsed = (now - startTime) / 1000;
      const t = Math.min(elapsed / 2.2, 1);
      // Cubic ease-out camera glide
      const eased = 1 - Math.pow(1 - t, 3);
      camera.position.lerpVectors(startCam, endCam, eased);
      camera.lookAt(targetVec.clone().multiplyScalar(0.35 * eased));

      // Subtle pulse on verified region rings
      const pulse = 1 + 0.35 * Math.sin(elapsed * 4.2);
      pulseRings.forEach((ring) => {
        ring.scale.setScalar(pulse);
      });

      renderer?.render(scene, camera);
      rafId = requestAnimationFrame(renderFrame);
    };

    rafId = requestAnimationFrame(renderFrame);

    const handleResize = () => {
      if (!container || !renderer) return;
      const w = container.clientWidth || window.innerWidth;
      const h = container.clientHeight || window.innerHeight;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    window.addEventListener("resize", handleResize);

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("resize", handleResize);
      sphereGeo.dispose();
      sphereMat.dispose();
      atmosGeo.dispose();
      atmosMat.dispose();
      lineMat.dispose();
      gratGeos.forEach((g) => g.dispose());
      beaconGeo.dispose();
      beaconMat.dispose();
      ringGeo.dispose();
      ringMat.dispose();
      renderer?.dispose();
      if (renderer?.domElement && renderer.domElement.parentNode === container) {
        container.removeChild(renderer.domElement);
      }
    };
  }, [onWebGLFallback]);

  if (failed) return null;
  return <div ref={mountRef} className="boot-globe-canvas" aria-hidden="true" />;
}
