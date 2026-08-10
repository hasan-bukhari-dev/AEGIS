const API_BASE = import.meta.env.VITE_AEGIS_API_URL ?? "http://127.0.0.1:8765/api/v1";

export type AnalyticsFilters = {
  period: string;
  library_id?: string;
  document_id?: string;
  owner?: string;
  lifecycle?: string;
  risk?: string;
  workflow_state?: string;
  change_type?: string;
};

export type IntelligenceOverview = {
  filters: {
    libraries:{id:string;name:string}[];
    documents:{id:string;name:string}[];
    owners:string[];lifecycles:string[];risks:string[];workflow_states:string[];change_types:string[];
  };
  kpis:{monitored_documents:number;documents_changed:number;changes_awaiting_review:number;high_critical_changes:number;overdue_actions:number;monitoring_coverage:number};
  change_activity:{date:string;documents_changed:number;change_events:number;content_fragments:number}[];
  risk_distribution:{name:string;value:number;key:string}[];
  change_type_distribution:{name:string;value:number;key:string}[];
  governance_funnel:{name:string;value:number;key:string}[];
  review_performance:{median_review_hours:number|null;median_open_review_age_hours:number|null;open_reviews:number;overdue_reviews:number;review_sla_hours?:number;median_closure_hours:number|null};
  top_documents:{document_id:string;name:string;library:string;events:number;fragments:number}[];
  owner_workload:{owner:string;open_actions:number;overdue_actions:number}[];
  monitoring_health:{total:number;healthy:number;inaccessible:number;missing:number;unsupported:number;error:number;parse_pending:number;coverage_percent:number;last_reconciliation_at:string|null;last_reconciliation_status:string|null};
  record_counts:{events:number;documents:number};
};

export type DrillRecord = Record<string, string|number|boolean|null> & {record_type:string;event_id?:string;document_id?:string;action_id?:string};

function query(filters:AnalyticsFilters, extra:Record<string,string|undefined>={}){
  const p=new URLSearchParams();
  Object.entries({...filters,...extra}).forEach(([k,v])=>{if(v!==undefined&&v!=="")p.set(k,String(v))});
  return p.toString();
}

export async function getIntelligence(filters:AnalyticsFilters, signal?:AbortSignal):Promise<IntelligenceOverview>{
  const r=await fetch(`${API_BASE}/analytics/overview?${query(filters)}`,{signal}); if(!r.ok)throw new Error(`Intelligence could not load (${r.status})`); return r.json();
}
export async function getDrillRecords(filters:AnalyticsFilters, metric:string, value?:string):Promise<DrillRecord[]>{
  const r=await fetch(`${API_BASE}/analytics/records?${query(filters,{metric,value})}`); if(!r.ok)throw new Error(`Records could not load (${r.status})`); return r.json();
}
export function csvUrl(filters:AnalyticsFilters, metric:string, value?:string){return `${API_BASE}/analytics/records.csv?${query(filters,{metric,value})}`}
