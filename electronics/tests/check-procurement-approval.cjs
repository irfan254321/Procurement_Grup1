const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const path=require('node:path');

function node(tag='div'){
  return {
    tag,dataset:{},children:[],value:'',textContent:'',
    prepend(child){this.children.unshift(child);},
    append(child){this.children.push(child);},
    setAttribute(){},
    querySelector(selector){
      if(selector==='select')return this.select??null;
      if(selector==='.procurement-plan-tables')return this.tables??null;
      return null;
    },
    querySelectorAll(selector){return selector==='button'?this.children.filter(child=>child.tag==='button'):[];},
    set innerHTML(value){
      this.markup=value;
      if(value.includes('procurement-plan-select')){
        this.select=node('select');this.tables=node();
      }
    },
    get innerHTML(){return this.markup??'';},
    focus(){},
  };
}
const context=vm.createContext({
  document:{createElement:node,getElementById:()=>null,activeElement:null},
  esc:value=>String(value??''),rupiah:value=>'Rp'+value,Intl,
});
vm.runInContext(fs.readFileSync(path.join(__dirname,'../web/procurement-plans.js'),'utf8'),context);
const plan=(state='pending',revision=1)=>({
  run_id:'run',active_rfq:null,plans:[{rfq:'RFQ-1',tick:25,product:'Laptop',requested_units:6,
    human_approval:{state,revision,deadline_day:4,reasons:[]},
    need:{dataset:{source:'Riwayat BIZ',observation_days:7,method:'EWMA',forecast:{forecast_3_days:9,dynamic_rop:3},stock:0,incoming:0}},
  }],
});
(async()=>{
  const container=node();
  const calls=[];
  const decide=async payload=>{calls.push(payload);return {status:200,data:plan('approved',2)};};
  context.renderProcurementPlans(container,plan(),decide);
  let form=container.tables.children.find(child=>child.tag==='form');
  assert.deepEqual(form.querySelectorAll('button').map(button=>button.value),['approve','revise','reject']);
  await form.onsubmit({preventDefault(){},submitter:{value:'approve'}});
  assert.equal(calls.length,1);
  assert.equal(calls[0].rfq,'RFQ-1');
  assert.equal(calls[0].run_id,'run');
  assert.equal(calls[0].revision,1);
  assert.equal(container.tables.children.some(child=>child.tag==='form'),false);
  context.renderProcurementPlans(container,plan('stale',3),decide);
  form=container.tables.children.find(child=>child.tag==='form');
  assert.deepEqual(form.querySelectorAll('button').map(button=>button.value),['revise','reject']);
  await form.onsubmit({preventDefault(){},submitter:{value:'reject'}});
  assert.equal(calls.length,1);
  form.children[0].value='Harga berubah';
  await form.onsubmit({preventDefault(){},submitter:{value:'revise'}});
  assert.equal(calls[1].revision,3);
  assert.equal(calls[1].reason,'Harga berubah');
  delete container.dataset.planSignature;
  context.renderProcurementPlans(container,plan(),async()=>({status:403,data:{error:'Ditolak'}}));
  form=container.tables.children.find(child=>child.tag==='form');
  await form.onsubmit({preventDefault(){},submitter:{value:'approve'}});
  assert.match(container.textContent,/Login kembali/);
  console.log('Checked shared approval controls, revision payload, same-tick updates, reasons and access rejection.');
})().catch(error=>{console.error(error);process.exitCode=1;});
