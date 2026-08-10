import { ArrowLeft, GitCompareArrows } from "lucide-react";
import { useEffect, useState } from "react";
import { versioningApi, type ChangeFragment } from "../lib/versioning";
import { presentationApi, type DocumentDetail, type VersionHistory } from "../lib/presentation";
import { DiffBlock } from "../components/ui/DiffBlock";
import { ErrorState, Skeleton } from "../components/ui/Primitives";

type CompareResponse={document_id:string;old_version_id:string;new_version_id:string;fragments:ChangeFragment[];diff_duration_ms:number};
export function VersionComparePage({documentId,oldId,newId,onBack}:{documentId:string;oldId:string;newId:string;onBack:()=>void}){
 const [doc,setDoc]=useState<DocumentDetail|null>(null),[versions,setVersions]=useState<VersionHistory[]>([]),[data,setData]=useState<CompareResponse|null>(null),[error,setError]=useState<string|null>(null),[loading,setLoading]=useState(true);
 useEffect(()=>{Promise.all([presentationApi.document(documentId),presentationApi.history(documentId),versioningApi.compare(documentId,oldId,newId)]).then(([d,v,c])=>{setDoc(d);setVersions(v);setData(c)}).catch(e=>setError(e.message)).finally(()=>setLoading(false))},[documentId,oldId,newId]);
 if(loading)return <Skeleton rows={8}/>;if(error||!doc||!data)return <ErrorState message={error||"Comparison unavailable"}/>;
 const a=versions.find(v=>v.version_id===oldId),b=versions.find(v=>v.version_id===newId);
 return <section className="stack-lg"><button className="back-button" onClick={onBack}><ArrowLeft size={16}/> Version history</button><div className="review-hero"><div><p className="eyebrow">VERSION COMPARE</p><h2>{doc.filename}</h2><p>Version {a?.version_number??"?"} → Version {b?.version_number??"?"}</p></div><div className="compare-count"><GitCompareArrows/><strong>{data.fragments.length}</strong><span>differences</span></div></div>{data.fragments.length? <div className="diff-stack">{data.fragments.map((f,i)=><DiffBlock key={`${f.fragment_id}-${i}`} fragment={f} index={i}/>)}</div>:<section className="surface-card center-copy"><GitCompareArrows/><h3>No semantic differences</h3><p>These stored versions have the same visible document content.</p></section>}</section>
}
