const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const web=path.join(__dirname,'../web');
const html=fs.readFileSync(path.join(web,'index.html'),'utf8');
const modes=[...html.matchAll(/<option value="([^"]+)">/g)].map(match=>match[1]);
const extra=['approval_wait','approval_decision','supplier_offline','carrier_offline','access_control','closing_time','restart_recovery'];
for(const mode of extra)assert.ok(modes.includes(mode),mode+' must be selectable without search.');
for(const id of ['scenario-description','scenario-selected','scenario-steps','scenario-expected'])assert.ok(html.includes('id="'+id+'"'));
const nodes=new Map();const get=id=>{if(!nodes.has(id))nodes.set(id,{value:'auto',textContent:'',innerHTML:'',hidden:false});return nodes.get(id);};
const catalog=[{id:'auto',label:'Otomatis · awal acak',description:'Semua skenario',steps:'Lihat pilihan',expected:'Manual approval'},...extra.map(id=>({id,label:id,description:'Kondisi '+id,steps:'Langkah '+id,expected:'Hasil '+id}))];
const context=vm.createContext({$:get,esc:String,models:{scenario_catalog:catalog},world:{mode:'auto',scenario:{id:'carrier_offline',label:'Ekspedisi offline',description:'JNE ditutup.'}}});
const source=fs.readFileSync(path.join(web,'app.js'),'utf8');
vm.runInContext(source.slice(0,source.indexOf('const offices =')),context);
context.configureScenarioOptions(context.models);
assert.equal((get('scenario').innerHTML.match(/<option/g)||[]).length,catalog.length);
for(const mode of extra){get('scenario').value=mode;get('scenario').onchange();assert.equal(get('scenario-description').textContent,'Kondisi '+mode);assert.equal(get('scenario-steps').textContent,'Langkah '+mode);assert.equal(get('scenario-expected').textContent,'Hasil '+mode);assert.equal(context.activeMode({mode,scenario:{id:mode}}),mode);}
get('scenario').value='auto';context.renderScenarioGuide();assert.equal(get('scenario-description').textContent,'Semua skenario');assert.match(get('scenario-selected').textContent,/Ekspedisi offline.*JNE ditutup/);
assert.equal(context.activeMode({mode:'unknown'}),'auto');
console.log('Checked seven new scenario choices, guide updates, actual random selection display, and mode restoration.');
