const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const html = fs.readFileSync("docs/index.html", "utf8");
const data = JSON.parse(html.split("const PAGE_DATA = ")[1].split(/;\r?\n/)[0]);
const ctx = vm.createContext({PAGE_DATA:data});
vm.runInContext(fs.readFileSync("kompass_dashboard.js", "utf8"), ctx);
const pool = data.weekly_history.snapshots.at(-1).assignments;
const original = {...pool};
const {areas, promotions, playoff, replacements, bayern} = data.dashboard;

function check(subs, pairs = []) {
  const {allocation, mean} = ctx.simulate(subs, pairs);
  assert(Number.isFinite(mean));
  for (const [a,b] of pairs) assert.equal(allocation[a], allocation[b]);
  for (const [from,to] of Object.entries(subs)) {
    assert(!allocation[from] && allocation[to]);
  }
  for (const g of ["Nord","Ost","West","Süd"]) {
    assert.equal(Object.values(allocation).filter(v => v === g).length,20);
  }
  for (const area of new Set(Object.values(areas))) {
    const members = Object.keys(allocation).filter(t => areas[t] === area);
    assert(new Set(members.map(t => allocation[t])).size <= 2);
  }
  return allocation;
}

for (const [team,other] of Object.entries(promotions)) {
  const subs = {[team]:other};
  if (playoff[team]) subs[playoff[team][0]] = playoff[team][1];
  check(subs);
}
for (const [team,other] of Object.entries(replacements)) check({[team]:other});
for (const subs of Object.values(bayern)) check(subs);
const clubs = Object.keys(pool);
const ranks = data.dashboard.ranks;
assert(ranks.length > 1 && ranks.length <= 10);
assert.deepEqual(ranks[0].assignments,pool);
for (const [i,row] of ranks.entries()) {
  const a = row.assignments;
  assert(row.rank <= 10 && (!i || row.rank > ranks[i-1].rank));
  const km = clubs.reduce((total,t) => total + clubs.reduce((s,u) =>
    s + (a[t] === a[u] ? 2*ctx.distance(t,u) : 0),0),0) / (80*19);
  assert(Math.abs(ctx.rankAverage(row,"air")-km)<0.001);
  for (const other of ranks.slice(i+1)) {
    const b = other.assignments, changes = ctx.rankChanges(a,b);
    const added = clubs.flatMap((t,j) => clubs.slice(j+1).filter(u => a[t] !== a[u] && b[t] === b[u])
      .map(u => [t,u]));
    assert.equal(changes.pairs,added.length);
    assert.equal(changes.affected,new Set(added.flat()).size);
    assert.deepEqual([...changes.moved].sort(),clubs.filter(t => a[t] !== b[t]).sort());
    assert(changes.moved.length >= 2);
  }
}
for (const team of clubs) {
  const counts = [...ctx.rankGroups(team).values()].flat();
  assert.deepEqual(counts.sort((i,j)=>i-j),ranks.map(r=>r.rank));
}
for (const team of clubs) check({}, [[team, clubs.find(t => pool[t] !== pool[team])]]);
const candidates = ctx.splitPairs(clubs);
assert.equal(candidates.length, 2400);
const tables = data.weekly_history.snapshots.at(-1).tables;
const source = new Map(tables.flatMap(table => table.rows.map(row => [row.team, table.name])));
for (const [i,p] of candidates.entries()) {
  assert.notEqual(pool[p.a],pool[p.b]);
  assert.equal(p.differentLeagues,source.get(p.a) !== source.get(p.b));
  if (i) assert(candidates[i-1].km <= p.km);
}
for (const choices of [candidates, candidates.filter(p => p.differentLeagues)]) {
  const examples = choices.slice(0,3).map(p => [p.a,p.b]);
  const result = check({},examples);
  assert.deepEqual(check({},examples.reverse().map(([a,b]) => [b,a])),result);
}
const {a,b} = candidates[0];
const c = clubs.find(t => t !== b && pool[t] === pool[b]);
const d = clubs.find(t => t !== a && pool[t] === pool[a]);
check({},[[a,b],[a,c]]);
check({},[[a,b],[c,d]]);
check({},[[a,b],[c,d],[a,c]]);
assert.equal(ctx.simulate({},[[a,d]]),null);
assert.equal(ctx.simulate({},[[a,"unknown"]]),null);
assert.equal(ctx.simulate({},clubs.filter(t => pool[t] === pool[b]).map(t => [a,t])),null);
assert.deepEqual(pool,original);
