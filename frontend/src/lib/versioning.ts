const API_BASE = import.meta.env.VITE_AEGIS_API_URL ?? "http://127.0.0.1:8765/api/v1";
export type ChangeEvent={event_id:string;document_id:string;old_version_id:string|null;new_version_id:string|null;event_type:string;old_relative_path:string|null;new_relative_path:string|null;detected_at:string;fragment_count:number;diff_duration_ms:number|null;workflow_state:string;classification:string|null;assigned_reviewer:string|null};
export type ChangeFragment={fragment_id?:string;event_id?:string;document_id?:string;old_version_id?:string|null;new_version_id?:string|null;fragment_type:string;clause_number:string|null;clause_title:string|null;removed_text:string|null;added_text:string|null;location_type:string|null;paragraph_number:number|null;clause_paragraph_number:number|null;table_number:number|null;table_row:number|null;table_column:number|null;page_number?:number|null;sheet_name?:string|null;cell_reference?:string|null;slide_number?:number|null;shape_name?:string|null;line_start?:number|null;line_end?:number|null;old_word_start:number|null;old_word_end:number|null;new_word_start:number|null;new_word_end:number|null;old_char_start?:number|null;old_char_end?:number|null;new_char_start?:number|null;new_char_end?:number|null;context_before:string|null;context_after:string|null;detected_at?:string};
export type CompareResult={document_id:string;old_version_id:string;new_version_id:string;fragment_count:number;diff_duration_ms:number;fragments:ChangeFragment[]};
async function req<T>(path:string):Promise<T>{const r=await fetch(`${API_BASE}${path}`);if(!r.ok){let m=`Request failed (${r.status})`;try{const j=await r.json();m=j?.error?.message||m}catch{}throw new Error(m)}return r.json() as Promise<T>}
export const versioningApi={
 changes:()=>req<ChangeEvent[]>("/changes"),
 change:(id:string)=>req<ChangeEvent & {fragments:ChangeFragment[]}>(`/changes/${id}`),
 events:(documentId:string)=>req<ChangeEvent[]>(`/documents/${documentId}/events`),
 compare:(documentId:string,oldId:string,newId:string)=>req<CompareResult>(`/documents/${documentId}/compare?old_version_id=${encodeURIComponent(oldId)}&new_version_id=${encodeURIComponent(newId)}`),
};
