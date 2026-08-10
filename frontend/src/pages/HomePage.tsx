import { Activity, AlertTriangle, ArrowRight, FileText, RefreshCw, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { presentationApi, type Overview } from "../lib/presentation";
import { ErrorState, MetricCard, Skeleton } from "../components/ui/Primitives";

function relativeDate(value:string|null){if(!value)return "Not yet";const d=new Date(value);const diff=Math.max(0,Date.now()-d.getTime());const m=Math.floor(diff/60000);if(m<1)return "Just now";if(m<60)return `${m} min ago`;const h=Math.floor(m/60);if(h<24)return `${h} hr ago`;return d.toLocaleDateString()}
function label(value:string){return value.replaceAll("_"," ").toLowerCase().replace(/\b\w/g,c=>c.toUpperCase())}

export function HomePage({onChanges,onDocuments,onIntelligence}:{onChanges:()=>void;onDocuments:()=>void;onIntelligence:()=>void}){
 const [data,setData]=useState<Overview|null>(null);const [error,setError]=useState<string|null>(null);const [loading,setLoading]=useState(true);
 const load=()=>{setLoading(true);setError(null);presentationApi.overview().then(setData).catch(e=>setError(e.message)).finally(()=>setLoading(false))};
 useEffect(load,[]);
 if(loading)return <Skeleton rows={7}/>;
 if(error||!data)return <ErrorState message={error||"Overview unavailable"} onRetry={load}/>;
 const healthy=data.needs_attention===0;
 return <div className="stack-page">
  <section className="home-hero"><div className={`hero-shield ${healthy?"good":"warn"}`}><ShieldCheck size={29}/></div><div className="home-hero-copy"><p className="eyebrow">AEGIS STATUS</p><h2>{data.protected_documents===0?"Ready when you are":healthy?"Everything looks protected":"A few things need attention"}</h2><p>{data.protected_documents===0?"Add a controlled library in Settings to create your trusted baseline.":`${data.protected_documents} documents protected · ${data.coverage_percent}% monitoring coverage`}</p></div><div className="hero-meta"><span>Last reconciliation</span><strong>{relativeDate(data.last_reconciliation_at)}</strong></div></section>
  <div className="metric-grid overview-metrics">
   <MetricCard label="Protected documents" value={data.protected_documents} icon={<FileText/>} caption="Across all monitored libraries"/>
   <MetricCard label="Changes detected" value={data.new_changes} icon={<Activity/>} caption="Recorded evidence"/>
   <MetricCard label="Needs attention" value={data.needs_attention} icon={<AlertTriangle/>} caption={data.needs_attention?"Monitoring exceptions":"No monitoring exceptions"}/>
   <MetricCard label="Coverage" value={`${data.coverage_percent}%`} icon={<RefreshCw/>} caption="Healthy monitored documents"/>
  </div>
  <div className="home-grid">
   <section className="surface-card"><div className="panel-title"><div><p className="eyebrow">NEEDS YOUR ATTENTION</p><h3>{data.new_changes?`${data.new_changes} recorded ${data.new_changes===1?"change":"changes"}`:"No new evidence to review"}</h3></div>{data.new_changes>0&&<button className="text-button" onClick={onChanges}>Review changes <ArrowRight size={15}/></button>}</div>
    {data.recent_changes.length===0?<div className="gentle-empty"><ShieldCheck/><span>AEGIS will surface detected changes here when they occur.</span></div>:<div className="activity-list">{data.recent_changes.slice(0,4).map(x=><button key={x.event_id} onClick={onChanges} className="activity-row"><span className="activity-dot"/><div><strong>{x.document_name}</strong><small>{label(x.event_type)} · {x.fragment_count} {x.fragment_count===1?"fragment":"fragments"}</small></div><time>{relativeDate(x.detected_at)}</time></button>)}</div>}
   </section>
   <section className="surface-card"><div className="panel-title"><div><p className="eyebrow">QUICK ACTIONS</p><h3>Get where you need to go</h3></div></div><div className="quick-actions"><button onClick={onDocuments}><FileText/><span><strong>Browse documents</strong><small>Find a controlled file and its history</small></span><ArrowRight/></button><button onClick={onChanges}><Activity/><span><strong>Review changes</strong><small>See exact before-and-after evidence</small></span><ArrowRight/></button><button onClick={onIntelligence}><RefreshCw/><span><strong>Open Intelligence</strong><small>Explore activity, risk, governance and health</small></span><ArrowRight/></button></div></section>
  </div>
 </div>
}
