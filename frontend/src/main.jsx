import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {BrowserRouter, HashRouter, NavLink, Route, Routes} from 'react-router-dom';
import {Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis} from 'recharts';
import {api, errorMessage, loadReport, staticMode} from './services/api';
import './style.css';

const usd = new Intl.NumberFormat('en-US', {style:'currency', currency:'USD', maximumFractionDigits:0});
const number = new Intl.NumberFormat('en-US', {maximumFractionDigits:2});
const percent = new Intl.NumberFormat('en-US', {style:'percent', maximumFractionDigits:2});
const routes = [
  ['/', 'Executive overview'], ['/sales','Sales analytics'], ['/customers','Customer intelligence'],
  ['/promotions','Promotion effectiveness'], ['/stockpiling','Customer stockpiling'],
  ['/cannibalization','Product cannibalization'], ['/predictions','ML predictions'],
  ['/deep-learning','Deep learning'], ['/simulator','Promotion simulator'],
  ['/assistant','AI business assistant'], ['/performance','Model performance'],
];
const caption = key => key.replaceAll('_',' ').replace(/^./, char=>char.toUpperCase());
const value = (input,key='') => input == null ? '—' : typeof input === 'boolean' ? input?'Yes':'No' :
  typeof input !== 'number' ? String(input) :
  /share|rate|lift|accuracy|precision|recall|auc|threshold|discount$|roi$/.test(key) ? percent.format(input) :
  /sales|revenue|monetary|profit|price|basket_value|cost|budget/.test(key) ? usd.format(input) : number.format(input);

function useReport(path) {
  const [state,setState] = useState({loading:true});
  useEffect(()=>{
    const controller=new AbortController();
    setState({loading:true});
    loadReport(path,{signal:controller.signal}).then(({data})=>{
      if (!controller.signal.aborted) setState({data});
    }).catch(error=>{
      if (!controller.signal.aborted) setState({error:errorMessage(error)});
    });
    return ()=>controller.abort();
  },[path]);
  return state;
}

function Status({state,children}) {
  if (state.loading) return <p role="status" className="status">Loading report…</p>;
  if (state.error) return <p role="alert" className="error">{state.error}</p>;
  return children(state.data);
}

function Panel({title,children}) {
  return <section className="panel"><h2>{title}</h2>{children}</section>;
}

function Table({rows,columns}) {
  if (!rows?.length) return <p className="status">No matching records.</p>;
  const fields=columns || Object.keys(rows[0]).slice(0,8);
  return <div className="scroll"><table><thead><tr>{fields.map(key=><th key={key}>{caption(key)}</th>)}</tr></thead>
  <tbody>{rows.map((row,index)=><tr key={index}>{fields.map(key=><td key={key}>{value(row[key],key)}</td>)}</tr>)}</tbody></table></div>;
}

function SalesChart() {
  const weekly = useReport('/analytics/weekly?limit=110');
  const [lower,setLower]=useState(1);
  const [upper,setUpper]=useState(102);
  return <Panel title="Weekly recorded sales">
    <div className="controls">
      <label>From week<input type="number" min="1" max="102" value={lower} onChange={event=>setLower(+event.target.value)}/></label>
      <label>Through week<input type="number" min="1" max="102" value={upper} onChange={event=>setUpper(+event.target.value)}/></label>
    </div>
    <Status state={weekly}>{data=>{
      const visible=data.filter(row=>row.week_no>=lower && row.week_no<=upper);
      return visible.length ? <div className="chart"><ResponsiveContainer width="100%" height="100%">
        <AreaChart data={visible} margin={{left:8,right:18,top:10,bottom:12}}>
          <defs><linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#27947c" stopOpacity=".33"/><stop offset="100%" stopColor="#27947c" stopOpacity=".03"/></linearGradient></defs>
          <CartesianGrid vertical={false} stroke="#e0e8e4"/><XAxis dataKey="week_no" tickLine={false} axisLine={false} />
          <YAxis tickFormatter={amount=>'$'+Math.round(amount/1000)+'k'} width={62} tickLine={false} axisLine={false}/>
          <Tooltip formatter={(amount,label)=>[usd.format(amount),caption(label)]} labelFormatter={week=>'Dataset week '+week}/>
          <Area type="monotone" dataKey="recorded_sales" stroke="#137962" strokeWidth={2.5} fill="url(#area)" isAnimationActive={false}/>
          <Area type="monotone" dataKey="discounted_sales" stroke="#c48538" fill="transparent" strokeWidth={1.5} isAnimationActive={false}/>
        </AreaChart></ResponsiveContainer></div> : <p>No weeks in the selected range.</p>;
    }}</Status>
  </Panel>;
}

function Overview(){
  const state=useReport('/analytics/overview');
  return <><header className="hero"><p>FMCG RETAIL ANALYTICS</p><h1>Executive overview</h1><span>Dunnhumby Complete Journey · Relative weeks 1–102</span></header>
    <Status state={state}>{data=><div className="metrics">{['recorded_sales','households','baskets','average_basket_value','discounted_line_sales_share','transaction_lines'].map(key=><article className="metric" key={key}><small>{caption(key)}</small><strong>{value(data[key],key)}</strong></article>)}</div>}</Status>
    <SalesChart/>
    <ReportTable title="Category sales" endpoint="categories" columns={['category','recorded_sales','revenue_share','baskets']}/>
  </>;
}

function ReportTable({title,endpoint,columns,filter}) {
  const state=useReport('/analytics/'+endpoint);
  const [text,setText]=useState('');
  return <Panel title={title}>{filter&&<label className="filter">{filter}<input value={text} onChange={event=>setText(event.target.value)} placeholder="Filter results"/></label>}
    <Status state={state}>{rows=><Table rows={rows.filter(row=>Object.values(row).some(item=>String(item).toLowerCase().includes(text.toLowerCase())))} columns={columns}/>}</Status></Panel>;
}

function Results({deep=false}) {
  const state=useReport('/analytics/'+(deep?'deep-learning':'models'));
  return <Panel title={deep?'Deep learning experiments':'Held-out model performance'}><Status state={state}>{data=><>
    {Object.entries(data).map(([name,result])=><details key={name} open={!deep}><summary>{caption(name)}{result.selected?' · '+result.selected:''}</summary>
      {result.comparison?<Table rows={result.comparison.map(row=>({model:row.model, ...row.test}))} columns={result.classification?['model','pr_auc','roc_auc','f1','brier']:['model','mae','rmse','wape']}/>:<pre>{JSON.stringify(result.test||result,null,2)}</pre>}
    </details>)}</>}</Status></Panel>;
}

function Predictions() {
  const state=useReport('/analytics/models');
  const [task,setTask]=useState('redemption');
  const [input,setInput]=useState({});
  const [result,setResult]=useState({});
  return <Panel title="Run a model prediction"><label>Model task<select value={task} onChange={event=>{setTask(event.target.value);setInput({});setResult({});}}>
  {['redemption','sales','switching','next_purchase'].map(name=><option key={name} value={name}>{caption(name)}</option>)}</select></label>
  <Status state={state}>{data=>{
    const fields=data[task]?.features||[];
    return <form onSubmit={async event=>{event.preventDefault(); setResult({loading:true}); try {
      const {data:prediction}=await api.post('/predict/'+task.replaceAll('_','-'),{features:input}); setResult({data:prediction});
    } catch(error){setResult({error:errorMessage(error)});}}}>
    <div className="controls">{fields.map(field=><label key={field}>{caption(field)}<input required type="number" step="any" value={input[field]??''} onChange={event=>setInput({...input,[field]:+event.target.value})}/></label>)}</div>
    <button disabled={result.loading || !fields.length}>Predict</button>
    {result.error&&<p className="error">{result.error}</p>}{result.data&&<p role="status" className="result">Estimated {result.data.is_probability?'probability':'value'}: {result.data.is_probability?percent.format(result.data.estimate):number.format(result.data.estimate)} · {result.data.algorithm}</p>}
    </form>;
  }}</Status></Panel>;
}

function Simulator(){
  const fields=['expected_units_without_promo','regular_price','unit_cost','elasticity','campaign_cost','budget','max_supported_discount'];
  const [data,setData]=useState({});
  const [output,setOutput]=useState({});
  return <Panel title="Discount scenario simulator">
    <p className="muted">Enter your assumptions. Use 0.30 for a supported upper discount of 30%.</p>
    <form onSubmit={async event=>{event.preventDefault();setOutput({loading:true});try{const result=await api.post('/simulation/discount',data);setOutput({data:result.data});}catch(error){setOutput({error:errorMessage(error)});}}}>
      <div className="controls">{fields.map(field=><label key={field}>{caption(field)}<input type="number" required step="any" onChange={event=>setData({...data,[field]:+event.target.value})}/></label>)}</div>
      <button disabled={output.loading}>Compare scenarios</button>
    </form>
    {output.error&&<p className="error">{output.error}</p>}
    {output.data&&<><p className="result">Best eligible scenario: {percent.format(output.data.best_under_assumptions?.discount || 0)} discount</p><Table rows={output.data.scenarios} columns={['discount','expected_units','revenue','profit','incremental_profit','roi','within_budget','within_supported_range']}/></>}
  </Panel>;
}

function Assistant(){
  const [question,setQuestion]=useState('');
  const [messages,setMessages]=useState([]);
  const [busy,setBusy]=useState(false);
  const ask=async text=>{
    if(text.trim().length<3||busy)return;
    setBusy(true);
    setQuestion('');
    try{
      const {data}=await api.post('/chat',{question:text,history:messages.map(item=>item.question).slice(-8)});
      setMessages(items=>[...items,{question:text,...data}]);
    }catch(error){setMessages(items=>[...items,{question:text,answer:errorMessage(error)}]);}
    finally{setBusy(false);}
  };
  const download=async ()=>{
    const {data}=await api.post('/reports/generate');
    const href=URL.createObjectURL(new Blob([data.markdown],{type:'text/markdown'}));
    const link=document.createElement('a');link.href=href;link.download='promosense-report.md';link.click();URL.revokeObjectURL(href);
  };
  return <Panel title="AI business assistant"><div className="pills">
    {['What counts as recorded sales?','Show evidence on stockpiling','Which campaigns had the most redemptions?'].map(item=><button key={item} className="secondary" onClick={()=>ask(item)} disabled={busy}>{item}</button>)}
  </div>
  <div aria-live="polite">{messages.map((item,index)=><article className="message" key={index}><strong>{item.question}</strong><p>{item.answer}</p>
    {(item.evidence?.rag||[]).map(s=><a className="source" key={s.ordinal} href={'https://github.com/shinzo-byte/PromoSense/blob/main/'+s.source} target="_blank" rel="noreferrer">{s.section} ↗</a>)}
    {item.evidence?.sql&&<details><summary>Executed SQL and results</summary><pre>{item.evidence.sql.sql}</pre><Table rows={item.evidence.sql.rows}/></details>}
    {Object.entries(item.evidence||{}).filter(([key])=>!['rag','sql'].includes(key)).map(([key,result])=><details key={key}><summary>{caption(key)} evidence</summary>{Array.isArray(result)?<Table rows={result.slice(0,25)}/>:<pre>{JSON.stringify(result,null,2)}</pre>}</details>)}
  </article>)}</div>
  <form className="ask" onSubmit={event=>{event.preventDefault();ask(question);}}><label className="sr-only" htmlFor="question">Business question</label><input id="question" value={question} maxLength="1000" placeholder="Ask a business question…" onChange={event=>setQuestion(event.target.value)}/><button disabled={busy}>{busy?'Checking evidence…':'Ask'}</button></form>
  <button className="secondary" onClick={()=>download().catch(error=>setMessages(items=>[...items,{question:'Download report',answer:errorMessage(error)}]))}>Download overview report</button>
  </Panel>;
}

function Layout() {
  return <div className="shell"><aside><NavLink className="brand" to="/"><span>PS</span><div>PromoSense<small>Retail intelligence</small></div></NavLink><nav aria-label="Analytics navigation">
    {routes.map(([href,label])=><NavLink end={href==='/'} to={href} key={href}>{label}</NavLink>)}
  </nav><footer>Complete Journey dataset</footer></aside>
  <main><Routes>
    <Route path="/" element={<Overview/>}/>
    <Route path="/sales" element={<><h1>Sales analytics</h1><SalesChart/><ReportTable title="Category performance" endpoint="categories" filter="Category"/><ReportTable title="Top products" endpoint="products" filter="Product"/></>}/>
    <Route path="/customers" element={<><h1>Customer intelligence</h1><ReportTable title="Customer segment profiles" endpoint="customers"/></>}/>
    <Route path="/promotions" element={<><h1>Promotion effectiveness</h1><ReportTable title="Before, during and after campaign windows" endpoint="promotions" columns={['campaign','window_days','assigned_households','before_daily_sales','during_daily_sales','after_daily_sales','during_observed_lift']}/></>}/>
    <Route path="/stockpiling" element={<><h1>Customer stockpiling</h1><ReportTable title="Quantity and repeat-gap sensitivity" endpoint="stockpiling"/></>}/>
    <Route path="/cannibalization" element={<><h1>Product cannibalization</h1><ReportTable title="Observed switching rates by category" endpoint="cannibalization" filter="Category"/></>}/>
    <Route path="/predictions" element={<><h1>ML predictions</h1>{!staticMode&&<Predictions/>}<ReportTable title="Baseline forecast versus actual" endpoint="forecast"/></>}/>
    <Route path="/deep-learning" element={<><h1>Deep learning</h1><Results deep/></>}/>
    <Route path="/simulator" element={<><h1>Promotion simulator</h1>{staticMode?<Panel title="Run the simulator locally"><a className="source" href="https://github.com/shinzo-byte/PromoSense/blob/main/deployment/deployment_guide.md">Full-stack setup instructions ↗</a></Panel>:<Simulator/>}</>}/>
    <Route path="/assistant" element={<><h1>AI business assistant</h1>{staticMode?<Panel title="Start the assistant locally"><a className="source" href="https://github.com/shinzo-byte/PromoSense/blob/main/deployment/deployment_guide.md">Full-stack setup instructions ↗</a></Panel>:<Assistant/>}</>}/>
    <Route path="/performance" element={<><h1>Model performance</h1><Results/></>}/>
    <Route path="*" element={<p>Page not found.</p>}/>
  </Routes></main></div>;
}

const Router = staticMode ? HashRouter : BrowserRouter;
createRoot(document.getElementById('root')).render(<Router><Layout/></Router>);
