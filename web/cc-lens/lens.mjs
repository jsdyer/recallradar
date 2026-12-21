// Local-only OCR. Load the model and worker only after the user selects a crop.
const local = name => new URL(name, import.meta.url).href;
const element = (tag, text, parent) => {
  const item = document.createElement(tag);
  if (text) item.textContent = text;
  parent.append(item);
  if (tag === 'button') item.type = 'button';
  return item;
};
const fit = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
function section(image, box) {
  const crop = document.createElement('canvas');
  const [x,y,w,h] = box;
  const scale = Math.min(2.4, 2050 / Math.max(w, h));
  crop.width = Math.round(w * scale) + 36;
  crop.height = Math.round(h * scale) + 36;
  const ctx = crop.getContext('2d');
  ctx.fillStyle = '#fff';
  ctx.fillRect(0,0,crop.width,crop.height);
  ctx.filter = 'grayscale(100%) contrast(130%)';
  ctx.drawImage(image,x,y,w,h,18,18,crop.width-36,crop.height-36);
  return crop;
}
export function attachLens(container, {label = 'Read photo', onText} = {}) {
  const pick = element('button',label,container);
  pick.className = 'cc-lens-open';
  const file = element('input','',container);
  file.type = 'file';
  file.accept = 'image/png,image/jpeg,image/webp';
  file.hidden = true;
  file.setAttribute('aria-label',label+' file');
  const notice = element('span','',container);
  notice.setAttribute('role','status');
  notice.hidden = true;
  let current = 0, active = null;
  function reset() {
    current++;
    if (active) active.close();
    file.value = '';
    notice.textContent = '';
    notice.hidden = true;
  }
  pick.addEventListener('click', () => {reset();file.click()});
  file.addEventListener('change', async () => {
    const photo = file.files?.[0];
    if (!photo) return;
    const serial = ++current;
    file.value = '';
    notice.hidden = false;
    notice.textContent = 'Opening photo on this device…';
    if (!['image/png','image/jpeg','image/webp'].includes(photo.type) || photo.size>24*1024*1024) {
      notice.textContent = 'Choose a JPEG, PNG or WebP up to 24 MB, or enter the text yourself.';
      return;
    }
    let bitmap;
    try {
      bitmap = await createImageBitmap(photo);
    } catch {
      notice.textContent = 'This photo could not be opened. Try a screenshot or type the text.';
      return;
    }
    if (current !== serial) {bitmap.close();return}
    notice.hidden = true;
    notice.textContent = '';
    // A shadow root keeps the crop controls independent of the host tool’s form styles.
    const host = element('div','',document.body);
    const root = host.attachShadow({mode:'open'});
    const css = element('link','',root);
    css.rel = 'stylesheet';
    css.href = local('crop.css');
    const dialog = element('dialog','',root);
    active = dialog;
    const head = element('div','',dialog);
    head.className = 'line';
    element('h2','Read a photo',head).id = 'photo-title';
    dialog.setAttribute('aria-labelledby','photo-title');
    element('button','Close',head).onclick = () => dialog.close();
    element('p','Drag around the text, or use the crop controls. Only the highlighted area is read. The image stays on this device.',dialog);
    const view = element('canvas','',dialog);
    view.setAttribute('aria-label','Preview with selected area');
    const source = document.createElement('canvas');
    const ratio = Math.min(1,2600 / Math.max(bitmap.width,bitmap.height));
    source.width = view.width = Math.max(1,Math.round(bitmap.width * ratio));
    source.height = view.height = Math.max(1,Math.round(bitmap.height * ratio));
    source.getContext('2d').drawImage(bitmap,0,0,source.width,source.height);
    bitmap.close();
    const ctx = view.getContext('2d');
    const tools = element('fieldset','',dialog);
    const line = element('div','',tools);
    line.className = 'line';
    const restore = element('button','Whole photo',line);
    const rotate = element('button','Rotate 90°',line);
    const details = element('details','',tools);
    element('summary','Crop controls',details);
    let start = null, box = [0,0,view.width,view.height], worker;
    const status = element('p','Text recognition loads about 6 MB on first use. Check the result against your photo.',dialog);
    status.setAttribute('role','status');
    const read = element('button','Read selected text',dialog);
    read.className = 'read';
    function paint() {
      const [x,y,w,h] = box;
      ctx.clearRect(0,0,view.width,view.height);
      ctx.drawImage(source,0,0);
      ctx.fillStyle='rgba(5,18,24,.68)';
      ctx.fillRect(0,0,view.width,view.height);
      ctx.drawImage(source,x,y,w,h,x,y,w,h);
      ctx.strokeStyle='#04be9d';
      ctx.lineWidth=Math.max(2,view.width/155);
      ctx.strokeRect(x,y,w,h);
      [x/view.width,y/view.height,(x+w)/view.width,(y+h)/view.height].forEach((p,i)=>{ranges[i].value=Math.round(p*100)});
    }
    const ranges = ['Left','Top','Right','Bottom'].map((name,i)=>{
      const range = element('input','',element('label',name,details));
      range.type='range';
      range.min=0; range.max=100;
      range.oninput=()=>{
        const v=ranges.map(r=>Number(r.value));
        if(i<2) v[i]=Math.min(v[i],v[i+2]-1);
        else v[i]=Math.max(v[i],v[i-2]+1);
        box=[v[0]*view.width/100,v[1]*view.height/100,(v[2]-v[0])*view.width/100,(v[3]-v[1])*view.height/100];
        paint();
      };
      return range;
    });
    const point = e => {
      const r = view.getBoundingClientRect();
      return [fit((e.clientX-r.left)/r.width,0,1)*view.width,fit((e.clientY-r.top)/r.height,0,1)*view.height];
    };
    view.onpointerdown=e=>{
      if(tools.disabled || !e.isPrimary) return;
      start=point(e);
      view.setPointerCapture(e.pointerId);
    };
    view.onpointermove=e=>{
      if(!start || !e.isPrimary) return;
      const [x,y]=point(e), w=Math.abs(x-start[0]), h=Math.abs(y-start[1]);
      if(w<view.width*.01 || h<view.height*.01) return;
      box=[Math.min(x,start[0]),Math.min(y,start[1]),w,h];
      paint();
    };
    view.onlostpointercapture=()=>{start=null};
    restore.onclick=()=>{box=[0,0,view.width,view.height];paint()};
    rotate.onclick=()=>{
      view.width=source.height;view.height=source.width;
      ctx.save();ctx.translate(view.width,0);ctx.rotate(Math.PI/2);
      ctx.drawImage(source,0,0);ctx.restore();
      source.width=view.width;source.height=view.height;
      source.getContext('2d').drawImage(view,0,0);
      restore.click();
    };
    const stop = ()=>{worker?.terminate();worker=null};
    dialog.onclose=()=>{
      stop();
      host.remove();
      if (active === dialog) active=null;
      view.width=source.width=1;
    };
    read.onclick=async()=>{
      read.disabled=tools.disabled=true;
      status.textContent='Loading the local reader…';
      let timer;
      try {
        const job = async()=>{
          const {default: OCR}=await import('./vendor/tesseract.esm.min.js');
          if (!dialog.open) return '';
          const result=await OCR.createWorker('eng',1,{
            workerPath:local('vendor/worker.min.js'),workerBlobURL:false,
            corePath:local('vendor/tesseract-core-lstm.js'),langPath:local('vendor/'),
            cacheMethod:'none',gzip:true,
            logger:m=>{if(m.status==='recognizing text') status.textContent='Reading text · '+Math.round(100*m.progress)+'%'},
            errorHandler:()=>{}
          });
          if(!dialog.open || !read.disabled){result.terminate();return ''}
          worker=result;
          const image=section(source,box);
          await worker.setParameters({tessedit_pageseg_mode:'6'});
          const {data}=await worker.recognize(image);
          return data.text.trim().slice(0,10000);
        };
        const text=await Promise.race([job(),new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('timeout')),60000)})]);
        if(!dialog.open || serial!==current) return;
        if(!text) {status.textContent='No clear text found. Try a tighter crop or type the text.';return}
        dialog.close();
        onText(text);
      } catch {
        status.textContent='The reader could not finish. Try a smaller crop, or close this window and enter the text.';
      } finally {
        clearTimeout(timer);
        stop();
        read.disabled=tools.disabled=false;
      }
    };
    paint();
    dialog.showModal();
  });
  return {reset};
}
