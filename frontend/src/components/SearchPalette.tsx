import { useEffect, useRef, useState } from "react";
import { Activity, FileText, Search, X } from "lucide-react";
import { presentationApi, type SearchResult } from "../lib/presentation";

export function SearchPalette({open,onClose,onDocument,onChange}:{open:boolean;onClose:()=>void;onDocument:(id:string)=>void;onChange:(id:string)=>void}){
 const [q,setQ]=useState(""); const [results,setResults]=useState<SearchResult[]>([]); const [loading,setLoading]=useState(false); const input=useRef<HTMLInputElement>(null);
 useEffect(()=>{if(open){setTimeout(()=>input.current?.focus(),20)}else{setQ("");setResults([])}},[open]);
 useEffect(()=>{if(!open||q.trim().length<2){setResults([]);return} const timer=setTimeout(async()=>{setLoading(true);try{setResults(await presentationApi.search(q))}finally{setLoading(false)}},180);return()=>clearTimeout(timer)},[q,open]);
 if(!open)return null;
 return <div className="command-backdrop" onMouseDown={e=>{if(e.target===e.currentTarget)onClose()}}><section className="command-palette" role="dialog" aria-modal="true" aria-label="Search AEGIS">
  <div className="command-input"><Search size={19}/><input ref={input} value={q} onChange={e=>setQ(e.target.value)} placeholder="Search documents and changes…" aria-label="Search"/><button className="icon-button" onClick={onClose} aria-label="Close search"><X size={17}/></button></div>
  <div className="command-results">{q.trim().length<2?<div className="command-hint">Type at least two characters. Search documents and recorded changes.</div>:loading?<div className="command-hint">Searching…</div>:results.length===0?<div className="command-hint">No matching documents or changes.</div>:results.map(r=><button key={`${r.type}-${r.id}`} className="command-result" onClick={()=>{onClose();r.type==="document"?onDocument(r.id):onChange(r.id)}}>{r.type==="document"?<FileText/>:<Activity/>}<span><strong>{r.title}</strong><small>{r.subtitle}</small></span></button>)}</div>
 </section></div>
}
