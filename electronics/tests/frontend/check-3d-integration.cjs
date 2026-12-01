const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const web = path.join(__dirname, '..', '..', 'web');

function element(tag = '') {
  const attributes = new Map();
  return {
    tagName: tag.toUpperCase(),
    style: {},
    dataset: {},
    children: [],
    classList: { toggle() {}, add() {}, remove() {}, contains() { return false; } },
    innerHTML: '',
    textContent: '',
    value: '5000',
    getContext: kind => kind === '2d' ? {} : null,
    append(...children) { this.children.push(...children); },
    appendChild(child) { this.append(child); },
    remove() { this.removed=true; },
    replaceChildren(...children) { this.children = children; },
    insertAdjacentHTML(_, markup) { this.innerHTML += markup; },
    setAttribute(name, value) { attributes.set(name, String(value)); },
    getAttribute(name) { return attributes.get(name) ?? null; },
    addEventListener() {},
    querySelectorAll: () => [],
    querySelector: () => null,
    focus() {},
  };
}

function fixture() {
  const vendor = 'CloudSoft Corp.';
  const secondVendor = 'TechMart Inc.';
  const roles = ['buyer', 'seller', 'stock', 'finance', 'procurement', 'deal', 'vendor'];
  const metadata = {
    scenarios: ['auto', 'healthy', 'normal', 'stock', 'cash', 'damage'],
    roles: Object.fromEntries(roles.map(role => [role, [role, 'Tugas agen']])),
    company_policy: {
      restock_threshold: 3,
      supplier_replenish_ticks: 24,
      negotiation_rounds: 3,
      offer_opening_multiplier: 1.1,
      offer_floor_multiplier: .9,
      min_markup: .15,
      carriers: {
        JNE: { description: 'Layanan kargo JNE', source_url: 'https://www.jne.co.id/jtr-id', capacity: 8 },
        'J&T Cargo': { description: 'Layanan kargo J&T Cargo', capacity: 12 },
        'Pos Logistik Indonesia': { description: 'Layanan Pos Logistik Indonesia', capacity: 16 },
      },
      suppliers: {
        [vendor]: { services: [
          { name: 'Reguler', distance: 15, path: [vendor, 'Hub Utara', 'JNE', 'Gudang BIZ'], carrier: 'JNE', capacity: 8, mode: 'Darat', fixed_rate: .018, unit_rate: .004 },
          { name: 'Ekspres', distance: 17, path: [vendor, 'Hub Selatan', 'J&T Cargo', 'Gudang BIZ'], carrier: 'J&T Cargo', capacity: 12, mode: 'Darat', fixed_rate: .03468, unit_rate: .0068 },
        ] },
        [secondVendor]: { services: [
          { name: 'Reguler', distance: 18, path: [secondVendor, 'Hub Utara', 'JNE', 'Gudang BIZ'], carrier: 'JNE', capacity: 8, mode: 'Darat', fixed_rate: .02, unit_rate: .004 },
        ] },
      },
    },
    benchmark: {
      agents: Object.fromEntries(roles.map(role => [role, {
        main: 'Model uji',
        candidates: {},
        selected: [],
        baseline: .5,
      }])),
    },
  };
  const order = id => ({ id, quantity: 2, product: 'Laptop', budget: 500, buy: true });
  const state = {
    tick: 30,
    mode: 'auto',
    opening: 'cash',
    scene: 'seller',
    phase: 'seller',
    case: order(21),
    history: [],
    queue: [order(22), { ...order(23), restocked: true }],
    waiting: [order(8), order(11), order(12)],
    customer_results: [{ id: 8, product: 'Laptop', status: 'Stok tidak cukup' }],
    products: [
      { name: 'Laptop', units: 4, retail: 150, vendors: [{ name: vendor, price: 100 }, { name: secondVendor, price: 110 }] },
      { name: 'Monitor', units: 0, retail: 90, vendors: [{ name: vendor, price: 60 }] },
      { name: 'Printer', units: 2, retail: 110, vendors: [{ name: vendor, price: 80 }] },
    ],
  };
  return { state, metadata };
}

async function checkStages() {
  const three = await import('../../web/three/three.module.min.js');
  const {buildDecorativePavilion,ROAD_Z,ROAD_WIDTH,MEADOW_SIZE}=await import('../../web/district-scenery.mjs');
  const pavilion=buildDecorativePavilion(new three.Scene());
  const pavilionBounds=new three.Box3().setFromObject(pavilion);
  assert.equal(pavilion.position.x,0);assert.equal(pavilion.position.z,-25,'Decoration belongs behind CloudSoft.');
  assert.ok(pavilionBounds.max.z<ROAD_Z[0]-ROAD_WIDTH/2-.5);
  assert.ok(pavilionBounds.min.z>=-MEADOW_SIZE.depth/2);
  const roofShells=[];pavilion.traverse(node=>{assert.equal(node.userData.role,undefined);if(node.userData.roofShell)roofShells.push(node);});
  assert.equal(roofShells.length,2);
  for(const roof of roofShells){const normals=roof.geometry.getAttribute('normal');let up=0;for(let i=0;i<normals.count;i++)up+=normals.getY(i);assert.ok(up/normals.count>.2,'Green shells must face upward for lighting.');}
  const {districtBounds,fitDistrictCamera,deliveryPath,shipmentMotion,shipmentPose}=await import('../../web/district-3d.mjs');
  for(const aspect of [.6,1,16/9,2.5]){
    const camera=new three.OrthographicCamera(-1,1,1,-1,.2,100);
    fitDistrictCamera(camera,aspect);
    assert.ok(Math.abs((camera.right-camera.left)/(camera.top-camera.bottom)-aspect)<1e-9);
    for(const x of [districtBounds.min.x,districtBounds.max.x])for(const y of [districtBounds.min.y,districtBounds.max.y])for(const z of [districtBounds.min.z,districtBounds.max.z]){
      const point=new three.Vector3(x,y,z).project(camera);
      assert.ok(Math.abs(point.x)<.94&&Math.abs(point.y)<.94,'The complete district must fit at aspect '+aspect);
      assert.ok(point.z>-1&&point.z<1,'Tower and lots must remain inside camera clipping planes.');
    }
  }
  const route=deliveryPath({x:16.2,y:6.6});
  assert.equal(route.length,4);
  assert.equal(route[1].z,4.7);
  assert.equal(route[2].z,4.7);
  assert.equal(route.at(-1).x,5.25);
  assert.equal(route.at(-1).z,3.22);

  const supplier = { x:16.2, y:6.6 };
  const carrier = { name:'JNE', x:8.2, y:13.2 };
  const motion = shipmentMotion(supplier, ['CloudSoft Corp.', 'Hub Selatan', carrier.name, 'Gudang BIZ'], carrier);
  const departure = shipmentPose(motion, 0);
  const pickup = shipmentPose(motion, 1250);
  const loading = shipmentPose(motion, 1600);
  const delivery = shipmentPose(motion, 1970);
  const arrival = shipmentPose(motion, 4450);
  assert.equal(departure.phase, 'approach');
  assert.equal(departure.position.x, carrier.x+.58);
  assert.ok(departure.position.z >= carrier.y && departure.position.z <= carrier.y+3);
  assert.equal(pickup.phase, 'pickup');
  assert.equal(pickup.position.x, supplier.x+.58);
  assert.ok(Math.abs(pickup.position.z-(supplier.y+.43)) < 1.1, 'Loading should happen at the supplier bay.');
  assert.equal(loading.phase, 'pickup');
  assert.ok(loading.position.equals(pickup.position));
  assert.ok(loading.load > 0 && loading.load < 1);
  assert.equal(delivery.phase, 'delivery');
  assert.ok(delivery.position.equals(pickup.position));
  assert.ok(motion.delivery.points.some(point => point.equals(departure.position)), 'The delivery leg should revisit the carrier terminal.');
  assert.equal(arrival.phase, 'arrived');
  assert.ok(arrival.position.equals(route.at(-1)), 'Carrier deliveries and direct deliveries end at Gudang BIZ.');
  const returning=shipmentPose(motion,5500),complete=shipmentPose(motion,8000);
  assert.equal(returning.phase,'returning','A truck must leave the warehouse after unloading');
  assert.equal(complete.phase,'complete','A completed trip cannot remain parked forever');
  assert.ok(complete.position.equals(departure.position),'The trip finishes back at the carrier terminal');
  assert.equal(complete.load,0);
  const { buildRoomStage, roomSeats, showroomPositions, sellerBooths } = await import('../../web/room-stage.mjs');
  const { createCharacter }=await import('../../web/character-3d.mjs');
  const renderModule = await import('../../web/room-3d.mjs');
  assert.equal(typeof renderModule.createRoom3D, 'function');
  const {planRoomPresence,sampleRoomPresence,roomEntrance,frameRoomCamera,pickShowroomBooth}=renderModule;
  for(const role of ['vendor','carrier']){
    for(const home of [[3.02,3.78],[7.5,5.6]]){
      const outgoing=planRoomPresence(home,roomEntrance,1000,180);
      assert.deepEqual(sampleRoomPresence(outgoing,1000).position,home);
      const halfway=sampleRoomPresence(outgoing,1180+outgoing.total/.007);
      assert.equal(halfway.moving,true);
      assert.equal(halfway.done,false);
      const finished=sampleRoomPresence(outgoing,1180+outgoing.total/.0035);
      assert.deepEqual(finished.position,roomEntrance);
      assert.equal(finished.done,true);
      assert.deepEqual(sampleRoomPresence(outgoing,1000,true).position,roomEntrance);
      const incoming=planRoomPresence(roomEntrance,home,5000);
      assert.deepEqual(sampleRoomPresence(incoming,5000).position,roomEntrance);
      assert.deepEqual(sampleRoomPresence(incoming,15000).position,home);
      const reversed=planRoomPresence(halfway.position,home,2500);
      assert.deepEqual(sampleRoomPresence(reversed,2500).position,halfway.position,
        role+' reverses a status change from its current position.');
    }
  }

  assert.equal(showroomPositions.buyer.length, 3);
  assert.equal(showroomPositions.seller.length, 3);
  for (const role of ['buyer', 'seller', 'stock', 'finance', 'procurement', 'deal', 'vendor', 'carrier', 'director']) {
    assert.ok(roomSeats[role][role==='seller'?'staff-2':'staff-0'], role + ' must have an occupied workstation');
    const scene = new three.Scene();
    const stage = buildRoomStage(three, scene, { floor: '#ededed', color: '#72b2ad' }, role);
    assert.equal(stage.parent, scene);
    const tasks={
      buyer:[[7.9,2.4],[6.6,4.2],[1.4,3.9],[8.75,3.9]],
      seller:[[5.8,3.5],[7.6,11.02],[2.5,8.34],[4.9,7.45],
        ...sellerBooths.flatMap(({x,z})=>[[x,z+1.18],[x-.7,z+1.53],[x+.55,z+1.53]])],
      stock:[[3.5,4.4],[9.2,6.3],[5.4,2.7]],
      procurement:[[4.45,5.22],[5.03,6.97]],
      vendor:[[7.5,5.6],[5.5,4.5],[9.6,6.7]],
      carrier:[[7.5,5.6],[9.3,6.2]],
    };
    const entrance=stage.userData.entrance??roomEntrance;
    const destinations=[entrance,...Object.values(roomSeats[role]).map(seat=>[seat.x,seat.z]),...(tasks[role]??[])];
    const footprints=stage.userData.walkObstacles;
    assert.ok(footprints.length>0,role+' must register its physical furniture.');
    if(['procurement','director'].includes(role))assert.ok(stage.userData.planBoard?.isMesh,'Procurement has a physical board.');
    for(const from of destinations)for(const to of destinations){
      const motion=planRoomPresence(from,to,0,0,footprints,stage.userData.walkBounds);
      assert.ok(motion,role+' must find a route to its workstations and entrance.');
      const start=motion.points[0],end=motion.points.at(-1);
      const contains=(point,box)=>point[0]>box.minX&&point[0]<box.maxX&&point[1]>box.minZ&&point[1]<box.maxZ;
      for(let segment=1;segment<motion.points.length;segment++){
        const a=motion.points[segment-1],b=motion.points[segment];
        const steps=Math.max(1,Math.ceil(Math.hypot(b[0]-a[0],b[1]-a[1])/.025));
        for(let index=0;index<=steps;index++){
          const t=index/steps,point=[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t];
          for(const box of footprints){
            // Only the worker's departure/arrival chair is used as a docking point.
            if(box.kind==='chair'&&(contains(start,box)||contains(end,box)))continue;
            const clearance=renderModule.roomWalkClearance-1e-8;
            assert.ok(!contains(point,{minX:box.minX-clearance,maxX:box.maxX+clearance,
              minZ:box.minZ-clearance,maxZ:box.maxZ+clearance}),
              role+' route crosses a '+box.kind+' footprint.');
          }
        }
      }
    }

    const bounds = new three.Box3().setFromObject(stage);
    const width = bounds.max.x - bounds.min.x;
    const depth = bounds.max.z - bounds.min.z;
    const expectedSize=role==='seller'?[20,14]:[11,8];
    assert.ok(width >= expectedSize[0] && width < expectedSize[0]+1, role + ' room must remain inside the stage.');
    assert.ok(depth >= expectedSize[1] && depth < expectedSize[1]+1, role + ' room must remain inside the stage.');
    assert.ok(bounds.max.y > 2 && bounds.max.y < 3, role + ' room must have visible walls.');
    if (role === 'seller') {
      const products=sellerBooths.flatMap(({category})=>[0,1,2].map(index=>({
        name:category+' '+index,category,display_name:category+' demo '+index,units:index,
      })));
      stage.userData.setStock(products);
      const camera=new three.OrthographicCamera();
      frameRoomCamera(camera,role);
      scene.updateMatrixWorld(true);
      assert.equal(footprints.filter(box=>box.kind==='booth').length,3);
      for(const {category,x,z} of sellerBooths){
        const counter=stage.getObjectByName('Booth '+category);
        assert.equal(counter.children.filter(item=>item.userData.stockDisplay).length,3);
        const empty=counter.getObjectByName(category+' demo 0');
        const available=counter.getObjectByName(category+' demo 1');
        assert.equal(empty.visible,false,'An unavailable model must leave its display slot empty.');
        assert.equal(empty.userData.stockAvailable,false);
        assert.equal(available.userData.stockAvailable,true);
        assert.equal(available.visible,true);
        const projected=new three.Vector3(x,.9,z+.45).project(camera);
        assert.equal(pickShowroomBooth(camera,stage,new three.Vector2(projected.x,projected.y)),category,
          'A click on the counter must select its booth.');
      }
      stage.userData.setStock(products.map(product=>({...product,units:0})));
      for(const {category} of sellerBooths)for(let i=0;i<3;i++)assert.equal(stage.getObjectByName(category+' demo '+i).visible,false);
      stage.userData.setStock(products.map(product=>({...product,units:2})));
      for(const {category} of sellerBooths)for(let i=0;i<3;i++)assert.equal(stage.getObjectByName(category+' demo '+i).visible,true,'Restocking restores the matching display model');
      for(const x of [bounds.min.x,bounds.max.x])for(const z of [bounds.min.z,bounds.max.z]){
        const projected=new three.Vector3(x,0,z).project(camera);
        assert.ok(Math.abs(projected.x)<1&&Math.abs(projected.y)<1,'The larger store fits the camera.');
      }
    }
    if (role === 'stock') {
      const cartons = stage.getObjectByName('Kardus persediaan');
      stage.userData.setStock([{ name: 'Laptop', units: 3 }, { name: 'Printer', units: 2 }]);
      assert.equal(cartons.count, 5, 'Rack cartons must reflect actual combined stock.');
      stage.userData.setStock([]);
      assert.equal(cartons.count, 0, 'Empty warehouse shelves must not display inventory.');
    }
  }
  const worker = createCharacter({role:'finance',gender:'female',variant:1,briefcase:false});
  const labelCamera=new three.OrthographicCamera(-9.4,9.4,5.5,-5.5,.1,80);
  renderModule.frameRoomCamera(labelCamera,'finance');
  const labelBefore=renderModule.roomAgentLabelPoint(worker,labelCamera,true).clone();
  for(const time of [1,2,3,4]){
    worker.animate('present',time,{seated:true});
    assert.ok(renderModule.roomAgentLabelPoint(worker,labelCamera,true).distanceTo(labelBefore)<1e-9,
      'A seated worker must not shake its clickable label while breathing or working.');
  }
  assert.equal(worker.root.userData.hairStyle,'bun');
  worker.animate('type',1,{seated:true,reducedMotion:true});
  assert.ok(worker.pelvis.position.y<.6);
  assert.ok(worker.rig.leftLeg.hip.rotation.x<-1);
  assert.ok(worker.rig.leftLeg.knee.rotation.x>1);
  worker.animate('walk',2,{reducedMotion:true});
  assert.ok(worker.pelvis.position.y>.8);
  worker.dispose();
}

async function checkCompanyStatus() {
  const script = fs.readFileSync(path.join(web, 'company-status.js'), 'utf8');
  for (const initiallyOffline of [false, true]) {
    let online = !initiallyOffline, reloads = 0, unavailable = false;
    const timers = new Map(), documentEvents = {}, windowEvents = {};
    let timerId = 0;
    const button = { disabled: false, addEventListener(_, listener) { this.click = listener; } };
    const message = { textContent: '' }, checkedAt = { textContent: '' };
    const document = {
      body: { dataset: { companyPath: '/cloudsoft/', companyOffline: String(initiallyOffline) } },
      hidden: false,
      getElementById: id => id === 'company-status-check' ? button : id === 'company-status-time' ? checkedAt : message,
      addEventListener: (name, listener) => { documentEvents[name] = listener; },
    };
    const routes = [];
    const context = vm.createContext({
      document, AbortSignal,
      window: { addEventListener: (name, listener) => { windowEvents[name] = listener; } },
      location: { reload() { reloads++; } },
      fetch: async route => {
        routes.push(route);
        if (unavailable) throw new Error('Server unavailable');
        return { ok: true, json: async () => ({ online, day: 593 }) };
      },
      setTimeout: callback => { timers.set(++timerId, callback); return timerId; },
      clearTimeout: id => timers.delete(id),
    });
    vm.runInContext(script, context);
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(reloads, 0);
    assert.equal(routes[0], '/api/companies/cloudsoft/status');
    assert.equal(timers.size, 1);
    if (initiallyOffline) {
      assert.match(message.textContent, /masih offline/);
      assert.match(checkedAt.textContent, /Diperiksa pukul.*593/);
    }

    unavailable = true;
    await button.click();
    assert.equal(reloads, 0, 'Connection failure must not reopen a closed company.');
    assert.match(message.textContent, /belum dapat diperiksa/);
    assert.equal(timers.size, 1);
    unavailable = false;

    document.hidden = true;
    documentEvents.visibilitychange();
    assert.equal(timers.size, 0);
    const count = routes.length;
    await button.click();
    assert.equal(routes.length, count);
    document.hidden = false;
    documentEvents.visibilitychange();
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(timers.size, 1);

    online = !online;
    await button.click();
    assert.equal(reloads, 1, 'Closing and reopening must each refresh the company site.');
    assert.equal(timers.size, 0);
    windowEvents.pagehide();
    await button.click();
    assert.equal(reloads, 1);
  }
}

async function checkRealPageStartup(){
  const html=fs.readFileSync(path.join(web,'index.html'),'utf8');
  const nodes=new Map([...html.matchAll(/<([\w-]+)\b([^>]*\bid="([^"]+)"[^>]*)>/g)].map(match=>{
    const node=element(match[1]);node.hidden=/\bhidden\b/.test(match[2]);return [match[3],node];
  }));
  const get=id=>nodes.get(id)??null;
  assert.equal(get('supplier-list'),null,'Removed panels must be absent, not fabricated by the DOM fixture.');
  const {state,metadata}=fixture();state.visual_only=true;
  state.case=null;state.queue=[];state.customer_results=[];
  const tabs=[...html.matchAll(/data-tab="([^"]+)"/g)].map(match=>({...element('button'),dataset:{tab:match[1]}}));
  let ready,reads=0,boots=0;
  const context=vm.createContext({document:{body:{dataset:{}},getElementById:get,createElement:element,activeElement:null,
    querySelectorAll:selector=>selector==='.tab'?tabs:[],querySelector:()=>null,
    addEventListener(type,fn){if(type==='DOMContentLoaded')ready=fn;}},
    window:{scrollTo(){},addEventListener(){}},sessionStorage:{getItem:()=>null},requestAnimationFrame(){},
    setInterval(){},clearInterval(){},setTimeout(){},clearTimeout(){},performance:{now:()=>0},
    on3DBoot(){boots++;},fetch:async route=>{reads++;assert.ok(['/api/world','/api/models'].includes(route));return {ok:true,json:async()=>route==='/api/world'?state:metadata};},
  });
  for(const match of html.matchAll(/<script defer src="\/([^"]+)"/g))vm.runInContext(fs.readFileSync(path.join(web,match[1]),'utf8'),context,{filename:match[1]});
  assert.equal(typeof ready,'function','Every production script must finish evaluation.');
  vm.runInContext('activateDistrict=()=>on3DBoot()',context);
  await ready();
  assert.equal(get('error').textContent,'','The actual page must initialize without missing-element errors.');
  assert.equal(reads,2);assert.equal(boots,1,'Startup must reach the Three.js boot path.');
  assert.equal(get('clock').textContent,'Giliran 30');
  assert.equal(get('markers').children.length,11,'Six floors, two fixture suppliers and three carriers must be selectable.');
  const dialog=get('agent-task-dialog');dialog.showModal=()=>{dialog.open=true;};dialog.close=()=>{dialog.open=false;};
  // Exercise every visible staff label with only public data and the actual page IDs.
  // These clicks must not depend on rendering private or legacy inspector panels.
  for(const marker of get('markers').children){
    marker.onclick();
    const people=vm.runInContext("roomRoster.filter(person=>!person.id.startsWith('customer-')).map(person=>({id:person.id,job:person.job}))",context);
    for(const person of people){
      get('floor-drawing').onclick({target:{closest:selector=>selector==='[data-person]'?{dataset:{person:person.id}}:null}});
      assert.equal(dialog.open,true,marker.dataset.role+' '+person.job+' must open tasks');
      assert.equal(get('agent-task-title').textContent,person.job);
      assert.equal((get('agent-task-content').innerHTML.match(/<li>/g)??[]).length,3);
      dialog.close();
    }
  }
}

async function check() {
  await checkRealPageStartup();
  await checkCompanyStatus();
  await checkStages();
  const { state, metadata } = fixture();
  const tabs = ['world', 'models', 'control-tower'].map(tab => ({ ...element('button'), dataset: { tab } }));
  const nodes = new Map();
  const get = id => {
    if (!nodes.has(id)) nodes.set(id, element());
    return nodes.get(id);
  };
  const companyTabs = ['room', 'profile', 'rules', 'logistics'].map(tab => ({
    ...element('button'), dataset: { companyTab: tab },
  }));
  get('company-nav').querySelectorAll = () => companyTabs;
  get('control-tower').hidden = true;
  let ready;
  let fetchCount=0;
  let autoResetStatus = 200;
  const actions = [];
  const timerDelays = [];
  const timerCallbacks = [];
  let auth = null;
  let demoAuth = null;
  let pendingWorldRead = null;
  const document = {
    getElementById: get,
    createElement: element,
    querySelectorAll: selector => selector === '.tab' ? tabs : [],
    addEventListener(type,listener) { if(type==='DOMContentLoaded')ready=listener; },
  };
  const context = vm.createContext({
    document,
    window: { scrollTo() {}, addEventListener() {} },
    confirm: () => true,
    sessionStorage: {
      getItem: key => {
        const session=key==='biz.demo.auth'?demoAuth:auth;
        return session ? JSON.stringify(session) : null;
      },
      setItem: (key, value) => { if(key==='biz.demo.auth')demoAuth=JSON.parse(value); else auth=JSON.parse(value); },
      removeItem: key => { if(key==='biz.demo.auth')demoAuth=null; else auth=null; },
    },
    fetch: async (route, options) => {
      fetchCount++;
      if(route==='/api/world'&&pendingWorldRead)await pendingWorldRead;
      if (options?.method === 'POST') actions.push(route);
      if (route === '/api/reset/auto' && autoResetStatus === 404) {
        return { ok: false, status: 404, json: async () => ({ error: 'Aksi tidak tersedia.' }) };
      }
      if(route==='/api/auth/login'){
        return {ok:true,json:async()=>({token:'demo-token',user:{role:'simulator_admin',username:'simulator',must_change_password:false}})};
      }
      if(route==='/api/simulation/control'){
        state.simulation={...state.simulation,...JSON.parse(options.body)};
        return {ok:true,json:async()=>state.simulation};
      }
      if (route.startsWith('/api/memory/'))return {ok:true,json:async()=>({memory:[]})};
      return { ok: true, json: async () => route.endsWith('models') ? metadata : state };
    },
    requestAnimationFrame() {},
    performance: { now: () => 100 },
    setTimeout(callback, delay) { timerDelays.push(delay); timerCallbacks.push(callback); },
    clearTimeout() {},
  });

  // Read scripts in page order so this catches missing scripts and integration dependencies.
  const html = fs.readFileSync(path.join(web, 'index.html'), 'utf8');
  assert.doesNotMatch(html, /data-company-tab=/, 'Operational tabs belong in the company portal.');
  assert.doesNotMatch(html, /data-tab="control-tower"/);
  assert.doesNotMatch(html, /id="inspector"|id="shelves"|id="supplier-section"|id="director-open"/);
  const scripts = [...html.matchAll(/<script defer src="\/([^"]+)"/g)].map(match => match[1]);
  assert.ok(scripts.includes('room-jobs.js'));
  assert.ok(scripts.indexOf('company-dashboard.js') >= 0 && scripts.indexOf('company-dashboard.js') < scripts.indexOf('interiors.js'));
  for (const file of scripts.filter(file=>!['director-workspace.js','workspace-portal.js'].includes(file))) {
    if(file==='interiors.js'){
      await new Promise(resolve => setImmediate(resolve));
      assert.equal(fetchCount,0,'Startup must wait while the interior script is loading.');
    }
    vm.runInContext(fs.readFileSync(path.join(web, file), 'utf8'), context, { filename: file });
  }
  assert.equal(typeof ready,'function');
  await ready();
  assert.equal(fetchCount,2,'Public startup reads the world and model metadata without requesting private agent memory.');
  assert.equal(get('reset').hidden,false,'Reset is visible and opens simulator sign-in when needed.');
  assert.equal(get('scenario').disabled,false,'Scenario selection is available before signing in.');
  await get('step').onclick();
  await timerCallbacks.at(-1)();
  assert.equal(actions.length,0,'Public refresh and automatic polling never advance or reset the world.');
  assert.equal(timerDelays.at(-1),2000);
  auth={token:'test-admin-token',user:{role:'simulator_admin',must_change_password:false}};
  vm.runInContext('simulationControls()',context);
  assert.equal(get('reset').hidden,false);
  assert.equal(get('error').textContent, '');
  assert.equal(get('scenario').value, 'auto');
  assert.match(get('scenario-current').textContent, /Sesi otomatis.*dana terbatas/);
  vm.runInContext("selected='Pemasok lama'; render();",context);
  assert.match(get('inspector').innerHTML, /Gudang/);
  get('scenario').value = 'damage';
  get('step').onclick();
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(actions, ['/api/step/auto']);
  assert.match(get('scenario-current').textContent, /Sesi otomatis.*dana terbatas/);
  vm.runInContext("selected='Pemasok lama'; render();",context);
  assert.match(get('inspector').innerHTML, /Gudang/);
  await get('reset').onclick();
  assert.deepEqual(actions, ['/api/step/auto', '/api/reset/damage']);
  const supportedScenarios = metadata.scenarios;
  metadata.scenarios = supportedScenarios.filter(scenario => scenario !== 'auto');
  get('scenario').value = 'auto';
  await get('reset').onclick();
  assert.equal(actions.length, 2, 'An old server must not receive an unsupported automatic reset.');
  assert.match(get('error').textContent, /belum mendukung mode otomatis.*Ctrl\+C/);
  delete metadata.scenarios;
  autoResetStatus = 404;
  await get('reset').onclick();
  assert.equal(actions.at(-1), '/api/reset/auto');
  assert.match(get('error').textContent, /belum mendukung mode otomatis.*Ctrl\+C/);
  autoResetStatus = 200;
  await get('reset').onclick();
  assert.equal(actions.at(-1), '/api/reset/auto');
  assert.equal(get('error').textContent, '');
  metadata.scenarios = supportedScenarios;
  get('scenario').value = 'stock';
  await get('reset').onclick();
  assert.equal(actions.at(-1), '/api/reset/stock');
  assert.equal(get('error').textContent, '');

  assert.match(get('customers').innerHTML, /Pelanggan 8.*Stok tidak cukup/);
  assert.doesNotMatch(get('customers').innerHTML, /Menunggu stok|Pelanggan (11|12|23)/);

  state.restock_holds = { Laptop: { quantity: 6, required: 940, available: 710, shortfall: 230 } };
  state.reinvested = 300;
  vm.runInContext('render()', context);
  assert.equal(get('restock-holds').hidden, false);
  assert.match(get('restock-hold-lines').innerHTML, /Laptop.*6 unit/);
  assert.match(get('restock-hold-lines').innerHTML, /Menunggu dana pengadaan/);
  assert.doesNotMatch(get('restock-hold-lines').innerHTML, /Rp/);
  state.restock_holds = {};
  vm.runInContext('render()', context);
  assert.equal(get('restock-holds').hidden, true);

  state.day=4;
  state.suppliers={ 'CloudSoft Corp.': {
    stock:{Laptop:5,Monitor:8,Printer:3},capacity:10,capacity_remaining:2,lead_days:3,
    late_probability:.28,source_vendor:'Acme <Healthcare>',domain_transfer:true,
  }};
  state.case.orders=[{id:'PO-1',vendor:'CloudSoft Corp.',quantity:2,cost:200,freight:5,invoice:227.55,
    status:'shipping',route:{name:'Jalur Utama',mode:'Darat',path:['CloudSoft Corp.','Hub Utara','Gudang BIZ']},arrival_day:7}];
  vm.runInContext('render()',context);
  assert.equal(get('supplier-section').hidden,false);
  assert.match(get('supplier-day').textContent,/Hari simulasi 4/);
  assert.match(get('supplier-list').innerHTML,/Kapasitas tersedia.*2 unit/);
  assert.match(get('supplier-list').innerHTML,/Laptop · 5 unit/);
  assert.match(get('supplier-list').innerHTML,/Acme &lt;Healthcare&gt;/);
  assert.match(get('supplier-context').textContent,/belum .*divalidasi.*elektronik/);
  assert.match(get('supply-orders').innerHTML,/PO-1.*Dikirim/);
  assert.match(get('supply-orders').innerHTML,/Ongkir.*Rp50[.]000/);
  assert.match(get('supply-orders').innerHTML,/Jalur Utama/);
  delete state.case.orders;

  const markers = get('markers').children;
  assert.equal(markers.length, 11);
  assert.equal(markers.filter(marker=>marker.dataset.role==='buyer').length,0);
  assert.deepEqual(markers.filter(marker=>marker.className.includes('carrier-marker')).map(marker=>marker.dataset.role),
    ['JNE','J&T Cargo','Pos Logistik Indonesia']);
  for (const marker of markers) {
    marker.onclick();
    assert.equal(get('map').hidden, true);
    assert.match(get('floor-drawing').innerHTML, /<svg\b/, 'Draw an SVG room when WebGL is unavailable.');
    assert.match(get('floor-roster').innerHTML, marker.dataset.role==='director'?/Direktur BIZ/:/Agent/);
    if(marker.dataset.role==='director')assert.doesNotMatch(get('floor-agent').innerHTML,/Model ·/);
  }

  markers.find(marker=>marker.dataset.role==='seller').onclick();
  const shop = get('floor-drawing').innerHTML;
  assert.match(get('floor-title').textContent, /Lantai 1 · BIZ Store/);
  assert.match(get('floor-roster').innerHTML,/Agent Resepsionis/);
  assert.match(get('floor-roster').innerHTML,/Agent Penjual/);
  assert.equal(get('floor-showroom').hidden,false);
  for(const name of ['Laptop','Monitor','Printer'])assert.match(get('floor-showroom').innerHTML,new RegExp(name));
  assert.match(get('floor-showroom').innerHTML,/Rp1[.]500[.]000/);
  const boothDialog=get('booth-catalogue');let boothOpens=0;
  boothDialog.showModal=()=>{boothDialog.open=true;boothOpens++;};boothDialog.close=()=>{boothDialog.open=false;};
  vm.runInContext("world.products[1].brand='Lenovo';world.products[1].model='L24i-40'",context);
  let stopped=0,prevented=0;
  const clickBoothLabel=(category,tagName='SPAN')=>get('floor-drawing').onclick({
    target:{tagName,closest:selector=>selector==='[data-booth-label]'?{dataset:{boothLabel:category}}:null},
    preventDefault(){prevented++;},stopPropagation(){stopped++;},
  });
  clickBoothLabel('Monitor');
  assert.match(get('booth-catalogue-products').innerHTML,/Lenovo/);
  assert.match(get('booth-catalogue-products').innerHTML,/L24i-40/);
  assert.match(get('booth-catalogue-products').innerHTML,/Habis/);
  boothDialog.close();clickBoothLabel('Monitor','STRONG');
  assert.equal(boothOpens,2,'Clicking the already selected booth must reopen its product details.');boothDialog.close();
  for(const category of ['Laptop','Printer']){
    clickBoothLabel(category,'BUTTON');
    assert.equal(get('booth-catalogue-title').textContent,'Booth '+category);
    assert.equal(boothDialog.open,true);boothDialog.close();
  }
  assert.equal(stopped,4);assert.equal(prevented,4);
  assert.equal(get('floor-plan-pin').removed,true,'The store must not retain a floating procurement-board label.');
  // Keyboard activation follows the same label route, without a renderer callback.
  get('floor-drawing').onkeydown({key:'Enter',target:{closest:()=>({dataset:{boothLabel:'Monitor'}})},preventDefault(){},stopPropagation(){}});
  assert.equal(get('booth-catalogue-title').textContent,'Booth Monitor');assert.equal(boothDialog.open,true);boothDialog.close();
  assert.match(get('floor-showroom').innerHTML,/Monitor.*Stok habis/);
  assert.match(get('floor-drawing').innerHTML,/Agent Kasir/);
  const taskDialog=get('agent-task-dialog');let taskOpens=0;taskDialog.showModal=()=>{taskDialog.open=true;taskOpens++;};taskDialog.close=()=>{taskDialog.open=false;};
  get('floor-drawing').onclick({target:{closest:selector=>selector==='[data-person]'?{dataset:{person:'staff-2'}}:null}});
  assert.equal(get('agent-task-title').textContent,'Agent Kasir');
  assert.match(get('agent-task-content').innerHTML,/pembayaran/);assert.match(get('agent-task-content').innerHTML,/bukti transaksi/);
  assert.equal(taskDialog.open,true);taskDialog.close();
  assert.match(shop, /customer-22"/);
  assert.match(shop, /customer-21"/);
  assert.doesNotMatch(shop, /customer-(8|11|12|23)"/);
  assert.match(get('floor-facts').innerHTML, /Antre di lobi/);
  assert.match(get('floor-facts').innerHTML, /Sedang dilayani · Kasir/);
  assert.doesNotMatch(get('floor-facts').innerHTML, /Menunggu stok/);

  state.products[1].units=5;
  vm.runInContext('renderInterior()',context);
  assert.match(get('floor-showroom').innerHTML,/Monitor.*5 unit tersedia/);
  const originalCase=state.case, originalQueue=state.queue, originalHistory=state.history;
  state.case={...originalCase,product:'Laptop',visit_intent:'consult',buy:false};
  state.queue=[{id:31,quantity:1,product:'Monitor',visit_intent:'browse'},
    {id:32,quantity:1,product:'Printer',visit_intent:'buy'}];
  state.history=[{tick:state.tick,role:'stock',title:'Pemeriksaan barang',
    inspection:{state:'inspected',accepted:2,product:'Laptop'}},...originalHistory];
  vm.runInContext('renderInterior()',context);
  assert.match(get('floor-roster').innerHTML,/Menjelaskan Laptop ke Pelanggan 21/);
  assert.match(get('floor-roster').innerHTML,/Mengisi booth · 2 × Laptop/);
  assert.match(get('floor-facts').innerHTML,/Pelanggan 21.*Bertanya kepada Penjual · Booth Laptop/);
  assert.match(get('floor-facts').innerHTML,/Pelanggan 31.*Lihat-lihat di booth · Booth Monitor/);
  assert.match(get('floor-facts').innerHTML,/Pelanggan 32.*Antre kasir/);
  assert.equal(vm.runInContext("floorJobs('seller',null,false,world)['staff-1'].prop",context),'laptop');
  state.case=originalCase;state.queue=originalQueue;state.history=originalHistory;

  markers.find(marker=>marker.dataset.role==='stock').onclick();
  assert.equal(get('floor-showroom').hidden,true);
  assert.match(get('floor-roster').innerHTML, /Agent[^<]*(?:Gudang|Penerimaan)/);
  assert.match(get('floor-drawing').innerHTML, /Agent[^<]*(?:Gudang|Penerimaan)/);
  assert.doesNotMatch(get('floor-roster').innerHTML, /\b(?:Raka|Dewi|Fajar)\b/);
  get('floor-drawing').onclick({target:{closest:selector=>selector==='[data-person]'?{dataset:{person:'staff-1'}}:null}});
  assert.equal(get('agent-task-title').textContent,'Agent Penerimaan Gudang');assert.match(get('agent-task-content').innerHTML,/kondisi barang/);taskDialog.close();
  state.tick++;
  state.history = [{
    tick: state.tick,
    role: 'stock',
    title: 'Barang diterima',
    shipment: 'delivered',
    detail: 'Laptop bertambah 4 unit.',
  }];
  vm.runInContext('renderInterior()', context);
  assert.match(get('floor-roster').innerHTML, /Menerima dan memindai kardus/);
  assert.match(get('floor-drawing').innerHTML, /Membawa kardus ke rak gudang/);
  get('floor-replay').onclick();
  assert.match(get('floor-drawing').innerHTML, /floor-arm/);

  get('floor-back').onclick();
  assert.equal(get('map').hidden, false);

  const cases = [
    ['stock', { title: 'Barang diterima', shipment: 'delivered' }, 'carry'],
    ['seller', { title: 'Penjualan berhasil' }, 'scan'],
    ['seller', { title: 'Stok tidak cukup' }, 'talk'],
    ['procurement', { title: 'Permintaan penawaran' }, 'mail'],
    ['finance', { title: 'Barang diterima', shipment: 'delivered' }, 'stamp'],
    ['deal', { meeting: { event: { speaker: 'vendor' } } }, 'talk'],
    ['vendor', { title: 'Barang dalam perjalanan', shipment: 'shipping' }, 'carry'],
  ];
  for (const [role, event, kind] of cases) {
    context.event = event;
    const jobs = vm.runInContext('roomJobs(' + JSON.stringify(role) + ', event, true)', context);
    assert.ok(Object.values(jobs).some(job => job.kind === kind && job.label), role + ' should show a ' + kind + ' task.');
    const standby = vm.runInContext('roomJobs(' + JSON.stringify(role) + ', event, false)', context);
    assert.ok(Object.values(standby).every(job => job.kind === 'idle'), role + ' must not show stale transaction motions.');
  }

  const companyMarker = key => markers.find(marker => marker.dataset.role === key);
  const selectAgent = id => {
    get('floor-roster').onclick({target:{closest:()=>({dataset:{person:id}})}});
    // Legacy hidden inspector content is refreshed on the next world render.
    vm.runInContext('renderInterior()',context);
  };
  const selectCompanyTab = key => {
    const button = companyTabs.find(tab => tab.dataset.companyTab === key);
    get('company-nav').onclick({ target: { closest: () => button } });
    assert.equal(button.getAttribute('aria-pressed'), 'true');
    assert.equal(get('company-room').hidden, key !== 'room');
    assert.equal(get('company-panel').hidden, key === 'room');
  };
  const panel = get('company-panel');
  companyMarker('CloudSoft Corp.').onclick();
  assert.equal(get('company-name').textContent, 'CloudSoft Corp.');
  assert.match(get('floor-person').innerHTML, /Tugas di CloudSoft Corp\./);
  assert.match(get('floor-person').innerHTML, /Negosiasikan harga satuan/);
  selectAgent('staff-1');
  assert.match(get('floor-person').innerHTML, /Agent Pengiriman Vendor/);
  assert.match(get('floor-person').innerHTML, /Belum ada kiriman tercatat/);
  selectCompanyTab('profile');
  assert.match(get('company-type').textContent, /pemasok/i);
  assert.match(panel.innerHTML, /Laptop/);
  assert.match(panel.innerHTML, /Monitor/);
  assert.match(panel.innerHTML, /Printer/);
  selectCompanyTab('rules');
  assert.match(panel.innerHTML, /24\s+giliran/i);
  assert.match(panel.innerHTML, /3\s+putaran/i);
  selectCompanyTab('logistics');
  assert.match(panel.innerHTML, /Reguler/);
  assert.match(panel.innerHTML, /Ekspres/);
  assert.match(panel.innerHTML, /Belum ada.*(?:kiriman|pesanan)/i);
  assert.match(panel.innerHTML, /Rp22[.]000/);
  const httpCallsBeforeEstimate = fetchCount;
  panel.onchange({ target: { id: 'company-estimate-quantity', value: '7' } });
  assert.match(panel.innerHTML, /Rp46[.]000/);
  panel.onchange({ target: { id: 'company-estimate-product', value: 'Monitor' } });
  assert.match(panel.innerHTML, /Rp27[.]600/);
  panel.onchange({ target: { id: 'company-estimate-quantity', value: '90' } });
  assert.match(panel.innerHTML, /company-estimate-quantity[^>]*value="40"/);
  assert.match(panel.innerHTML, /Maks\. 8 unit/);
  assert.match(panel.innerHTML, /Maks\. 12 unit/);
  assert.equal(fetchCount, httpCallsBeforeEstimate, 'Estimating freight should not send a transaction.');

  const purchaseOrder = (id, vendor, status, freight, carrier='JNE') => ({
    id, vendor, status, freight, product:'Laptop', quantity:2, unit_cost:100, cost:200+freight,
    goods_cost:200, invoice:227.55, route:{name:'Reguler',carrier,path:[vendor,'Hub Utara',carrier,'Gudang BIZ']},
    arrival_day:7, deadline_day:8,
  });
  const paid = purchaseOrder('CS-PAID', 'CloudSoft Corp.', 'paid', 10, 'J&T Cargo');
  const shipping = purchaseOrder('CS-OPEN', 'CloudSoft Corp.', 'shipping', 5);
  const other = purchaseOrder('TM-PAID', 'TechMart Inc.', 'paid', 90);
  state.purchase_orders = [{ product:'Laptop', orders:[paid, other] }];
  state.last_purchase = { product:'Laptop', orders:[{ ...paid }, shipping] };
  state.case.orders = [purchaseOrder(undefined, 'CloudSoft Corp.', 'proposed', 42)];
  vm.runInContext('renderInterior()', context);
  assert.equal((panel.innerHTML.match(/data-company-order="CS-PAID"/g) ?? []).length, 1,
    'A settled order retained in purchase history and the latest batch should be counted once.');
  assert.match(panel.innerHTML, /data-company-order="CS-OPEN"/);
  assert.doesNotMatch(panel.innerHTML, /TM-PAID|Rp420[.]000/);
  assert.match(panel.innerHTML, /id="company-paid-freight"[^>]*>\s*Rp100[.]000/);
  assert.match(panel.innerHTML, /id="company-open-freight"[^>]*>\s*Rp50[.]000/);

  state.tick++;
  state.scene='vendor';
  state.history=[{tick:state.tick, role:'vendor', shipment:'shipping', vendor:shipping.vendor,
    title:'Barang dalam perjalanan', detail:'Kiriman dalam perjalanan.', shipments:[shipping]}];
  vm.runInContext('render(); playing=true; schedule(); playing=false;', context);
  assert.match(get('live-scene').innerHTML, /JNE/);
  assert.match(get('live-scene').innerHTML, /CloudSoft Corp\./);
  assert.equal(timerDelays.at(-1), 2000, 'The browser observes the single server clock every two seconds; animation never owns simulation timing.');

  selectCompanyTab('room');
  selectAgent('staff-1');
  assert.match(get('floor-person').innerHTML, /CS-OPEN.*JNE/);
  assert.doesNotMatch(get('floor-person').innerHTML, /TM-PAID/);

  companyMarker('JNE').onclick();
  assert.equal(get('company-name').textContent, 'JNE');
  assert.match(get('floor-title').textContent, /Terminal logistik/i);
  assert.match(get('floor-roster').innerHTML, /Agent Dispatch.*Agent Angkut/);
  assert.match(get('floor-person').innerHTML, /Periksa jumlah muatan/);
  selectAgent('staff-1');
  assert.match(get('floor-person').innerHTML, /Berhenti untuk mengambil dan memuat barang/);
  assert.match(get('floor-person').innerHTML, /CS-OPEN.*CloudSoft Corp\./);
  assert.doesNotMatch(get('floor-person').innerHTML, /CS-PAID/);
  selectCompanyTab('profile');
  assert.match(get('company-type').textContent, /perusahaan logistik/i);
  assert.match(panel.innerHTML, /https:\/\/www\.jne\.co\.id\/jtr-id/);
  selectCompanyTab('rules');
  assert.match(panel.innerHTML, /8\s+unit per kiriman/);
  assert.match(panel.innerHTML, /terminal pengangkut/);
  selectCompanyTab('logistics');
  assert.match(panel.innerHTML, /data-company-order="CS-OPEN"/);
  assert.match(panel.innerHTML, /data-company-order="TM-PAID"/);
  assert.doesNotMatch(panel.innerHTML, /CS-PAID|Ekspres/);
  assert.match(panel.innerHTML, /id="company-paid-freight"[^>]*>\s*Rp900[.]000/);
  assert.match(panel.innerHTML, /id="company-open-freight"[^>]*>\s*Rp50[.]000/);
  panel.onchange({ target: { id:'company-estimate-vendor', value:'TechMart Inc.' } });
  assert.match(panel.innerHTML, /Rp26[.]400/);

  companyMarker('J&T Cargo').onclick();
  selectCompanyTab('logistics');
  assert.match(panel.innerHTML, /data-company-order="CS-PAID"/);
  assert.doesNotMatch(panel.innerHTML, /CS-OPEN|TM-PAID/);
  assert.match(panel.innerHTML, /id="company-paid-freight"[^>]*>\s*Rp100[.]000/);

  companyMarker('TechMart Inc.').onclick();
  assert.equal(get('company-name').textContent, 'TechMart Inc.');
  assert.match(get('floor-person').innerHTML, /Tugas di TechMart Inc\./);
  selectAgent('staff-1');
  assert.match(get('floor-person').innerHTML, /TM-PAID/);
  assert.doesNotMatch(get('floor-person').innerHTML, /CS-OPEN/);
  assert.equal(panel.hidden, true, 'Changing companies should return to the interior view.');
  selectCompanyTab('profile');
  assert.match(panel.innerHTML, /Laptop/);
  assert.doesNotMatch(panel.innerHTML, /Monitor|Printer/);
  selectCompanyTab('logistics');
  assert.match(panel.innerHTML, /data-company-order="TM-PAID"/);
  assert.doesNotMatch(panel.innerHTML, /CS-PAID|CS-OPEN/);

  companyMarker('finance').onclick();
  assert.equal(get('company-name').textContent, 'PT. Biz Indonesia Market');
  selectCompanyTab('profile');
  assert.match(get('company-type').textContent, /distributor/i);
  assert.match(panel.innerHTML, /6\s+lantai/);
  assert.match(panel.innerHTML, /2\s+perusahaan/);
  assert.match(panel.innerHTML, /Pengangkut terdaftar.*3\s+perusahaan/);
  selectCompanyTab('rules');
  assert.match(panel.innerHTML, /15\s*%/);
  selectCompanyTab('logistics');
  assert.match(panel.innerHTML, /data-company-order="TM-PAID"/);
  assert.match(panel.innerHTML, /data-company-order="CS-PAID"/);
  assert.match(panel.innerHTML, /id="company-paid-freight"[^>]*>\s*Rp1[.]000[.]000/);
  companyMarker('stock').onclick();
  assert.equal(panel.hidden, false, 'Moving between BIZ floors should preserve the selected company tab.');
  selectCompanyTab('room');
  get('floor-back').onclick();
  assert.equal(get('floor-view').hidden, true);
  assert.equal(get('map').hidden, false);


  selectCompanyTab('room');
  for(const name of [...Object.keys(metadata.company_policy.suppliers),...Object.keys(metadata.company_policy.carriers)]){
    companyMarker(name).onclick();
    state.company_availability ??= {};
    state.company_availability[name]=false;
    state.history=[{tick:state.tick,role:'vendor',vendor:name,title:'Pesanan disiapkan',detail:'Pesanan perusahaan.',
      shipments:[{vendor:'CloudSoft Corp.',quantity:1,route:{carrier:name}}]}];
    vm.runInContext('renderInterior()',context);
    assert.match(get('floor-status').textContent,/Offline/);
    assert.doesNotMatch(get('floor-drawing').innerHTML,/data-person=/,
      name+' has no people or pins in the offline SVG fallback.');
    assert.match(get('floor-roster').innerHTML,/Di luar kantor/);
    if(state.history.length)assert.equal(get('floor-replay').disabled,true);
    state.company_availability[name]=true;
    vm.runInContext('renderInterior()',context);
    assert.match(get('floor-drawing').innerHTML,/data-person="staff-0"/,
      name+' repopulates when the company comes online.');
  }

  auth=null;
  const dialog=get('demo-controls');
  dialog.showModal=function(){this.open=true;};
  dialog.close=function(){this.open=false;};
  const form=get('demo-login');
  form.elements={username:{value:'simulator'},password:{value:'fixture-password'},new_password:{value:''}};
  form.reset=()=>{};
  const beforeDemo=actions.length;
  await get('reset').onclick();
  assert.equal(dialog.open,true,'Reset opens sign-in directly from the district.');
  assert.equal(actions.length,beforeDemo,'Opening sign-in does not reset the world.');
  auth={token:'company-session',user:{role:'company_admin',company_slug:'biz'}};
  await form.onsubmit({preventDefault(){},currentTarget:form});
  assert.equal(dialog.open,false);
  assert.equal(demoAuth.user.role,'simulator_admin');
  assert.equal(auth.token,'company-session','Demo sign-in must leave the company session unchanged.');
  assert.deepEqual(actions.slice(beforeDemo),['/api/auth/login','/api/reset/stock']);
  state.simulation={running:true};
  await get('demo-step').onclick();
  assert.deepEqual(actions.slice(-2),['/api/simulation/control','/api/step/auto'],
    'A demo step pauses the server clock before advancing exactly one turn.');
  assert.equal(state.simulation.running,false);
  let releaseWorldRead;
  pendingWorldRead=new Promise(resolve=>{releaseWorldRead=resolve;});
  const poll=vm.runInContext('advance()',context);
  const beforePendingStep=actions.length;
  const pendingStep=get('demo-step').onclick();
  await get('demo-step').onclick();
  assert.equal(actions.length,beforePendingStep,'Manual turns wait for the current world read.');
  releaseWorldRead();
  await Promise.all([poll,pendingStep]);
  pendingWorldRead=null;
  assert.deepEqual(actions.slice(beforePendingStep),['/api/step/auto'],
    'A click during polling is retained and repeated clicks cannot submit a second turn.');
  console.log('Checked district framing, carrier delivery, dashboards, stock, roster, SVG fallback, and demo sign-in/reset/manual step.');
}

check().catch(error => {
  console.error(error);
  process.exitCode = 1;
});



