// Standalone dependency-free research experiment. Node.js 22+.
function experiment(seed=42,keepData=false){
  let state=seed>>>0;
  const rand=()=>{state=(Math.imul(1664525,state)+1013904223)>>>0;return (state+.5)/4294967296};
  const noise=()=>Math.sqrt(-2*Math.log(rand()))*Math.cos(2*Math.PI*rand());
  const clamp=(v,l,h)=>Math.min(h,Math.max(l,v)), round=(v,n=3)=>Number(v.toFixed(n));
  const mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
  const data=[], deliveries=[], baskets=[];
  const stores=Array.from({length:20},(_,i)=>({id:i,lat:12.3+(rand()-.5)*.06,lon:76.65+(rand()-.5)*.06,lead_days:2+Math.floor(rand()*12)}));
  const products=Array.from({length:800},(_,i)=>({id:i,unit:i%2?'pcs':'kg',mrp:10000+Math.floor(rand()*100)*100,cost_ratio:.55+rand()*.18}));
  const customers=Array.from({length:50},(_,i)=>({id:i,preferred_category:i%8}));
  // Separate simulated experiment; existing production-like SQLite seed is untouched.
  for(const store of stores)for(let k=0;k<8;k++){
    const p=products[(store.id*8+k)%products.length],base=1+rand()*8,elasticity=-.4-rand()*1.6, cost=Math.floor(p.mrp*p.cost_ratio),reference=Math.round(p.mrp*.9/100)*100;
    let onhand=base*8, incoming=[],remainingLife=4+Math.floor(rand()*16);
    const history=[];
    for(let day=0;day<210;day++){
      const weekday=day%7,festival=[30,70,110,150,190].some(d=>Math.abs(d-day)<=2)?1:0,season=Math.sin(2*Math.PI*day/91);
      const price=Math.min(p.mrp,Math.max(Math.ceil(cost*1.1/100)*100,Math.round(reference*(1+(.16*rand()-.08))/100)*100));
      const ratio=price/reference;
      const mu=Math.max(.05,base*(1+.18*(weekday>=5)+.42*festival+.17*season)*Math.pow(ratio,elasticity));
      const receipts=incoming.filter(x=>x.day===day).reduce((s,x)=>s+x.qty,0);incoming=incoming.filter(x=>x.day>day);onhand+=receipts;
      // Expiry loss is an explicitly simulated aggregate event, not a FEFO simulator.
      remainingLife--;let waste=0;if(remainingLife<=0){waste=Math.min(onhand,onhand*.15);onhand-=waste;remainingLife=4+Math.floor(rand()*16)}
      const demand=Math.max(0,mu+noise()*Math.sqrt(mu)*.55);
      const latent=p.unit==='pcs'?Math.round(demand):round(demand);
      const available=p.unit==='pcs'?Math.floor(onhand):round(onhand);
      const sold=Math.min(latent,available);onhand=Math.max(0,onhand-sold);
      const censor=sold<latent||available===0;
      const past=history.slice(-7).filter(x=>!x.censored).map(x=>x.sold);
      const row={store_id:store.id,product_id:p.id,unit:p.unit,day,weekday,festival,season:round(season,6),price_paise:price,cost_paise:cost,mrp_paise:p.mrp,reference_price_paise:reference,price_ratio:ratio,lead_days:store.lead_days,opening_stock:available,sold,latent_demand:latent,censored:censor,expiry_loss:round(waste),days_to_expiry:remainingLife,history_mean:past.length?mean(past):null,lag7:history.length>=7&&!history.at(-7).censored?history.at(-7).sold:null,is_synthetic:true};
      data.push(row);history.push(row);
      if(onhand+incoming.reduce((s,x)=>s+x.qty,0)<base*store.lead_days && rand()>.12)incoming.push({day:day+store.lead_days,qty:Math.ceil(base*(store.lead_days+5))});
    }
  }
  for(let day=0;day<210;day++)for(let j=0;j<12;j++){
    const a=stores[Math.floor(rand()*stores.length)],b=stores[Math.floor(rand()*stores.length)],customer=customers[Math.floor(rand()*customers.length)],dx=(a.lon-b.lon)*108,dy=(a.lat-b.lat)*111;
    const direct=Math.max(.2,Math.hypot(dx,dy)),road=direct*(1.15+rand()*.55),stops=1+Math.floor(rand()*4),peak=rand()<.35?1:0,load=1+rand()*14;
    const duration=Math.max(1,road*3.5+stops*4.5+peak*8+load*.15+noise()*2);
    deliveries.push({day,store_id:a.id,customer_id:customer.id,direct_km:direct,simulated_road_km:road,stops,peak,load_kg:load,duration_min:duration,is_synthetic:true});
  }
  for(let day=0;day<210;day++)for(let j=0;j<4;j++){
    const customer=customers[Math.floor(rand()*customers.length)],n=2+Math.floor(rand()*3);
    const items=Array.from({length:n},(_,i)=>({sku:(customer.preferred_category*20+i),quantity:1+Math.floor(rand()*3),offers:stores.slice(0,3).map(s=>({store:s.id,price:5000+Math.floor(rand()*80)*100,stock:Math.floor(rand()*6)}))}));
    const fees=[2500,3500,4500],budget=20000+Math.floor(rand()*120000);
    baskets.push({day,customer_id:customer.id,items,fees,budget,is_synthetic:true});
  }
  // Fixed chronological train/validation/test, no test data used for scaling or model selection.
  const split=r=>r.day<140?'train':r.day<175?'validation':'test';
  const fit=(rows,features,target,lambda)=>{
    const x=rows.map(features),y=rows.map(target),d=x[0].length,mu=Array.from({length:d},(_,i)=>mean(x.map(r=>r[i]))),sd=Array.from({length:d},(_,i)=>Math.sqrt(mean(x.map(r=>(r[i]-mu[i])**2)))||1);
    const z=x.map(r=>[1,...r.map((v,i)=>(v-mu[i])/sd[i])]),w=Array(d+1).fill(0);w[0]=mean(y);
    // Full batch ridge gradient descent, fixed iterations, scaled train features.
    for(let step=0;step<160;step++){const grad=Array(d+1).fill(0);for(let j=0;j<z.length;j++){const err=z[j].reduce((s,v,i)=>s+v*w[i],0)-y[j];for(let i=0;i<grad.length;i++)grad[i]+=err*z[j][i]}for(let i=0;i<w.length;i++)w[i]-=.04*(grad[i]/z.length+(i?lambda*w[i]:0))}
    return {predict:r=>Math.max(0,w[0]+features(r).reduce((s,v,i)=>s+(v-mu[i])/sd[i]*w[i+1],0)),parameters:{weights:w,means:mu,scales:sd,lambda}};
  };
  const metrics=(rows,target,predict)=>{const y=rows.map(target),e=rows.map((r,i)=>predict(r)-y[i]),abs=e.reduce((s,v)=>s+Math.abs(v),0),den=y.reduce((s,v)=>s+Math.abs(v),0);return {n:rows.length,mae:round(abs/rows.length,6),rmse:round(Math.sqrt(mean(e.map(x=>x*x))),6),wape:den?round(abs/den,6):null}};
  const choose=(train,val,features,target)=>[.001,.05,.5].map(lambda=>{const m=fit(train,features,target,lambda);return {m,score:metrics(val,target,m.predict).mae}}).sort((a,b)=>a.score-b.score)[0].m;
  const forecasting={};
  for(const unit of ['kg','pcs']){
    const usable=data.filter(r=>r.unit===unit&&r.history_mean!==null&&r.lag7!==null);
    const train=usable.filter(r=>split(r)==='train'&&!r.censored),val=usable.filter(r=>split(r)==='validation'&&!r.censored),test=usable.filter(r=>split(r)==='test');
    const features=r=>[r.history_mean,r.lag7,r.weekday>=5?1:0,r.festival,r.season,r.price_ratio];
    const model=choose(train,val,features,r=>r.sold),target=r=>r.latent_demand;
    forecasting[unit]={train_rows:train.length,validation_rows:val.length,censored_test_rows:test.filter(r=>r.censored).length,model:metrics(test,target,model.predict),moving_average:metrics(test,target,r=>r.history_mean),seasonal_naive:metrics(test,target,r=>r.lag7),parameters:model.parameters};
  }
  const deliveryFeatures=r=>[r.simulated_road_km,r.stops,r.peak,r.load_kg],duration=r=>r.duration_min;
  const etaModel=choose(deliveries.filter(r=>split(r)==='train'),deliveries.filter(r=>split(r)==='validation'),deliveryFeatures,duration),etaTest=deliveries.filter(r=>split(r)==='test');
  const eta={model:metrics(etaTest,duration,etaModel.predict),road_constant_speed:metrics(etaTest,duration,r=>r.simulated_road_km*4+r.stops*5),straight_line:metrics(etaTest,duration,r=>r.direct_km*4+r.stops*5),parameters:etaModel.parameters};
  // Estimate a pooled price-response coefficient on log(sales+1), not a causal retail claim.
  const priceRows=data.filter(r=>r.history_mean!==null&&!r.censored);
  const priceFeatures=r=>[Math.log1p(r.history_mean),Math.log(r.price_ratio),r.weekday>=5?1:0,r.festival,r.season,r.unit==='kg'?1:0];
  const priceTarget=r=>Math.log1p(r.sold);
  const priceModel=choose(priceRows.filter(r=>split(r)==='train'),priceRows.filter(r=>split(r)==='validation'),priceFeatures,priceTarget);
  const priceTest=priceRows.filter(r=>split(r)==='test');
  const pricing={train_rows:priceRows.filter(r=>split(r)==='train').length,validation_rows:priceRows.filter(r=>split(r)==='validation').length,heldout_log_sales:metrics(priceTest,priceTarget,priceModel.predict),price_log_feature_coefficient:round(priceModel.parameters.weights[2]/priceModel.parameters.scales[1],6),parameters:priceModel.parameters,limitations:'Randomized synthetic price variation; stockout exclusion may induce selection bias. Coefficient is on log(1+sales), not a retail elasticity estimate. Not connected to live prices.'};
  let feasible=0,greedyFeasible=0,both=0,greedyTotal=0,optimalTotal=0;
  for(const b of baskets.filter(r=>split(r)==='test')){
    const total=choices=>choices.reduce((s,o,i)=>s+o.price*b.items[i].quantity,0)+[...new Set(choices.map(o=>o.store))].reduce((s,i)=>s+b.fees[i],0);
    const choices=b.items.map(i=>i.offers.filter(o=>o.stock>=i.quantity));if(choices.some(c=>!c.length))continue;
    let best=Infinity;function enumerate(i,path){if(i===choices.length){best=Math.min(best,total(path));return}for(const o of choices[i])enumerate(i+1,[...path,o])}enumerate(0,[]);
    const greedy=total(choices.map(c=>[...c].sort((a,b)=>a.price-b.price)[0]));
    if(best<=b.budget)feasible++;if(greedy<=b.budget)greedyFeasible++;
    if(best<=b.budget&&greedy<=b.budget){both++;optimalTotal+=best;greedyTotal+=greedy}
  }
  const report={seed,method:'Standalone deterministic synthetic research benchmark; not production service execution',splits:{train_days:[0,139],validation_days:[140,174],test_days:[175,209]},counts:{stores:stores.length,master_products:products.length,customers:customers.length,active_series:160,inventory_days:data.length,stockout_censored_days:data.filter(r=>r.censored).length,expiry_loss_days:data.filter(r=>r.expiry_loss>0).length,price_varied_series:160,delivery_scenarios:deliveries.length,basket_scenarios:baskets.length},forecasting,pricing,eta,shopping:{test_scenarios:baskets.filter(r=>split(r)==='test').length,exact_feasible:feasible,greedy_feasible:greedyFeasible,common_feasible:both,exact_total_paise:optimalTotal,greedy_total_paise:greedyTotal,savings_fraction:greedyTotal?round((greedyTotal-optimalTotal)/greedyTotal,6):null,limitations:'Independent exact enumeration of single-store-per-line offers, not live OR-Tools execution.'},not_evaluated:['real SKU detection mAP/top-k','real speech WER/CER','real semantic relevance','actual road travel/ETA','live transactional agent recovery','real waste or profit impact'],limitations:['simulated latent demand and road proxies, no real records','synthetic price variation not daily price policy simulation','aggregate expiry loss not FEFO simulation','test dates overlap across series; no independence claim','forecast uses prior observed noncensored values and known future calendar/current candidate price; one-day prediction only','models not deployed; existing service policies unchanged']};
  return keepData?{report,datasets:{stores,products,customers,inventory_days:data,deliveries,baskets}}:{report};
}
import {mkdirSync,writeFileSync} from 'node:fs';
import {resolve,join} from 'node:path';
const args=process.argv.slice(2);
const output=args[args.indexOf('--output')+1];
if(!args.includes('--output')||!output||output.startsWith('--'))throw Error('Specify --output <new directory> outside tracked project data');
const dir=resolve(output);mkdirSync(dir,{recursive:false});
const result=experiment(42,args.includes('--export-data'));
writeFileSync(join(dir,'report.json'),JSON.stringify(result.report,null,2)+'\n',{flag:'wx'});
for(const [name,rows] of Object.entries(result.datasets||{}))writeFileSync(join(dir,name+'.jsonl'),rows.map(x=>JSON.stringify(x)).join('\n')+'\n',{flag:'wx'});
console.log(JSON.stringify(result.report.counts,null,2));
