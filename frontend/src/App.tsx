import { useEffect, useState } from "react";
import { Sidebar } from "./components/Sidebar";
import { Topbar } from "./components/Topbar";
import { SearchPalette } from "./components/SearchPalette";
import { HomePage } from "./pages/HomePage";
import { SettingsPage } from "./pages/SettingsPage";
import { ChangesPage } from "./pages/ChangesPage";
import { DocumentsPage } from "./pages/DocumentsPage";
import { DocumentProfilePage } from "./pages/DocumentProfilePage";
import { ChangeReviewPage } from "./pages/ChangeReviewPage";
import { VersionComparePage } from "./pages/VersionComparePage";
import { ActionsPage } from "./pages/ActionsPage";
import { IntelligencePage } from "./pages/IntelligencePage";
import { Onboarding } from "./components/Onboarding";
import { experienceApi } from "./lib/experience";
import { NotificationBridge } from "./components/NotificationBridge";

export type PageKey = "home" | "documents" | "changes" | "actions" | "intelligence" | "settings";
type View = {kind:"page";page:PageKey}|{kind:"document";id:string}|{kind:"change";id:string}|{kind:"compare";documentId:string;oldId:string;newId:string};
const titles: Record<PageKey, string> = {home:"Home",documents:"Documents",changes:"Changes",actions:"Actions",intelligence:"Intelligence",settings:"Settings"};

export default function App() {
  const [view,setView]=useState<View>({kind:"page",page:"home"}); const [searchOpen,setSearchOpen]=useState(false); const [setup,setSetup]=useState<any>(null); const [setupError,setSetupError]=useState<string|null>(null);
  const loadSetup=async()=>{setSetupError(null);setSetup(null);let last:any=null;for(let i=0;i<12;i++){try{const r=await fetch("http://127.0.0.1:8765/api/v1/health");if(r.ok){try{setSetup(await experienceApi.setup());return}catch(e:any){setSetupError(`AEGIS started, but workspace setup could not be loaded. ${e.message||""}`);return}}}catch(e){last=e}await new Promise(r=>setTimeout(r,500))}setSetupError(`AEGIS Core is unavailable. ${last instanceof Error?last.message:"Start or restart AEGIS and try again."}`)};
  useEffect(()=>{loadSetup()},[]);
  const page:PageKey=view.kind==="page"?view.page:view.kind==="document"?"documents":"changes";
  const navigate=(p:PageKey)=>setView({kind:"page",page:p});
  useEffect(()=>{let unlisten:any; import('@tauri-apps/api/event').then(({listen})=>listen<string>('tray-action',async e=>{if(e.payload==='scan'){try{const m=await import('./lib/monitoring');const libs=await m.monitoringApi.list();for(const l of libs)if(l.current_baseline_id&&!l.is_paused)await m.monitoringApi.reconcile(l.library_id)}catch{}}else if(e.payload==='pause'){try{const m=await import('./lib/monitoring');const libs=await m.monitoringApi.list();for(const l of libs)if(!l.is_paused)await m.monitoringApi.pause(l.library_id)}catch{}}}).then(fn=>unlisten=fn)).catch(()=>{});return()=>{if(unlisten)unlisten()}},[]);
  useEffect(()=>{const handler=(e:KeyboardEvent)=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"){e.preventDefault();setSearchOpen(true)}if(e.key==="Escape")setSearchOpen(false)};window.addEventListener("keydown",handler);return()=>window.removeEventListener("keydown",handler)},[]);
  let body;
  if(view.kind==="document") body=<DocumentProfilePage documentId={view.id} onBack={()=>navigate("documents")} onChange={id=>setView({kind:"change",id})} onCompare={(documentId,oldId,newId)=>setView({kind:"compare",documentId,oldId,newId})}/>;
  else if(view.kind==="change") body=<ChangeReviewPage eventId={view.id} onBack={()=>navigate("changes")} onDocument={id=>setView({kind:"document",id})}/>;
  else if(view.kind==="compare") body=<VersionComparePage documentId={view.documentId} oldId={view.oldId} newId={view.newId} onBack={()=>setView({kind:"document",id:view.documentId})}/>;
  else body=view.page==="home"?<HomePage onChanges={()=>navigate("changes")} onDocuments={()=>navigate("documents")} onIntelligence={()=>navigate("intelligence")}/>:view.page==="documents"?<DocumentsPage onOpen={id=>setView({kind:"document",id})}/>:view.page==="changes"?<ChangesPage onOpen={id=>setView({kind:"change",id})}/>:view.page==="actions"?<ActionsPage/>:view.page==="intelligence"?<IntelligencePage onChange={id=>setView({kind:"change",id})} onDocument={id=>setView({kind:"document",id})}/>:<SettingsPage/>;
  const title=view.kind==="document"?"Document":view.kind==="change"?"Change Review":view.kind==="compare"?"Version Compare":titles[view.page];
  if(setupError)return <div className="onboard-shell"><div className="onboard-card"><p className="eyebrow">STARTUP CHECK</p><h2>AEGIS Core is not responding</h2><p>{setupError}</p><button onClick={loadSetup}>Try again</button></div></div>;
  if(!setup)return <div className="onboard-shell"><div className="onboard-card"><h2>Starting AEGIS…</h2><p>Checking the local AEGIS Core…</p></div></div>;
  if(!setup.onboarding_complete)return <Onboarding onDone={()=>experienceApi.setup().then(setSetup)}/>;
  return <div className="app-shell"><NotificationBridge/><Sidebar page={page} onNavigate={navigate}/><main className="main-shell"><Topbar title={title} onSearch={()=>setSearchOpen(true)}/><div className="page-content">{body}</div></main><SearchPalette open={searchOpen} onClose={()=>setSearchOpen(false)} onDocument={id=>setView({kind:"document",id})} onChange={id=>setView({kind:"change",id})}/></div>;
}
