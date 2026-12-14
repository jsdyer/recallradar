import {additions} from './history.mjs';

export function el(tag,text) {
  const node=document.createElement(tag);
  node.textContent=text;
  return node;
}
export function official(row) {
  const link=el('a', row?.title || 'Search official notices');
  link.href = row?.url?.startsWith('https://recalls-rappels.canada.ca/') ? row.url :
    row?.number ? 'https://tc.canada.ca/en/road-transportation/defects-recalls-vehicles-tires-child-car-seats' :
    'https://recalls-rappels.canada.ca/en';
  return link;
}
function fields(container,pairs,first,last) {
  for (const [field,[before,after]] of pairs) {
    const section=el('div','');
    section.className='wording';
    section.append(el('strong',field),
      el('p',first+' · '+(String(before) || '(blank)')),
      el('p',last+' · '+(String(after) || '(blank)')));
    if (['title','product'].includes(field)) {
      const words=additions(before,after);
      if (words.length) section.append(el('small','Added wording · '+words.join(' · ')));
    }
    container.append(section);
  }
}
export function historyView(group) {
  const container=el('div','');
  container.append(el('p',group.edits.length+' recorded edit'+(group.edits.length===1?'':'s')+
    ' · '+group.edits[0].before+' to '+group.after));
  fields(container,group.fields,'First','Latest');
  if (group.edits.length>1) {
    const details=el('details','');
    details.append(el('summary','Read all '+group.edits.length+' edits in order'));
    for (const edit of group.edits) fields(details,Object.entries(edit.fields),edit.before,edit.after);
    container.append(details);
  }
  return container;
}
