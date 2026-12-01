// Run against an isolated, paused server whose world contains an active daytime negotiation.
const assert=require('node:assert/strict');
const path=require('node:path');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE??'playwright-core');
const base=process.env.BIZ_QA_URL??'http://127.0.0.1:8096';
const output=path.resolve(__dirname,'../../../tmp');

(async()=>{
  const browser=await chromium.launch({headless:true,...(process.env.BROWSER_EXECUTABLE?{executablePath:process.env.BROWSER_EXECUTABLE}:{}),
    args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.route('**/district-3d.mjs',async route=>{
    const response=await route.fetch(),source=await response.text();
    await route.fulfill({response,body:source.replace('lastEvent=event;',
      'window.qaFleet=[...fleet.values()];window.qaAmbient=ambientCars;lastEvent=event;')});
  });
  await page.route('**/room-3d.mjs',async route=>{
    const response=await route.fetch(),source=await response.text();
    await route.fulfill({response,body:source.replace('const current=new Set(people.map(person=>person.id));',
      'window.qaRoomActors=actors;const current=new Set(people.map(person=>person.id));')});
  });
  try{
    const response=await page.request.get(base+'/api/world'),actual=await response.json();
    assert.ok(actual.visual_only&&actual.negotiation?.vendor,'Server must expose safe live actor metadata');
    assert.equal(actual.case,null);assert.equal(actual.negotiation.event?.amount,undefined);
    await page.goto(base+'/',{waitUntil:'networkidle'});
    await page.locator('#live-scene .meeting').waitFor({state:'visible'});
    await page.waitForFunction(()=>window.qaAmbient?.length===5);
    const ambientStart=await page.evaluate(()=>qaAmbient.map(({vehicle})=>vehicle.position.toArray()));
    const topRight=async()=>{
      const box=await page.locator('#live-scene').boundingBox(),map=await page.locator('#map').boundingBox();
      assert.ok(box&&map);assert.ok(box.y>=map.y&&box.y-map.y<=15,'Overlay stays at the top');
      assert.ok(Math.abs(map.x+map.width-box.x-box.width)<=15,'Overlay stays on the right');
      assert.ok(box.x>=map.x&&box.x+box.width<=page.viewportSize().width,'Overlay cannot be clipped outside the viewport');
    };
    await topRight();
    await page.screenshot({path:path.join(output,'qa6-negotiation-panel.png')});
    await page.locator('#biz-tower-badge').click();
    await page.locator('#biz-tower-floors [data-floor="deal"]').click();
    const guest=page.locator('#floor-drawing [data-person="visitor"]');
    await guest.waitFor({state:'visible'});
    await page.waitForFunction(()=>window.qaRoomActors?.get('visitor')?.actor.root.visible);
    await guest.click();
    assert.match(await page.locator('#agent-task-company').innerText(),new RegExp(actual.negotiation.vendor.replaceAll('.','\\.')));
    assert.ok(await page.locator('#agent-task-content li').count()>0);
    await page.locator('#agent-task-close').click();
    await page.screenshot({path:path.join(output,'qa6-vendor-room.png')});

    let fixture=structuredClone(actual),version=actual.tick+1;
    await page.route('**/api/world',route=>route.fulfill({json:{...fixture,tick:version}}));
    const update=async change=>{
      fixture={...fixture,...change};version++;
      await page.evaluate(()=>advance());
      await page.waitForFunction(tick=>world.tick===tick,version);
    };
    await update({negotiation:{vendor:'TechMart Inc.',round:1,event:{speaker:'vendor',action:'counter'}}});
    await page.waitForFunction(()=>window.qaRoomActors?.get('visitor')?.person.company==='TechMart Inc.');
    await update({negotiation:null,history:[{tick:version+1,role:'buyer',title:'Pelanggan tiba'}]});
    await page.waitForFunction(()=>!window.qaRoomActors?.has('visitor'));
    await page.locator('#floor-back').click();
    const quote={product:'Laptop',orders:[{vendor:'CloudSoft Corp.',selected_carrier:'JNE',
      options:['JNE','J&T Cargo','Pos Logistik Indonesia'].map(carrier=>({carrier,selected:carrier==='JNE',eligible:true,online:true}))}]};
    await update({history:[{tick:version+1,role:'procurement',title:'Bandingkan penawaran logistik',carrier_quote:quote}]});
    await page.locator('#live-scene .carrier-negotiation-art').waitFor({state:'visible'});
    assert.equal(await page.locator('#live-scene .carrier-data-path').count(),3);
    assert.equal(await page.locator('#live-scene .carrier-data-path.selected').count(),1);
    assert.doesNotMatch(await page.locator('#live-scene').innerText(),/undefined|NaN/);
    await topRight();
    await page.screenshot({path:path.join(output,'qa6-carrier-panel.png')});
    await page.setViewportSize({width:390,height:844});
    await page.waitForTimeout(300);await topRight();
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'No mobile page overflow');
    await page.screenshot({path:path.join(output,'qa6-mobile-panel.png')});
    await page.setViewportSize({width:1440,height:1000});
    await update({history:[{tick:version+1,role:'vendor',title:'Dikemas',shipment:'packing',vendor:'CloudSoft Corp.'}]});
    await page.locator('#live-scene .ship-packing').waitFor({state:'visible'});
    await update({history:[{tick:version+1,role:'stock',title:'Pemeriksaan',inspection:{vendor:'CloudSoft Corp.',product:'Laptop',state:'inspected',damaged:true}}]});
    assert.match(await page.locator('#live-scene').innerText(),/Ada kerusakan/);
    await update({history:[{tick:version+1,role:'stock',title:'Tiba',shipment:'delivered',inspection:{vendor:'CloudSoft Corp.',product:'Laptop',state:'inspected',damaged:false}}]});
    await page.locator('#live-scene .ship-delivered').waitFor({state:'visible'});

    const shipment={id:'qa-finite-trip-1',vendor:'CloudSoft Corp.',route:{carrier:'JNE'}};
    const waiting=()=>[{tick:version+1,role:'stock',title:'Menunggu kedatangan barang'}];
    await update({shipments:[shipment],history:waiting()});
    await page.waitForFunction(()=>qaFleet.some(entry=>entry.shipmentId==='qa-finite-trip-1'&&entry.vehicle.visible));
    const first=await page.evaluate(()=>{const entry=qaFleet.find(e=>e.shipmentId==='qa-finite-trip-1');return {started:entry.started,position:entry.vehicle.position.toArray()};});
    const phases=new Set();
    for(let i=0;i<32;i++){
      const pose=await page.evaluate(()=>{const e=qaFleet.find(e=>e.shipmentId==='qa-finite-trip-1');return {phase:e.vehicle.userData.transportPhase,visible:e.vehicle.visible,started:e.started};});
      phases.add(pose.phase);assert.equal(pose.started,first.started,'Unrelated logs never restart a journey');
      if(pose.phase==='complete'){assert.equal(pose.visible,false);break;}
      if(i%4===0)await update({history:waiting()});
      await page.waitForTimeout(270);
    }
    for(const phase of ['approach','pickup','delivery','arrived','returning','complete'])assert.ok(phases.has(phase),'Missing phase '+phase);
    assert.equal(fixture.shipments.length,1,'Visual completion does not forge business receipt');
    const ambientEnd=await page.evaluate(()=>qaAmbient.map(({vehicle})=>vehicle.position.toArray()));
    assert.ok(ambientStart.some((p,i)=>p.some((v,j)=>Math.abs(v-ambientEnd[i][j])>.1)));
    await page.reload({waitUntil:'networkidle'});
    await page.waitForFunction(()=>Array.isArray(window.qaFleet));
    assert.equal(await page.evaluate(()=>qaFleet.some(e=>e.vehicle.visible)),false,'Completed trip never replays on refresh');
    const second={...shipment,id:'qa-finite-trip-2'},third={...shipment,id:'qa-finite-trip-3'};
    await update({shipments:[shipment,second,third],history:waiting()});
    await page.waitForFunction(()=>qaFleet.some(e=>e.shipmentId==='qa-finite-trip-2'&&e.vehicle.visible));
    await page.waitForFunction(()=>qaFleet.some(e=>e.shipmentId==='qa-finite-trip-3'&&e.vehicle.visible),null,{timeout:15000});
    await update({shipments:[],history:[{tick:version-20,role:'vendor',shipment:'shipping'}]});
    await page.waitForFunction(()=>qaFleet.every(e=>!e.vehicle.visible));
    await page.locator('#live-scene').waitFor({state:'hidden'});
    await update({run_id:actual.run_id+'-new',shipments:[shipment],history:waiting()});
    await page.waitForFunction(()=>qaFleet.some(e=>e.shipmentId==='qa-finite-trip-1'&&e.vehicle.visible));
    assert.deepEqual(errors,[]);
    console.log(JSON.stringify({vendorGuest:true,changedVendor:true,removedGuest:true,topRightDesktopMobile:true,
      threeCarrierActors:true,packingInspectionArrival:true,ambientCars:5,phases:[...phases],noRefreshReplay:true,
      sameLaneQueue:true,newRunResets:true,errors}));
  }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
