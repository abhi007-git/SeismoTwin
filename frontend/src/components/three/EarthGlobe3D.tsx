import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { Globe2 } from "lucide-react";
import { VERIFIED_REGIONS } from "../../config/regions";

type RegionKey = "overview" | "antakya" | "jindires" | "nurdagi";

interface EarthGlobe3DProps {
  selectedRegion: RegionKey;
  onSelectRegion: (region: RegionKey) => void;
  reducedMotion?: boolean;
}

const GLOBE_RADIUS = 1.65;
const _targetCam = new THREE.Vector3();
const _tempVec = new THREE.Vector3();

function latLonToVector3(
  latDeg: number,
  lonDeg: number,
  radius: number,
  out = new THREE.Vector3(),
): THREE.Vector3 {
  const phi = THREE.MathUtils.degToRad(90 - latDeg);
  const theta = THREE.MathUtils.degToRad(lonDeg + 180);
  out.set(
    -radius * Math.sin(phi) * Math.cos(theta),
    radius * Math.cos(phi),
    radius * Math.sin(phi) * Math.sin(theta),
  );
  return out;
}

function createProceduralEarthTexture(): THREE.CanvasTexture {
  const width = 1024;
  const height = 512;
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");

  if (ctx) {
    const oceanGrad = ctx.createLinearGradient(0, 0, 0, height);
    oceanGrad.addColorStop(0, "#091829");
    oceanGrad.addColorStop(0.5, "#071526");
    oceanGrad.addColorStop(1, "#091829");
    ctx.fillStyle = oceanGrad;
    ctx.fillRect(0, 0, width, height);

    const toX = (lon: number) => ((lon + 180) / 360) * width;
    const toY = (lat: number) => ((90 - lat) / 180) * height;
    const drawPoly = (coords: [number, number][], fill: string, stroke: string) => {
      ctx.beginPath();
      coords.forEach(([lon, lat], i) => {
        if (i === 0) ctx.moveTo(toX(lon), toY(lat));
        else ctx.lineTo(toX(lon), toY(lat));
      });
      ctx.closePath();
      ctx.fillStyle = fill;
      ctx.fill();
      ctx.strokeStyle = stroke;
      ctx.lineWidth = 1.2;
      ctx.stroke();
    };

    const land = "#12263b";
    const border = "rgba(56, 189, 248, 0.28)";

    drawPoly(
      [[-168, 66], [-140, 70], [-100, 68], [-80, 58], [-62, 46], [-78, 34], [-82, 24], [-98, 22], [-105, 18], [-84, 10], [-78, 9], [-92, 16], [-115, 32], [-126, 48], [-148, 60]],
      land,
      border,
    );
    drawPoly(
      [[-78, 10], [-60, 8], [-36, -6], [-40, -22], [-54, -36], [-68, -54], [-74, -44], [-72, -18], [-81, -4]],
      land,
      border,
    );
    drawPoly(
      [[-10, 36], [4, 42], [18, 40], [26, 41], [28, 37], [36, 36.2], [44, 38], [46, 44], [38, 48], [30, 52], [24, 60], [10, 64], [2, 54], [-8, 44]],
      land,
      border,
    );
    drawPoly(
      [[-16, 16], [-6, 35], [10, 36], [26, 32], [33, 30], [43, 12], [50, 12], [42, -4], [36, -24], [20, -34], [12, -18], [6, 4], [-10, 8]],
      land,
      border,
    );
    drawPoly(
      [[36, 36.2], [37, 30], [44, 14], [58, 22], [68, 26], [76, 8], [90, 22], [102, 14], [116, 22], [124, 36], [140, 44], [142, 62], [110, 72], [72, 70], [48, 62], [38, 48], [44, 38]],
      land,
      border,
    );
    drawPoly(
      [[114, -22], [130, -12], [144, -14], [152, -26], [146, -38], [132, -32], [116, -34]],
      land,
      border,
    );

    const sectorGrad = ctx.createRadialGradient(toX(36.5), toY(36.6), 2, toX(36.5), toY(36.6), 54);
    sectorGrad.addColorStop(0, "rgba(34, 211, 238, 0.45)");
    sectorGrad.addColorStop(0.45, "rgba(45, 212, 191, 0.16)");
    sectorGrad.addColorStop(1, "rgba(34, 211, 238, 0)");
    ctx.fillStyle = sectorGrad;
    ctx.fillRect(toX(20), toY(50), toX(54) - toX(20), toY(22) - toY(50));

    ctx.strokeStyle = "rgba(148, 163, 184, 0.11)";
    ctx.lineWidth = 0.8;
    for (let lon = -150; lon <= 180; lon += 30) {
      const x = toX(lon);
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, height);
      ctx.stroke();
    }
    for (let lat = -60; lat <= 60; lat += 30) {
      const y = toY(lat);
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(width, y);
      ctx.stroke();
    }
  }

  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

function detectSoftwareWebGL(): boolean {
  try {
    const canvas = document.createElement("canvas");
    const gl = canvas.getContext("webgl2") || canvas.getContext("webgl");
    if (!gl) return true;
    const ext = gl.getExtension("WEBGL_debug_renderer_info");
    const param = ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER;
    const gpu = String(gl.getParameter(param) || "");
    gl.getExtension("WEBGL_lose_context")?.loseContext();
    return /SwiftShader|llvmpipe|softpipe|Software|Basic Render/i.test(gpu);
  } catch {
    return true;
  }
}

function hasWebGLSupport(): boolean {
  if (typeof document === "undefined") return false;
  try {
    const probe = document.createElement("canvas");
    return Boolean(probe.getContext("webgl2") || probe.getContext("webgl"));
  } catch {
    return false;
  }
}

export function EarthGlobe3D({
  selectedRegion,
  onSelectRegion,
  reducedMotion = false,
}: EarthGlobe3DProps) {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const selectedRegionRef = useRef<RegionKey>(selectedRegion);
  const userInteractedRef = useRef(false);
  const [webglUnavailable, setWebglUnavailable] = useState(() => !hasWebGLSupport());

  useEffect(() => {
    selectedRegionRef.current = selectedRegion;
    userInteractedRef.current = false;
  }, [selectedRegion]);

  useEffect(() => {
    const container = mountRef.current;
    if (!container || webglUnavailable) return;

    let renderer: THREE.WebGLRenderer;
    const isSoftwareGl = detectSoftwareWebGL();
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: !isSoftwareGl,
        alpha: true,
        powerPreference: "high-performance",
      });
    } catch {
      queueMicrotask(() => setWebglUnavailable(true));
      return;
    }

    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.12;
    renderer.setPixelRatio(
      isSoftwareGl ? 1 : Math.min(window.devicePixelRatio || 1, 2),
    );
    renderer.setClearColor(0x000000, 0);

    const width = Math.max(container.clientWidth, 240);
    const height = Math.max(container.clientHeight, 240);
    renderer.setSize(width, height);
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();

    const pmremGenerator = new THREE.PMREMGenerator(renderer);
    const envTarget = pmremGenerator.fromScene(new RoomEnvironment(), 0.04);
    scene.environment = envTarget.texture;
    pmremGenerator.dispose();

    const camera = new THREE.PerspectiveCamera(40, width / height, 0.1, 100);
    const initialTarget = latLonToVector3(36.5, 36.5, 5.65);
    camera.position.copy(initialTarget);
    camera.lookAt(0, 0, 0);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enablePan = false;
    controls.enableDamping = !isSoftwareGl;
    controls.dampingFactor = 0.06;
    controls.minDistance = 2.75;
    controls.maxDistance = 6.6;
    controls.autoRotate = false;

    const handleControlStart = () => {
      userInteractedRef.current = true;
    };
    controls.addEventListener("start", handleControlStart);

    const keyLight = new THREE.DirectionalLight(0xfff4e0, 2.2);
    keyLight.position.set(4.8, 3.6, 4.2);
    scene.add(keyLight);

    const hemiLight = new THREE.HemisphereLight(0x6ec6f5, 0x0b1a2e, 1.05);
    scene.add(hemiLight);

    const rimLight = new THREE.DirectionalLight(0x22d3ee, 1.15);
    rimLight.position.set(-5, 2.2, -3.5);
    scene.add(rimLight);

    const geometries: THREE.BufferGeometry[] = [];
    const materials: THREE.Material[] = [];
    const textures: THREE.Texture[] = [];

    const earthTex = createProceduralEarthTexture();
    earthTex.anisotropy = renderer.capabilities.getMaxAnisotropy();
    textures.push(earthTex);

    const earthGeo = new THREE.SphereGeometry(GLOBE_RADIUS, 64, 48);
    const earthMat = new THREE.MeshStandardMaterial({
      map: earthTex,
      roughness: 0.72,
      metalness: 0.18,
    });
    scene.add(new THREE.Mesh(earthGeo, earthMat));
    geometries.push(earthGeo);
    materials.push(earthMat);

    const atmoGeo = new THREE.SphereGeometry(GLOBE_RADIUS * 1.06, 48, 36);
    const atmoMat = new THREE.MeshBasicMaterial({
      color: 0x22d3ee,
      transparent: true,
      opacity: 0.08,
      side: THREE.BackSide,
      depthWrite: false,
    });
    scene.add(new THREE.Mesh(atmoGeo, atmoMat));
    geometries.push(atmoGeo);
    materials.push(atmoMat);

    const orbitRingGeo = new THREE.TorusGeometry(GLOBE_RADIUS * 1.18, 0.005, 8, 96);
    const orbitRingMat = new THREE.MeshBasicMaterial({
      color: 0x38bdf8,
      transparent: true,
      opacity: 0.22,
    });
    const orbitRing = new THREE.Mesh(orbitRingGeo, orbitRingMat);
    orbitRing.rotation.x = Math.PI * 0.42;
    orbitRing.rotation.y = 0.25;
    scene.add(orbitRing);
    geometries.push(orbitRingGeo);
    materials.push(orbitRingMat);

    const regionColors: Record<string, number> = {
      antakya: 0x22d3ee,
      jindires: 0x2dd4bf,
      nurdagi: 0xf59e0b,
    };

    const pinBaseGeo = new THREE.CylinderGeometry(0.022, 0.036, 0.018, 16);
    const pinStemGeo = new THREE.CylinderGeometry(0.006, 0.009, 0.16, 10);
    const pinHeadGeo = new THREE.SphereGeometry(0.024, 16, 16);
    geometries.push(pinBaseGeo, pinStemGeo, pinHeadGeo);

    const markerGroups: Record<string, THREE.Group> = {};
    Object.values(VERIFIED_REGIONS).forEach((meta) => {
      const group = new THREE.Group();
      const pos = latLonToVector3(meta.centroidLat, meta.centroidLon, GLOBE_RADIUS);
      group.position.copy(pos);
      const normal = pos.clone().normalize();
      group.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), normal);

      const accent = regionColors[meta.region] ?? 0x22d3ee;
      const baseMat = new THREE.MeshStandardMaterial({
        color: accent,
        roughness: 0.35,
        metalness: 0.6,
        emissive: accent,
        emissiveIntensity: 0.35,
      });
      const stemMat = new THREE.MeshStandardMaterial({
        color: 0xe2e8f0,
        roughness: 0.3,
        metalness: 0.85,
      });
      const headMat = new THREE.MeshStandardMaterial({
        color: accent,
        roughness: 0.2,
        metalness: 0.4,
        emissive: accent,
        emissiveIntensity: 0.75,
      });
      materials.push(baseMat, stemMat, headMat);

      const base = new THREE.Mesh(pinBaseGeo, baseMat);
      base.position.y = 0.008;
      const stem = new THREE.Mesh(pinStemGeo, stemMat);
      stem.position.y = 0.085;
      const head = new THREE.Mesh(pinHeadGeo, headMat);
      head.position.y = 0.17;

      group.add(base, stem, head);
      scene.add(group);
      markerGroups[meta.region] = group;
    });

    const waveRingGeo = new THREE.RingGeometry(0.06, 0.072, 48);
    geometries.push(waveRingGeo);
    const sectorPos = latLonToVector3(36.5, 36.55, GLOBE_RADIUS + 0.012);
    const sectorNormal = sectorPos.clone().normalize();
    const waveRings: { mesh: THREE.Mesh; mat: THREE.MeshBasicMaterial; phase: number }[] = [];

    for (let i = 0; i < 3; i++) {
      const mat = new THREE.MeshBasicMaterial({
        color: 0x22d3ee,
        transparent: true,
        opacity: 0.45,
        side: THREE.DoubleSide,
        depthWrite: false,
      });
      materials.push(mat);
      const mesh = new THREE.Mesh(waveRingGeo, mat);
      mesh.position.copy(sectorPos);
      mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), sectorNormal);
      scene.add(mesh);
      waveRings.push({ mesh, mat, phase: i / 3 });
    }

    const starCount = 180;
    const starPositions = new Float32Array(starCount * 3);
    for (let i = 0; i < starCount; i++) {
      const r = 10 + (i % 7) * 1.4;
      const u = ((i * 73) % 360) * (Math.PI / 180);
      const v = Math.acos(1 - 2 * (((i * 29) % 100) / 100));
      starPositions[i * 3] = r * Math.sin(v) * Math.cos(u);
      starPositions[i * 3 + 1] = r * Math.cos(v);
      starPositions[i * 3 + 2] = r * Math.sin(v) * Math.sin(u);
    }
    const starGeo = new THREE.BufferGeometry();
    starGeo.setAttribute("position", new THREE.BufferAttribute(starPositions, 3));
    const starMat = new THREE.PointsMaterial({
      color: 0x94a3b8,
      size: 0.045,
      transparent: true,
      opacity: 0.55,
    });
    scene.add(new THREE.Points(starGeo, starMat));
    geometries.push(starGeo);
    materials.push(starMat);

    const resizeObserver = new ResizeObserver(() => {
      if (!container) return;
      const w = Math.max(container.clientWidth, 240);
      const h = Math.max(container.clientHeight, 240);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    });
    resizeObserver.observe(container);

    let disposed = false;
    let frameId = 0;
    let lastTime = performance.now();
    let elapsed = 0;

    function afterDraw(cb: () => void) {
      const gl = renderer.getContext() as WebGL2RenderingContext;
      const sync = gl.fenceSync?.(gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
      gl.flush();
      const poll = () => {
        if (disposed) return;
        const state = sync ? gl.getSyncParameter(sync, gl.SYNC_STATUS) : gl.ALREADY_SIGNALED;
        if (state === gl.UNSIGNALED) {
          frameId = window.setTimeout(poll, 8);
        } else {
          if (sync) gl.deleteSync(sync);
          frameId = window.setTimeout(cb, 80);
        }
      };
      frameId = window.setTimeout(poll, 8);
    }

    const tick = (now = performance.now()) => {
      if (disposed) return;
      const dt = Math.min((now - lastTime) / 1000, 0.1);
      lastTime = now;
      if (!reducedMotion) {
        elapsed += dt;
      }

      if (!userInteractedRef.current) {
        const key = selectedRegionRef.current;
        if (key === "overview") {
          latLonToVector3(36.5, 36.5, 5.65, _targetCam);
        } else {
          const meta = VERIFIED_REGIONS[key];
          if (meta) {
            latLonToVector3(meta.centroidLat, meta.centroidLon, 3.2, _targetCam);
          }
        }
        const dampLambda = reducedMotion ? 20 : 3.4;
        camera.position.x = THREE.MathUtils.damp(camera.position.x, _targetCam.x, dampLambda, dt);
        camera.position.y = THREE.MathUtils.damp(camera.position.y, _targetCam.y, dampLambda, dt);
        camera.position.z = THREE.MathUtils.damp(camera.position.z, _targetCam.z, dampLambda, dt);
        _tempVec.copy(camera.position).normalize().multiplyScalar(THREE.MathUtils.clamp(camera.position.length(), 2.8, 6.4));
        camera.position.copy(_tempVec);
      }

      waveRings.forEach((ring) => {
        const cycle = (elapsed * 0.28 + ring.phase) % 1;
        const scale = 1 + cycle * 4.4;
        ring.mesh.scale.set(scale, scale, 1);
        ring.mat.opacity = reducedMotion ? 0.22 : (1 - cycle) * 0.42;
      });

      Object.entries(markerGroups).forEach(([regionKey, grp]) => {
        const active = selectedRegionRef.current === regionKey;
        const s = active ? 1.28 : 1.0;
        grp.scale.set(s, s, s);
      });

      controls.update();
      renderer.render(scene, camera);

      if (reducedMotion) return;
      if (isSoftwareGl) {
        afterDraw(() => tick(performance.now()));
      } else {
        frameId = requestAnimationFrame(tick);
      }
    };

    if (reducedMotion) {
      renderer.render(scene, camera);
    } else {
      tick(performance.now());
    }

    return () => {
      disposed = true;
      cancelAnimationFrame(frameId);
      clearTimeout(frameId);
      resizeObserver.disconnect();
      controls.removeEventListener("start", handleControlStart);
      controls.dispose();
      geometries.forEach((g) => g.dispose());
      materials.forEach((m) => m.dispose());
      textures.forEach((t) => t.dispose());
      envTarget.dispose();
      renderer.dispose();
    };
  }, [reducedMotion, webglUnavailable]);

  const buttons: { id: RegionKey; label: string }[] = [
    { id: "overview", label: "Sector" },
    { id: "antakya", label: "Antakya" },
    { id: "jindires", label: "Jindires" },
    { id: "nurdagi", label: "Nurdagi" },
  ];

  return (
    <div className="st-globe-frame" data-testid="earth-globe-3d">
      <div className="st-globe-badge">
        {selectedRegion === "overview"
          ? "36.18°N–37.19°N · ILLUSTRATIVE WAVE OVERLAY"
          : `${VERIFIED_REGIONS[selectedRegion].centroidLat.toFixed(4)}°N, ${VERIFIED_REGIONS[selectedRegion].centroidLon.toFixed(4)}°E · EPSG:4326`}
      </div>

      {webglUnavailable ? (
        <div className="st-globe-fallback">
          <Globe2 size={42} strokeWidth={1.3} aria-hidden="true" />
          <strong style={{ color: "#edf4fa" }}>3D WebGL unavailable</strong>
          <span style={{ fontSize: "0.82rem", maxWidth: "34ch" }}>
            Interactive Earth projection requires WebGL. Use the Spatial Explorer
            or module navigation to inspect Antakya, Jindires, and Nurdagi.
          </span>
        </div>
      ) : (
        <div
          ref={mountRef}
          className="st-globe-mount"
          aria-label="Interactive 3D Earth showing SeismoTwin study regions"
        />
      )}

      <div className="st-globe-dock" role="group" aria-label="Focus 3D globe camera on study region">
        {buttons.map((btn) => (
          <button
            key={btn.id}
            type="button"
            className={selectedRegion === btn.id ? "active" : ""}
            aria-pressed={selectedRegion === btn.id}
            onClick={() => onSelectRegion(btn.id)}
          >
            {btn.label}
          </button>
        ))}
      </div>
    </div>
  );
}

export default EarthGlobe3D;
