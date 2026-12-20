const one = selector => document.querySelector(selector);
document.querySelectorAll('[data-menu]').forEach(el => el.onclick = () => document.body.classList.toggle('open'));
document.addEventListener('keydown', e => {if (e.key === 'Escape') document.body.classList.remove('open')});
one('#verClave')?.addEventListener('click', function() {
  const input = one('[name=clave]');
  const visible = input.type === 'password';
  input.type = visible ? 'text' : 'password';
  this.setAttribute('aria-label',visible?'Ocultar contraseña':'Mostrar contraseña');
  this.querySelector('use').setAttribute('href','/static/iconos.svg#'+(visible?'eye-off':'eye'));
});
const limpio = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().trim();
function buscar(){
  let visibles=0;
  for(const tr of document.querySelectorAll('[data-nombre]')){
    tr.hidden = !limpio(tr.dataset.nombre).includes(limpio(one('#buscar').value)) ||
      (one('#estado').value && tr.dataset.estado !== one('#estado').value);
    if(!tr.hidden) visibles++;
  }
  one('#vacio').hidden = visibles>0;
}
one('#buscar')?.addEventListener('input',buscar);
one('#estado')?.addEventListener('change',buscar);
one('#local')?.addEventListener('input',function(){
  let n=0;
  for(const tr of this.closest('section').querySelectorAll('tbody tr')){
    tr.hidden=!limpio(tr.textContent).includes(limpio(this.value));
    if(!tr.hidden)n++;
  }
  one('.count').textContent=n;
  one('#ninguno').hidden=n!==0;
});
function categoria(){
 const campos = {Particular:['medio','notas'],Afiliado:['aseguradora','regimen','afiliacion'],Convenio:['convenio','codigo','cargo']};
 for(const [grupo, nombres] of Object.entries(campos)){
   for(const nombre of nombres){
     const campo=one('.patient [name='+nombre+']');
     const activo=grupo===one('.patient [name=categoria]').value;
     campo.closest('label').hidden=!activo;
     campo.disabled=!activo;
     campo.required=activo && !['medio','notas','cargo'].includes(nombre);
   }
 }
}
if(one('.patient')){categoria();one('.patient [name=categoria]').onchange=categoria;}
document.querySelectorAll('.appointments tbody tr').forEach(tr=>tr.addEventListener('click',e=>{
  if(!e.target.closest('a')) location.assign(tr.querySelector('a').href);
}));
document.querySelectorAll('.print').forEach(boton=>boton.onclick=()=>{
 const registro=boton.closest('.record');
 registro.classList.add('elegida');
 document.body.classList.add('imprimir');
 window.print();
});
window.addEventListener('afterprint',()=>{
  document.body.classList.remove('imprimir');
  one('.elegida')?.classList.remove('elegida');
});

one('#filtro-convenio')?.addEventListener('change', function () {
  const filas = this.closest('section').querySelectorAll('tbody tr');
  filas.forEach((fila, indice) => {
    fila.hidden = this.value !== '' && indice !== Number(this.value);
  });
});
