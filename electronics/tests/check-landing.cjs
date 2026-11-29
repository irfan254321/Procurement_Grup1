const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const path=require('node:path');
const output={value:'',focus(){this.focused=true;},select(){this.selected=true;}};
const status={textContent:''},draft={hidden:true},fields={disabled:true},copy={addEventListener(_,fn){this.click=fn;}};
const form={dataset:{companyName:'TechMart Inc.'},elements:{customer:{value:'<script>demo</script>'},need:{value:'2 laptop untuk Senin'}},
 querySelector(selector){return {'.story-draft':draft,'#inquiry-draft':output,'[data-inquiry-status]':status,'[data-copy-inquiry]':copy,'[data-inquiry-fields]':fields}[selector];},
 addEventListener(_,fn){this.submit=fn;}};
const copied=[];
const context={document:{querySelectorAll:()=>[form]},window:{matchMedia:()=>({matches:true})},navigator:{clipboard:{writeText:async text=>copied.push(text)}}};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../web/landing.js'),'utf8'),context);
(async()=>{
 assert.equal(fields.disabled,false);
 form.submit({preventDefault(){}});
 assert.equal(draft.hidden,false);assert.ok(output.focused);assert.match(output.value,/<script>demo<\/script>/);assert.match(status.textContent,/Belum dikirim/);
 await copy.click();assert.equal(copied[0],output.value);
 context.navigator.clipboard=null;await copy.click();assert.ok(output.selected);assert.match(status.textContent,/teks yang telah dipilih/);
 form.elements.need.value=' ';form.submit({preventDefault(){}});assert.match(status.textContent,/Isi nama/);
 console.log('Checked local inquiry composition, plain text, clipboard fallback and reduced-motion form access.');
})().catch(error=>{console.error(error);process.exitCode=1;});
