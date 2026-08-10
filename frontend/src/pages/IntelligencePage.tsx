import {useEffect,useMemo,useState,type ReactNode} from "react";
import {Activity,AlertTriangle,BarChart3,CheckCircle2,Clock3,Download,FileText,FolderCheck,ShieldCheck,Users,X} from "lucide-react";
import {Area,AreaChart,Bar,BarChart,CartesianGrid,Cell,Legend,Line,ResponsiveContainer,Tooltip,XAxis,YAxis} from "recharts";
import {AnalyticsFilters,csvUrl,DrillRecord,getDrillRecords,getIntelligence,IntelligenceOverview} from "../lib/analytics";

const PALETTE=["#07713A","#1BB472","#70B545","#D97706","#B42318","#516358"];
const fmt=(n:number)=>new Intl.NumberFormat().format(n);
const hours=(n:number|null)=>n==null?"—":n<24?`${n.toFixed(1)}h`:`${(n/24).toFixed(1)}d`;

type Props={onChange:(id:string)=>void;onDocument:(id:string)=>void};

type Drill={metric:string;value?:string;title:string}|null;

export function IntelligencePage({onChange,onDocument}:Props){
  const [filters,setFilters]=useState<AnalyticsFilters>({period:"30d"}); const [area,setArea]=useState("overview"); const [data,setData]=useState<IntelligenceOverview|null>(null); const [loading,setLoading]=useState(true); const [error,setError]=useState<string|null>(null); const [drill,setDrill]=useState<Drill>(null); const [records,setRecords]=useState<DrillRecord[]>([]); const [recordLoading,setRecordLoading]=useState(false);
  useEffect(()=>{const c=new AbortController();setLoading(true);setError(null);getIntelligence(filters,c.signal).then(setData).catch(e=>{if(e.name!=="AbortError")setError(e.message)}).finally(()=>setLoading(false));return()=>c.abort()},[filters]);
  useEffect(()=>{if(!drill)return;setRecordLoading(true);getDrillRecords(filters,drill.metric,drill.value).then(setRecords).finally(()=>setRecordLoading(false))},[drill]);
  const set=(key:keyof AnalyticsFilters,value:string)=>setFilters(f=>({...f,[key]:value||undefined}));
  const clear=()=>setFilters({period:"30d"});
  const active=useMemo(()=>Object.values(filters).filter(Boolean).length>1,[filters]);
  if(loading&&!data)return <IntelligenceSkeleton/>;
  if(error&&!data)return <section className="stack-page"><div className="empty-panel"><AlertTriangle/><h3>Intelligence could not load</h3><p>{error}</p></div></section>;
  if(!data)return null;
  const k=data.kpis;
  const openDrill=(metric:string,title:string,value?:string)=>setDrill({metric,title,value});
  return <section className="stack-page intelligence-page">
    <div className="page-heading"><div><p className="eyebrow">AEGIS INTELLIGENCE</p><h2>See the whole library. Act on the exact record.</h2><p>Operational intelligence built directly from AEGIS evidence and governance history.</p></div><button onClick={()=>window.open(csvUrl(filters,"events"),"_blank")}><Download size={15}/> Export records</button></div>
    <div className="intelligence-filters">
      <Filter label="Period" value={filters.period} onChange={v=>set("period",v)} options={[['7d','7 days'],['30d','30 days'],['90d','90 days'],['365d','1 year'],['all','All time']]}/>
      <Filter label="Library" value={filters.library_id||""} onChange={v=>set("library_id",v)} options={data.filters.libraries.map(x=>[x.id,x.name])}/>
      <Filter label="Owner" value={filters.owner||""} onChange={v=>set("owner",v)} options={data.filters.owners.map(x=>[x,x])}/>
      <Filter label="Lifecycle" value={filters.lifecycle||""} onChange={v=>set("lifecycle",v)} options={data.filters.lifecycles.map(x=>[x,x.replaceAll('_',' ')])}/>
      <Filter label="Risk" value={filters.risk||""} onChange={v=>set("risk",v)} options={data.filters.risks.map(x=>[x,x])}/>
      <Filter label="Workflow" value={filters.workflow_state||""} onChange={v=>set("workflow_state",v)} options={data.filters.workflow_states.map(x=>[x,x.replaceAll('_',' ')])}/>
      <Filter label="Change type" value={filters.change_type||""} onChange={v=>set("change_type",v)} options={data.filters.change_types.map(x=>[x,x.replaceAll('_',' ')])}/>
      {active&&<button className="filter-reset" onClick={clear}>Clear</button>}
    </div>
    <div className="intel-tabs" role="tablist" aria-label="Intelligence areas">{[["overview","Overview"],["change","Change Intelligence"],["governance","Governance Performance"],["documents","Document Health"],["monitoring","Monitoring Health"]].map(([key,label])=><button key={key} role="tab" aria-selected={area===key} className={area===key?"active":""} onClick={()=>setArea(key)}>{label}</button>)}</div>

    {(area==="overview")&&<div className="intel-kpis">
      <Kpi icon={<FolderCheck/>} label="Monitored documents" value={fmt(k.monitored_documents)} onClick={()=>openDrill("monitored_documents","Monitored documents")}/>
      <Kpi icon={<FileText/>} label="Documents changed" value={fmt(k.documents_changed)} note={filters.period==='all'?'all time':filters.period} onClick={()=>openDrill("documents_changed","Documents changed")}/>
      <Kpi icon={<Clock3/>} label="Awaiting review" value={fmt(k.changes_awaiting_review)} attention={k.changes_awaiting_review>0} onClick={()=>openDrill("changes_awaiting_review","Changes awaiting review")}/>
      <Kpi icon={<AlertTriangle/>} label="High / critical" value={fmt(k.high_critical_changes)} critical={k.high_critical_changes>0} onClick={()=>openDrill("high_critical_changes","High and critical changes")}/>
      <Kpi icon={<Activity/>} label="Overdue actions" value={fmt(k.overdue_actions)} attention={k.overdue_actions>0} onClick={()=>openDrill("overdue_actions","Overdue actions")}/>
      <Kpi icon={<ShieldCheck/>} label="Monitoring coverage" value={`${k.monitoring_coverage.toFixed(1)}%`} good={k.monitoring_coverage>=99}/>
    </div>}

    {data.record_counts.events===0 && area!=="monitoring"?<HealthyEmpty monitored={k.monitored_documents}/>:<>
      {(area==="overview"||area==="change")&&<div className="intel-grid two-one">
        <Panel title="Change activity" subtitle="Documents, events and exact content fragments over time" className="wide-panel">
          <div className="chart-box"><ResponsiveContainer width="100%" height="100%"><AreaChart data={data.change_activity}><CartesianGrid strokeDasharray="3 3" vertical={false}/><XAxis dataKey="date" tick={{fontSize:10}}/><YAxis tick={{fontSize:10}}/><Tooltip/><Legend/><Area type="monotone" dataKey="content_fragments" name="Fragments" stroke={PALETTE[1]} fill={PALETTE[1]} fillOpacity={.12}/><Line type="monotone" dataKey="change_events" name="Events" stroke={PALETTE[0]} strokeWidth={2}/><Line type="monotone" dataKey="documents_changed" name="Documents" stroke={PALETTE[3]} strokeWidth={2}/></AreaChart></ResponsiveContainer></div>
        </Panel>
        <Panel title="Risk distribution" subtitle="Deterministic, explainable assessment">
          <div className="bar-list">{data.risk_distribution.map((x,i)=><button key={x.key} onClick={()=>openDrill("risk",`${x.name} risk changes`,x.key)}><span><i style={{background:PALETTE[Math.min(i,PALETTE.length-1)]}}/>{x.name}</span><strong>{x.value}</strong></button>)}</div>
        </Panel>
      </div>}
      {(area==="overview"||area==="change"||area==="governance")&&<div className="intel-grid thirds">
        {(area==="overview"||area==="change")&&<Panel title="Change type" subtitle="What kind of document events occurred"><div className="chart-box small"><ResponsiveContainer width="100%" height="100%"><BarChart data={data.change_type_distribution} layout="vertical"><CartesianGrid strokeDasharray="3 3" horizontal={false}/><XAxis type="number" hide/><YAxis type="category" dataKey="name" width={110} tick={{fontSize:9}}/><Tooltip/><Bar dataKey="value" name="Events" radius={[0,4,4,0]} onClick={(x:any)=>x?.key&&openDrill("change_type",`${x.name}`,x.key)}>{data.change_type_distribution.map((_,i)=><Cell key={i} fill={PALETTE[i%3]}/>)}</Bar></BarChart></ResponsiveContainer></div></Panel>}
        {(area==="overview"||area==="governance")&&<Panel title="Governance funnel" subtitle="Cumulative workflow milestones"><div className="funnel-list">{data.governance_funnel.map((x,i)=><div key={x.key}><span>{x.name}</span><div><i style={{width:`${Math.max(5,(x.value/(data.governance_funnel[0]?.value||1))*100)}%`,background:PALETTE[Math.min(i,2)]}}/></div><strong>{x.value}</strong></div>)}</div></Panel>}
        {(area==="overview"||area==="governance")&&<Panel title="Review performance" subtitle={`Open review SLA: ${data.review_performance.review_sla_hours||72} hours`}><div className="review-metrics"><Mini label="Median review" value={hours(data.review_performance.median_review_hours)}/><Mini label="Open review age" value={hours(data.review_performance.median_open_review_age_hours)}/><Mini label="Open reviews" value={String(data.review_performance.open_reviews)}/><Mini label="Overdue reviews" value={String(data.review_performance.overdue_reviews)} warn={data.review_performance.overdue_reviews>0}/><Mini label="Median closure" value={hours(data.review_performance.median_closure_hours)}/></div></Panel>}
      </div>}
      {(area==="overview"||area==="documents"||area==="governance")&&<div className="intel-grid halves">
        {(area==="overview"||area==="documents")&&<Panel title="Documents with highest activity" subtitle="Where change is concentrated"><div className="rank-list">{data.top_documents.map((x,i)=><button key={x.document_id} onClick={()=>onDocument(x.document_id)}><span className="rank">{i+1}</span><span><strong>{x.name}</strong><small>{x.library}</small></span><em>{x.events} events · {x.fragments} fragments</em></button>)}</div></Panel>}
        {(area==="overview"||area==="governance")&&<Panel title="Owner workload" subtitle="Open governance actions by owner"><div className="rank-list">{data.owner_workload.length?data.owner_workload.map(x=><button key={x.owner} onClick={()=>openDrill("owner",`${x.owner} workload`,x.owner)}><Users size={15}/><span><strong>{x.owner}</strong><small>{x.overdue_actions?`${x.overdue_actions} overdue`:'No overdue actions'}</small></span><em>{x.open_actions} open</em></button>):<p className="gentle-copy">No open governance actions in this view.</p>}</div></Panel>}
      </div>}
    </>}

    {(area==="overview"||area==="monitoring")&&<Panel title="Monitoring health" subtitle="Trust the evidence layer before interpreting the analytics">
      <div className="health-analytics"><Health name="Healthy" value={data.monitoring_health.healthy} total={data.monitoring_health.total} good onClick={()=>openDrill("monitoring_health","Healthy documents","Healthy")}/><Health name="Inaccessible" value={data.monitoring_health.inaccessible} total={data.monitoring_health.total} onClick={()=>openDrill("monitoring_health","Inaccessible documents","Inaccessible")}/><Health name="Missing" value={data.monitoring_health.missing} total={data.monitoring_health.total} onClick={()=>openDrill("monitoring_health","Missing documents","Missing")}/><Health name="Errors" value={data.monitoring_health.error} total={data.monitoring_health.total} onClick={()=>openDrill("monitoring_health","Documents with errors","Error")}/><div className="health-meta"><CheckCircle2/><span><strong>{data.monitoring_health.coverage_percent.toFixed(1)}% coverage</strong><small>{data.monitoring_health.last_reconciliation_at?`Last reconciliation ${new Date(data.monitoring_health.last_reconciliation_at).toLocaleString()}`:'No completed reconciliation yet'}</small></span></div></div>
    </Panel>}
    {drill&&<DrillModal drill={drill} loading={recordLoading} records={records} onClose={()=>{setDrill(null);setRecords([])}} onChange={onChange} onDocument={onDocument} exportUrl={csvUrl(filters,drill.metric,drill.value)}/>} 
  </section>
}

function Filter({label,value,onChange,options}:{label:string;value:string;onChange:(v:string)=>void;options:[string,string][]}){return <label><span>{label}</span><select value={value} onChange={e=>onChange(e.target.value)}>{label!=="Period"&&<option value="">All</option>}{options.map(([v,n])=><option key={v} value={v}>{n}</option>)}</select></label>}
function Kpi({icon,label,value,note,onClick,attention,critical,good}:{icon:ReactNode;label:string;value:string;note?:string;onClick?:()=>void;attention?:boolean;critical?:boolean;good?:boolean}){return <button className={`intel-kpi ${attention?'attention':''} ${critical?'critical':''} ${good?'good':''}`} onClick={onClick} disabled={!onClick}><span className="kpi-icon">{icon}</span><span>{label}{note&&<small>{note}</small>}</span><strong>{value}</strong></button>}
function Panel({title,subtitle,children,className=""}:{title:string;subtitle:string;children:ReactNode;className?:string}){return <article className={`intel-panel ${className}`}><header><div><h3>{title}</h3><p>{subtitle}</p></div></header>{children}</article>}
function Mini({label,value,warn}:{label:string;value:string;warn?:boolean}){return <div className={warn?'warn':''}><span>{label}</span><strong>{value}</strong></div>}
function Health({name,value,total,good,onClick}:{name:string;value:number;total:number;good?:boolean;onClick:()=>void}){return <button onClick={onClick}><span><strong>{name}</strong><small>{value} document{value===1?'':'s'}</small></span><div><i className={good?'good':''} style={{width:`${total?value/total*100:0}%`}}/></div></button>}
function HealthyEmpty({monitored}:{monitored:number}){return <div className="intel-empty"><ShieldCheck/><div><h3>No changes in this period</h3><p>{monitored?`AEGIS is monitoring ${fmt(monitored)} documents and found no matching change events. That is a valid healthy result, not an empty dashboard.`:'Add and baseline a document library to start building Intelligence.'}</p></div></div>}
function IntelligenceSkeleton(){return <section className="stack-page"><div className="page-heading"><div><p className="eyebrow">AEGIS INTELLIGENCE</p><h2>Loading trusted analytics…</h2></div></div><div className="intel-kpis">{Array.from({length:6}).map((_,i)=><div className="intel-kpi skeleton" key={i}/>)}</div><div className="intel-panel skeleton big"/></section>}
function DrillModal({drill,loading,records,onClose,onChange,onDocument,exportUrl}:{drill:NonNullable<Drill>;loading:boolean;records:DrillRecord[];onClose:()=>void;onChange:(id:string)=>void;onDocument:(id:string)=>void;exportUrl:string}){return <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label={drill.title}><div className="modal intelligence-modal"><div className="drill-head"><div><p className="eyebrow">DRILL THROUGH</p><h3>{drill.title}</h3><p>{records.length} supporting record{records.length===1?'':'s'}</p></div><button className="icon-button" onClick={onClose} aria-label="Close"><X/></button></div><div className="drill-actions"><button onClick={()=>window.open(exportUrl,"_blank")}><Download size={14}/> CSV</button></div>{loading?<p className="gentle-copy">Loading supporting records…</p>:records.length===0?<p className="gentle-copy">No records support this selection.</p>:<div className="drill-list">{records.map((r,i)=><button key={String(r.event_id||r.document_id||r.action_id||i)} onClick={()=>{if(r.event_id)onChange(String(r.event_id));else if(r.document_id)onDocument(String(r.document_id));onClose()}}><span><strong>{String(r.document_name||r.title||r.record_type)}</strong><small>{[r.library,r.owner,r.workflow_state,r.status].filter(Boolean).join(' · ')}</small></span><em>{r.risk_band?String(r.risk_band):r.change_type?String(r.change_type).replaceAll('_',' '):r.due_date?`Due ${r.due_date}`:''}</em></button>)}</div>}</div></div>}
