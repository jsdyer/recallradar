import test from "node:test";
import assert from "node:assert/strict";
import { matches, byNotice, noticeFilters } from "../web/model.mjs";
test("exact model and year, deduplicate and count shared notices", () => {
  const x = {
    number: "123",
    variants: [
      ["Model S", "2021"],
      ["X", 2020],
    ],
  };
  assert.equal(matches([x, x], " model s ", 2021).length, 1);
  assert.equal(matches([x], "Model", 2021).length, 0);
  assert.equal(matches([x], "X", 2021).length, 0);
  assert.equal(byNotice([[x, x], [x]])[0].vehicles.size, 2);
});

test("only matches are exclusive within the garage, independent of duplicate rows", () => {
  const vehicles = [2016, 2017].map((year) => ({ make: "HONDA", model: "CIVIC", year }));
  const x = { number: "2026251", date: "2026-04-10" };
  const notices = byNotice([
    [x, x, { number: "A" }, { number: "B" }],
    [x, ...["C", "D", "E", "F", "G"].map((number) => ({ number }))],
  ]);
  const filters = noticeFilters(notices, vehicles, true);
  assert.deepEqual(filters.map((f) => f.items.length), [8, 1, 2, 5]);
  assert.equal(filters[1].items[0].notice.number, x.number);
  assert.deepEqual([...filters[1].items[0].vehicles], [0, 1]);
  assert.equal(filters[2].label, "2016 only");
  assert.equal(notices[0].notice.number, x.number);
});

test("multiple makes, missing files and a shared notice across three cars", () => {
  const cars = ["A", "B", "C"].map((make) => ({ make, model: "X", year: 2000 }));
  const a = { number: "A" }, b = { number: "B" };
  const partial = byNotice([[a], null, [a, b]]);
  assert.deepEqual([...partial[0].vehicles], [0, 2]);
  assert.equal(noticeFilters(partial, cars, false).length, 2);
  const full = noticeFilters(byNotice([[a], [a], [a, b]]), cars, true);
  assert.equal(full[4].label, "2000 C X only");
  assert.deepEqual(full.map((f) => f.items.length), [2, 1, 0, 0, 1]);
});
