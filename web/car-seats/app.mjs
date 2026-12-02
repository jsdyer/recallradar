import {matchSeat} from "./model.mjs";
const form=document.querySelector("#seat-lookup"),out=document.querySelector("#matches"),status=document.querySelector("#seat-status");
const model=document.querySelector("#seat-model"),made=document.querySelector("#seat-date");
let data, sequence=0;
function el(tag,text){const node=document.createElement(tag);node.textContent=text;return node;}
async function lookup() {
  const request=++sequence;
  out.replaceChildren();
  try {
    if(!data){const r=await fetch("./notices.json");if(!r.ok)throw Error("The reviewed data could not be loaded.");data=await r.json();}
    if(request!==sequence)return;
    const found=matchSeat(data.records,model.value,made.value);
    status.textContent=found.length ? found.length+" reviewed notice"+(found.length===1?"":"s")+" containing this exact model number." : "No exact model number appears in this reviewed set. Check Transport Canada’s full index and manufacturer notices.";
    for(const {row,result} of found){
      const card=el("article",""),source=el("a","Open Transport Canada’s notice and corrective action");
      source.href=row.source;card.append(el("h3",row.seat+" · "+row.subject),el("strong",result),el("p","Canadian notice "+row.published+". Manufactured "+row.start+" through "+row.end+" inclusive."),source);out.append(card);
    }
  } catch(e) {if(request===sequence)status.textContent=e.message;}
}
form.addEventListener("submit",e=>{e.preventDefault();lookup();});
const params=new URLSearchParams(location.search);
if(params.has("model")){model.value=params.get("model");made.value=params.get("made") || "";lookup();}
