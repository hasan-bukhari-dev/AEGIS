import type { ReactNode } from "react";
import { AlertCircle, Inbox, LoaderCircle } from "lucide-react";

export function Badge({children,tone="neutral"}:{children:ReactNode;tone?:"neutral"|"good"|"warn"|"danger"|"info"}){return <span className={`badge badge-${tone}`}>{children}</span>}
export function EmptyState({title,copy,icon}:{title:string;copy:string;icon?:ReactNode}){return <div className="empty-state">{icon??<Inbox size={26}/>}<h3>{title}</h3><p>{copy}</p></div>}
export function ErrorState({message,onRetry}:{message:string;onRetry?:()=>void}){return <div className="state-panel error-state"><AlertCircle/><div><strong>Something needs attention</strong><p>{message}</p></div>{onRetry&&<button onClick={onRetry}>Try again</button>}</div>}
export function Skeleton({rows=4}:{rows?:number}){return <div className="skeleton-stack" aria-label="Loading">{Array.from({length:rows}).map((_,i)=><div key={i} className="skeleton-line" style={{width:`${92-i*7}%`}}/>)}<span className="sr-only"><LoaderCircle/>Loading</span></div>}
export function MetricCard({label,value,caption,icon}:{label:string;value:ReactNode;caption?:string;icon?:ReactNode}){return <article className="metric-card">{icon&&<div className="metric-icon">{icon}</div>}<span>{label}</span><strong>{value}</strong>{caption&&<small>{caption}</small>}</article>}
