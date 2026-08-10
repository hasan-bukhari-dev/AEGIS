import type { ChangeFragment } from "../../lib/versioning";
import { Badge } from "./Primitives";

function location(f:ChangeFragment){
 const bits:string[]=[];
 if(f.location_type==="PdfPage"&&f.page_number) bits.push(`Page ${f.page_number}`);
 else if((f.location_type==="SpreadsheetCell"||f.location_type==="CsvCell")&&f.cell_reference){
   if(f.sheet_name)bits.push(`Sheet "${f.sheet_name}"`);
   bits.push(`Cell ${f.cell_reference}`);
 }
 else if((f.location_type==="PowerPointShape"||f.location_type==="PowerPointTableCell")&&f.slide_number){
   bits.push(`Slide ${f.slide_number}`); if(f.shape_name)bits.push(f.shape_name);
   if(f.location_type==="PowerPointTableCell")bits.push(`row ${f.table_row ?? "?"}, column ${f.table_column ?? "?"}`);
 }
 else if(f.location_type==="TextLine"&&f.line_start) bits.push(f.line_end&&f.line_end!==f.line_start?`Lines ${f.line_start}-${f.line_end}`:`Line ${f.line_start}`);
 else {
   if(f.clause_number&&f.clause_number!=="CSV")bits.push(`Clause ${f.clause_number}`);
   if(f.location_type==="TableCell")bits.push(`Table ${f.table_number ?? "?"}, row ${f.table_row ?? "?"}, column ${f.table_column ?? "?"}`);
   else if(f.paragraph_number)bits.push(`Paragraph ${f.paragraph_number}`);
 }
 return bits.join(" · ")||"Document content";
}
function heading(f:ChangeFragment){
 if(f.location_type==="PdfPage") return f.page_number?`Page ${f.page_number}`:"PDF content";
 if(f.location_type==="SpreadsheetCell") return f.sheet_name?`Sheet ${f.sheet_name}`:"Spreadsheet content";
 if(f.location_type==="CsvCell") return "CSV data";
 if(f.location_type==="PowerPointShape"||f.location_type==="PowerPointTableCell") return f.slide_number?`Slide ${f.slide_number}`:"Presentation content";
 if(f.location_type==="TextLine") return "Text content";
 return f.clause_number?`Clause ${f.clause_number}`:"Document content";
}
export function DiffBlock({fragment,index}:{fragment:ChangeFragment;index:number}){
 const added=fragment.added_text||""; const removed=fragment.removed_text||"";
 return <article className="diff-card">
   <header className="diff-head"><div><span className="diff-index">Change {index+1}</span><h3>{heading(fragment)}{fragment.clause_title&&fragment.location_type==="Paragraph"?` — ${fragment.clause_title}`:""}</h3><p>{location(fragment)}</p></div><Badge tone={fragment.fragment_type==="REMOVED"?"danger":fragment.fragment_type==="ADDED"?"good":"info"}>{fragment.fragment_type}</Badge></header>
   {removed&&<div className="diff-side removed"><span>REMOVED</span><p>{removed}</p></div>}
   {added&&<div className="diff-side added"><span>ADDED</span><p>{added}</p></div>}
   {(fragment.context_before||fragment.context_after)&&<details className="context-detail"><summary>Show surrounding context</summary><p>{[fragment.context_before,removed||added,fragment.context_after].filter(Boolean).join(" ")}</p></details>}
 </article>
}
