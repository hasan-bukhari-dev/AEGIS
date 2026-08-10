const API_BASE = import.meta.env.VITE_AEGIS_API_URL ?? "http://127.0.0.1:8765/api/v1";
export type Library={library_id:string;name:string;source_type:string;root_path:string;status:string;extensions:string[];realtime_enabled:boolean;reconciliation_interval_minutes:number;is_paused:boolean;created_at:string;last_scan_at:string|null;current_baseline_id:string|null};
export const DEFAULT_EXTENSIONS=[".docx",".docm",".pdf",".xlsx",".xlsm",".pptx",".pptm",".txt",".md",".csv"] as const;
export type LibraryHealth={library_id:string;library_name:string;status:string;documents_monitored:number;healthy:number;inaccessible:number;missing:number;unsupported:number;errors:number;coverage_percent:number;last_scan_at:string|null};
async function req<T>(path:string,init?:RequestInit):Promise<T>{const r=await fetch(`${API_BASE}${path}`,{headers:{"Content-Type":"application/json",...(init?.headers||{})},...init});if(!r.ok){let m=`Request failed (${r.status})`;try{const j=await r.json();m=j?.error?.message||m}catch{}throw new Error(m)}return (r.status===204?undefined:await r.json()) as T}
export const monitoringApi={
 list:()=>req<Library[]>("/libraries"),
 create:(body:any)=>req<Library>("/libraries",{method:"POST",body:JSON.stringify(body)}),
 update:(id:string,body:any)=>req<Library>(`/libraries/${id}`,{method:"PATCH",body:JSON.stringify(body)}),
 preview:(id:string)=>req<any>(`/libraries/${id}/baseline/preview`),
 baseline:(id:string,body:any={})=>req<any>(`/libraries/${id}/baseline`,{method:"POST",body:JSON.stringify(body)}),
 reconcile:(id:string)=>req<any>(`/libraries/${id}/reconcile`,{method:"POST"}),
 pause:(id:string)=>req<Library>(`/libraries/${id}/pause`,{method:"POST"}), resume:(id:string)=>req<Library>(`/libraries/${id}/resume`,{method:"POST"}),
 health:(id:string)=>req<LibraryHealth>(`/libraries/${id}/health`),
 reset:(id:string,confirmation:string)=>req<any>(`/libraries/${id}/baseline/reset`,{method:"POST",body:JSON.stringify({confirmation})}),
 remove:(id:string)=>req<void>(`/libraries/${id}`,{method:"DELETE"})
};
