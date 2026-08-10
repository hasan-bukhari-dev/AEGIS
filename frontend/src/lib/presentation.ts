const API_BASE = import.meta.env.VITE_AEGIS_API_URL ?? "http://127.0.0.1:8765/api/v1";

export type Overview = {
  libraries:number; protected_documents:number; healthy_documents:number; needs_attention:number;
  coverage_percent:number; last_reconciliation_at:string|null; new_changes:number;
  recent_changes:Array<{event_id:string;document_id:string;document_name:string;event_type:string;detected_at:string;fragment_count:number;modified_by:string|null}>;
};
export type DocumentSummary = {
  document_id:string;library_id:string;library_name:string;filename:string;relative_path:string;extension:string;
  monitoring_status:string;current_version:number|null;last_changed_at:string|null;modified_by:string|null;
  title:string;document_number:string|null;lifecycle:string|null;owner:string|null;
};
export type DocumentDetail = DocumentSummary & {
  first_seen_at:string;last_seen_at:string|null;file_modified_at:string|null;size_bytes:number|null;last_error:string|null;
  current_sha256:string|null;version_count:number;change_event_count:number;reviewer:string|null;approver:string|null;category:string|null;review_cycle_months:number|null;next_review_date:string|null;tags:string[];
};
export type VersionHistory = {version_id:string;version_number:number;sha256:string;source_modified_at:string|null;word_modified_at:string|null;modified_by:string|null;detected_at:string;file_size:number;change_count:number};
export type SearchResult = {type:"document"|"change";id:string;document_id?:string;title:string;subtitle:string};

async function req<T>(path:string):Promise<T>{
  const r=await fetch(`${API_BASE}${path}`);
  if(!r.ok){let m=`Request failed (${r.status})`;try{const j=await r.json();m=j?.error?.message||m}catch{}throw new Error(m)}
  return r.json() as Promise<T>;
}
export const presentationApi={
  overview:()=>req<Overview>("/overview"),
  documents:(params?:{query?:string;status?:string;library_id?:string})=>{const q=new URLSearchParams();Object.entries(params||{}).forEach(([k,v])=>{if(v)q.set(k,v)});return req<DocumentSummary[]>(`/documents${q.size?`?${q}`:""}`)},
  document:(id:string)=>req<DocumentDetail>(`/documents/${id}`),
  history:(id:string)=>req<VersionHistory[]>(`/documents/${id}/history`),
  search:(q:string)=>req<SearchResult[]>(`/search?q=${encodeURIComponent(q)}`),
};
