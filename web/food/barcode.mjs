// Small offline EAN-13/UPC-A and EAN-8 reader for clean, front-on photos.
// Read widths between colour transitions. Each digit spans seven modules and four runs.
import {digits, validGTIN} from './model.mjs';
const widths = ['3211','2221','2122','1411','1132','1231','1114','1312','1213','3112'];
const mirror = widths.map(s => [...s].reverse().join(''));
const parity = ['LLLLLL','LLGLGG','LLGGLG','LLGGGL','LGLLGG','LGGLLG','LGGGLL','LGLGLG','LGLGGL','LGGLGL'];

function decode(runs, offset, half) {
  const mid = offset + 3 + 4 * half, end = mid + 5 + 4 * half;
  if (end + 3 > runs.length) return;
  const unit = (runs[offset]+runs[offset+1]+runs[offset+2])/3;
  if (unit < 1.4 || runs[offset-1] < 3*unit || runs[end+3] < 3*unit) return;
  for (const [start, count] of [[offset,3],[mid,5],[end,3]]) {
    for (let i=0; i<count; i++) if (Math.abs(runs[start+i]-unit) > unit*.65) return;
  }
  let type = '', value = '';
  for (let i=0; i<2*half; i++) {
    const j=offset+3+i*4+(i<half ? 0 : 5);
    const span=runs.slice(j,j+4), scale=span.reduce((a,b)=>a+b,0)/7;
    if (scale < unit*.6 || scale > unit*1.5) return;
    const pattern=span.map(n=>Math.round(n/scale)).join('');
    const digit=widths.indexOf(pattern);
    if (digit>=0) {
      value+=digit;
      if (i<half) type+='L';
    } else if (i<half && half===6 && mirror.includes(pattern)) {
      type+='G'; value+=mirror.indexOf(pattern);
    } else return;
  }
  if (half===6) {
    const first=parity.indexOf(type);
    if (first<0) return;
    value=first+value;
    if (first===0) value=value.slice(1);
  }
  if (validGTIN(value)) return value;
}

export function readLine(line) {
  const low=Math.min(...line), high=Math.max(...line);
  if (high-low<65) return [];
  const threshold=(high+low)/2;
  let dark=false;
  const runs=[0];
  for (const sample of line) {
    if ((sample<threshold)!==dark) {
      runs.push(0);
      dark=!dark;
    }
    runs[runs.length-1]++;
  }
  if (dark) runs.push(0);
  const results = new Set();
  for (const values of [runs,runs.slice().reverse()]) {
    for (let i=1; i+43<=values.length; i+=2) {
      if (values[i-1]<4) continue;
      const found=decode(values,i,6) || decode(values,i,4);
      if (found) results.add(found);
    }
  }
  return [...results];
}

function fromPixels(image) {
  const canvas=document.createElement('canvas');
  const scale=Math.min(1,2200/Math.max(image.width,image.height));
  const w=canvas.width=Math.max(1,Math.round(image.width*scale));
  const h=canvas.height=Math.max(1,Math.round(image.height*scale));
  const ctx=canvas.getContext('2d',{willReadFrequently:true});
  ctx.fillStyle='white';
  ctx.fillRect(0,0,w,h);
  ctx.drawImage(image,0,0,w,h);
  const pixels=ctx.getImageData(0,0,w,h).data;
  const hits=new Map();
  for (const vertical of [false,true]) {
    const across=vertical?h:w, along=vertical?w:h;
    for (let pos=0;pos<along;pos+=Math.max(1,Math.floor(along/72))) {
      const line=new Uint8Array(across);
      for(let i=0;i<across;i++){
        const j=4*(vertical?i*w+pos:pos*w+i);
        line[i]=(pixels[j]+2*pixels[j+1]+pixels[j+2])>>2;
      }
      for(const value of readLine(line)) hits.set(value,(hits.get(value)||0)+1);
    }
  }
  return [...hits.keys()].filter(v=>hits.get(v)>=3);
}
export async function scan(file) {
  if (!['image/jpeg','image/png','image/webp'].includes(file.type) || file.size>24*1024*1024)
    throw Error('Choose a JPEG, PNG or WebP photo up to 24 MB.');
  const image=await createImageBitmap(file);
  try {
    if (globalThis.BarcodeDetector) {
      try {
        const detector=new BarcodeDetector({formats:['ean_13','ean_8','upc_a']});
        const values=(await detector.detect(image)).map(x=>digits(x.rawValue)).filter(validGTIN);
        if (values.length) return [...new Set(values)];
      } catch { /* Some browsers expose only the QR reader. */ }
    }
    return fromPixels(image);
  } finally { image.close(); }
}
