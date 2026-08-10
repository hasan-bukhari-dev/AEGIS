const API_BASE = import.meta.env.VITE_AEGIS_API_URL ?? "http://127.0.0.1:8765/api/v1";
export type RiskFactor={rule_code:string;label:string;points:number;evidence:string|null};
export type RiskAssessment={assessment_id:string;event_id:string;score:number;band:string;assessed_at:string;engine_version:string;factors:RiskFactor[]};
export type Review={review_id:string;event_id:string;reviewer:string;status:string;started_at:string;completed_at:string|null;decision:string|null;notes:string|null};
export type Comment={comment_id:string;event_id:string;fragment_id:string|null;parent_comment_id:string|null;actor:string;body:string;created_at:string};
export type Action={action_id:string;event_id:string|null;fragment_id:string|null;title:string;description:string|null;owner:string;priority:string;status:string;due_date:string|null;created_at:string;created_by:string;completed_at:string|null;verified_at:string|null;verified_by:string|null;overdue:boolean};
export type Transition={transition_id:string;actor:string;occurred_at:string;old_state:string;new_state:string;reason:string|null};
export type EventGovernance={event_id:string;workflow_state:string;classification:string|null;assigned_reviewer:string|null;risk:RiskAssessment;reviews:Review[];comments:Comment[];actions:Action[];transitions:Transition[]};
export type DocumentGovernance={document_id:string;title:string|null;document_number:string|null;owner:string|null;approver:string|null;category:string|null;lifecycle:string;review_cycle_months:number|null;next_review_date:string|null;tags:string[];updated_at:string;updated_by:string};
async function req<T>(path:string,options?:RequestInit):Promise<T>{const r=await fetch(`${API_BASE}${path}`,{headers:{"Content-Type":"application/json",...(options?.headers||{})},...options});if(!r.ok){let m=`Request failed (${r.status})`;try{const j=await r.json();m=j?.error?.message||m}catch{}throw new Error(m)}return r.json() as Promise<T>}
const json=(body:unknown)=>JSON.stringify(body);
export const governanceApi={
 profile:()=>req<{user_id:string;display_name:string;role:string}>("/governance/profile"),
 classifications:()=>req<Array<{classification_id:string;name:string;sort_order:number}>>("/governance/classifications"),
 event:(id:string)=>req<EventGovernance>(`/changes/${id}/governance`),
 transition:(id:string,new_state:string,reason?:string)=>req<EventGovernance>(`/changes/${id}/transition`,{method:"POST",body:json({new_state,reason})}),
 assign:(id:string,reviewer:string)=>req<EventGovernance>(`/changes/${id}/assign`,{method:"POST",body:json({reviewer})}),
 classify:(id:string,classification:string)=>req<EventGovernance>(`/changes/${id}/classify`,{method:"POST",body:json({classification})}),
 comment:(id:string,body:string,fragment_id?:string)=>req<Comment>(`/changes/${id}/comments`,{method:"POST",body:json({body,fragment_id})}),
 createAction:(id:string,payload:{title:string;description?:string;owner:string;priority:string;due_date?:string;fragment_id?:string})=>req<Action>(`/changes/${id}/actions`,{method:"POST",body:json(payload)}),
 actions:(owner?:string,status?:string)=>{const q=new URLSearchParams();if(owner)q.set("owner",owner);if(status)q.set("status",status);return req<Action[]>(`/actions${q.size?`?${q}`:""}`)},
 updateAction:(id:string,status:string)=>req<Action>(`/actions/${id}`,{method:"PATCH",body:json({status})}),
 document:(id:string)=>req<DocumentGovernance>(`/documents/${id}/governance`),
 updateDocument:(id:string,payload:Record<string,unknown>)=>req<DocumentGovernance>(`/documents/${id}/governance`,{method:"PUT",body:json(payload)}),
 audit:(type:string,id:string)=>req<any[]>(`/audit/${type}/${id}`),
 auditValidate:()=>req<{valid:boolean;checked:number;broken_at:string|null}>("/audit/validate/chain"),
};
