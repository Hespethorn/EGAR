function run(doc){
 const names=doc.trajectories,steps={
  non_witness_flip:[["1,2","Y"],["1,2","N"]],
  unknown_insert_restore:[["1,2","?"],["1,2","N"]],
  witness_loss_replace:[["0,1","N"],["0,1","Y"]],
  last_witness_loss_restore:[["0,1","N"],["0,2","N"],["0,1","Y"],["0,2","Y"]],
  no_op:[["1,2","N"]]
 };
 const counter=()=>({initialPairReads:0,eventPairReads:0,aggregateUpdates:0,indexInsertions:0,indexDeletions:0,witnessReplacementLookups:0,consumerOutputChanges:0});
 const state=(positive,unknown)=>({K:[1,0,0],U:positive&&!unknown?[]:["o"]});
 const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 function full(initial){
  const R=new Map(initial),c=counter();
  function scan(first){let y=false,u=false;for(const x of R.values()){c[first?"initialPairReads":"eventPairReads"]++;y=y||x==="Y";u=u||x==="?";}return state(y,u);}
  let current=scan(true);
  return {c,read:()=>current,step:(id,x)=>{c.eventPairReads++;const old=R.get(id);if(old===x)return current;R.set(id,x);const next=scan(false);if(!eq(current,next))c.consumerOutputChanges++;current=next;return current;}};
 }
 function aggregate(initial){
  const R=new Map(initial),c=counter();let yes=0,unknown=0;
  for(const x of R.values()){c.initialPairReads++;if(x==="Y")yes++;if(x==="?")unknown++;}
  let current=state(yes>0,unknown>0);
  return {c,read:()=>current,step:(id,x)=>{c.eventPairReads++;const old=R.get(id);if(old===x)return current;
    R.set(id,x);for(const k of ["Y","?"]){const delta=+(x===k)-+(old===k);if(delta!==0){c.aggregateUpdates++;if(k==="Y")yes+=delta;else unknown+=delta;}}
    const next=state(yes>0,unknown>0);if(!eq(current,next))c.consumerOutputChanges++;current=next;return current;}};
 }
 function witness(initial){
  const R=new Map(initial),c=counter(),Y=new Set();let unknown=0,w=null;
  for(const [id,x] of R){c.initialPairReads++;if(x==="Y"){Y.add(id);c.indexInsertions++;if(w===null)w=id;}if(x==="?")unknown++;}
  let current=state(w!==null,unknown>0);
  return {c,read:()=>current,step:(id,x)=>{c.eventPairReads++;const old=R.get(id);if(old===x)return current;
   R.set(id,x);
   if(old==="Y"){Y.delete(id);c.indexDeletions++;}
   if(x==="Y"){Y.add(id);c.indexInsertions++;}
   const delta=+(x==="?")-+(old==="?");if(delta){unknown+=delta;c.aggregateUpdates++;}
   if(w===id&&x!=="Y"){c.witnessReplacementLookups++;w=Y.values().next().value??null;}
   else if(w===null&&x==="Y")w=id;
   const next=state(w!==null,unknown>0);if(!eq(current,next))c.consumerOutputChanges++;current=next;return current;
  },inspect:()=>({witness:w,indexSize:Y.size,unknown})};
 }
 const rows=[];
 for(const n of doc.sizes)for(const name of names){
  const initial=new Map();for(let i=0;i<n;i++)for(let j=i+1;j<n;j++){const k=i+","+j;initial.set(k,k==="0,1"||k==="0,2"?"Y":"N");}
  const A=full(initial),B=aggregate(initial),C=witness(initial);
  // D is exactly the same algorithmic specialization as C: a generic indexed EXISTS view with a cached witness.
  // It is not a fourth independently executed implementation.
  const relation=new Map(initial);let confirmed=2,possible=0;const events=[];let wChanges=0;
  const initialMatch=eq(A.read(),B.read())&&eq(A.read(),C.read())&&eq(A.read(),state(true,false));
  for(const [id,next] of steps[name]){
   const old=relation.get(id),before=state(confirmed>0,possible>0);
   relation.set(id,next);confirmed+=+(next==="Y")-+(old==="Y");possible+=+(next==="?")-+(old==="?");const expected=state(confirmed>0,possible>0);
   const wDelta=[];if(old!==next){if(old==="Y"||old==="?")wDelta.push(["remove",old,id]);if(next==="Y"||next==="?")wDelta.push(["add",next,id]);}wChanges+=wDelta.length;
   const a=A.step(id,next),b=B.step(id,next),c=C.step(id,next);
   events.push({id,old,next,before,expected,full:a,aggregate:b,witness:c,witnessState:C.inspect(),Wdelta:wDelta,status:eq(a,expected)&&eq(b,expected)&&eq(c,expected)?"PASS":"FAIL"});
  }
  const expectedChanges=name==="unknown_insert_restore"||name==="last_witness_loss_restore"?2:0;
  const ok=initialMatch&&events.every(e=>e.status==="PASS")&&[A,B,C].every(x=>x.c.consumerOutputChanges===expectedChanges);
  rows.push({n,name,edges:initial.size,initialMatch,status:ok?"PASS":"FAIL",events,costs:{full:A.c,aggregate:B.c,witness:C.c},explicitWTupleChanges:wChanges,expectedConsumerChanges:expectedChanges});
 }
 const summaries=doc.sizes.map(n=>{const x=rows.filter(r=>r.n===n),sum=(method,k)=>x.reduce((a,b)=>a+b.costs[method][k],0);return {n,trajectories:x.length,events:x.reduce((a,b)=>a+b.events.length,0),fullInitialReads:sum("full","initialPairReads"),aggregateInitialReads:sum("aggregate","initialPairReads"),witnessInitialReads:sum("witness","initialPairReads"),fullEventReads:sum("full","eventPairReads"),aggregateEventReads:sum("aggregate","eventPairReads"),witnessEventReads:sum("witness","eventPairReads"),aggregateCounterUpdates:sum("aggregate","aggregateUpdates"),witnessCounterUpdates:sum("witness","aggregateUpdates"),witnessIndexInsertions:sum("witness","indexInsertions"),witnessIndexDeletions:sum("witness","indexDeletions"),witnessReplacementLookups:sum("witness","witnessReplacementLookups"),consumerChanges:sum("aggregate","consumerOutputChanges"),explicitWTupleChanges:x.reduce((a,b)=>a+b.explicitWTupleChanges,0)};});
 return {rows,summaries,trajectories:rows.length,events:rows.reduce((a,b)=>a+b.events.length,0),passed:rows.filter(x=>x.status==="PASS").length,failures:rows.filter(x=>x.status!=="PASS").length,baselineD:"Same generic indexed EXISTS algorithm as C; equivalence by construction, no independent execution or performance claim."};
}
export {run};
