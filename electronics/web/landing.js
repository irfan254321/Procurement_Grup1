(()=>{
  // Compose a request locally; never imply that a contact message was sent.
  document.querySelectorAll('[data-company-inquiry]').forEach(form=>{
    const draft=form.querySelector('.story-draft'),output=form.querySelector('#inquiry-draft'),status=form.querySelector('[data-inquiry-status]');
    form.addEventListener('submit',event=>{
      event.preventDefault();
      const customer=form.elements.customer.value.trim(),need=form.elements.need.value.trim();
      if(!customer||!need){status.textContent='Isi nama dan kebutuhan terlebih dahulu.';draft.hidden=false;return;}
      output.value=`Kepada ${form.dataset.companyName}\n\nSaya ${customer}.\n\nKebutuhan: ${need}\n\nMohon informasi ketersediaan, estimasi biaya, dan langkah selanjutnya.`;
      draft.hidden=false;status.textContent='Draf siap. Belum dikirim ke perusahaan.';output.focus();
    });
    form.querySelector('[data-copy-inquiry]').addEventListener('click',async()=>{
      if(!output.value){status.textContent='Susun permintaan terlebih dahulu.';return;}
      try{
        if(!navigator.clipboard?.writeText)throw new Error('Clipboard unavailable');
        await navigator.clipboard.writeText(output.value);status.textContent='Draf disalin. Belum dikirim ke perusahaan.';
      }catch{output.focus();output.select();status.textContent='Pilih Salin pada teks yang telah dipilih.';}
    });
    // Keep native submission disabled unless the local-only handlers are ready.
    form.querySelector('[data-inquiry-fields]').disabled=false;
  });
  const reduced=window.matchMedia('(prefers-reduced-motion: reduce)');
  if(reduced.matches||!('IntersectionObserver' in window))return;
  const observer=new IntersectionObserver(entries=>entries.forEach(entry=>{
    if(!entry.isIntersecting)return;observer.unobserve(entry.target);
    const editorial=document.body.classList.contains('profile-furniworks')||document.body.classList.contains('profile-pos-logistik');
    entry.target.animate?.([{opacity:.45,translate:editorial?'14px 0':'0 18px'},{opacity:1,translate:'0 0'}],{duration:editorial?650:450,easing:'cubic-bezier(.2,.7,.2,1)'});
  }),{threshold:.12});
  document.querySelectorAll('[data-profile-reveal]').forEach(section=>observer.observe(section));
})();
