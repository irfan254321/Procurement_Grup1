const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const context=vm.createContext({$:()=>null,esc:String,productLabel:x=>x,rupiah:String,percent:v=>(v*100).toFixed(2)+'%',document:{},Intl});
vm.runInContext(fs.readFileSync(path.join(__dirname,'../web/floor-workspace.js'),'utf8'),context);
const panel={innerHTML:'',querySelector:()=>({dataset:{runId:""},replaceWith(){}}),querySelectorAll:()=>[]};context.panel=panel;
context.data={floor:'company',online:true,company:'jne',catalogue:[],rounds:[],schedule:[{order_key:'PO-3',product:'Laptop',product_label:'Lenovo IdeaPad Slim 3i',units:7,eta_day:4,gps_iot_status:'Dalam perjalanan'}]};
vm.runInContext('renderFloorData(panel,data)',context);assert.match(panel.innerHTML,/Lenovo IdeaPad Slim 3i/);assert.match(panel.innerHTML,/<td>7<\/td>/);assert.match(panel.innerHTML,/Hari 4/);
context.data={floor:'deal',rounds:[],schedule:[{cycle:'RFQ-1',partner:'CloudSoft',state:'Sepakat',stage:'Negosiasi harga',day:2}]};vm.runInContext('renderFloorData(panel,data)',context);assert.match(panel.innerHTML,/Sepakat/);assert.match(panel.innerHTML,/Negosiasi harga/);
context.data={floor:'finance',invoices:[{id:'PO-1',vendor:'CloudSoft',invoice:111,vat:11,status:'paid'}],finance:{cash:10,fund:5,reserved:0,balance_sheet:{total_assets:10,total_liabilities:0,equity:10},profit_report:{periods:[{month:2,gross_profit:0,net_profit:0}]}}};vm.runInContext('renderFloorData(panel,data)',context);assert.match(panel.innerHTML,/Laba bersih · bulan 2/);assert.doesNotMatch(panel.innerHTML,/workspace-finance-action|Pencatatan beban & pajak/);assert.match(panel.innerHTML,/PPN/);
vm.runInContext(fs.readFileSync(path.join(__dirname,'../web/procurement-plans.js'),'utf8'),context);assert.equal(vm.runInContext('forecastUnits(4.684)',context),'4,68');assert.equal(vm.runInContext('forecastUnits(1234.5)',context),'1.234,5');
console.log('Verified carrier units/model/ETA, negotiation state, profit month and Indonesian forecast decimals.');


