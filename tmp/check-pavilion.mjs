import * as THREE from '../electronics/web/three/three.module.min.js';
import {buildDecorativePavilion,ROAD_Z,ROAD_WIDTH,MEADOW_SIZE} from '../electronics/web/district-scenery.mjs';
import fs from 'node:fs';
import assert from 'node:assert/strict';
const scene=new THREE.Scene(),building=buildDecorativePavilion(scene);
const bounds=new THREE.Box3().setFromObject(building);
assert.equal(building.position.x,0);assert.equal(building.position.z,-25);
assert.ok(bounds.max.z<ROAD_Z[0]-ROAD_WIDTH/2-.5,'Pavilion must stay north of the road.');
assert.ok(bounds.min.z>=-MEADOW_SIZE.depth/2,'Pavilion must remain in the meadow.');
building.traverse(o=>{assert.equal(o.userData.role,undefined);if(o.material)assert.ok(!o.material.map);});
building.position.z=0;scene.updateMatrixWorld(true);
const camera=new THREE.OrthographicCamera(-9.5,9.5,7.4,-7.4,.1,100);camera.position.set(14,13,18);camera.lookAt(0,1.7,0);camera.updateMatrixWorld(true);
const triangles=[],light=new THREE.Vector3(-.35,.8,.5).normalize(),toCamera=camera.position.clone().normalize();
scene.traverse(o=>{
 if(!o.isMesh)return;
 const g=o.geometry,pos=g.getAttribute('position'),index=g.getIndex();
 for(let i=0;i<(index?index.count:pos.count);i+=3){
  const vertices=[0,1,2].map(k=>new THREE.Vector3().fromBufferAttribute(pos,index?index.getX(i+k):i+k).applyMatrix4(o.matrixWorld));
  const normal=vertices[1].clone().sub(vertices[0]).cross(vertices[2].clone().sub(vertices[0])).normalize();
  if(o.material.side!==THREE.DoubleSide&&normal.dot(toCamera)<0)continue;
  const lighting=.57+.43*Math.max(0,normal.dot(light));
  const color=o.material.color.clone().convertLinearToSRGB();
  const depth=vertices.reduce((v,p)=>v+p.clone().applyMatrix4(camera.matrixWorldInverse).z,0)/3;
  const points=vertices.map(p=>{p.project(camera);return [(p.x+1)*450,(1-p.y)*350];});
  triangles.push({depth,points,color:[color.r,color.g,color.b].map(c=>Math.round(Math.min(1,c*lighting)*255))});
 }
});
triangles.sort((a,b)=>a.depth-b.depth);fs.writeFileSync('tmp/pavilion-triangles.json',JSON.stringify(triangles));
console.log('Verified north-of-CloudSoft placement, meadow bounds and non-interactive decoration.');
