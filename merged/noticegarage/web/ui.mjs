export const $ = (id) => document.getElementById(id);
export const el = (tag, text, cls) => {
  const e = document.createElement(tag);
  if (text != null) e.textContent = text;
  if (cls) e.className = cls;
  return e;
};
export const link = (text, url) => {
  const a = el("a", text);
  a.href = url;
  return a;
};
export async function read(url) {
  const r = await fetch(url);
  if (!r.ok) throw Error("File unavailable");
  return r.json();
}
export const count = (n) => n.toLocaleString("en-CA");
