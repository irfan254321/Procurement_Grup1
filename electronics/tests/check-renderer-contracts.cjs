/* Byte-for-byte markup contracts recorded before renderer extraction. */
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');

function element() {
  return {
    dataset: {}, hidden: false, innerHTML: '', textContent: '', children: [], queries: new Map(),
    append(...children) { this.children.push(...children); },
    prepend(...children) { this.children.unshift(...children); },
    querySelectorAll() { return []; },
    querySelector(selector) {
      if (selector.includes('select')) return null;
      if (!this.queries.has(selector)) this.queries.set(selector, element());
      return this.queries.get(selector);
    },
  };
}

function markup(node) {
  return {html: node.innerHTML, children: node.children.map(markup), queries: [...node.queries].map(([key,value]) => [key,markup(value)])};
}

const context = vm.createContext({
  world: null,
  $: () => null, productLabel: String, rupiah: String, percent: String, Intl,
  document: {body: {dataset: {}}, createElement: element, getElementById: () => null},
  renderProcurementPlans(panel, data) { panel.innerHTML = 'plan:' + JSON.stringify(data); },
  renderDirectorWorkspace(panel, data) { panel.innerHTML = 'director:' + JSON.stringify(data); },
});
for (const file of ['format.js','floor-workspace.js']) {
  vm.runInContext(fs.readFileSync(path.join(__dirname,'../web',file),'utf8'),context);
}
const product = {sku:'Laptop',name:'Laptop',category:'Laptop',brand:'Lenovo',model:'Model <&>',display_name:'Lenovo Model <&>',units:3,unit_price_idr:7499000,retail_idr:7499000};
const results = {};
for (const floor of ['seller','stock','finance','deal','procurement','company','director','unknown']) {
  for (const populated of [false,true]) {
    const data = {
      floor,company:'jne',online:populated,catalogue:populated?[product]:[],supplier_catalogue:[],
      products:[product],inventory:[product],customers:[],results:[],receipts:[],invoices:[],
      supplier:{stock:{Laptop:3}},suppliers:{Cloud:{stock:{Laptop:4},capacity_remaining:4,lead_days:2}},
      schedule:populated?[{cycle:'RFQ-1',order_key:'PO-1',product:'Laptop',units:7,eta_day:4,state:'Sepakat',day:2}]:[],
      rounds:populated?[{cycle:'RFQ-1',vendor:'Cloud',round:1,action:'accept',amount:10}]:[],
      orders:[],plans:{plans:[]},daily_demand:[],
      finance:{cash:10,fund:5,reserved:0,balance_sheet:{total_assets:10,total_liabilities:0,equity:10},profit_report:{periods:populated?[{month:2,sales:20,cogs:10,operating_expenses:0,net_profit:10}]:[]},cash_flow:{periods:[],legacy_categories_before_tick:populated?0:null}},
    };
    const panel=element();
    context.renderFloorData(panel,data);
    results[floor+'/'+populated]=createHash('sha256').update(JSON.stringify(markup(panel))).digest('hex');
  }
}
const fixture=path.join(__dirname,'fixtures/renderer-contracts.json');
if(process.argv.includes('--record')) {
  fs.mkdirSync(path.dirname(fixture),{recursive:true});
  fs.writeFileSync(fixture,JSON.stringify(results,null,2)+'\n');
} else {
  assert.deepEqual(results,JSON.parse(fs.readFileSync(fixture,'utf8')));
  console.log('Verified 16 pre-refactor workspace markup contracts byte for byte.');
}
