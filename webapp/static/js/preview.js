(() => {
  const form = document.querySelector('.estimator');
  const result = document.getElementById('result');
  if (result) {
    if (matchMedia('(max-width: 991px)').matches) {
      result.focus({preventScroll: true});
      result.scrollIntoView({block: 'start'});
    }
    const label = result.querySelector('.text-uppercase');
    form.addEventListener('input', () => {
      label.textContent = 'Previous estimate · submit to update';
    });
    return;
  }
  const $ = id => document.getElementById(id);
  const model = $('model');
  // Axonometric diagram. All geometry is illustrative, never model input.
  function draw() {
    const type = $('property_type').value;
    const levels = type === 'Bungalow' ? 1 : ['Flat','Penthouse'].includes(type) ? 3 : 2;
    const h = levels === 3 ? 44 : 62;
    let art = '';
    const point = (x,y,z) => [302+1.19*(x-y), 129+.49*(x+y)-z];
    function face(points,color,extra='') {
      art += '<polygon points="'+points.map(v=>point(...v).join(',')).join(' ')+'" fill="'+color+'" '+extra+'/>';
    }
    function box(x,y,z,w,d,height,colors) {
      const a=x+w,b=y+d,c=z+height;
      face([[a,y,z],[a,b,z],[a,b,c],[a,y,c]],colors[1]);
      face([[x,b,z],[a,b,z],[a,b,c],[x,b,c]],colors[2]);
      face([[x,y,c],[a,y,c],[a,b,c],[x,b,c]],colors[0]);
    }
    const ivory=['#fffef7','#b7b4a7','#f0e9db'], glass=['#85a39d','#263c3e','#476260'], timber=['#d9945a','#77432d','#be7345'], coal=['#606662','#252f2b','#374340'];
    const plant=['#9baf77','#4c6646','#758857'];
    function tree(x,y,height){
      const [u,v]=point(x,y,0);
      art+='<g transform="translate('+u+' '+v+')"><ellipse rx="18" ry="5" cx="6" fill="#263b2c" opacity=".18"/><path d="M0 0L1 -'+height+'" stroke="#6e5843" stroke-width="4"/>';
      for(const [dx,dy,r,c] of [[0,8,20,'#435d41'],[8,0,15,'#5e7649'],[-9,-3,15,'#879858'],[-3,-14,13,'#a6b679']]){
        art+='<ellipse cx="'+dx+'" cy="'+(dy-height)+'" rx="'+r+'" ry="'+r*1.26+'" fill="'+c+'"/>';
      }
      art+='</g>';
    }
    box(0,0,-13,222,201,12,['#d2cdbd','#948f80','#b5b09d']);
    box(0,0,-1,222,201,2,['#aeb98d','#7d9060','#899868']);
    box(17,12,1,173,145,3,ivory);
    tree(12,28,71);tree(29,8,48);tree(200,15,65);
    box(180,38,1,29,107,2,plant);
    for(let i=0;i<levels;i++) {
      const z=4+i*h, x=i===1?21:31, width=type==='Terrace'?116:144;
      box(x-4,19,z,width+9,123,6,ivory);
      box(x,24,z+6,width,108,h-7,glass);
      for(let k=0;k<7;k++) {
        box(x+k*width/7,132,z+6,2,1,h-7,coal);
        box(x+width,24+k*15,z+6,1,2,h-7,coal);
      }
      box(x,130,z+6,width,3,4,coal);
      box(x+width-27,20,z+6,29,115,h-7,timber);
      for(let k=0;k<11;k++)box(x+width-26+k*2.7,135,z+6,1.4,3,h-7,coal);
      for(let k=0;k<24;k++)box(x+width+2,22+k*4.6,z+6,2,1.5,h-7,timber);
      box(x-2,21,z+6,6,117,h-6,ivory);
      if(i){
        box(x-4,140,z+6,width-25,1,15,['#c5d5d2','#486863','#8faea8']);
        box(x-4,140,z+21,width-25,1,1,coal);
        for(let j=0;j<6;j++)box(x-4+j*(width-25)/5,140,z+6,1,1,15,coal);
      }else{
        box(x+46,133,z+6,20,3,h-12,timber);
        box(x+61,136,z+19,1.6,1.6,14,coal);
      }
      box(x-5,17,z+h,width+12,128,6,ivory);
      if(i===levels-1){
        box(x+2,24,z+h+6,width-2,113,1,['#e5e1d7','#bdb7ab','#ded7ca']);
        box(x+14,37,z+h+7,51,40,3,coal);
        for(let j=0;j<4;j++)box(x+16+j*12,39,z+h+10,10,36,1,glass);
        box(x+width-35,38,z+h+7,17,17,13,ivory);
      }
    }
    for(let i=0;i<4;i++)box(66,144+i*5,1,49,5,9-i*2,ivory);
    for(let i=0;i<5;i++)box(71,165+i*7,1,39,5,1,ivory);
    if($('has_pool').checked){
      box(119,150,1,91,39,2,ivory);
      box(122,153,3,85,33,1,['#60b5bf','#357b80','#5cb9bf']);
      for(let i=0;i<5;i++)box(132+i*14,156+i%3*8,4,9,1,.3,['#b3edef','#74cccc','#74cccc']);
    }else{
      box(119,150,1,89,35,2,['#cfc4b0','#aea392','#beb599']);
      for(let i=0;i<8;i++)box(119+i*11,150,3,1,35,.4,ivory);
      box(125,181,3,82,6,7,plant);
    }
    if($('furnished').checked){for(let i=0;i<2;i++)box(121+i*12,136,10,9,6,7,timber)}
    tree(15,114,59);tree(31,169,44);tree(198,77,49);
    box(4,186,1,55,9,9,plant);
    if($('has_security').checked){box(113,192,1,6,6,15,coal);box(113,192,16,6,6,3,ivory)}
    model.innerHTML=art;
  }
  for(const id of ['bedrooms','bathrooms','parking_spaces']) {
    const field=$(id), wrap=document.createElement('div');
    wrap.className='stepper';
    field.before(wrap);wrap.append(field);
    for(const sign of [-1,1]){
      const btn=document.createElement('button');
      btn.type='button';btn.textContent=sign===1?'+':'−';
      btn.setAttribute('aria-label',(sign===1?'Increase ':'Decrease ')+id.replace('_',' '));
      btn.onclick=()=>{field.stepUp(sign);field.dispatchEvent(new Event('input',{bubbles:true}))};
      if(sign<0)wrap.prepend(btn);else wrap.append(btn);
    }
  }
  function refresh(){
    for(const [id,field] of Object.entries({area:'location',kind:'property_type',beds:'bedrooms',baths:'bathrooms',size:'size_sqm',parking:'parking_spaces'})){
      $(id).textContent=$(field).value||'—';
    }
    draw();
  }
  $('expand').onclick=()=>{
    const copy=model.cloneNode(true);
    copy.removeAttribute('id');
    $('zoom').querySelector('div').replaceChildren(copy);
    $('zoom').showModal();
  };
  form.addEventListener('input',refresh);
  window.addEventListener('pageshow',refresh);
  refresh();
})();

