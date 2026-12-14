// The archive can hold multiple observations of an edit to the same notice.
// Keep the entire sequence even when the latest text returns to its first value.
export function groupEdits(changes, since='') {
  const groups = new Map();
  for (const edit of changes) {
    if (edit.after <= since) continue;
    if (!groups.has(edit.id)) groups.set(edit.id, []);
    groups.get(edit.id).push(edit);
  }
  return [...groups].map(([id, edits])=>{
    edits.sort((a,b)=>a.after.localeCompare(b.after));
    const latest = edits.at(-1);
    const fields = new Map();
    for (const edit of edits) {
      for (const [name,[from,to]] of Object.entries(edit.fields)) {
        fields.set(name,[fields.has(name) ? fields.get(name)[0] : from, to]);
      }
    }
    return {id,title:latest.title,url:latest.url,after:latest.after,edits,fields};
  }).sort((a,b)=>b.after.localeCompare(a.after));
}

// Highlight literal additions only. A new word or code does not imply expanded scope.
export function additions(before, after) {
  const words = text => String(text).match(/[\p{L}\p{N}]+(?:[-./][\p{L}\p{N}]+)*/gu) || [];
  const old = new Set(words(before).map(word=>word.toLowerCase()));
  return [...new Set(words(after).filter(word=>!old.has(word.toLowerCase())))];
}

export function digest(previous, current, history, rows) {
  const sections = {new:[], revised:[], lost:[]};
  if (!previous || previous.at === current.at) return sections;
  if (previous.at > current.at) throw Error('Older snapshot');
  const edits = new Map(groupEdits(history, previous.at).map(group=>[group.id,group]));
  const existing = new Set(previous.ids);
  const before = new Set(previous.matches);
  const now = new Set(current.matches);
  const byId = new Map(rows.map(row=>[row.id,row]));
  for (const id of new Set([...now,...before])) {
    const row = byId.get(id);
    const group = edits.get(id);
    let type, reason;
    if (!now.has(id)) {
      type='lost';
      reason = !row ? 'Absent from this snapshot' : row.archived ? 'Now archived' : 'No longer matches';
    } else if (!existing.has(id)) {
      type='new';
      reason='New to this snapshot';
    } else if (!before.has(id) || group) {
      type='revised';
      reason = before.has(id) ? 'Recorded revision' : 'Existing notice newly matching';
    } else continue;
    sections[type].push({id,reason,row,group});
  }
  return sections;
}
