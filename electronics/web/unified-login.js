/* One entry point. The authenticated server identity determines the destination. */
function workspaceDestination(user,company){
  if(company&&user?.company_slug!==company)throw new Error('Gunakan akun perusahaan pada website ini.');
  const floors=['seller','stock','finance','procurement','deal','director'];
  const companies=['cloudsoft','furniworks','quickdeliver','techmart','jne','jt-cargo','pos-logistik'];
  if(user?.company_slug==='biz'&&floors.includes(user.floor_slug)&&user.role===(user.floor_slug==='director'?'biz_director':'company_admin'))return {key:'biz.floor.auth:'+user.floor_slug,path:'/biz/floors/'+user.floor_slug+'/'};
  if(user?.role==='company_admin'&&companies.includes(user.company_slug))return {key:'biz.company.auth:'+user.company_slug,path:'/companies/'+user.company_slug+'/workspace/'};
  if(user?.role==='simulator_admin')return {key:'biz.demo.auth',path:'/district/'};
  throw new Error('Akun tidak mempunyai ruang kerja aktif.');
}
const openUnifiedLogin=(()=>{
  const dialog=document.getElementById('site-login');if(!dialog?.showModal)return ()=>{};
  const form=document.getElementById('site-login-form'), message=document.getElementById('site-login-message'),extra=document.getElementById('site-new-password');
  let pending=null,busy=false,opener,generation=0;
  const company=()=>document.body?.dataset?.loginCompany??document.body?.dataset?.companyPath?.split('/').filter(Boolean)[0];
  function reset(){extra.hidden=true;form.elements.new_password.required=false;form.elements.username.readOnly=false;form.querySelector('[type="submit"]').textContent='Masuk';}
  function revoke(session){if(session?.token)fetch('/api/auth/logout',{method:'POST',keepalive:true,headers:{'Content-Type':'application/json',Authorization:'Bearer '+session.token},body:'{}'}).catch(()=>{});}
  document.querySelectorAll('[data-login-open]').forEach(button=>button.addEventListener('click',event=>{event.preventDefault();openUnifiedLogin(button);}));
  document.getElementById('site-login-close').onclick=()=>dialog.close();
  dialog.addEventListener('close',()=>{generation++;revoke(pending);pending=null;form.reset();reset();opener?.focus?.();});
  form.onsubmit=async event=>{
    event.preventDefault();if(busy)return;busy=true;
    const version=generation,submit=form.querySelector('[type="submit"]');submit.disabled=true;message.textContent='Memeriksa akun…';message.classList?.add('is-instruction');
    try{
      const changing=!!pending;
      const response=await fetch(changing?'/api/auth/password':'/api/auth/login',{method:'POST',headers:{'Content-Type':'application/json',...(changing?{Authorization:'Bearer '+pending.token}:{})},body:JSON.stringify(changing?{current_password:form.elements.password.value,new_password:form.elements.new_password.value}:{username:form.elements.username.value,password:form.elements.password.value,...(company()?{company_slug:company()}:{})})});
      const data=await response.json();
      if(version!==generation){if(data.token)revoke(data);return;}
      if(!response.ok)throw new Error(data.error??'Login gagal.');
      const session={token:data.token??pending?.token,user:data.user};
      let destination;
      try{destination=workspaceDestination(session.user,company());}catch(error){revoke(session);throw error;}
      if(session.user.must_change_password){pending=session;extra.hidden=false;form.elements.new_password.required=true;form.elements.username.readOnly=true;submit.textContent='Simpan & lanjutkan';message.textContent='Ganti password awal. Masukkan password saat ini dan password baru.';return;}
      sessionStorage.setItem(destination.key,JSON.stringify(session));pending=null;
      dialog.close();location.assign(destination.path);
    }catch(error){message.classList?.remove('is-instruction');message.textContent=error.message;}
    finally{form.elements.password.value='';form.elements.new_password.value='';busy=false;submit.disabled=false;}
  };
  return button=>{
    if(dialog.open)return;opener=button;message.textContent='';reset();
    const name=document.body?.dataset?.company;
    document.getElementById('site-login-title').textContent=name?'Login '+name:'Masuk ke ruang kerja';
    const copy=dialog.querySelector?.('.site-login-copy');if(copy)copy.textContent=name?'Khusus akun '+name+(/[.!?]$/.test(name)?'':'.')+' Menu ruang kerja mengikuti hak akses akun Anda.':'Gunakan akun yang berwenang untuk melanjutkan.';
    dialog.showModal();
  };
})();
