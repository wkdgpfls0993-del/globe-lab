/* =========================================================
   지구본 공통 엔진 (three.js r128)
   - 실감 지구(낮 질감, 바다 반사, 지형 굴곡, 밤 불빛, 구름, 대기)
   - 끌어서 회전, 휠/핀치 확대, 시점 이동(flyTo)
   - 도시 점, 이름표(HTML, 지구 뒤쪽은 숨김), 경위도 선
   사용: const G = Globe.create({...});  자세한 옵션은 아래 create() 참고
   ========================================================= */
(function () {
  const D2R = Math.PI / 180;

  /* 경위도 → 지구 좌표 (지구 질감과 맞춘 식). lat,lon 은 도 단위 */
  function ll2v(lat, lon, r = 1) {
    return new THREE.Vector3(
      r * Math.cos(lat * D2R) * Math.cos(lon * D2R),
      r * Math.sin(lat * D2R),
      -r * Math.cos(lat * D2R) * Math.sin(lon * D2R)
    );
  }
  /* 지구 좌표 → 경위도 */
  function v2ll(v) {
    const n = v.clone().normalize();
    return { lat: Math.asin(n.y) / D2R, lon: Math.atan2(-n.z, n.x) / D2R };
  }
  /* 두 지점 사이 큰원 거리(km) */
  function distKm(a, b) {
    const R = 6371, p1 = a.lat * D2R, p2 = b.lat * D2R, dp = p2 - p1, dl = (b.lon - a.lon) * D2R;
    const h = Math.sin(dp / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
    return 2 * R * Math.asin(Math.min(1, Math.sqrt(h)));
  }
  /* 큰원 위 보간점 배열 (선이 지구 표면을 따라가게) */
  function greatCircle(a, b, stepDeg = 1) {
    const va = ll2v(a.lat, a.lon), vb = ll2v(b.lat, b.lon);
    const ang = va.angleTo(vb), n = Math.max(1, Math.ceil(ang / D2R / stepDeg)), out = [];
    for (let i = 0; i <= n; i++) {
      const t = i / n, s = Math.sin(ang);
      const v = s < 1e-6 ? va.clone() :
        va.clone().multiplyScalar(Math.sin((1 - t) * ang) / s).add(vb.clone().multiplyScalar(Math.sin(t * ang) / s));
      out.push(v2ll(v));
    }
    return out;
  }

  function create(opts = {}) {
    const o = Object.assign({
      canvas: document.getElementById('gl'),
      clouds: true, cloudOpacity: 0.5,
      nightLights: true,
      dist: 4.4, minDist: 1.6, maxDist: 8,
      offsetX: 0.09,          // 오른쪽 조작판만큼 지구를 왼쪽으로 (넓은 화면에서만)
      spin: true, spinSpeed: 0.07, // 라디안/초
      start: { lat: 30, lon: 120 },
      sunDir: new THREE.Vector3(5, 2, 4), // 화면 기준 고정 햇빛. subsolar 를 쓰면 무시됨
      stars: true,
      labelLayer: null
    }, opts);

    const renderer = new THREE.WebGLRenderer({ canvas: o.canvas, antialias: true, preserveDrawingBuffer: false });
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    renderer.outputEncoding = THREE.sRGBEncoding;
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(40, 1, 0.05, 200);
    let camDist = o.dist, camDistGoal = o.dist;

    /* 빛 */
    const sun = new THREE.DirectionalLight(0xffffff, 1.25);
    sun.position.copy(o.sunDir); scene.add(sun);
    const amb = new THREE.AmbientLight(0x5a6a8a, 0.3); scene.add(amb);
    let subsolar = null; // {lat,lon} 지정 시 지구에 붙은 태양 위치

    /* 지구 */
    const earthGroup = new THREE.Group(); scene.add(earthGroup);
    const loader = new THREE.TextureLoader();
    const TEX = window.__TEX__;
    const tex = k => { const t = loader.load(TEX[k]); t.anisotropy = 8; return t; };
    const dayT = tex('day'); dayT.encoding = THREE.sRGBEncoding;
    const nightT = tex('night'); nightT.encoding = THREE.sRGBEncoding;
    const nightUniform = { value: o.nightLights ? 1.3 : 0 };
    const earthMat = new THREE.MeshPhongMaterial({
      map: dayT, specularMap: tex('spec'), normalMap: tex('norm'), normalScale: new THREE.Vector2(0.9, 0.9),
      specular: new THREE.Color(0x1c2c40), shininess: 40
    });
    earthMat.onBeforeCompile = sh => {
      sh.uniforms.nightMap = { value: nightT };
      sh.uniforms.nightK = nightUniform;
      sh.fragmentShader = sh.fragmentShader
        .replace('#include <common>', '#include <common>\nuniform sampler2D nightMap; uniform float nightK;')
        .replace('#include <emissivemap_fragment>',
          `#include <emissivemap_fragment>
           #if NUM_DIR_LIGHTS > 0
           float dN = dot(normal, directionalLights[0].direction);
           float nf = smoothstep(0.08,-0.25,dN);
           totalEmissiveRadiance += texture2D(nightMap, vUv).rgb * nf * nightK;
           #endif`);
    };
    const earth = new THREE.Mesh(new THREE.SphereGeometry(1, 128, 96), earthMat);
    earthGroup.add(earth);

    const clouds = new THREE.Mesh(new THREE.SphereGeometry(1.012, 96, 64),
      new THREE.MeshPhongMaterial({ map: tex('cloud'), transparent: true, opacity: o.cloudOpacity, depthWrite: false }));
    clouds.visible = o.clouds; earthGroup.add(clouds);

    /* 밤 그늘: 지구 위 모든 겹(시간대 색, 경계선 등)까지 밤쪽을 어둡게 덮고, 그 위에 도시 불빛을 다시 얹는다 */
    const shadeMat = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
      uniforms: { sunDir: { value: o.sunDir.clone().normalize() }, nightMap: { value: nightT }, nightK: nightUniform, strength: { value: o.nightShade ?? 0.72 } },
      vertexShader: `varying vec3 vW; varying vec2 vUv; void main(){vUv=uv;vW=normalize(mat3(modelMatrix)*normal);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
      fragmentShader: `varying vec3 vW; varying vec2 vUv; uniform vec3 sunDir; uniform sampler2D nightMap; uniform float nightK, strength;
        void main(){
          float on = step(0.001, nightK);
          float d = dot(normalize(vW), sunDir);
          float a = smoothstep(0.06, -0.18, d) * strength * on;
          vec3 lights = texture2D(nightMap, vUv).rgb * nightK * 0.75 * smoothstep(0.0, -0.2, d);
          gl_FragColor = vec4(lights * on, a);
        }`
    });
    const shade = new THREE.Mesh(new THREE.SphereGeometry(1.028, 128, 96), shadeMat);
    shade.renderOrder = 50; earthGroup.add(shade);

    /* 대기 */
    const atmoMat = new THREE.ShaderMaterial({
      transparent: true, side: THREE.BackSide, blending: THREE.AdditiveBlending, depthWrite: false,
      uniforms: { sunDir: { value: o.sunDir.clone().normalize() } },
      vertexShader: `varying vec3 vN; varying vec3 vW; void main(){vN=normalize(normalMatrix*normal);vW=normalize(mat3(modelMatrix)*normal);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
      fragmentShader: `varying vec3 vN; varying vec3 vW; uniform vec3 sunDir;
        void main(){float i=pow(0.72-dot(vN,vec3(0,0,1.)),3.2); float lit=0.35+0.65*smoothstep(-0.3,0.5,dot(vW,sunDir));
        gl_FragColor=vec4(0.25,0.55,1.0,1.)*i*1.5*lit;}`
    });
    scene.add(new THREE.Mesh(new THREE.SphereGeometry(1.16, 64, 48), atmoMat));
    const rim = new THREE.Mesh(new THREE.SphereGeometry(1.02, 64, 48), new THREE.ShaderMaterial({
      transparent: true, blending: THREE.AdditiveBlending, depthWrite: false,
      vertexShader: `varying vec3 vN; void main(){vN=normalize(normalMatrix*normal);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
      fragmentShader: `varying vec3 vN; void main(){float f=pow(1.-max(dot(vN,vec3(0,0,1.)),0.),3.); gl_FragColor=vec4(0.3,0.6,1.,1.)*f*0.55;}`
    }));
    scene.add(rim);

    /* 별 */
    if (o.stars) {
      const n = 2500, p = new Float32Array(n * 3);
      for (let i = 0; i < n; i++) {
        const u = Math.random() * 2 - 1, th = Math.random() * Math.PI * 2, r = 40 + Math.random() * 10, s = Math.sqrt(1 - u * u);
        p.set([r * s * Math.cos(th), r * u, r * s * Math.sin(th)], i * 3);
      }
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(p, 3));
      scene.add(new THREE.Points(g, new THREE.PointsMaterial({ color: 0xffffff, size: 0.12, transparent: true, opacity: .85 })));
    }

    /* ---------- 회전·확대 조작 ---------- */
    const canvas = o.canvas;
    let rotY = (-90 - o.start.lon) * D2R, rotX = o.start.lat * D2R;
    let velY = 0, velX = 0, drag = false, lx = 0, ly = 0, target = null, spin = o.spin;
    const clampX = () => { rotX = Math.max(-1.5, Math.min(1.5, rotX)); };
    canvas.addEventListener('pointerdown', e => { if (spin) setSpin(false); drag = true; lx = e.clientX; ly = e.clientY; canvas.setPointerCapture(e.pointerId); target = null; });
    canvas.addEventListener('pointerup', () => drag = false);
    canvas.addEventListener('pointercancel', () => drag = false);
    canvas.addEventListener('pointermove', e => {
      if (drag) {
        const k = 0.0055 * (camDist / 4.4);
        velY = (e.clientX - lx) * k; velX = (e.clientY - ly) * k;
        rotY += velY; rotX += velX; clampX(); lx = e.clientX; ly = e.clientY;
      }
      api._hover && api._hover(e);
    });
    canvas.addEventListener('wheel', e => { e.preventDefault(); camDistGoal = Math.min(o.maxDist, Math.max(o.minDist, camDistGoal * (1 + e.deltaY * 0.001))); }, { passive: false });
    canvas.addEventListener('dblclick', () => { camDistGoal = o.dist; });
    let pd = 0;
    canvas.addEventListener('touchmove', e => {
      if (e.touches.length === 2) {
        const d = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
        if (pd) camDistGoal = Math.min(o.maxDist, Math.max(o.minDist, camDistGoal * (pd / d))); pd = d;
      }
    }, { passive: true });
    canvas.addEventListener('touchend', () => pd = 0);

    /* 자동 회전 켜고 끄기: 화면 위 가운데 버튼 + 페이지의 #spin 버튼 모양을 함께 맞춘다 */
    let spinBtn = null;
    if (o.spinButton !== false) {
      spinBtn = document.createElement('button');
      spinBtn.className = 'g-spin';
      spinBtn.addEventListener('click', () => setSpin(!spin));
      document.body.appendChild(spinBtn);
    }
    function setSpin(v) {
      spin = !!v;
      if (spinBtn) { spinBtn.textContent = spin ? '⏸ 회전 멈추기' : '▶ 자동 회전'; spinBtn.classList.toggle('on', spin); }
      const pageBtn = document.getElementById('spin');
      if (pageBtn) pageBtn.classList.toggle('on', spin);
      window.dispatchEvent(new CustomEvent('globe-spin', { detail: spin }));
    }
    setSpin(spin);

    function flyTo(lat, lon, dist) {
      target = { rx: Math.max(-1.5, Math.min(1.5, lat * D2R)), ry: (-90 - lon) * D2R };
      if (dist) camDistGoal = dist;
      velX = velY = 0;
    }

    /* ---------- 이름표 ---------- */
    let layer = o.labelLayer;
    if (!layer) { layer = document.createElement('div'); layer.className = 'g-labels'; document.body.appendChild(layer); }
    const labels = [];
    function addLabel(lat, lon, text, opt = {}) {
      const el = document.createElement('div');
      el.className = 'g-label ' + (opt.cls || '');
      el.textContent = text; if (opt.color) el.style.color = opt.color;
      layer.appendChild(el);
      const L = { el, lat, lon, r: opt.r || 1.02, visible: true, minFacing: opt.minFacing ?? 0.12,
        dx: opt.dx ?? 10, set(t) { el.textContent = t; }, setPos(la, lo) { L.lat = la; L.lon = lo; },
        remove() { el.remove(); labels.splice(labels.indexOf(L), 1); } };
      labels.push(L); return L;
    }
    const _w = new THREE.Vector3(), _c = new THREE.Vector3();
    function updateLabels() {
      layer.style.display = api.labelsVisible ? 'block' : 'none';
      if (!api.labelsVisible) return;
      earthGroup.updateMatrixWorld(true);
      const W = innerWidth, H = innerHeight;
      labels.forEach(L => {
        if (!L.visible) { L.el.style.display = 'none'; return; }
        _w.copy(ll2v(L.lat, L.lon, L.r)); earthGroup.localToWorld(_w);
        const facing = _w.clone().normalize().dot(camera.position.clone().sub(_w).normalize());
        if (facing < L.minFacing) { L.el.style.display = 'none'; return; }
        _c.copy(_w).project(camera);
        L.el.style.display = 'block';
        L.el.style.transform = `translate(${(_c.x * .5 + .5) * W + L.dx}px,${(-_c.y * .5 + .5) * H}px) translateY(-50%)`;
      });
    }

    /* ---------- 표식·선 도우미 ---------- */
    function addMarker(lat, lon, opt = {}) {
      const g = new THREE.Group();
      const m = new THREE.Mesh(new THREE.SphereGeometry(opt.size || 0.016, 16, 12), new THREE.MeshBasicMaterial({ color: opt.color || '#fff' }));
      const p = ll2v(lat, lon, opt.r || 1.022); m.position.copy(p); g.add(m);
      if (opt.ring !== false) {
        const ring = new THREE.Mesh(new THREE.RingGeometry((opt.size || 0.016) * 1.25, (opt.size || 0.016) * 1.6, 32),
          new THREE.MeshBasicMaterial({ color: opt.color || '#fff', transparent: true, opacity: .85, side: THREE.DoubleSide }));
        ring.position.copy(p); ring.lookAt(p.clone().multiplyScalar(2)); g.add(ring);
      }
      g.userData = Object.assign({ lat, lon }, opt.data || {}); m.userData = g.userData;
      (opt.parent || earthGroup).add(g); return g;
    }
    /* pts: [{lat,lon}] → 표면을 따라가는 선 (gc:true 면 점 사이를 큰원으로 채움) */
    function addLine(pts, opt = {}) {
      let all = pts;
      if (opt.gc) { all = []; for (let i = 0; i < pts.length - 1; i++) { const seg = greatCircle(pts[i], pts[i + 1], opt.step || 1); if (i) seg.shift(); all.push(...seg); } }
      const r = opt.r || 1.006;
      const geo = new THREE.BufferGeometry().setFromPoints(all.map(p => ll2v(p.lat, p.lon, r)));
      const line = new THREE.Line(geo, new THREE.LineBasicMaterial({ color: opt.color || '#fff', transparent: true, opacity: opt.opacity ?? 1, depthWrite: false }));
      (opt.parent || earthGroup).add(line); return line;
    }
    /* 두꺼운 선이 필요할 때: 튜브 (반지름은 지구 반지름 비율) */
    function addTube(pts, opt = {}) {
      let all = pts;
      if (opt.gc !== false) { all = []; for (let i = 0; i < pts.length - 1; i++) { const seg = greatCircle(pts[i], pts[i + 1], opt.step || 0.7); if (i) seg.shift(); all.push(...seg); } }
      const r = opt.r || 1.008;
      const curve = new THREE.CatmullRomCurve3(all.map(p => ll2v(p.lat, p.lon, r)));
      const geo = new THREE.TubeGeometry(curve, Math.max(16, all.length * 2), opt.width || 0.006, 8, false);
      const mesh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: opt.color || '#fff', transparent: true, opacity: opt.opacity ?? 1 }));
      (opt.parent || earthGroup).add(mesh); return mesh;
    }
    /* 경위도선 묶음 */
    function addGrid(opt = {}) {
      const g = new THREE.Group();
      const m = new THREE.LineBasicMaterial({ color: opt.color || 0xffffff, transparent: true, opacity: opt.opacity ?? .22 });
      const step = opt.step || 30, r = opt.r || 1.004;
      for (let lat = -90 + step; lat < 90; lat += step) { const p = []; for (let l = -180; l <= 180; l += 2) p.push(ll2v(lat, l, r)); g.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(p), m)); }
      for (let lon = -180; lon < 180; lon += step) { const p = []; for (let la = -90; la <= 90; la += 2) p.push(ll2v(la, lon, r)); g.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(p), m)); }
      (opt.parent || earthGroup).add(g); return g;
    }

    /* 마우스 위치의 지구 경위도 (없으면 null) */
    const ray = new THREE.Raycaster(), mouse = new THREE.Vector2();
    function pick(e, objects) {
      mouse.set(e.clientX / innerWidth * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
      ray.setFromCamera(mouse, camera);
      const hits = ray.intersectObjects([earth, ...(objects || [])], true);
      if (!hits.length) return null;
      const h = hits[0];
      const local = earthGroup.worldToLocal(h.point.clone());
      return Object.assign({ object: h.object, isEarth: h.object === earth }, v2ll(local));
    }

    /* ---------- 크기·루프 ---------- */
    function frameGlobe() {
      const w = innerWidth, h = innerHeight;
      if (window.GlobeUI) window.GlobeUI.frame(camera, w, h, o.offsetX);
      else camera.setViewOffset(w, h, w > 820 ? w * o.offsetX : 0, 0, w, h);
    }
    addEventListener('globe-layout', frameGlobe);
    function resize() {
      const w = innerWidth, h = innerHeight;
      renderer.setSize(w, h, false);
      frameGlobe();
    }
    addEventListener('resize', resize); resize();

    const frameFns = [];
    const clock = new THREE.Clock(); let time = 0;
    const api = {
      scene, camera, renderer, earthGroup, earth, earthMat, clouds, sun, ambient: amb, atmoMat,
      ll2v, v2ll, distKm, greatCircle, D2R,
      addLabel, addMarker, addLine, addTube, addGrid, pick, flyTo,
      labelsVisible: true,
      onFrame(fn) { frameFns.push(fn); },
      setSpin, getSpin() { return spin; },
      setSpinSpeed(v) { o.spinSpeed = v; },
      setNightLights(k) { nightUniform.value = k; },
      /* 밤 그늘 진하기 0~1 */
      setNightShade(v) { shadeMat.uniforms.strength.value = v; },
      /* 태양 바로 아래 지점(직하점). null 이면 화면 고정 햇빛 */
      setSubsolar(lat, lon) { subsolar = (lat == null) ? null : { lat, lon }; },
      setDist(d) { camDistGoal = d; },
      get rot() { return { x: rotX, y: rotY }; },
      setRot(x, y) { rotX = x; rotY = y; target = null; },
      /* 지금 화면 정면에 보이는 경위도 */
      center() { return { lat: rotX / D2R, lon: ((-90 - rotY / D2R) % 360 + 540) % 360 - 180 }; },
      _hover: null,
      onHover(fn) { api._hover = fn; },
      get time() { return time; }
    };

    function loop() {
      const dt = Math.min(clock.getDelta(), 0.05); time += dt;
      if (!drag) {
        if (target) {
          const k = 1 - Math.exp(-dt * 6);
          let dy = target.ry - rotY; dy = Math.atan2(Math.sin(dy), Math.cos(dy));
          rotY += dy * k; rotX += (target.rx - rotX) * k;
          if (Math.abs(dy) < 0.002 && Math.abs(target.rx - rotX) < 0.002) target = null;
        } else {
          if (spin) rotY += o.spinSpeed * dt;
          rotY += velY; rotX += velX; velY *= 0.93; velX *= 0.93; clampX();
        }
      }
      camDist += (camDistGoal - camDist) * (1 - Math.exp(-dt * 8));
      earthGroup.rotation.set(rotX, rotY, 0, 'XYZ');
      clouds.rotation.y += dt * 0.004;
      camera.position.set(0, 0, camDist); camera.lookAt(0, 0, 0);
      if (subsolar) {
        earthGroup.updateMatrixWorld(true);
        const s = ll2v(subsolar.lat, subsolar.lon, 10); earthGroup.localToWorld(s);
        sun.position.copy(s); atmoMat.uniforms.sunDir.value.copy(s).normalize(); shadeMat.uniforms.sunDir.value.copy(s).normalize();
      } else {
        sun.position.copy(o.sunDir); atmoMat.uniforms.sunDir.value.copy(o.sunDir).normalize(); shadeMat.uniforms.sunDir.value.copy(o.sunDir).normalize();
      }
      frameFns.forEach(f => f(dt, time));
      renderer.render(scene, camera);
      updateLabels();
      requestAnimationFrame(loop);
    }
    requestAnimationFrame(loop);
    return api;
  }

  window.Globe = { create, ll2v, v2ll, distKm, greatCircle, D2R };
})();
