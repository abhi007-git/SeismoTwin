import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import {
  Camera,
  ChevronDown,
  ChevronUp,
  Pause,
  Play,
  RotateCcw,
} from "lucide-react";
import type { ThemeMode } from "../../types/dashboard";
import { exportCanvasPng } from "../../utils/exports";

export type DamageClassLevel = 1 | 2 | 3 | 4;

export interface BuildingTwin3DProps {
  buildingLabel: string;
  floors: number;
  widthM: number;
  depthM: number;
  damageLevel: DamageClassLevel;
  onChangeDamageLevel?: (level: DamageClassLevel) => void;
  theme: ThemeMode;
  isEstimatedGeometry?: boolean;
  reducedMotion?: boolean;
}

const DAMAGE_COLORS: Record<DamageClassLevel, { hex: number; label: string; css: string }> = {
  1: { hex: 0x22d3ee, label: "Class 1 · Intact / Minor", css: "#22d3ee" },
  2: { hex: 0xf59e0b, label: "Class 2 · Moderate", css: "#f59e0b" },
  3: { hex: 0xfb923c, label: "Class 3 · Severe", css: "#fb923c" },
  4: { hex: 0xf43f5e, label: "Class 4 · Collapse Risk", css: "#f43f5e" },
};

function detectSoftwareWebGL(): boolean {
  try {
    const probe = document.createElement("canvas");
    const gl = probe.getContext("webgl2") || probe.getContext("webgl");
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

function createConcreteTexture(isDark: boolean): THREE.CanvasTexture {
  const size = 256;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.fillStyle = isDark ? "#2f3d50" : "#cdd6e0";
    ctx.fillRect(0, 0, size, size);
    // Subtle architectural panel grid and mineral grain
    ctx.strokeStyle = isDark ? "rgba(15, 23, 42, 0.35)" : "rgba(71, 85, 105, 0.22)";
    ctx.lineWidth = 1;
    for (let i = 0; i < size; i += 32) {
      ctx.beginPath();
      ctx.moveTo(i, 0);
      ctx.lineTo(i, size);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, i);
      ctx.lineTo(size, i);
      ctx.stroke();
    }
    for (let i = 0; i < 650; i++) {
      const x = (i * 73) % size;
      const y = (i * 139) % size;
      const a = 0.04 + ((i * 19) % 10) * 0.008;
      ctx.fillStyle = i % 2 === 0 ? `rgba(255,255,255,${a})` : `rgba(0,0,0,${a})`;
      ctx.fillRect(x, y, 2, 2);
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  return tex;
}

export function BuildingTwin3D({
  buildingLabel,
  floors,
  widthM,
  depthM,
  damageLevel,
  onChangeDamageLevel,
  theme,
  isEstimatedGeometry = true,
  reducedMotion = false,
}: BuildingTwin3DProps) {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const requestRenderRef = useRef<(() => void) | null>(null);
  const resetCameraRef = useRef<(() => void) | null>(null);

  const [webglUnavailable, setWebglUnavailable] = useState(() => !hasWebGLSupport());
  const [dockOpen, setDockOpen] = useState(true);
  const [showWireframe, setShowWireframe] = useState(false);
  const [animPlaying, setAnimPlaying] = useState(false);
  const [damageProgress, setDamageProgress] = useState(0);

  const animPlayingRef = useRef(animPlaying);
  const damageProgressRef = useRef(damageProgress);
  const damageLevelRef = useRef<DamageClassLevel>(damageLevel);
  const showWireframeRef = useRef(showWireframe);

  useEffect(() => {
    animPlayingRef.current = animPlaying;
    requestRenderRef.current?.();
  }, [animPlaying]);

  useEffect(() => {
    damageProgressRef.current = damageProgress;
    requestRenderRef.current?.();
  }, [damageProgress]);

  useEffect(() => {
    damageLevelRef.current = damageLevel;
    requestRenderRef.current?.();
  }, [damageLevel]);

  useEffect(() => {
    showWireframeRef.current = showWireframe;
    requestRenderRef.current?.();
  }, [showWireframe]);

  useEffect(() => {
    const container = mountRef.current;
    if (!container || webglUnavailable) return;

    const isDark = theme === "dark";
    const isSoftwareGl = detectSoftwareWebGL();

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: !isSoftwareGl,
        alpha: false,
        preserveDrawingBuffer: true,
        powerPreference: "high-performance",
      });
    } catch {
      queueMicrotask(() => setWebglUnavailable(true));
      return;
    }

    canvasRef.current = renderer.domElement;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = isDark ? 1.12 : 1.05;
    renderer.setPixelRatio(
      isSoftwareGl ? 1 : Math.min(window.devicePixelRatio || 1, 2),
    );
    renderer.shadowMap.enabled = !isSoftwareGl;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;

    const bgHex = isDark ? 0x060d18 : 0xdfe8f2;
    renderer.setClearColor(bgHex, 1);

    const width = Math.max(container.clientWidth, 260);
    const height = Math.max(container.clientHeight, 260);
    renderer.setSize(width, height);
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(bgHex);
    scene.fog = new THREE.Fog(bgHex, 24, 64);

    const pmremGenerator = new THREE.PMREMGenerator(renderer);
    const envTarget = pmremGenerator.fromScene(new RoomEnvironment(), 0.04);
    scene.environment = envTarget.texture;
    pmremGenerator.dispose();

    // Scale building to comfortable scene units (1 unit ≈ 2.2m)
    const clampedFloors = Math.max(2, Math.min(12, Math.round(floors)));
    const bw = THREE.MathUtils.clamp(widthM / 2.2, 3.6, 8.2);
    const bd = THREE.MathUtils.clamp(depthM / 2.2, 3.2, 7.2);
    const floorH = 1.12;
    const totalH = clampedFloors * floorH;

    const camera = new THREE.PerspectiveCamera(38, width / height, 0.1, 140);
    const defaultCamPos = new THREE.Vector3(bw * 1.95, totalH * 0.92 + 3.8, bd * 2.45);
    const defaultTarget = new THREE.Vector3(0, totalH * 0.44, 0);
    camera.position.copy(defaultCamPos);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.target.copy(defaultTarget);
    controls.enableDamping = !isSoftwareGl;
    controls.dampingFactor = 0.07;
    controls.maxPolarAngle = Math.PI * 0.485;
    controls.minDistance = 6.5;
    controls.maxDistance = 38;
    controls.update();

    resetCameraRef.current = () => {
      camera.position.copy(defaultCamPos);
      controls.target.copy(defaultTarget);
      controls.update();
      requestRenderRef.current?.();
    };

    // Lighting rig: warm directional key + cool sky hemisphere + subtle rim
    const hemiLight = new THREE.HemisphereLight(
      isDark ? 0x9ac8f0 : 0xffffff,
      isDark ? 0x0b1628 : 0x8ea0b2,
      isDark ? 0.95 : 1.15,
    );
    scene.add(hemiLight);

    const keyLight = new THREE.DirectionalLight(0xfff1dc, isDark ? 2.1 : 1.85);
    keyLight.position.set(14, 20, 12);
    if (!isSoftwareGl) {
      keyLight.castShadow = true;
      keyLight.shadow.mapSize.set(1024, 1024);
      keyLight.shadow.camera.near = 2;
      keyLight.shadow.camera.far = 55;
      keyLight.shadow.camera.left = -14;
      keyLight.shadow.camera.right = 14;
      keyLight.shadow.camera.top = 18;
      keyLight.shadow.camera.bottom = -10;
      keyLight.shadow.bias = -0.0005;
    }
    scene.add(keyLight);

    const rimLight = new THREE.DirectionalLight(isDark ? 0x22d3ee : 0x0ea5e9, 0.72);
    rimLight.position.set(-14, 10, -10);
    scene.add(rimLight);

    const geometries: THREE.BufferGeometry[] = [];
    const materials: THREE.Material[] = [];
    const textures: THREE.Texture[] = [];

    const concreteTex = createConcreteTexture(isDark);
    concreteTex.anisotropy = renderer.capabilities.getMaxAnisotropy();
    textures.push(concreteTex);

    // Ground site plane & subtle architectural grid
    const groundGeo = new THREE.CylinderGeometry(18, 18, 0.16, 48);
    const groundMat = new THREE.MeshStandardMaterial({
      color: isDark ? 0x0b1526 : 0xd0dce8,
      roughness: 0.92,
      metalness: 0.05,
    });
    const groundMesh = new THREE.Mesh(groundGeo, groundMat);
    groundMesh.position.y = -0.08;
    groundMesh.receiveShadow = true;
    scene.add(groundMesh);
    geometries.push(groundGeo);
    materials.push(groundMat);

    const grid = new THREE.GridHelper(
      28,
      28,
      isDark ? 0x1e3a5f : 0x94a3b8,
      isDark ? 0x102238 : 0xb8c7d9,
    );
    grid.position.y = 0.01;
    scene.add(grid);
    geometries.push(grid.geometry);
    if (Array.isArray(grid.material)) materials.push(...grid.material);
    else materials.push(grid.material);

    // Surrounding context ghost buildings (clearly recessed, matte silhouettes)
    const ghostMat = new THREE.MeshStandardMaterial({
      color: isDark ? 0x122238 : 0xb6c5d6,
      roughness: 0.9,
      metalness: 0.05,
      transparent: true,
      opacity: isDark ? 0.42 : 0.48,
    });
    materials.push(ghostMat);
    const neighborSpecs: [number, number, number, number, number][] = [
      [-bw * 1.45, -bd * 0.9, 3.6, 3.2, totalH * 0.56],
      [bw * 1.55, -bd * 0.5, 3.2, 4.1, totalH * 0.42],
      [-bw * 1.25, bd * 1.25, 4.2, 2.8, totalH * 0.34],
      [bw * 1.35, bd * 1.15, 2.8, 3.0, totalH * 0.62],
    ];
    neighborSpecs.forEach(([nx, nz, nw, nd, nh]) => {
      const geo = new THREE.BoxGeometry(nw, nh, nd);
      const mesh = new THREE.Mesh(geo, ghostMat);
      mesh.position.set(nx, nh / 2, nz);
      scene.add(mesh);
      geometries.push(geo);
    });

    // Composite hero building root group (allows controlled illustrative drift/tilt)
    const buildingGroup = new THREE.Group();
    scene.add(buildingGroup);

    const concreteMat = new THREE.MeshStandardMaterial({
      map: concreteTex,
      color: isDark ? 0x627792 : 0xe2e8f0,
      roughness: 0.78,
      metalness: 0.08,
    });
    const slabMat = new THREE.MeshStandardMaterial({
      color: isDark ? 0x7b93b0 : 0xcbd5e1,
      roughness: 0.62,
      metalness: 0.14,
    });
    const columnMat = new THREE.MeshStandardMaterial({
      color: isDark ? 0x94a8c0 : 0x94a3b8,
      roughness: 0.55,
      metalness: 0.25,
    });
    const glassMat = new THREE.MeshStandardMaterial({
      color: isDark ? 0x0f2b42 : 0x3b6a8c,
      roughness: 0.18,
      metalness: 0.72,
      emissive: 0x082f49,
      emissiveIntensity: isDark ? 0.22 : 0.05,
    });
    const coreMat = new THREE.MeshStandardMaterial({
      color: isDark ? 0x26384d : 0x9aa8b8,
      roughness: 0.8,
      metalness: 0.12,
    });
    const accentBandMat = new THREE.MeshStandardMaterial({
      color: DAMAGE_COLORS[damageLevel].hex,
      emissive: DAMAGE_COLORS[damageLevel].hex,
      emissiveIntensity: 0.38,
      roughness: 0.35,
      metalness: 0.35,
    });
    materials.push(concreteMat, slabMat, columnMat, glassMat, coreMat, accentBandMat);

    const wireMaterials: THREE.Material[] = [concreteMat, slabMat, columnMat, coreMat];

    // Foundation plinth
    const plinthGeo = new THREE.BoxGeometry(bw + 0.5, 0.32, bd + 0.5);
    const plinthMesh = new THREE.Mesh(plinthGeo, slabMat);
    plinthMesh.position.y = 0.16;
    plinthMesh.castShadow = true;
    plinthMesh.receiveShadow = true;
    buildingGroup.add(plinthMesh);
    geometries.push(plinthGeo);

    // Status accent collar around plinth
    const collarGeo = new THREE.BoxGeometry(bw + 0.58, 0.08, bd + 0.58);
    const collarMesh = new THREE.Mesh(collarGeo, accentBandMat);
    collarMesh.position.y = 0.34;
    buildingGroup.add(collarMesh);
    geometries.push(collarGeo);

    // Structural floor plates + core + recessed window bays
    const slabGeo = new THREE.BoxGeometry(bw + 0.18, 0.18, bd + 0.18);
    const coreGeo = new THREE.BoxGeometry(bw * 0.86, floorH - 0.18, bd * 0.86);
    const winFBGeo = new THREE.BoxGeometry(bw * 0.88, floorH * 0.52, bd * 0.9);
    const winLRGeo = new THREE.BoxGeometry(bw * 0.9, floorH * 0.52, bd * 0.88);
    geometries.push(slabGeo, coreGeo, winFBGeo, winLRGeo);

    const storyGroups: THREE.Group[] = [];
    for (let f = 0; f < clampedFloors; f++) {
      const sg = new THREE.Group();
      const baseY = 0.32 + f * floorH;
      sg.position.y = baseY;

      const core = new THREE.Mesh(coreGeo, concreteMat);
      core.position.y = (floorH - 0.18) / 2;
      core.castShadow = true;
      core.receiveShadow = true;
      sg.add(core);

      const winFB = new THREE.Mesh(winFBGeo, glassMat);
      winFB.position.y = floorH * 0.45;
      sg.add(winFB);

      const winLR = new THREE.Mesh(winLRGeo, glassMat);
      winLR.position.y = floorH * 0.45;
      sg.add(winLR);

      const slab = new THREE.Mesh(slabGeo, slabMat);
      slab.position.y = floorH - 0.09;
      slab.castShadow = true;
      slab.receiveShadow = true;
      sg.add(slab);

      buildingGroup.add(sg);
      storyGroups.push(sg);
    }

    // Perimeter reinforced-concrete columns (corners + mid-span)
    const colGeo = new THREE.BoxGeometry(0.28, totalH, 0.28);
    geometries.push(colGeo);
    const xCols = [-bw / 2, 0, bw / 2];
    const zCols = [-bd / 2, 0, bd / 2];
    xCols.forEach((cx) => {
      zCols.forEach((cz) => {
        if (cx === 0 && cz === 0) return;
        const col = new THREE.Mesh(colGeo, columnMat);
        col.position.set(cx, 0.32 + totalH / 2, cz);
        col.castShadow = true;
        buildingGroup.add(col);
      });
    });

    // Roof parapet + stair/mechanical penthouse
    const parapetH = 0.42;
    const roofY = 0.32 + totalH;
    const pFBGeo = new THREE.BoxGeometry(bw + 0.18, parapetH, 0.18);
    const pLRGeo = new THREE.BoxGeometry(0.18, parapetH, bd + 0.18);
    geometries.push(pFBGeo, pLRGeo);

    const pFront = new THREE.Mesh(pFBGeo, slabMat);
    pFront.position.set(0, roofY + parapetH / 2, bd / 2);
    const pBack = new THREE.Mesh(pFBGeo, slabMat);
    pBack.position.set(0, roofY + parapetH / 2, -bd / 2);
    const pLeft = new THREE.Mesh(pLRGeo, slabMat);
    pLeft.position.set(-bw / 2, roofY + parapetH / 2, 0);
    const pRight = new THREE.Mesh(pLRGeo, slabMat);
    pRight.position.set(bw / 2, roofY + parapetH / 2, 0);
    buildingGroup.add(pFront, pBack, pLeft, pRight);

    const stairGeo = new THREE.BoxGeometry(bw * 0.34, 1.05, bd * 0.36);
    const stairMesh = new THREE.Mesh(stairGeo, coreMat);
    stairMesh.position.set(-bw * 0.18, roofY + 0.525, -bd * 0.12);
    stairMesh.castShadow = true;
    buildingGroup.add(stairMesh);
    geometries.push(stairGeo);

    // Subtle elevation crack overlays (visible during damage animation / severe state)
    const crackMat = new THREE.LineBasicMaterial({
      color: 0xf43f5e,
      transparent: true,
      opacity: 0,
    });
    materials.push(crackMat);
    const crackPoints = [
      new THREE.Vector3(-bw * 0.35, 0.5, bd / 2 + 0.12),
      new THREE.Vector3(-bw * 0.12, totalH * 0.28, bd / 2 + 0.12),
      new THREE.Vector3(bw * 0.05, totalH * 0.48, bd / 2 + 0.12),
      new THREE.Vector3(bw * 0.22, totalH * 0.72, bd / 2 + 0.12),
    ];
    const crackGeo = new THREE.BufferGeometry().setFromPoints(crackPoints);
    const crackLine = new THREE.Line(crackGeo, crackMat);
    buildingGroup.add(crackLine);
    geometries.push(crackGeo);

    const crackPointsB = [
      new THREE.Vector3(bw * 0.36, 0.65, bd / 2 + 0.12),
      new THREE.Vector3(bw * 0.14, totalH * 0.32, bd / 2 + 0.12),
      new THREE.Vector3(-bw * 0.18, totalH * 0.64, bd / 2 + 0.12),
    ];
    const crackGeoB = new THREE.BufferGeometry().setFromPoints(crackPointsB);
    const crackLineB = new THREE.Line(crackGeoB, crackMat);
    buildingGroup.add(crackLineB);
    geometries.push(crackGeoB);

    // Illustrative dust/debris particle cloud (visible only when damage progress > 0)
    const particleCount = 120;
    const basePositions = new Float32Array(particleCount * 3);
    const particlePositions = new Float32Array(particleCount * 3);
    for (let i = 0; i < particleCount; i++) {
      const ang = ((i * 53) % 360) * (Math.PI / 180);
      const rad = (bw * 0.52) + ((i * 17) % 10) * 0.18;
      const py = 0.2 + ((i * 29) % 100) / 100 * (totalH * 0.85);
      basePositions[i * 3] = Math.cos(ang) * rad;
      basePositions[i * 3 + 1] = py;
      basePositions[i * 3 + 2] = Math.sin(ang) * rad;
      particlePositions[i * 3] = basePositions[i * 3];
      particlePositions[i * 3 + 1] = py;
      particlePositions[i * 3 + 2] = basePositions[i * 3 + 2];
    }
    const dustGeo = new THREE.BufferGeometry();
    dustGeo.setAttribute("position", new THREE.BufferAttribute(particlePositions, 3));
    const dustMat = new THREE.PointsMaterial({
      color: isDark ? 0xdbeafe : 0x64748b,
      size: 0.18,
      transparent: true,
      opacity: 0,
      depthWrite: false,
    });
    const dustPoints = new THREE.Points(dustGeo, dustMat);
    scene.add(dustPoints);
    geometries.push(dustGeo);
    materials.push(dustMat);

    // Apply visual state (damage severity + illustrative progression)
    function applyVisualState(p: number, level: DamageClassLevel, wire: boolean) {
      const colorInfo = DAMAGE_COLORS[level];
      accentBandMat.color.setHex(colorInfo.hex);
      accentBandMat.emissive.setHex(colorInfo.hex);
      accentBandMat.emissiveIntensity = 0.35 + p * 0.5;

      wireMaterials.forEach((m) => {
        if ("wireframe" in m) {
          (m as THREE.MeshStandardMaterial).wireframe = wire;
        }
      });

      const severityScale = (level - 1) / 3; // 0..1
      const effectiveP = p * (0.25 + severityScale * 0.75);

      // Subtle illustrative drift & tilt (never real FEA simulation)
      buildingGroup.rotation.z = -effectiveP * 0.12 * severityScale;
      buildingGroup.rotation.x = effectiveP * 0.04 * severityScale;
      buildingGroup.position.y = -effectiveP * 0.42 * severityScale;

      storyGroups.forEach((sg, idx) => {
        const storyFactor = (idx + 1) / storyGroups.length;
        sg.position.x = Math.sin(effectiveP * Math.PI) * 0.18 * storyFactor * severityScale;
      });

      crackMat.opacity = Math.min(0.92, effectiveP * 1.15);
      crackMat.color.setHex(colorInfo.hex);

      dustMat.opacity = effectiveP * 0.55;
      const posAttr = dustGeo.getAttribute("position") as THREE.BufferAttribute;
      for (let i = 0; i < particleCount; i++) {
        const bx = basePositions[i * 3];
        const by = basePositions[i * 3 + 1];
        const bz = basePositions[i * 3 + 2];
        const spread = 1 + effectiveP * 0.65;
        const drop = Math.max(0.12, by - effectiveP * (0.35 + (i % 5) * 0.25));
        posAttr.setXYZ(i, bx * spread, drop, bz * spread);
      }
      posAttr.needsUpdate = true;
    }

    let disposed = false;
    let rafId = 0;
    let timerId = 0;
    let dirty = true;
    let lastTime = performance.now();

    function renderOnce() {
      if (disposed) return;
      applyVisualState(
        damageProgressRef.current,
        damageLevelRef.current,
        showWireframeRef.current,
      );
      controls.update();
      renderer.render(scene, camera);
      dirty = false;
    }

    function afterDraw(cb: () => void) {
      const gl = renderer.getContext() as WebGL2RenderingContext;
      const sync = gl.fenceSync?.(gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
      gl.flush();
      const poll = () => {
        if (disposed) return;
        const state = sync ? gl.getSyncParameter(sync, gl.SYNC_STATUS) : gl.ALREADY_SIGNALED;
        if (state === gl.UNSIGNALED) {
          timerId = window.setTimeout(poll, 8);
        } else {
          if (sync) gl.deleteSync(sync);
          timerId = window.setTimeout(cb, 80);
        }
      };
      timerId = window.setTimeout(poll, 8);
    }

    function scheduleTick() {
      if (disposed) return;
      if (animPlayingRef.current && !reducedMotion) {
        if (isSoftwareGl) {
          afterDraw(tick);
        } else {
          rafId = requestAnimationFrame(tick);
        }
      }
    }

    function tick() {
      if (disposed) return;
      const now = performance.now();
      const dt = Math.min((now - lastTime) / 1000, 0.1);
      lastTime = now;

      if (animPlayingRef.current && !reducedMotion) {
        const nextP = (damageProgressRef.current + dt * 0.28) % 1;
        damageProgressRef.current = nextP;
        setDamageProgress(nextP);
      }

      renderOnce();
      scheduleTick();
    }

    const requestRender = () => {
      if (disposed) return;
      if (animPlayingRef.current && !reducedMotion) {
        if (!rafId && !timerId) {
          lastTime = performance.now();
          scheduleTick();
        }
        return;
      }
      if (!dirty) {
        dirty = true;
        rafId = requestAnimationFrame(() => {
          rafId = 0;
          renderOnce();
        });
      }
    };

    requestRenderRef.current = requestRender;

    const handleControlChange = () => {
      if (!animPlayingRef.current) {
        renderOnce();
      }
    };
    controls.addEventListener("change", handleControlChange);

    const resizeObserver = new ResizeObserver(() => {
      if (disposed || !container) return;
      const w = Math.max(container.clientWidth, 260);
      const h = Math.max(container.clientHeight, 260);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
      renderOnce();
    });
    resizeObserver.observe(container);

    // Initial synchronous frame so canvas is crisp immediately
    renderOnce();

    return () => {
      disposed = true;
      requestRenderRef.current = null;
      resetCameraRef.current = null;
      cancelAnimationFrame(rafId);
      clearTimeout(timerId);
      resizeObserver.disconnect();
      controls.removeEventListener("change", handleControlChange);
      controls.dispose();
      geometries.forEach((g) => g.dispose());
      materials.forEach((m) => m.dispose());
      textures.forEach((t) => t.dispose());
      envTarget.dispose();
      renderer.dispose();
      canvasRef.current = null;
    };
  }, [floors, widthM, depthM, theme, reducedMotion, webglUnavailable, damageLevel]);

  const activeInfo = DAMAGE_COLORS[damageLevel];

  return (
    <div className="st-twin-stage" data-testid="building-twin-3d">
      <div className="st-twin-header">
        <div className="st-twin-caption-block">
          <strong>{buildingLabel}</strong>
          <span>
            {floors} FLOORS · {widthM.toFixed(0)}m × {depthM.toFixed(0)}m ·{" "}
            {isEstimatedGeometry ? "ESTIMATED GEOMETRY" : "MEASURED GEOMETRY"}
          </span>
        </div>
        <div
          className="st-twin-caption-block st-twin-caption-right"
          style={{ color: activeInfo.css }}
        >
          <strong>{activeInfo.label}</strong>
          <span>ILLUSTRATIVE VISUALIZATION · NOT FEA</span>
        </div>
      </div>

      {webglUnavailable ? (
        <div className="st-globe-fallback" style={{ flex: 1 }}>
          <strong>3D WebGL context unavailable</strong>
          <span style={{ fontSize: "0.82rem", maxWidth: "38ch" }}>
            Use the structural specification table alongside this viewport to
            review building features, predictions, and uncertainty.
          </span>
        </div>
      ) : (
        <div
          ref={mountRef}
          className="st-twin-canvas-wrap"
          aria-label={`Interactive 3D structural twin for ${buildingLabel}`}
        />
      )}

      <div className="st-twin-dock">
        <div className="st-twin-dock-bar">
          <div className="st-segmented" role="group" aria-label="Illustrative damage state">
            {([1, 2, 3, 4] as DamageClassLevel[]).map((lvl) => (
              <button
                key={lvl}
                type="button"
                className={damageLevel === lvl ? "active" : ""}
                onClick={() => onChangeDamageLevel?.(lvl)}
                aria-pressed={damageLevel === lvl}
              >
                Class {lvl}
              </button>
            ))}
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <button
              type="button"
              className="st-btn-ghost"
              style={{ minHeight: 30, padding: "0 10px", fontSize: "0.74rem" }}
              onClick={() => resetCameraRef.current?.()}
              title="Reset camera view"
            >
              <RotateCcw size={13} aria-hidden="true" />
              <span>Reset View</span>
            </button>
            <button
              type="button"
              className="st-btn-ghost"
              style={{ minHeight: 30, padding: "0 10px", fontSize: "0.74rem" }}
              onClick={() => exportCanvasPng(`${buildingLabel.replace(/\s+/g, "_")}_twin.png`, canvasRef.current)}
              title="Export PNG snapshot"
            >
              <Camera size={13} aria-hidden="true" />
              <span>PNG</span>
            </button>
            <button
              type="button"
              className="st-btn-ghost"
              style={{ minHeight: 30, padding: "0 8px" }}
              onClick={() => setDockOpen((prev) => !prev)}
              aria-expanded={dockOpen}
              aria-label={dockOpen ? "Collapse 3D controls" : "Expand 3D controls"}
            >
              {dockOpen ? <ChevronDown size={14} /> : <ChevronUp size={14} />}
            </button>
          </div>
        </div>

        {dockOpen && (
          <div className="st-twin-dock-controls">
            <button
              type="button"
              className={animPlaying ? "st-btn-primary" : "st-btn-ghost"}
              style={{ minHeight: 30, padding: "0 10px", fontSize: "0.74rem" }}
              onClick={() => setAnimPlaying((prev) => !prev)}
              disabled={reducedMotion}
              title={
                reducedMotion
                  ? "Animation paused due to reduced-motion preference"
                  : "Toggle illustrative damage-state animation"
              }
            >
              {animPlaying ? <Pause size={13} aria-hidden="true" /> : <Play size={13} aria-hidden="true" />}
              <span>{animPlaying ? "Pause Illustrative Mode" : "Play Illustrative Mode"}</span>
            </button>

            <label className="st-range-field">
              <span>Stage {Math.round(damageProgress * 100)}%</span>
              <input
                type="range"
                min={0}
                max={1}
                step={0.01}
                value={damageProgress}
                onChange={(e) => {
                  setAnimPlaying(false);
                  setDamageProgress(Number(e.target.value));
                }}
                aria-label="Illustrative damage progression stage"
              />
            </label>

            <label style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: "0.76rem", cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={showWireframe}
                onChange={(e) => setShowWireframe(e.target.checked)}
              />
              <span>Structural Wireframe</span>
            </label>
          </div>
        )}
      </div>
    </div>
  );
}

export default BuildingTwin3D;
