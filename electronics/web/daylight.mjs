// Shared lighting clock; update existing lights instead of rebuilding geometry.
export function applyDaylight(scene,clock){
  if(!clock)return;
  const hour=clock.minute/60;
  const daylight=Math.max(0,Math.sin((hour-6)*Math.PI/12));
  const dayColor=scene.background.clone().set('#d5e6ec');
  scene.background.set('#14263c').lerp(dayColor,daylight);
  for(const light of scene.children.filter(node=>node.isLight)){
    light.userData.dayIntensity??=light.intensity;
    light.intensity=light.userData.dayIntensity*(.24+.76*daylight);
  }
  if(scene.userData.lightChildCount!==scene.children.length){
    const materials=new Set();
    scene.traverse(node=>{if(node.userData.nightLamp&&node.material?.emissive)materials.add(node.material);});
    scene.userData.nightMaterials=[...materials];scene.userData.lightChildCount=scene.children.length;
  }
  for(const material of scene.userData.nightMaterials){
    material.emissive.set('#ffdb87');material.emissiveIntensity=daylight>.05?.02:.8;
  }
}
