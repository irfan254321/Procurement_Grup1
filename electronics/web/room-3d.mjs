import {applyDaylight} from './daylight.mjs';
import * as THREE from './three/three.module.min.js';
import {buildRoomStage,roomSeats,showroomPositions,showroomProducts,showroomCategory,sellerBooths,sellerRoomSize} from './room-stage.mjs';

import {studio} from './studio.mjs';
import {createCharacter} from './character-3d.mjs';
import {loadPolyAssets} from './poly-assets.mjs';

export const roomEntrance = [10.25, 8.18];

export const roomWalkClearance=.2;
const inside=(point,box)=>point[0]>box.minX&&point[0]<box.maxX&&point[1]>box.minZ&&point[1]<box.maxZ;
const padded=box=>({...box,minX:box.minX-roomWalkClearance,maxX:box.maxX+roomWalkClearance,
  minZ:box.minZ-roomWalkClearance,maxZ:box.maxZ+roomWalkClearance});
const standardBounds = {maxX:10.78,maxZ:8.18};
const inRoom=(point,bounds)=>point[0]>=.22&&point[0]<=bounds.maxX&&point[1]>=.22&&point[1]<=bounds.maxZ;

export function resolveRoomPoint(point,obstacles,bounds=standardBounds){
  const blockers=obstacles.filter(box=>box.kind!=='chair'||!inside(point,box)).map(padded);
  const blocked=candidate=>!inRoom(candidate,bounds)||blockers.some(box=>inside(candidate,box));
  if(!blocked(point))return point.slice();
  const candidates=[];
  for(const box of blockers){
    candidates.push([box.minX-.02,point[1]],[box.maxX+.02,point[1]],
      [point[0],box.minZ-.02],[point[0],box.maxZ+.02]);
    for(const x of [box.minX-.02,box.maxX+.02])for(const z of [box.minZ-.02,box.maxZ+.02])candidates.push([x,z]);
  }
  candidates.push([Math.min(bounds.maxX,Math.max(.22,point[0])),Math.min(bounds.maxZ,Math.max(.22,point[1]))]);
  return candidates.filter(candidate=>!blocked(candidate)).sort((a,b)=>
    Math.hypot(a[0]-point[0],a[1]-point[1])-Math.hypot(b[0]-point[0],b[1]-point[1]))[0]??null;
}

export function roomSegmentClear(from,to,obstacles){
  for(const box of obstacles){
    let near=0,far=1;
    for(const [axis,min,max] of [[0,box.minX,box.maxX],[1,box.minZ,box.maxZ]]){
      const delta=to[axis]-from[axis];
      if(Math.abs(delta)<1e-10){
        if(from[axis]<=min||from[axis]>=max){near=2;break;}
      }else{
        const a=(min-from[axis])/delta,b=(max-from[axis])/delta;
        near=Math.max(near,Math.min(a,b));
        far=Math.min(far,Math.max(a,b));
      }
    }
    if(near<far&&near<=1&&far>=0)return false;
  }
  return true;
}

export function planRoomPresence(from,to,now,delay=0,obstacles=[],bounds=standardBounds){
  const start=resolveRoomPoint(from,obstacles,bounds),goal=resolveRoomPoint(to,obstacles,bounds);
  if(!start||!goal)return null;
  // A seated worker may stand up from their own chair or dock at their workstation.
  const blockers=obstacles.filter(box=>box.kind!=='chair'||(!inside(start,box)&&!inside(goal,box))).map(padded);
  const nodes=[start,goal];
  for(const box of blockers)for(const x of [box.minX-.02,box.maxX+.02])for(const z of [box.minZ-.02,box.maxZ+.02]){
    const point=[x,z];
    if(inRoom(point,bounds)&&!blockers.some(other=>inside(point,other)))nodes.push(point);
  }
  const distance=nodes.map(()=>Infinity),previous=nodes.map(()=>-1),visited=new Set();
  distance[0]=0;
  for(let pass=0;pass<nodes.length;pass++){
    let current=-1;
    for(let index=0;index<nodes.length;index++){
      if(!visited.has(index)&&(current<0||distance[index]<distance[current]))current=index;
    }
    if(current<0||distance[current]===Infinity)break;
    if(current===1)break;
    visited.add(current);
    for(let next=0;next<nodes.length;next++){
      if(visited.has(next)||!roomSegmentClear(nodes[current],nodes[next],blockers))continue;
      const candidate=distance[current]+Math.hypot(nodes[next][0]-nodes[current][0],nodes[next][1]-nodes[current][1]);
      if(candidate<distance[next]){distance[next]=candidate;previous[next]=current;}
    }
  }
  if(distance[1]===Infinity)return null;
  const points=[];
  for(let index=1;index>=0;index=previous[index])points.unshift(nodes[index]);
  const lengths=points.slice(1).map((point,i)=>Math.hypot(point[0]-points[i][0],point[1]-points[i][1]));
  return {points,lengths,total:distance[1],started:now+delay};
}

export function sampleRoomPresence(motion, now, reducedMotion=false) {
  const distance=reducedMotion?motion.total:Math.max(0,now-motion.started)*(motion.speed??.0035);
  if(distance>=motion.total)return {position:motion.points.at(-1),done:true,moving:false};
  let remaining=distance;
  for(let index=0;index<motion.lengths.length;index++){
    const length=motion.lengths[index];
    if(length===0)continue;
    if(remaining<=length){
      const from=motion.points[index],to=motion.points[index+1],t=remaining/length;
      return {position:[from[0]+(to[0]-from[0])*t,from[1]+(to[1]-from[1])*t],
              facing:Math.atan2(to[0]-from[0],to[1]-from[1]),done:false,moving:now>motion.started};
    }
    remaining-=length;
  }
  return {position:motion.points.at(-1),done:true,moving:false};
}

export function frameRoomCamera(camera,role){
  const store=role==='seller';
  const {width,depth}=store?sellerRoomSize:{width:11,depth:8};
  const x=width/2,z=depth/2;
  const scale=store?1.73:1;
  camera.left=-9.4*scale;
  camera.right=9.4*scale;
  camera.top=5.5*scale;
  camera.bottom=-5.5*scale;
  camera.position.set(x+10,11.8,z+12);
  camera.lookAt(x,.93,z);
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld();
}

export function roomAgentLabelPoint(actor,camera,seated=false,target=new THREE.Vector3()){
  // Anchor UI to the character's location, not the animated head/breathing rig.
  actor.root.getWorldPosition(target);
  target.y+=seated?1.49:1.72;
  return target.project(camera);
}

export function pickShowroomBooth(camera,stage,pointer){
  if(!stage?.userData.boothTargets?.length)return null;
  const ray=new THREE.Raycaster();
  ray.setFromCamera(pointer,camera);
  const hit=ray.intersectObjects(stage.userData.boothTargets,true)[0];
  for(let item=hit?.object;item&&item!==stage;item=item.parent){
    if(item.userData.boothCategory)return item.userData.boothCategory;
  }
  return null;
}

export async function createRoom3D() {
  const assets=await loadPolyAssets(['laptop','monitor','printer','sofa']);
  const renderer = new THREE.WebGLRenderer({antialias:true,alpha:false});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.5));
  renderer.setSize(940,550,false);
  renderer.domElement.className='floor-art floor-webgl';
  renderer.domElement.setAttribute('aria-hidden','true');
  const scene=new THREE.Scene();
  scene.background=new THREE.Color('#daeae9');
  studio(renderer,scene);
  const camera=new THREE.OrthographicCamera(-9.4,9.4,5.5,-5.5,.1,80);
  frameRoomCamera(camera);
  const lowMotion=window.matchMedia('(prefers-reduced-motion: reduce)');
  const actors=new Map();
  const point=new THREE.Vector3();
  let stage, stageKey, roomIdentity, mount, frame=0, wasOffline;
  let selectBooth, openPlan;
  function pointerInRoom(event){
    const bounds=renderer.domElement.getBoundingClientRect();
    if(!bounds.width||!bounds.height)return null;
    return new THREE.Vector2(
      2*(event.clientX-bounds.left)/bounds.width-1,
      1-2*(event.clientY-bounds.top)/bounds.height,
    );
  }
  function planAtPointer(pointer){
    if(!pointer||!openPlan||!stage?.userData.planBoard)return false;
    const ray=new THREE.Raycaster();
    ray.setFromCamera(pointer,camera);
    return ray.intersectObject(stage.userData.planBoard).length>0;
  }
  renderer.domElement.addEventListener('click',event=>{
    const pointer=pointerInRoom(event);
    if(planAtPointer(pointer)){openPlan();return;}
    const booth=selectBooth&&pointer?pickShowroomBooth(camera,stage,pointer):null;
    if(booth)selectBooth(booth);
  });
  renderer.domElement.addEventListener('pointermove',event=>{
    const pointer=pointerInRoom(event);
    const interactive=planAtPointer(pointer)||(selectBooth&&pointer&&pickShowroomBooth(camera,stage,pointer));
    renderer.domElement.style.cursor=interactive?'pointer':'';
  });
  renderer.domElement.addEventListener('pointerleave',()=>{renderer.domElement.style.cursor='';});
  const workModes={type:'type',scan:'inspect',inspect:'inspect',read:'inspect',stamp:'type',talk:'present',mail:'carry',walk:'walk',carry:'carry'};
  const workProps={scan:'paper',mail:'paper',carry:'box'};

  function turn(facing,targetX,targetZ,currentX,currentZ){
    return Math.hypot(targetX-currentX,targetZ-currentZ)>.025?
      Math.atan2(targetX-currentX,targetZ-currentZ):facing;
  }

  function draw(time){
    frame=0;
    if(!mount?.isConnected||!mount.getClientRects().length)return;
    for(const state of actors.values()){
      const {actor,person,job,seat}=state;
      const {root}=actor;
      if(state.presence){
        const pose=sampleRoomPresence(state.presence,time,lowMotion.matches);
        root.position.set(pose.position[0],0,pose.position[1]);
        root.visible=!(pose.done&&state.offline);
        if(pose.facing!==undefined)root.rotation.y=pose.facing;
        actor.animate(pose.moving?'walk':'idle',time/1000,{reducedMotion:lowMotion.matches,seated:false});
        if(person.pin){
          person.pin.hidden=!root.visible;
          if(!person.pin.matches(':hover,:focus-visible')){
            roomAgentLabelPoint(actor,camera,false,point);
            person.pin.style.left=50+50*point.x+'%';
            person.pin.style.top=50-50*point.y+'%';
          }
        }
        if(!pose.done)continue;
        state.presence=null;
        state.fromX=root.position.x;
        state.fromY=root.position.z;
        state.started=time;
        state.route=planRoomPresence([state.fromX,state.fromY],[state.toX,state.toY],time,0,
          stage.userData.walkObstacles,stage.userData.walkBounds);
        state.travel=(state.route?.total??0)/3.5;
      }
      if(state.offline){
        root.visible=false;
        if(person.pin)person.pin.hidden=true;
        continue;
      }
      root.visible=true;
      if(person.pin)person.pin.hidden=false;
      const age=(time-state.started)/1000;
      const pose=state.route?sampleRoomPresence(state.route,time,lowMotion.matches):null;
      const moving=!!pose?.moving&&!pose.done;
      if(pose)root.position.set(pose.position[0],0,pose.position[1]);
      root.rotation.y=moving?pose.facing:state.facing;
      const working=age<state.travel+2.7;
      const arrival=working&&(person.enters||person.called)&&job.kind==='idle';
      const seated=!!seat&&!moving;
      const deskMode=job.kind==='talk'&&working?'present':job.kind==='scan'&&working?'read':seat?.work;
      const mode=moving?'walk':seated?(person.offline?'sit':deskMode):
        working?(workModes[job.kind]??(arrival?'wave':'idle')):'idle';
      actor.animate(mode,time/1000,{
        reducedMotion:lowMotion.matches,seated,prop:working&&!seated?(job.prop??workProps[job.kind]):undefined,
      });
      if(person.pin&&!person.pin.matches(':hover,:focus-visible')){
        roomAgentLabelPoint(actor,camera,seated,point);
        person.pin.style.left=50+50*point.x+'%';
        person.pin.style.top=50-50*point.y+'%';
      }
    }
    const occupied=[];
    const width=mount.clientWidth,height=mount.clientHeight;
    const pins=[...actors.values()].map(state=>state.person.pin).filter(pin=>pin&&!pin.hidden);
    pins.sort((a,b)=>Number(b.matches(':hover,:focus-visible'))-Number(a.matches(':hover,:focus-visible')));
    for(const pin of pins){
      const w=pin.offsetWidth,h=pin.offsetHeight;
      const x=Math.max(w/2+3,Math.min(width-w/2-3,parseFloat(pin.style.left)*width/100));
      let bottom=parseFloat(pin.style.top)*height/100;
      if(!pin.matches(':hover,:focus-visible')){
        for(let attempt=0;attempt<pins.length;attempt++){
          const overlap=occupied.find(rect=>x+w/2>rect.left-4&&x-w/2<rect.right+4&&bottom>rect.top-4&&bottom-h<rect.bottom+4);
          if(!overlap)break;
          bottom=overlap.top-5;
        }
        pin.style.left=x/width*100+'%';pin.style.top=bottom/height*100+'%';
      }
      occupied.push({left:x-w/2,right:x+w/2,top:bottom-h,bottom});
    }
    renderer.render(scene,camera);
    frame=requestAnimationFrame(draw);
  }

  function labelProducts(node,role,products,selectedBooth){
    if(role==='seller'){
      if(node.firstElementChild?.dataset.boothLabel!==sellerBooths[0].category){
        node.replaceChildren(...sellerBooths.map(({category,color})=>{
          const label=document.createElement('button');
          label.type='button';
          label.className='room-product-label booth-select';
          label.dataset.boothLabel=category;
          label.style.setProperty('--booth-color',color);
          const name=document.createElement('strong');
          name.textContent='Booth '+category;
          const stock=document.createElement('span');
          label.append(name,stock);
          // Labels use the stable room container's delegated click handler.
          // They must keep working when a frame replaces actors or callbacks.
          label.setAttribute('aria-label','Lihat produk booth '+category);
          label.title='Klik untuk melihat merek, model, harga, dan ketersediaan';
          return label;
        }));
      }
      for(const [index,{category,x,z}] of sellerBooths.entries()){
        const label=node.children[index];
        const variants=products.filter(product=>showroomCategory(product)===category);
        const available=variants.filter(product=>product.units>0).length;
        label.lastElementChild.textContent=available+' dari '+variants.length+' model tersedia';
        label.setAttribute('aria-pressed',String(category===selectedBooth));
        label.classList.toggle('sold-out',available===0);
        point.set(x,2.52,z-.52).project(camera);
        label.style.left=50+50*point.x+'%';
        label.style.top=50-50*point.y+'%';
      }
      return;
    }
    const positions=showroomPositions[role]??[];
    const heights=[1.45,1.78,1.43];
    node.replaceChildren(...positions.map(([x,z],index)=>{
      const name=showroomProducts[index];
      const stock=products.some(product=>showroomCategory(product)===name&&product.units>0);
      const label=document.createElement('span');
      label.className='room-product-label'+(stock>0?'':' sold-out');
      label.textContent=stock>0?name:name+' · Habis';
      point.set(x,stock>0?heights[index]:1,z).project(camera);
      label.style.left=50+50*point.x+'%';
      label.style.top=50-50*point.y+'%';
      return label;
    }));
  }

  function clearActors(){
    for(const {actor} of actors.values()){
      actor.root.removeFromParent();
      actor.dispose();
    }
    actors.clear();
  }

  function update(node,productLabels,key,room,role,people,activityKey,replay=false,products=[],uniform=room.color,
    {selectedBooth,onSelectBooth,planButton,onOpenPlan,calendar}={}){
    applyDaylight(scene,calendar);
    selectBooth=role==='seller'?onSelectBooth:undefined;
    openPlan=['seller','stock','finance','procurement','deal','director'].includes(role)?onOpenPlan:undefined;
    if(roomIdentity!==key){
      clearActors();
      roomIdentity=key;
      wasOffline=undefined;
    }
    if(stageKey!==room){
      if(stage){
        scene.remove(stage);
        const stageResources=new Set();
        stage.traverse(item=>{
          for(let ancestor=item;ancestor!==stage;ancestor=ancestor.parent){
            if(ancestor.userData.polyAsset)return;
          }
          if(item.geometry)stageResources.add(item.geometry);
          if(item.isInstancedMesh)item.dispose();
          for(const material of Array.isArray(item.material)?item.material:[item.material]){
            if(material){
              if(material.map)stageResources.add(material.map);
              stageResources.add(material);
            }
          }
        });
        stageResources.forEach(resource=>resource.dispose());
      }
      stage=buildRoomStage(THREE,scene,room,role,assets);
      stageKey=room;
      frameRoomCamera(camera,role);
      stage.updateMatrixWorld(true);
    }
    if(planButton&&stage.userData.planBoard){
      stage.userData.planBoard.getWorldPosition(point);
      point.y+=.55;
      point.project(camera);
      planButton.style.left=50+50*point.x+'%';
      planButton.style.top=50-50*point.y+'%';
    }
    const entrance=stage.userData.entrance??roomEntrance;
    const {walkObstacles,walkBounds}=stage.userData;
    stage.userData.setStock(products);
    stage.userData.selectBooth?.(selectedBooth);
    labelProducts(productLabels,role,products,selectedBooth);
    if(mount!==node||renderer.domElement.parentElement!==node){
      mount=node;
      node.replaceChildren(renderer.domElement);
    }
    const current=new Set(people.map(person=>person.id));
    for(const [id,state] of actors){
      if(current.has(id))continue;
      state.actor.root.removeFromParent();
      state.actor.dispose();
      actors.delete(id);
    }
    for(const [index,person] of people.entries()){
      let existing=actors.get(person.id);
      if(existing&&existing.person.company!==person.company){
        existing.actor.root.removeFromParent();existing.actor.dispose();actors.delete(person.id);existing=null;
      }
      const offline=person.offline===true;
      if(!existing&&offline){
        if(person.pin)person.pin.hidden=true;
        continue;
      }
      const customer=person.id.startsWith('customer-');
      const state=existing??{actor:createCharacter({role:customer?'customer':person.role??role,variant:person.variant??index,
        gender:person.gender,jacket:customer?undefined:person.uniform??uniform,briefcase:false})};
      const {root}=state.actor;
      if(!existing){
        root.scale.setScalar(.72);
        scene.add(root);
      }
      const job=person.jobMotion??{kind:'idle',label:''};
      const seat=!job.to&&job.kind!=='carry'&&job.kind!=='walk'?roomSeats[role]?.[person.id]:null;
      const target=resolveRoomPoint(job.to??[seat?.x??person.x,seat?.z??person.y],walkObstacles,walkBounds);
      if(!target)continue;
      const [toX,toY]=target;
      if(!existing||state.activity!==activityKey||state.toX!==toX||state.toY!==toY||state.job.kind!==job.kind||replay){
        const enter=(!existing||replay)&&(person.enters||person.called);
        const restockStart=role==='seller'&&job.kind==='carry'&&(!existing||replay);
        const initial=job.from&&(!existing||replay)?job.from:null;
        const fromX=enter?entrance[0]:initial?.[0]??(restockStart?person.x:existing?root.position.x:toX);
        const fromY=enter?entrance[1]:initial?.[1]??(restockStart?person.y:existing?root.position.z:toY);
        const route=planRoomPresence([fromX,fromY],[toX,toY],performance.now(),0,walkObstacles,walkBounds);
        const speed=role==='seller'?6.1:3.5;
        if(route)route.speed=speed/1000;
        Object.assign(state,{fromX,fromY,toX,toY,started:performance.now(),activity:activityKey,seat,
          route,travel:(route?.total??0)/speed,facing:seat?.facing??job.facing??turn(.65,toX,toY,fromX,fromY),job});
      }
      if((existing&&state.offline!==offline)||(!existing&&wasOffline===true&&!offline)){
        const start=existing&&root.visible?[root.position.x,root.position.z]:entrance;
        const destination=offline?entrance:[toX,toY];
        state.presence=planRoomPresence(start,destination,performance.now(),index*180,walkObstacles,walkBounds);
        if(state.presence)state.presence.speed=.0045;
        root.position.set(start[0],0,start[1]);
        root.visible=true;
      }
      state.offline=offline;
      state.person=person;
      if(person.pin)person.pin.hidden=offline&&!state.presence;
      actors.set(person.id,state);
    }
    wasOffline=people.length>0&&people.every(person=>person.offline);
    if(!frame)frame=requestAnimationFrame(draw);
  }
  return {update, stop(){
    cancelAnimationFrame(frame);
    frame=0;
  }};
}
