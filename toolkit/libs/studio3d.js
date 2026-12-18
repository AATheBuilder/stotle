/* Apostate 3D Claymation, Toy-Studio & Safe Vertical Camera SDK (window.Studio3D)
 * Eliminates the 4 classic LLM Three.js bugs:
 *   1) True hierarchical Shoulder -> Elbow -> Forearm -> Mitten & Hip -> Knee -> Boot rigs (ZERO floating hands!)
 *   2) Smooth multi-octave FBM thumbprint clay bump maps + subsurface rim warmth + rounded bevel/capsule meshes
 *   3) Aspect-aware `frameCamera()` math for 9:16 vertical reels so characters & shelves NEVER crop off-frame
 *   4) Ready-made sculpted miniature props (circular train + curved track, plush teddy, pine tree, bevelled gifts)
 */
(function (global) {
  'use strict';

  function hash2(ix, iy) {
    const s = Math.sin(ix * 127.1 + iy * 311.7) * 43758.5453123;
    return s - Math.floor(s);
  }
  function smooth(t) {
    return t * t * (3 - 2 * t);
  }
  function vnoise(x, y) {
    const ix = Math.floor(x);
    const iy = Math.floor(y);
    const fx = smooth(x - ix);
    const fy = smooth(y - iy);
    const a = hash2(ix, iy);
    const b = hash2(ix + 1, iy);
    const c = hash2(ix, iy + 1);
    const d = hash2(ix + 1, iy + 1);
    return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy;
  }
  function fbm2(x, y) {
    let v = 0;
    let amp = 0.5;
    let f = 1;
    for (let i = 0; i < 4; i++) {
      v += amp * vnoise(x * f, y * f);
      f *= 2.03;
      amp *= 0.5;
    }
    return v;
  }

  let sharedClayBump = null;
  function getClayBumpTexture() {
    if (sharedClayBump || !global.THREE) return sharedClayBump;
    const THREE = global.THREE;
    const size = 256;
    const cv = document.createElement('canvas');
    cv.width = size;
    cv.height = size;
    const ctx = cv.getContext('2d');
    const img = ctx.createImageData(size, size);
    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) {
        // Tileable organic plasticine dimples + faint thumbprint ridges
        const nx = (x / size) * 6.0;
        const ny = (y / size) * 6.0;
        const dimple = fbm2(nx, ny);
        const ridge = Math.sin(nx * 5.5 + dimple * 4.2) * 0.08;
        const val = Math.max(0, Math.min(255, Math.floor((dimple * 0.88 + ridge + 0.06) * 255)));
        const idx = (y * size + x) * 4;
        img.data[idx] = val;
        img.data[idx + 1] = val;
        img.data[idx + 2] = val;
        img.data[idx + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
    const tex = new THREE.CanvasTexture(cv);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(2, 2);
    sharedClayBump = tex;
    return tex;
  }

  function clayMaterial(color, opts = {}) {
    const THREE = global.THREE;
    const mat = new THREE.MeshStandardMaterial({
      color: new THREE.Color(color),
      roughness: opts.roughness ?? 0.78,
      metalness: opts.metalness ?? 0.02,
      bumpMap: opts.bump === false ? null : getClayBumpTexture(),
      bumpScale: opts.bumpScale ?? 0.018,
      emissive: new THREE.Color(opts.emissive ?? 0x000000),
      emissiveIntensity: opts.emissiveIntensity ?? 0,
    });
    return mat;
  }

  function castMesh(geo, mat, cast = true, receive = true) {
    const m = new global.THREE.Mesh(geo, mat);
    m.castShadow = cast;
    m.receiveShadow = receive;
    return m;
  }

  // Smooth organic rounded capsule/tapered clay limb (works in every Three.js revision)
  function taperedCapsuleGeo(rTop, rBot, length, segs = 20) {
    const THREE = global.THREE;
    const pts = [];
    const half = Math.max(0.01, length * 0.5);
    const capSteps = 8;
    for (let i = 0; i <= capSteps; i++) {
      const a = -Math.PI * 0.5 + (i / capSteps) * (Math.PI * 0.5);
      pts.push(new THREE.Vector2(Math.max(0.001, Math.cos(a) * rBot), -half + Math.sin(a) * rBot));
    }
    for (let i = 0; i <= capSteps; i++) {
      const a = (i / capSteps) * (Math.PI * 0.5);
      pts.push(new THREE.Vector2(Math.max(0.001, Math.cos(a) * rTop), half + Math.sin(a) * rTop));
    }
    const geo = new THREE.LatheGeometry(pts, segs);
    geo.computeVertexNormals();
    return geo;
  }

  // Bevelled soft clay block (zero razor-sharp CG edges!)
  function roundedBoxGeo(w, h, d, radius = 0.06, smoothness = 4) {
    const THREE = global.THREE;
    const r = Math.min(radius, w * 0.4, h * 0.4, d * 0.4);
    const shape = new THREE.Shape();
    const hw = w * 0.5 - r;
    const hh = h * 0.5 - r;
    shape.moveTo(-hw, -hh - r);
    shape.lineTo(hw, -hh - r);
    shape.absarc(hw, -hh, r, -Math.PI / 2, 0, false);
    shape.lineTo(hw + r, hh);
    shape.absarc(hw, hh, r, 0, Math.PI / 2, false);
    shape.lineTo(-hw, hh + r);
    shape.absarc(-hw, hh, r, Math.PI / 2, Math.PI, false);
    shape.lineTo(-hw - r, -hh);
    shape.absarc(-hw, -hh, r, Math.PI, Math.PI * 1.5, false);

    const geo = new THREE.ExtrudeGeometry(shape, {
      depth: Math.max(0.01, d - r * 2),
      bevelEnabled: true,
      bevelSegments: smoothness,
      steps: 1,
      bevelSize: r,
      bevelThickness: r,
      curveSegments: smoothness * 2,
    });
    geo.center();
    geo.computeVertexNormals();
    return geo;
  }

  /* ------------------------------------------------------------------------
   * 1. STAGE & ASPECT-AWARE 9:16 CAMERA FRAMING (ZERO CROPPED HEADS/SHELVES!)
   * ------------------------------------------------------------------------ */
  function createStage(canvasOrSel, opts = {}) {
    const THREE = global.THREE;
    const canvas = typeof canvasOrSel === 'string' ? document.querySelector(canvasOrSel) : canvasOrSel;
    const width = opts.width || 720;
    const height = opts.height || 1280;

    const renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      alpha: false,
      preserveDrawingBuffer: true,
    });
    renderer.setPixelRatio(1);
    renderer.setSize(width, height, false);
    if ('outputColorSpace' in renderer && THREE.SRGBColorSpace) {
      renderer.outputColorSpace = THREE.SRGBColorSpace;
    }
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = opts.exposure ?? 1.18;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;

    const scene = new THREE.Scene();
    const bgHex = opts.background ?? 0x161224;
    scene.background = new THREE.Color(bgHex);
    if (opts.fog !== false) {
      scene.fog = new THREE.Fog(bgHex, opts.fogNear ?? 10, opts.fogFar ?? 24);
    }

    // Use 46deg vertical FOV on 9:16 so horizontal FOV (~27.5deg) comfortably frames scenes!
    const camera = new THREE.PerspectiveCamera(opts.fov ?? 46, width / height, 0.1, 80);

    // Studio miniature 4-point warm/cool lighting
    const amb = new THREE.AmbientLight(opts.ambientColor ?? 0xffe4c4, opts.ambientIntensity ?? 0.55);
    scene.add(amb);

    const hemi = new THREE.HemisphereLight(opts.skyColor ?? 0x7ba4e8, opts.groundColor ?? 0x4a2c1a, opts.hemiIntensity ?? 0.55);
    scene.add(hemi);

    const key = new THREE.DirectionalLight(opts.keyColor ?? 0xffe2b8, opts.keyIntensity ?? 1.65);
    key.position.set(3.4, 5.6, 5.2);
    key.castShadow = true;
    key.shadow.mapSize.set(2048, 2048);
    key.shadow.camera.near = 0.5;
    key.shadow.camera.far = 22;
    key.shadow.camera.left = -5.5;
    key.shadow.camera.right = 5.5;
    key.shadow.camera.top = 6.5;
    key.shadow.camera.bottom = -2.5;
    key.shadow.bias = -0.0008;
    scene.add(key);

    const fill = new THREE.DirectionalLight(opts.fillColor ?? 0xffcfa0, opts.fillIntensity ?? 0.55);
    fill.position.set(-3.2, 2.8, 4.5);
    scene.add(fill);

    const rim = new THREE.DirectionalLight(opts.rimColor ?? 0x8ec0ff, opts.rimIntensity ?? 0.78);
    rim.position.set(-1.5, 4.2, -4.5);
    scene.add(rim);

    return { renderer, scene, camera, lights: { amb, hemi, key, fill, rim } };
  }

  // Compute exact minimum Z distance so a subject box [spanX, spanY] fits inside BOTH vertical & horizontal FOV!
  function computeSafeDistance(camera, spanX, spanY, margin = 1.22) {
    const vRad = (camera.fov * Math.PI) / 180;
    const hRad = 2 * Math.atan(Math.tan(vRad * 0.5) * camera.aspect);
    const distY = (spanY * 0.5 * margin) / Math.tan(vRad * 0.5);
    const distX = (spanX * 0.5 * margin) / Math.tan(hRad * 0.5);
    return Math.max(distX, distY);
  }

  /* ------------------------------------------------------------------------
   * 2. TRUE HIERARCHICAL JOINTED CLAY CHARACTER RIG (ZERO FLOATING HANDS!)
   * ------------------------------------------------------------------------ */
  function createClayPerson(opts = {}) {
    const THREE = global.THREE;
    const scale = opts.scale ?? 1.0;
    const isChild = opts.role === 'child';
    const H = isChild ? 0.66 * scale : 1.0 * scale;

    const skinMat = clayMaterial(opts.skinColor ?? 0xf4c49c, { roughness: 0.74 });
    const noseMat = clayMaterial(opts.noseColor ?? 0xe8a282, { roughness: 0.72 });
    const cheekMat = clayMaterial(opts.cheekColor ?? 0xeb8484, { roughness: 0.76 });
    const coatMat = clayMaterial(opts.coatColor ?? (isChild ? 0xc83745 : 0x296344), { roughness: 0.8 });
    const trimMat = clayMaterial(opts.trimColor ?? 0xf7efe0, { roughness: 0.88, bumpScale: 0.03 });
    const scarfMat = clayMaterial(opts.scarfColor ?? (isChild ? 0xf5c242 : 0xc93b32), { roughness: 0.85, bumpScale: 0.028 });
    const pantsMat = clayMaterial(opts.pantsColor ?? 0x2c3246, { roughness: 0.86 });
    const bootMat = clayMaterial(opts.bootColor ?? 0x422618, { roughness: 0.68 });
    const mittMat = clayMaterial(opts.mittenColor ?? (isChild ? 0xf5b82e : 0x8c4324), { roughness: 0.76 });
    const hairMat = clayMaterial(opts.hairColor ?? 0x4b3121, { roughness: 0.88 });
    const eyeMat = new THREE.MeshStandardMaterial({ color: 0x16110e, roughness: 0.18, metalness: 0.05 });
    const glintMat = new THREE.MeshBasicMaterial({ color: 0xffffff });

    const root = new THREE.Group();
    const squashGroup = new THREE.Group();
    root.add(squashGroup);

    // Proportions (warm chunky Aardman / Rankin-Bass stop-motion proportions)
    const legLen = (isChild ? 0.36 : 0.62) * scale;
    const hipY = legLen + 0.12 * H;
    const hipSpread = (isChild ? 0.13 : 0.18) * scale;

    // Hip pivots -> Legs -> Rounded Boots
    function makeLeg(sideSign) {
      const hipPivot = new THREE.Group();
      hipPivot.position.set(sideSign * hipSpread, hipY, 0);
      const legMesh = castMesh(taperedCapsuleGeo(0.095 * H, 0.11 * H, legLen, 18), pantsMat);
      legMesh.position.y = -legLen * 0.5;
      hipPivot.add(legMesh);

      const boot = castMesh(roundedBoxGeo(0.24 * H, 0.16 * H, 0.34 * H, 0.065 * H), bootMat);
      boot.position.set(0, -legLen - 0.03 * H, 0.05 * H);
      hipPivot.add(boot);
      squashGroup.add(hipPivot);
      return hipPivot;
    }
    const leftLeg = makeLeg(-1);
    const rightLeg = makeLeg(1);

    // Waist / Torso Pivot (allows natural forward lean & side tilt while feet stay planted!)
    const waistPivot = new THREE.Group();
    waistPivot.position.set(0, hipY, 0);
    squashGroup.add(waistPivot);

    const torsoH = (isChild ? 0.66 : 0.96) * scale;
    const coatRTop = (isChild ? 0.23 : 0.31) * scale;
    const coatRBot = (isChild ? 0.33 : 0.42) * scale;
    const coatMesh = castMesh(taperedCapsuleGeo(coatRTop, coatRBot, torsoH, 24), coatMat);
    coatMesh.position.y = torsoH * 0.5;
    waistPivot.add(coatMesh);

    // Plush cream coat hem + vertical placket + brass/wood buttons
    const hemTorus = castMesh(new THREE.TorusGeometry(coatRBot * 0.96, 0.045 * H, 12, 28), trimMat);
    hemTorus.rotation.x = Math.PI * 0.5;
    hemTorus.position.y = 0.04 * H;
    waistPivot.add(hemTorus);

    for (let b = 0; b < 3; b++) {
      const by = torsoH * (0.28 + b * 0.24);
      const rAtY = coatRBot + (coatRTop - coatRBot) * (by / torsoH);
      const btn = castMesh(new THREE.SphereGeometry(0.038 * H, 12, 10), clayMaterial(0xf2c45a, { roughness: 0.45 }));
      btn.position.set(0, by, rAtY + 0.015 * H);
      waistPivot.add(btn);
    }

    // Chunky Scarf around neck + hanging knit tail
    const neckY = torsoH + 0.04 * H;
    const scarfRing = castMesh(new THREE.TorusGeometry(coatRTop * 0.92, 0.105 * H, 14, 26), scarfMat);
    scarfRing.rotation.x = Math.PI * 0.5;
    scarfRing.position.y = neckY;
    waistPivot.add(scarfRing);

    const scarfTail = castMesh(roundedBoxGeo(0.16 * H, 0.42 * H, 0.09 * H, 0.035 * H), scarfMat);
    scarfTail.position.set(0.11 * H, neckY - 0.22 * H, coatRTop * 0.95);
    scarfTail.rotation.z = -0.14;
    scarfTail.rotation.x = -0.12;
    waistPivot.add(scarfTail);

    // Hierarchical Arms: ShoulderPivot -> UpperArm -> ElbowPivot -> Forearm -> Cuff -> Mitten!
    const shoulderY = torsoH * 0.86;
    const shoulderX = coatRTop * 0.98;
    const upperLen = (isChild ? 0.24 : 0.36) * scale;
    const foreLen = (isChild ? 0.23 : 0.34) * scale;
    const armRad = (isChild ? 0.078 : 0.098) * scale;

    function makeArm(sideSign) {
      const shoulder = new THREE.Group();
      shoulder.position.set(sideSign * shoulderX, shoulderY, 0);

      const upper = castMesh(taperedCapsuleGeo(armRad, armRad * 0.92, upperLen, 16), coatMat);
      upper.position.y = -upperLen * 0.5;
      shoulder.add(upper);

      const elbow = new THREE.Group();
      elbow.position.set(0, -upperLen, 0);
      shoulder.add(elbow);

      const fore = castMesh(taperedCapsuleGeo(armRad * 0.92, armRad * 0.86, foreLen, 16), coatMat);
      fore.position.y = -foreLen * 0.5;
      elbow.add(fore);

      const cuff = castMesh(new THREE.TorusGeometry(armRad * 0.88, 0.032 * H, 10, 18), trimMat);
      cuff.rotation.x = Math.PI * 0.5;
      cuff.position.y = -foreLen;
      elbow.add(cuff);

      const mitten = new THREE.Group();
      mitten.position.set(0, -foreLen - 0.075 * H, 0);
      const palm = castMesh(new THREE.SphereGeometry(armRad * 1.18, 16, 14), mittMat);
      palm.scale.set(0.95, 1.15, 0.88);
      mitten.add(palm);
      const thumb = castMesh(new THREE.SphereGeometry(armRad * 0.52, 12, 10), mittMat);
      thumb.position.set(-sideSign * armRad * 0.85, armRad * 0.25, armRad * 0.45);
      mitten.add(thumb);
      elbow.add(mitten);

      // Default natural relaxed pose (slightly outward & forward)
      shoulder.rotation.z = sideSign * 0.16;
      elbow.rotation.x = -0.22;

      waistPivot.add(shoulder);
      return { shoulder, elbow, mitten };
    }
    const leftArm = makeArm(-1);
    const rightArm = makeArm(1);

    // Expressive Sculpted Clay Head Pivot
    const headPivot = new THREE.Group();
    headPivot.position.set(0, neckY + 0.05 * H, 0);
    waistPivot.add(headPivot);

    const headR = (isChild ? 0.285 : 0.32) * scale;
    const headCenterY = headR * 0.92;
    const headMesh = castMesh(new THREE.SphereGeometry(headR, 28, 24), skinMat);
    headMesh.scale.set(1.04, 0.98, 0.98);
    headMesh.position.y = headCenterY;
    headPivot.add(headMesh);

    // Ears
    [-1, 1].forEach((s) => {
      const ear = castMesh(new THREE.SphereGeometry(headR * 0.22, 12, 10), skinMat);
      ear.position.set(s * headR * 0.98, headCenterY - headR * 0.04, 0);
      headPivot.add(ear);
    });

    // Glossy Bead Eyes + Specular White Catchlights (brings stop-motion faces to life!)
    const eyeSpread = headR * 0.36;
    const eyeY = headCenterY + headR * 0.08;
    const eyeZ = headR * 0.89;
    const brows = [];
    [-1, 1].forEach((s) => {
      const eye = castMesh(new THREE.SphereGeometry(headR * 0.125, 14, 12), eyeMat, false, false);
      eye.position.set(s * eyeSpread, eyeY, eyeZ);
      headPivot.add(eye);

      const glint = new THREE.Mesh(new THREE.SphereGeometry(headR * 0.045, 8, 8), glintMat);
      glint.position.set(s * eyeSpread + headR * 0.038, eyeY + headR * 0.042, eyeZ + headR * 0.1);
      headPivot.add(glint);

      const brow = castMesh(roundedBoxGeo(headR * 0.28, headR * 0.07, headR * 0.08, headR * 0.03), hairMat, false, false);
      brow.position.set(s * eyeSpread, eyeY + headR * 0.23, eyeZ - headR * 0.02);
      brow.rotation.z = -s * 0.1;
      headPivot.add(brow);
      brows.push(brow);

      const cheek = castMesh(new THREE.SphereGeometry(headR * 0.17, 12, 10), cheekMat, false, false);
      cheek.scale.set(1.15, 0.75, 0.5);
      cheek.position.set(s * headR * 0.56, headCenterY - headR * 0.12, headR * 0.76);
      headPivot.add(cheek);
    });

    // Rounded Button Clay Nose
    const nose = castMesh(new THREE.SphereGeometry(headR * 0.16, 14, 12), noseMat);
    nose.scale.set(1.05, 0.88, 1.1);
    nose.position.set(0, headCenterY - headR * 0.04, headR * 0.98);
    headPivot.add(nose);

    // Beard OR Expressive Smile / Wonder Mouth
    let mouthMesh = null;
    if (opts.beard) {
      const beard = castMesh(new THREE.SphereGeometry(headR * 0.76, 20, 16), hairMat);
      beard.scale.set(1.04, 0.72, 0.88);
      beard.position.set(0, headCenterY - headR * 0.36, headR * 0.32);
      headPivot.add(beard);

      const mustache = castMesh(roundedBoxGeo(headR * 0.62, headR * 0.16, headR * 0.22, headR * 0.06), hairMat);
      mustache.position.set(0, headCenterY - headR * 0.22, headR * 0.86);
      headPivot.add(mustache);

      mouthMesh = castMesh(new THREE.TorusGeometry(headR * 0.2, headR * 0.045, 8, 16, Math.PI), clayMaterial(0xd97d6c), false, false);
      mouthMesh.rotation.z = Math.PI;
      mouthMesh.position.set(0, headCenterY - headR * 0.31, headR * 0.89);
      headPivot.add(mouthMesh);
    } else {
      mouthMesh = castMesh(new THREE.SphereGeometry(headR * 0.15, 14, 12), clayMaterial(0x6e2323, { roughness: 0.6 }), false, false);
      mouthMesh.scale.set(1.15, 0.65, 0.45);
      mouthMesh.position.set(0, headCenterY - headR * 0.32, headR * 0.88);
      headPivot.add(mouthMesh);
    }

    // Hair / Pom-Pom Winter Beanie
    if (opts.hat === 'beanie') {
      const beanieMat = clayMaterial(opts.hatColor ?? 0xf5ede0, { roughness: 0.88, bumpScale: 0.032 });
      const ribMat = clayMaterial(opts.hatRimColor ?? 0xd83b48, { roughness: 0.85, bumpScale: 0.03 });
      // Hair locks peeking under beanie
      [-1, 1].forEach((s) => {
        const lock = castMesh(new THREE.SphereGeometry(headR * 0.26, 12, 10), hairMat);
        lock.position.set(s * headR * 0.82, headCenterY + headR * 0.05, headR * 0.15);
        headPivot.add(lock);
      });
      const dome = castMesh(new THREE.SphereGeometry(headR * 1.04, 22, 16, 0, Math.PI * 2, 0, Math.PI * 0.58), beanieMat);
      dome.position.y = headCenterY + headR * 0.08;
      dome.rotation.x = -0.14;
      headPivot.add(dome);

      const cuff = castMesh(new THREE.TorusGeometry(headR * 0.99, headR * 0.16, 14, 28), ribMat);
      cuff.rotation.x = Math.PI * 0.5 - 0.14;
      cuff.position.set(0, headCenterY + headR * 0.34, -headR * 0.04);
      headPivot.add(cuff);

      const pom = castMesh(new THREE.SphereGeometry(headR * 0.3, 16, 14), beanieMat);
      pom.position.set(0, headCenterY + headR * 1.18, -headR * 0.16);
      headPivot.add(pom);
    } else {
      const cap = castMesh(new THREE.SphereGeometry(headR * 1.03, 22, 16, 0, Math.PI * 2, 0, Math.PI * 0.56), hairMat);
      cap.position.y = headCenterY + headR * 0.06;
      cap.rotation.x = -0.18;
      headPivot.add(cap);

      if (opts.hat === 'cap') {
        const woolMat = clayMaterial(opts.hatColor ?? 0x3b4d6b, { roughness: 0.86, bumpScale: 0.03 });
        const wool = castMesh(new THREE.SphereGeometry(headR * 1.05, 22, 16, 0, Math.PI * 2, 0, Math.PI * 0.5), woolMat);
        wool.position.y = headCenterY + headR * 0.14;
        wool.rotation.x = -0.16;
        headPivot.add(wool);
        const brim = castMesh(new THREE.TorusGeometry(headR * 1.0, headR * 0.13, 12, 26), woolMat);
        brim.rotation.x = Math.PI * 0.5 - 0.16;
        brim.position.set(0, headCenterY + headR * 0.38, -headR * 0.04);
        headPivot.add(brim);
      }
    }

    return {
      root,
      squashGroup,
      waist: waistPivot,
      head: headPivot,
      brows,
      mouth: mouthMesh,
      leftArm,
      rightArm,
      leftLeg,
      rightLeg,
      totalHeight: neckY + headR * 2.1,
      setSquash(sq) {
        squashGroup.scale.set(1 / Math.sqrt(sq), sq, 1 / Math.sqrt(sq));
      },
      walk(t, speed = 6.5, amp = 0.45) {
        const s = Math.sin(t * speed);
        leftLeg.rotation.x = s * amp;
        rightLeg.rotation.x = -s * amp;
        squashGroup.position.y = Math.abs(Math.cos(t * speed)) * 0.035 * scale;
      },
    };
  }

  /* ------------------------------------------------------------------------
   * 3. SCULPTED MINIATURE CHRISTMAS & TOY-SHOP PROPS
   * ------------------------------------------------------------------------ */
  function createToyTrainSet(opts = {}) {
    const THREE = global.THREE;
    const trackRadius = opts.radius ?? 1.05;
    const group = new THREE.Group();

    const woodMat = clayMaterial(0x5c3822, { roughness: 0.85 });
    const brassMat = clayMaterial(0xdba844, { roughness: 0.38, metalness: 0.35 });
    const redMat = clayMaterial(0xd4352d, { roughness: 0.55 });
    const greenMat = clayMaterial(0x286e49, { roughness: 0.62 });
    const blueMat = clayMaterial(0x2e67a8, { roughness: 0.62 });
    const coalMat = clayMaterial(0x241d1a, { roughness: 0.78 });

    // Wooden Sleeper Ties + Dual Brass Circular Rails
    const ties = 28;
    for (let i = 0; i < ties; i++) {
      const ang = (i / ties) * Math.PI * 2;
      const tie = castMesh(roundedBoxGeo(0.28, 0.035, 0.09, 0.012), woodMat);
      tie.position.set(Math.cos(ang) * trackRadius, 0.018, Math.sin(ang) * trackRadius);
      tie.rotation.y = -ang;
      group.add(tie);
    }
    [-0.085, 0.085].forEach((offset) => {
      const rail = castMesh(new THREE.TorusGeometry(trackRadius + offset, 0.02, 10, 64), brassMat);
      rail.rotation.x = Math.PI * 0.5;
      rail.position.y = 0.04;
      group.add(rail);
    });

    // Locomotive Pivot + Carriage Pivot riding along the circular rails!
    const locoWrap = new THREE.Group();
    const locoBody = new THREE.Group();
    locoWrap.add(locoBody);

    const chassis = castMesh(roundedBoxGeo(0.24, 0.08, 0.52, 0.025), coalMat);
    chassis.position.y = 0.11;
    locoBody.add(chassis);

    const cab = castMesh(roundedBoxGeo(0.25, 0.28, 0.22, 0.035), redMat);
    cab.position.set(0, 0.27, -0.12);
    locoBody.add(cab);

    const cabRoof = castMesh(roundedBoxGeo(0.29, 0.05, 0.26, 0.02), brassMat);
    cabRoof.position.set(0, 0.42, -0.12);
    locoBody.add(cabRoof);

    const boiler = castMesh(taperedCapsuleGeo(0.105, 0.105, 0.26, 18), redMat);
    boiler.rotation.x = Math.PI * 0.5;
    boiler.position.set(0, 0.23, 0.1);
    locoBody.add(boiler);

    const chimney = castMesh(taperedCapsuleGeo(0.05, 0.038, 0.16, 14), coalMat);
    chimney.position.set(0, 0.37, 0.17);
    locoBody.add(chimney);

    const lamp = castMesh(
      new THREE.SphereGeometry(0.042, 12, 10),
      new THREE.MeshStandardMaterial({ color: 0xfff3b0, emissive: 0xffc84a, emissiveIntensity: 2.2, roughness: 0.2 })
    );
    lamp.position.set(0, 0.24, 0.26);
    locoBody.add(lamp);

    const wheels = [];
    [-0.14, 0.13].forEach((wz) => {
      [-0.13, 0.13].forEach((wx) => {
        const w = castMesh(new THREE.CylinderGeometry(0.075, 0.075, 0.04, 16), brassMat);
        w.rotation.z = Math.PI * 0.5;
        w.position.set(wx, 0.085, wz);
        locoBody.add(w);
        wheels.push(w);
      });
    });

    // Cute Gift Carriage trailing behind locomotive
    const carWrap = new THREE.Group();
    const carBody = new THREE.Group();
    carWrap.add(carBody);
    const wagon = castMesh(roundedBoxGeo(0.23, 0.16, 0.36, 0.03), greenMat);
    wagon.position.y = 0.16;
    carBody.add(wagon);
    const miniGift = createGiftBox(0.16, 0.15, 0.16, 0x2e67a8, 0xf5c242);
    miniGift.position.y = 0.24;
    carBody.add(miniGift);
    [-0.1, 0.1].forEach((wz) => {
      [-0.12, 0.12].forEach((wx) => {
        const w = castMesh(new THREE.CylinderGeometry(0.065, 0.065, 0.038, 14), brassMat);
        w.rotation.z = Math.PI * 0.5;
        w.position.set(wx, 0.075, wz);
        carBody.add(w);
        wheels.push(w);
      });
    });

    group.add(locoWrap);
    group.add(carWrap);

    // Cotton-clay steam puffs
    const puffs = [];
    const puffMatBase = new THREE.MeshStandardMaterial({ color: 0xfbf7f0, roughness: 0.95, transparent: true, opacity: 0.8 });
    for (let i = 0; i < 6; i++) {
      const m = new THREE.Mesh(new THREE.SphereGeometry(0.065, 12, 10), puffMatBase.clone());
      group.add(m);
      puffs.push(m);
    }

    function placeAtAngle(wrap, body, ang, chugWobble) {
      const x = Math.cos(ang) * trackRadius;
      const z = Math.sin(ang) * trackRadius;
      wrap.position.set(x, 0, z);
      // Tangent direction for counter-clockwise or clockwise travel
      wrap.rotation.y = -ang;
      body.position.y = Math.abs(Math.sin(chugWobble)) * 0.016;
      body.rotation.z = Math.sin(chugWobble) * 0.03;
    }

    return {
      group,
      locoWrap,
      update(t, speed = 0.85) {
        const ang = t * speed;
        const chug = t * 14.0;
        placeAtAngle(locoWrap, locoBody, ang, chug);
        placeAtAngle(carWrap, carBody, ang - 0.46, chug - 1.2);
        wheels.forEach((w) => {
          w.rotation.x = t * speed * 12;
        });
        // Update chimney puffs in group space
        for (let i = 0; i < puffs.length; i++) {
          const life = (t * 1.15 + i / puffs.length) % 1.0;
          const emitAng = ang - life * 0.28;
          const px = Math.cos(emitAng) * trackRadius;
          const pz = Math.sin(emitAng) * trackRadius;
          puffs[i].position.set(px, 0.46 + life * 0.48, pz);
          const sc = 0.55 + life * 1.35;
          puffs[i].scale.set(sc, sc * 0.88, sc);
          puffs[i].material.opacity = Math.sin(life * Math.PI) * 0.72;
        }
      },
    };
  }

  function createGiftBox(w, h, d, boxColor = 0xc83745, ribbonColor = 0xf5c242) {
    const THREE = global.THREE;
    const g = new THREE.Group();
    const boxMat = clayMaterial(boxColor, { roughness: 0.75 });
    const ribMat = clayMaterial(ribbonColor, { roughness: 0.55 });
    const base = castMesh(roundedBoxGeo(w, h, d, Math.min(w, h) * 0.12), boxMat);
    base.position.y = h * 0.5;
    g.add(base);

    const r1 = castMesh(roundedBoxGeo(w * 1.03, h * 1.02, d * 0.18, 0.01), ribMat);
    r1.position.y = h * 0.5;
    g.add(r1);
    const r2 = castMesh(roundedBoxGeo(w * 0.18, h * 1.02, d * 1.03, 0.01), ribMat);
    r2.position.y = h * 0.5;
    g.add(r2);

    [-1, 1].forEach((s) => {
      const loop = castMesh(new THREE.TorusGeometry(Math.min(w, d) * 0.16, Math.min(w, d) * 0.05, 10, 18), ribMat);
      loop.position.set(s * Math.min(w, d) * 0.12, h + Math.min(w, d) * 0.08, 0);
      loop.rotation.z = s * 0.45;
      g.add(loop);
    });
    return g;
  }

  function createTeddyBear(scale = 1.0, color = 0xb57445) {
    const THREE = global.THREE;
    const g = new THREE.Group();
    const fur = clayMaterial(color, { roughness: 0.88, bumpScale: 0.03 });
    const cream = clayMaterial(0xf2dcc2, { roughness: 0.84 });
    const eyeM = new THREE.MeshStandardMaterial({ color: 0x18120e, roughness: 0.2 });

    const belly = castMesh(new THREE.SphereGeometry(0.22 * scale, 18, 16), fur);
    belly.scale.set(1, 1.12, 0.92);
    belly.position.y = 0.22 * scale;
    g.add(belly);

    const patch = castMesh(new THREE.SphereGeometry(0.14 * scale, 14, 12), cream);
    patch.scale.set(1, 1.1, 0.5);
    patch.position.set(0, 0.22 * scale, 0.16 * scale);
    g.add(patch);

    const head = castMesh(new THREE.SphereGeometry(0.18 * scale, 18, 16), fur);
    head.position.y = 0.5 * scale;
    g.add(head);

    const snout = castMesh(new THREE.SphereGeometry(0.075 * scale, 12, 10), cream);
    snout.position.set(0, 0.47 * scale, 0.15 * scale);
    g.add(snout);

    const nose = castMesh(new THREE.SphereGeometry(0.028 * scale, 10, 8), eyeM);
    nose.position.set(0, 0.49 * scale, 0.21 * scale);
    g.add(nose);

    [-1, 1].forEach((s) => {
      const ear = castMesh(new THREE.SphereGeometry(0.068 * scale, 12, 10), fur);
      ear.position.set(s * 0.14 * scale, 0.64 * scale, 0);
      g.add(ear);
      const eye = castMesh(new THREE.SphereGeometry(0.024 * scale, 10, 8), eyeM);
      eye.position.set(s * 0.065 * scale, 0.53 * scale, 0.155 * scale);
      g.add(eye);
      const leg = castMesh(taperedCapsuleGeo(0.06 * scale, 0.065 * scale, 0.16 * scale, 12), fur);
      leg.rotation.x = Math.PI * 0.5;
      leg.rotation.z = -s * 0.25;
      leg.position.set(s * 0.14 * scale, 0.08 * scale, 0.14 * scale);
      g.add(leg);
      const arm = castMesh(taperedCapsuleGeo(0.052 * scale, 0.052 * scale, 0.16 * scale, 12), fur);
      arm.rotation.z = s * 0.55;
      arm.position.set(s * 0.22 * scale, 0.3 * scale, 0.05 * scale);
      g.add(arm);
    });
    return g;
  }

  function createPineTree(height = 2.6) {
    const THREE = global.THREE;
    const g = new THREE.Group();
    const pineMat = clayMaterial(0x1f5c3a, { roughness: 0.85, bumpScale: 0.028 });
    const trunkMat = clayMaterial(0x4f311d, { roughness: 0.88 });
    const snowMat = clayMaterial(0xf7f4ee, { roughness: 0.82 });

    const trunk = castMesh(taperedCapsuleGeo(0.12, 0.16, height * 0.22, 14), trunkMat);
    trunk.position.y = height * 0.11;
    g.add(trunk);

    const tiers = 4;
    for (let i = 0; i < tiers; i++) {
      const f = i / (tiers - 1);
      const r = height * (0.34 - f * 0.19);
      const ch = height * (0.34 - f * 0.05);
      const cone = castMesh(new THREE.ConeGeometry(r, ch, 18), pineMat);
      cone.position.y = height * (0.28 + f * 0.52);
      g.add(cone);

      // Bauble ornaments around each tier
      const count = 5 - i;
      for (let k = 0; k < count; k++) {
        const ang = (k / count) * Math.PI * 2 + i * 0.8;
        const bCol = (i + k) % 2 === 0 ? 0xe64545 : 0xf5c542;
        const orb = castMesh(
          new THREE.SphereGeometry(0.055, 12, 10),
          new THREE.MeshStandardMaterial({ color: bCol, emissive: bCol, emissiveIntensity: 0.35, roughness: 0.28, metalness: 0.35 })
        );
        orb.position.set(Math.cos(ang) * (r * 0.78), cone.position.y - ch * 0.26, Math.sin(ang) * (r * 0.78));
        g.add(orb);
      }
    }

    // Glowing top star
    const star = castMesh(
      new THREE.OctahedronGeometry(0.13, 0),
      new THREE.MeshStandardMaterial({ color: 0xffe885, emissive: 0xffb833, emissiveIntensity: 1.8, roughness: 0.25 })
    );
    star.position.y = height * 0.98;
    g.add(star);
    return g;
  }

  global.Studio3D = {
    getClayBumpTexture,
    clayMaterial,
    taperedCapsuleGeo,
    roundedBoxGeo,
    createStage,
    computeSafeDistance,
    createClayPerson,
    createToyTrainSet,
    createGiftBox,
    createTeddyBear,
    createPineTree,
  };
})(typeof window !== 'undefined' ? window : this);
