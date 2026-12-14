import assert from 'node:assert/strict';
import {indexGraph,filterGraph,contextFor} from './public/graphify.mjs';
const g={commit:'a'.repeat(40),nodes:[['foo','src/a.py',1,0],['bar','src/b.py',2,1]],edges:[[0,1,'INFERRED','calls']]};
const a=indexGraph(g);assert.equal(a[0][0].direction,'→');assert.equal(a[1][0].direction,'←');assert.deepEqual(filterGraph(g,'b.py'),[1]);assert.deepEqual(filterGraph(g,'','0'),[0]);assert.match(contextFor(g,0,a[0]),/INFERRED/);assert.match(contextFor(g,0,a[0]),/src\/b.py/);
