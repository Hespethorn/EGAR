import fs from 'node:fs';
import {run} from './same_semantics.mjs';
const doc = JSON.parse(fs.readFileSync(new URL('./matrix.json', import.meta.url), 'utf8'));
const r = run(doc);
console.log(JSON.stringify({trajectories:r.trajectories,events:r.events,passed:r.passed,failures:r.failures,summaries:r.summaries},null,2));
const expected = [[291,11,11],[4971,11,11],[81291,11,11]];
if(r.trajectories!==15||r.events!==33||r.passed!==15||r.failures!==0||JSON.stringify(r.summaries.map(x=>[x.fullEventReads,x.aggregateEventReads,x.witnessEventReads]))!==JSON.stringify(expected))process.exitCode=1;
