import {useEffect,useState} from 'react';
import {RefreshCw,Pause,Play,Trash2,DatabaseBackup,Info,ShieldCheck,Bell,SlidersHorizontal,Plus,Pencil,RotateCcw} from 'lucide-react';
import {monitoringApi,Library,DEFAULT_EXTENSIONS} from '../lib/monitoring';
import {experienceApi} from '../lib/experience';

const sections=['Libraries','Monitoring','Governance','Risk Rules','Notifications','Backup','About'];
async function pickFolder(){try{const m=await import('@tauri-apps/plugin-dialog');const x=await m.open({directory:true,multiple:false,title:'Choose a controlled-document folder'});return typeof x==='string'?x:null}catch{return window.prompt('Folder path')}}
type Draft={name:string;root_path:string;extensions:string[];realtime_enabled:boolean;reconciliation_interval_minutes:number};
const blank=():Draft=>({name:'Controlled Documents',root_path:'',extensions:[...DEFAULT_EXTENSIONS],realtime_enabled:true,reconciliation_interval_minutes:360});

export function SettingsPage(){
 const [section,setSection]=useState('Libraries'),[libs,setLibs]=useState<Library[]>([]),[about,setAbout]=useState<any>(null),[msg,setMsg]=useState('');
 const [mode,setMode]=useState<'add'|'edit'|null>(null),[editing,setEditing]=useState<Library|null>(null),[draft,setDraft]=useState<Draft>(blank()),[busy,setBusy]=useState(false);
 const load=()=>monitoringApi.list().then(setLibs).catch(e=>setMsg(e.message));
 useEffect(()=>{load();experienceApi.about().then(setAbout)},[]);
 const toggleExt=(ext:string)=>setDraft(d=>({...d,extensions:d.extensions.includes(ext)?d.extensions.filter(x=>x!==ext):[...d.extensions,ext]}));
 const startAdd=()=>{setEditing(null);setDraft(blank());setMode('add');setMsg('')};
 const startEdit=(l:Library)=>{setEditing(l);setDraft({name:l.name,root_path:l.root_path,extensions:[...l.extensions],realtime_enabled:l.realtime_enabled,reconciliation_interval_minutes:l.reconciliation_interval_minutes});setMode('edit');setMsg('')};
 const save=async()=>{setBusy(true);setMsg('');try{
   if(mode==='add'){
     const l=await monitoringApi.create(draft); const preview=await monitoringApi.preview(l.library_id);
     if(!confirm(`AEGIS found ${preview.discovered_count} supported files (${preview.exception_count} need attention). Create the trusted baseline now?`)){setMode(null);load();return}
     await monitoringApi.baseline(l.library_id,{created_by:'Local User',notes:'Created from Settings'});
   }else if(editing){
     await monitoringApi.update(editing.library_id,draft);
   }
   setMode(null); await load();
 }catch(e:any){setMsg(e.message)}finally{setBusy(false)}};
 const reset=async(l:Library)=>{const c=prompt(`Reset the trusted baseline for "${l.name}"?\n\nThis removes active baseline protection but preserves AEGIS evidence/history. Type RESET BASELINE to continue.`);if(c!=='RESET BASELINE')return;try{await monitoringApi.reset(l.library_id,c);setMsg(`Baseline reset for ${l.name}. You may now edit its path, remove it, or create a new baseline.`);load()}catch(e:any){setMsg(e.message)}};
 const remove=async(l:Library)=>{if(!confirm(`Remove "${l.name}" from AEGIS?\n\nSource documents are never deleted.`))return;try{await monitoringApi.remove(l.library_id);load()}catch(e:any){setMsg(e.message)}};
 return <div className='settings-layout'><aside className='settings-nav'>{sections.map(x=><button className={section===x?'active':''} onClick={()=>setSection(x)} key={x}>{x}</button>)}</aside><section className='settings-panel'><div className='page-heading'><div><p className='eyebrow'>SETTINGS</p><h2>{section}</h2></div>{section==='Libraries'&&<button className='primary' onClick={startAdd}><Plus size={15}/> Add library</button>}</div>
 {msg&&<div className='alert'>{msg}</div>}
 {section==='Libraries'&&<div className='stack-page'>{libs.length===0?<div className='empty-panel'><ShieldCheck/><h3>No libraries yet</h3><p>Add one or more controlled-document folders. Each library keeps its own baseline and monitoring state.</p><button className='primary' onClick={startAdd}><Plus size={15}/> Add library</button></div>:libs.map(l=><div className='library-card' key={l.library_id}><div><strong>{l.name}</strong><p className='path-text'>{l.root_path}</p><small>{l.current_baseline_id?'Protection active':'Baseline required'} · {l.status} · {l.extensions.length} file types</small>{l.source_type==='ONEDRIVE_SYNC_FOLDER'&&<p className='helper compact'>OneDrive detected. For reliable monitoring, keep controlled files locally available ("Always keep on this device").</p>}</div><div className='card-actions'>
 <button disabled={!l.current_baseline_id} onClick={async()=>{try{await monitoringApi.reconcile(l.library_id);load()}catch(e:any){setMsg(e.message)}}}><RefreshCw size={14}/> Scan now</button>
 <button onClick={async()=>{l.is_paused?await monitoringApi.resume(l.library_id):await monitoringApi.pause(l.library_id);load()}}>{l.is_paused?<Play size={14}/>:<Pause size={14}/>} {l.is_paused?'Resume':'Pause'}</button>
 {!l.current_baseline_id&&<button onClick={async()=>{try{const p=await monitoringApi.preview(l.library_id);if(confirm(`Create baseline from ${p.discovered_count} discovered files?`)){await monitoringApi.baseline(l.library_id,{created_by:'Local User'});load()}}catch(e:any){setMsg(e.message)}}}><ShieldCheck size={14}/> Create baseline</button>}
 <button onClick={()=>startEdit(l)}><Pencil size={14}/> Edit</button>
 {l.current_baseline_id&&<button className='danger-quiet' onClick={()=>reset(l)}><RotateCcw size={14}/> Reset baseline</button>}
 <button className='danger-quiet' onClick={()=>remove(l)}><Trash2 size={14}/> Remove</button>
 </div></div>)}</div>}
 {section==='Monitoring'&&<div className='settings-card'><SlidersHorizontal/><h3>Sensible defaults</h3><p>Real-time monitoring is enabled by default. Reconciliation remains the source of truth and each library can use its own interval.</p><p><b>Supported:</b> DOCX, DOCM, PDF (text-based), XLSX, XLSM, PPTX, PPTM, TXT, Markdown, and CSV.</p><p className='muted'>Image-only/scanned PDFs are detected as OCR-required instead of being misreported as corrupt.</p></div>}
 {section==='Governance'&&<div className='settings-card'><h3>Human-controlled decisions</h3><p>Detection remains separate from review, actions, and approvals. Governance configuration grows only when you need it.</p></div>}
 {section==='Risk Rules'&&<div className='settings-card'><h3>Explainable by design</h3><p>AEGIS uses deterministic rules. Every score can be traced to the exact rule and evidence that caused it.</p></div>}
 {section==='Notifications'&&<div className='settings-card'><Bell/><h3>Desktop attention, not noise</h3><p>High-risk changes, critical changes, assigned reviews, overdue actions, and monitoring failures are the notification categories for AEGIS Desktop.</p></div>}
 {section==='Backup'&&<div className='settings-card'><DatabaseBackup/><h3>Protect AEGIS history</h3><p>A backup includes the database, retained document versions, semantic snapshots, settings, and audit history.</p><button className='primary' onClick={async()=>{try{const x=await experienceApi.backup();setMsg(`Backup created: ${x.path}`)}catch(e:any){setMsg(e.message)}}}>Create backup</button><button onClick={async()=>{const path=prompt('Path to .aegisbackup file');if(!path)return;const c=prompt('Restoring replaces current AEGIS history. Type RESTORE BACKUP to continue.');if(c!=='RESTORE BACKUP')return;try{await experienceApi.restore(path,c);setMsg('Backup restored. Restart AEGIS before continuing.')}catch(e:any){setMsg(e.message)}}}>Restore backup…</button></div>}
 {section==='About'&&<div className='settings-card'><Info/><h3>AEGIS</h3>{about&&<><p>Version {about.version} · {about.build}</p><dl className='technical-grid'><dt>Data location</dt><dd>{about.data_location}</dd><dt>Database schema</dt><dd>{about.database_schema}</dd><dt>License</dt><dd>{about.license}</dd></dl></>}<button onClick={async()=>{const x=await experienceApi.diagnostics();setMsg(`Diagnostic bundle created: ${x.path}`)}}>Export diagnostics</button></div>}
 </section>
 {mode&&<div className='modal-backdrop' onMouseDown={()=>!busy&&setMode(null)}><div className='modal wide' onMouseDown={e=>e.stopPropagation()}><p className='eyebrow'>{mode==='add'?'ADD LIBRARY':'EDIT LIBRARY'}</p><h3>{mode==='add'?'Protect another folder':editing?.name}</h3>
 <label>Library name<input value={draft.name} onChange={e=>setDraft({...draft,name:e.target.value})}/></label>
 <label>Folder<div className='folder-row'><input readOnly={!!editing?.current_baseline_id} value={draft.root_path} placeholder='Choose a folder…'/><button disabled={!!editing?.current_baseline_id} onClick={async()=>{const x=await pickFolder();if(x)setDraft({...draft,root_path:x})}}>Browse</button></div></label>
 {editing?.current_baseline_id&&<p className='helper'>The path is locked while a trusted baseline is active. Reset the baseline before relocating this library.</p>}
 <label>Reconciliation interval (minutes)<input type='number' min={5} max={10080} value={draft.reconciliation_interval_minutes} onChange={e=>setDraft({...draft,reconciliation_interval_minutes:Number(e.target.value)})}/></label>
 <label className='check-row'><input type='checkbox' checked={draft.realtime_enabled} onChange={e=>setDraft({...draft,realtime_enabled:e.target.checked})}/> Real-time monitoring</label>
 <div><p className='field-label'>File types</p><div className='extension-grid'>{DEFAULT_EXTENSIONS.map(ext=><label key={ext} className='extension-chip'><input type='checkbox' checked={draft.extensions.includes(ext)} onChange={()=>toggleExt(ext)}/><span>{ext}</span></label>)}</div></div>
 {draft.root_path.toLowerCase().includes('onedrive')&&<p className='helper'>OneDrive folder detected. Keep controlled files locally available for reliable hashing and parsing.</p>}
 <div className='modal-actions'><button disabled={busy} onClick={()=>setMode(null)}>Cancel</button><button className='primary' disabled={busy||!draft.name.trim()||!draft.root_path||draft.extensions.length===0} onClick={save}>{busy?'Saving…':mode==='add'?'Add and baseline':'Save changes'}</button></div>
 </div></div>}
 </div>
}
