import React, { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'

type Role = 'employee' | 'manager' | 'admin' | 'auditor'
type Session = { name: string; role: Role; token: string }
type Tab = 'Workspace' | 'Review' | 'Tickets' | 'Access' | 'Activity' | 'Audit' | 'Tools'
type Tone = 'success' | 'pending' | 'denied' | 'neutral' | 'primary'
type Json = Record<string, unknown>
type RequestRecord = {
  id: string; actor: string; message: string; tool: string | null; args: Json | null;
  status: string; reason: string | null; reviewer: string | null; review_note: string | null;
  expires: number | null; created: string; updated: string; result: unknown;
  model: string | null; usage: Json | null; duration_ms: number | null; policy_version: string;
}
type EventRecord = { seq: number; ts: string; request_id: string; actor: string; event: string; details: Json; hash: string; prev_hash: string }
type Ticket = { id: string; owner: string; title: string; description: string; priority: string; status: string; created: string }
type Access = { employee: string; resource: string; level: string; created: string }
type Tool = { name: string; description: string; parameters: Json }
type Workspace = { requests: RequestRecord[]; events: EventRecord[]; tickets: Ticket[]; access: Access[]; verification: {ok: boolean; records: number; message: string; head?: string} | null }
type Runtime = { mode: string; mcp: string; tools: number; model?: string }
type IconName = 'shield' | 'workspace' | 'ticket' | 'key' | 'activity' | 'tools' | 'audit' | 'review' | 'logout' | 'sun' | 'moon' | 'menu' | 'close' | 'check' | 'clock' | 'arrow' | 'spark' | 'refresh' | 'alert' | 'chevron' | 'link' | 'list' | 'info' | 'minus' | 'user'

const iconPaths: Record<IconName, React.ReactNode> = {
  shield: <><path d="M12 3 21 7v5c0 5-4 8-9 10-5-2-9-5-9-10V7z"/><path d="m8.5 12 2.5 2.5 4.5-5"/></>,
  workspace: <><rect x="3" y="3" width="18" height="18" rx="3"/><path d="M3 9h18M9 9v12"/></>,
  ticket: <><path d="M3 8V5h18v3a4 4 0 0 0 0 8v3H3v-3a4 4 0 0 0 0-8Z"/><path d="M14 5v2m0 4v2m0 4v2"/></>,
  key: <><circle cx="8" cy="15" r="5"/><path d="m12 11 8-8 2 2-3 3 2 2-3 3-2-2-3 3"/></>,
  activity: <path d="M3 12h4l3-7 4 14 3-7h4"/>,
  tools: <><path d="m8 7-5 5 5 5m8-10 5 5-5 5M14 4l-4 16"/></>,
  audit: <><rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V2h6v2M9 10h6m-6 4h6m-6 4h3"/></>,
  review: <><rect x="4" y="4" width="16" height="16" rx="3"/><path d="m8 12 3 3 5-6"/></>,
  logout: <><path d="M10 4H5v16h5m5-12 4 4-4 4m4-4H9"/></>,
  sun: <><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2"/></>,
  moon: <path d="M20.8 14.4A8.9 8.9 0 0 1 9.6 3.2 9 9 0 1 0 20.8 14.4Z"/>,
  menu: <path d="M4 6h16M4 12h16M4 18h16"/>,
  close: <path d="m6 6 12 12M18 6 6 18"/>,
  check: <path d="m5 12 4 4L19 6"/>,
  clock: <><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>,
  arrow: <path d="M4 12h15m-6-6 6 6-6 6"/>,
  spark: <><path d="m12 2 2.5 7.5L22 12l-7.5 2.5L12 22l-2.5-7.5L2 12l7.5-2.5L12 2Z"/></>,
  refresh: <><path d="M20 11a8 8 0 0 0-14-5L3 9m0-6v6h6m-5 4a8 8 0 0 0 14 5l3-3m0 6v-6h-6"/></>,
  alert: <><path d="m12 3 10 18H2Z"/><path d="M12 9v5m0 3v.1"/></>,
  chevron: <path d="m9 5 7 7-7 7"/>,
  link: <><path d="M10 13a4 4 0 0 0 6 .5l3-3a4 4 0 0 0-6-6l-2 2m3 4a4 4 0 0 0-6-.5l-3 3a4 4 0 0 0 6 6l2-2"/></>,
  list: <><path d="M9 6h12M9 12h12M9 18h12M3 6h2M3 12h2M3 18h2"/></>,
  info: <><circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v.1"/></>,
  minus: <path d="M6 12h12"/>,
  user: <><circle cx="12" cy="8" r="4"/><path d="M4 21v-2a8 8 0 0 1 16 0v2"/></>,
}
function Icon({ name, size = 20, className }: { name: IconName; size?: number; className?: string }) {
  return <svg className={className} width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">{iconPaths[name]}</svg>
}

const accounts: Record<string, { label: string; name: string; description: string }> = {
  E001: {label:'Rahul · Engineering', name:'Rahul', description:'Engineering'},
  E002: {label:'Aisha · Design', name:'Aisha', description:'Design'},
  E003: {label:'Dev · Finance', name:'Dev', description:'Finance'},
  E004: {label:'Nisha · IT', name:'Nisha', description:'IT'},
  manager: {label:'Team manager', name:'Team manager', description:'Manager'},
  admin: {label:'IT administrator', name:'IT administrator', description:'Administrator'},
  audit: {label:'Auditor', name:'Auditor', description:'Auditor'},
}
const roleTabs: Record<Role, Tab[]> = {
  employee: ['Workspace','Tickets','Access','Activity','Tools'],
  manager: ['Review','Activity'],
  admin: ['Tickets','Access','Activity','Tools'],
  auditor: ['Audit','Activity','Tools'],
}
const tabIcons: Record<Tab, IconName> = { Workspace:'workspace', Review:'review', Tickets:'ticket', Access:'key', Activity:'activity', Audit:'audit', Tools:'tools' }
const pageDescriptions: Record<Tab, string> = {
  Workspace: 'Raise IT issues and request software access through the governed agent.',
  Review: 'Review the exact access changes proposed for employees.',
  Tickets: 'Track IT incidents and their current status.',
  Access: 'View the software permissions currently assigned.',
  Activity: 'Inspect requests, policy decisions and execution traces.',
  Audit: 'Verify audit-chain consistency and inspect recorded events.',
  Tools: 'Inspect tools discovered from the connected MCP server.',
}
const resourceNames: Record<string, string> = {'github-engineering':'Engineering repository', vpn:'Company VPN', figma:'Design workspace', 'power-bi':'Reporting workspace'}
const toolNames: Record<string, string> = {create_ticket:'Create ticket', get_ticket_status:'Check ticket status', search_tickets:'Find tickets', list_catalog:'List software catalog', get_employee:'Find employee', grant_software_access:'Grant software access', revoke_software_access:'Revoke software access'}
const examples = [
  {label:'Onboarding', message:'I need access to GitHub, VPN and Power BI. My laptop is overheating'},
  {label:'Follow-up', message:'What’s its status?'},
  {label:'Software catalog', message:'Show the software catalog'},
  {label:'Policy check', message:'Give me administrator access'},
]
const sensitive = (tool: string | null) => tool === 'grant_software_access' || tool === 'revoke_software_access'
const formatName = (value: string) => value.replaceAll('_', ' ').replace(/^./, char => char.toUpperCase())
const resourceName = (value: unknown) => resourceNames[String(value)] || String(value ?? 'Unknown resource')
const employeeName = (value: string) => accounts[value]?.name || value
const displayDate = (value: string | number | null) => {
  if (value == null) return '—'
  const date = new Date(typeof value === 'number' ? value * 1000 : value)
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString(undefined, {day:'numeric', month:'short', year:'numeric', hour:'numeric', minute:'2-digit'})
}
const statusTone = (status: string): Tone => {
  if (['executed','approved','resolved','granted'].includes(status)) return 'success'
  if (['pending','ready','open','clarification','escalated','planning'].includes(status)) return 'pending'
  if (['rejected','denied','failed','expired'].includes(status)) return 'denied'
  return 'neutral'
}
function Badge({ status, tone }: { status: string; tone?: Tone }) {
  return <span className={'badge tone-' + (tone || statusTone(status))}><span className="status-dot"/>{formatName(status)}</span>
}
function Brand() {
  return <div className="brand"><span className="brand-mark"><Icon name="shield" size={25}/></span><div><strong>AgentGuard <span>AI</span></strong><small>IT service desk</small></div></div>
}
function ThemeButton({ dark, toggle }: { dark:boolean; toggle:()=>void }) {
  return <button type="button" className="icon-button theme-button" onClick={toggle} aria-label={dark ? 'Switch to light mode' : 'Switch to dark mode'} title={dark ? 'Switch to light mode' : 'Switch to dark mode'}><Icon name={dark ? 'sun' : 'moon'}/></button>
}
function Empty({ icon, title, description }: { icon:IconName; title:string; description:string }) {
  return <div className="empty"><span className="empty-icon"><Icon name={icon} size={25}/></span><h3>{title}</h3><p>{description}</p></div>
}
function JsonBlock({ value }: { value:unknown }) {
  return <pre className="json">{JSON.stringify(value ?? null,null,2)}</pre>
}
function Details({ label, children }: {label:React.ReactNode; children:React.ReactNode}) {
  return <details className="details"><summary><Icon name="chevron" size={17}/><span>{label}</span></summary><div className="details-content">{children}</div></details>
}

type Step = { name: string; label: string; tone: Tone; icon: IconName }
function Progress({ row, trace }: { row:RequestRecord; trace:EventRecord[] }) {
  const status = row.status
  const hasPlan = Boolean(row.tool)
  const stopped = ['denied','clarification'].includes(status) || (status === 'failed' && !hasPlan)
  const reviewed = [...trace].reverse().find(e => e.event === 'review')?.details.decision ?? (row.reviewer ? status === 'executed' || status === 'failed' ? 'approved' : status : null)
  const isSensitive = sensitive(row.tool)
  const planned: Step = status === 'planning'
    ? {name:'Planned',label:'Planning',tone:'pending',icon:'clock'}
    : hasPlan ? {name:'Planned',label:'Action proposed',tone:'success',icon:'check'}
    : {name:'Planned',label:status === 'failed' ? 'Failed' : 'No action',tone:status === 'failed' ? 'denied' : 'neutral',icon:status === 'failed' ? 'close' : 'minus'}
  const policy: Step = status === 'planning'
    ? {name:'Policy check',label:'Waiting',tone:'neutral',icon:'minus'}
    : status === 'denied' ? {name:'Policy check',label:'Denied',tone:'denied',icon:'close'}
    : status === 'clarification' ? {name:'Policy check',label:'Needs information',tone:'pending',icon:'alert'}
    : stopped ? {name:'Policy check',label:'Not reached',tone:'neutral',icon:'minus'}
    : {name:'Policy check',label:'Passed',tone:'success',icon:'check'}
  let approval: Step = {name:'Approval',label:'Not reached',tone:'neutral',icon:'minus'}
  if (!stopped && status !== 'planning') {
    if (isSensitive) {
      if (status === 'pending') approval = {name:'Approval',label:'Awaiting review',tone:'pending',icon:'clock'}
      else if (status === 'rejected' || reviewed === 'rejected') approval = {name:'Approval',label:'Rejected',tone:'denied',icon:'close'}
      else if (status === 'expired') approval = {name:'Approval',label:'Expired',tone:'denied',icon:'close'}
      else if (reviewed === 'approved' || status === 'approved' || status === 'executed') approval = {name:'Approval',label:'Approved',tone:'success',icon:'check'}
    } else approval = {name:'Approval',label:'Not required',tone:'neutral',icon:'minus'}
  }
  const verified = [...trace].reverse().find(e => e.event === 'read_back')?.details.verified
  let done: Step = {name:'Done',label:'Not executed',tone:'neutral',icon:'minus'}
  if (status === 'executed') done = {name:'Done',label:verified === false ? 'Read-back failed' : verified === true ? 'Verified' : 'Executed',tone:verified === false ? 'denied' : 'success',icon:verified === false ? 'alert' : 'check'}
  else if (status === 'failed' && hasPlan) done = {name:'Done',label:'Execution failed',tone:'denied',icon:'close'}
  else if (['ready','approved'].includes(status)) done = {name:'Done',label:'Awaiting execution',tone:'pending',icon:'clock'}
  return <ol className="progress" aria-label="Request progress">{[planned,policy,approval,done].map(step=><li className={'progress-step tone-'+step.tone} key={step.name}>
    <span className="step-marker"><Icon name={step.icon} size={14}/></span>
    <span className="step-text"><strong>{step.name}</strong><small>{step.label}</small></span>
  </li>)}</ol>
}
function ResultSummary({ row }: {row:RequestRecord}) {
  if (row.status !== 'executed' || row.result == null) return null
  const result = row.result
  if (Array.isArray(result)) {
    return <div className="result-box"><div className="result-title"><Icon name="check" size={17}/>{row.tool === 'list_catalog' ? 'Software catalog' : 'Matching records'} · {result.length}</div>
      {result.length > 0 ? <ul className="result-list">{result.map((item:Json,i:number)=><li key={String(item.id ?? item.resource ?? i)}><span>{String(item.title ?? item.name ?? item.resource ?? 'Record')}</span>{item.id != null && <code>{String(item.id)}</code>}{item.status != null && <Badge status={String(item.status)}/>}</li>)}</ul> : <span className="muted">No matching records.</span>}
    </div>
  }
  if (typeof result !== 'object') return <div className="result-box">{String(result)}</div>
  const r = result as Json
  if (row.tool === 'create_ticket' || row.tool === 'get_ticket_status') return <div className="result-box">
    <div className="result-title"><Icon name="ticket" size={17}/>{String(r.title ?? 'Ticket')} <Badge status={String(r.status ?? 'executed')}/></div>
    <div className="result-meta"><code>{String(r.id ?? '')}</code><span>Priority: {String(r.priority ?? '—')}</span></div>
  </div>
  if (sensitive(row.tool)) return <div className="result-box"><div className="result-title"><Icon name="check" size={17}/>Access {String(r.access ?? 'updated')}</div><div className="result-meta"><span>{resourceName(r.resource)} · {String(r.level ?? '')}</span>{r.simulated === true && <span>Simulated change</span>}</div></div>
  if (row.tool === 'get_employee') return <div className="result-box"><div className="result-title"><Icon name="user" size={17}/>{String(r.name ?? 'Employee')}</div><div className="result-meta"><code>{String(r.id ?? '')}</code><span>{String(r.department ?? '')}</span></div></div>
  return <div className="result-box"><div className="result-title"><Icon name="check" size={17}/>Result available in details</div></div>
}
type RunAction = (key:string, path:string, body:Json, onSuccess?:()=>void) => Promise<void>
function RequestCard({ row, events, role, busy, runAction }: {row:RequestRecord; events:EventRecord[]; role:Role; busy:string|null; runAction:RunAction}) {
  const trace = events
  const reviewable = role === 'manager' && row.status === 'pending'
  const accessRequest = row.args?.resource != null
  const title = row.tool ? toolNames[row.tool] || formatName(row.tool) : 'Request'
  const [note,setNote]=useState('')
  const actionKey = 'review:'+row.id
  const retryable = role === 'employee' && ['ready','approved'].includes(row.status)
  const reason = row.status === 'failed' ? row.reason : row.review_note || row.reason
  return <article className="request-card">
    <div className="request-heading"><span className="request-icon"><Icon name={accessRequest ? 'key' : row.tool === 'create_ticket' || row.tool === 'get_ticket_status' ? 'ticket' : 'activity'} size={21}/></span>
      <div className="request-title"><h3>{title}</h3><div className="request-meta"><span>{employeeName(row.actor)} <code>{row.actor}</code></span><span>{displayDate(row.created)}</span></div></div>
      <Badge status={row.status}/>
    </div>
    <p className="request-message">{row.message}</p>
    {accessRequest && <dl className="request-facts"><div><dt>Resource</dt><dd>{resourceName(row.args?.resource)} <code>{String(row.args?.resource)}</code></dd></div><div><dt>Permission</dt><dd>{formatName(String(row.args?.level ?? '—'))}</dd></div><div><dt>Reason</dt><dd>{String(row.args?.reason ?? '—')}</dd></div></dl>}
    {row.status === 'pending' && row.expires != null && <div className="expiry"><Icon name="clock" size={16}/><span>Review expires {displayDate(row.expires)}</span></div>}
    {row.status === 'executed' ? <ResultSummary row={row}/> : reason && <div className={'decision-note tone-'+statusTone(row.status)}><Icon name={row.status === 'pending' ? 'clock' : ['denied','failed','expired','rejected'].includes(row.status) ? 'alert' : 'info'} size={17}/><span>{reason}</span></div>}
    <Progress row={row} trace={trace}/>
    {reviewable && <form className="review-form" onSubmit={e=>{
      e.preventDefault()
      const submitter=(e.nativeEvent as SubmitEvent).submitter
      if (!(submitter instanceof HTMLButtonElement)) return
      void runAction(actionKey,'review/'+row.id,{approve:submitter.value==='yes',note})
    }}>
      <label htmlFor={'note-'+row.id}>Decision reason</label>
      <input id={'note-'+row.id} name="note" value={note} onChange={e=>setNote(e.target.value)} placeholder="Enter a reason for your decision" required maxLength={300} disabled={Boolean(busy)}/>
      <div className="review-actions"><button type="submit" value="no" className="danger-button" disabled={Boolean(busy)}><Icon name="close" size={17}/>Reject</button><button type="submit" value="yes" className="primary-button" disabled={Boolean(busy)}><Icon name={busy===actionKey?'clock':'check'} size={17}/>{busy===actionKey?'Submitting…':'Approve'}</button></div>
    </form>}
    {retryable && <div className="retry-row"><button className="secondary-button" disabled={Boolean(busy)} onClick={()=>void runAction('retry:'+row.id,'retry/'+row.id,{})}><Icon name="refresh" size={17}/>{busy==='retry:'+row.id?'Retrying…':'Retry saved action'}</button></div>}
    <Details label={<><span>View details</span><code className="detail-id">{row.id.slice(0,12)}</code></>}>
      <dl className="detail-facts"><div><dt>Request ID</dt><dd><code>{row.id}</code></dd></div><div><dt>Planner</dt><dd>{row.model || '—'}</dd></div><div><dt>Planning time</dt><dd>{row.duration_ms == null ? '—' : row.duration_ms+' ms'}</dd></div><div><dt>Tokens</dt><dd>{String(row.usage?.totalTokenCount ?? '—')}</dd></div><div><dt>Policy version</dt><dd>{row.policy_version}</dd></div>{row.review_note && <div><dt>Review note</dt><dd>{row.review_note}</dd></div>}</dl>
      {trace.length > 0 && <div className="trace"><h4>Execution trace</h4>{trace.map(event=><Details key={event.seq} label={<><span>{formatName(event.event)}</span><span className="muted"> · {event.actor}</span></>}><JsonBlock value={event.details}/></Details>)}</div>}
      <h4>Request data</h4><JsonBlock value={{arguments:row.args,review:row.review_note,planner_ms:row.duration_ms,usage:row.usage}}/>
      {row.result != null && <><h4>Tool result</h4><JsonBlock value={row.result}/></>}
    </Details>
  </article>
}

function RuntimeInfo({ runtime }: { runtime:Runtime|null }) {
  const tone: Tone = runtime?.mcp === 'connected' ? 'success' : runtime ? 'denied' : 'neutral'
  return <div className="runtime"><span className="runtime-model"><Icon name="spark" size={16}/>{runtime?.model || (runtime?.mode === 'gemini' ? 'Gemini' : runtime?.mode === 'demo' ? 'Deterministic demo' : 'Checking runtime')}</span><span className={'runtime-state tone-'+tone}><span className="status-dot"/>{runtime ? 'MCP '+runtime.mcp : 'Checking MCP'}{runtime && <span className="runtime-count"> · {runtime.tools} tools</span>}</span></div>
}
function Login({ busy, error, submit, dark, toggle }: {busy:boolean; error:string; submit:(body:Json)=>void; dark:boolean; toggle:()=>void}) {
  const [showPassword,setShowPassword] = useState(false)
  const [demoEnabled,setDemoEnabled] = useState(false)
  useEffect(()=>{let active=true;fetch('/api/demo-config',{cache:'no-store'}).then(res=>res.json()).then(config=>{if(active)setDemoEnabled(config.enabled===true)}).catch(()=>{});return()=>{active=false}},[])
  return <main className="login-page">
    <div className="login-top"><ThemeButton dark={dark} toggle={toggle}/></div>
    <form className="login-card" onSubmit={e=>{e.preventDefault();submit(Object.fromEntries(new FormData(e.currentTarget)))}}>
      <Brand/>
      <h1>Sign in</h1><p className="login-description">An AI service desk with policy checks and human approvals.</p>
      {error && <div className="error-banner" role="alert"><Icon name="alert"/><span>{error}</span></div>}
      {demoEnabled && <section className="demo-login" aria-label="Try the public demo">
        <h2>Explore the demo</h2><p>Choose a role. No password required.</p>
        {([{role:'employee',title:'Employee',description:'Create tickets and request access',icon:'user'}, {role:'manager',title:'Manager',description:'Approve or reject access',icon:'review'}, {role:'auditor',title:'Auditor',description:'Inspect the audit trail',icon:'audit'}] as const).map(choice=><button type="button" className="demo-role secondary-button" key={choice.role} disabled={busy} onClick={()=>submit({demoRole:choice.role})} style={{display:'flex',width:'100%',marginBottom:8,justifyContent:'flex-start',gap:12,textAlign:'left'}}><Icon name={choice.icon}/><span><strong>{choice.title}</strong><small style={{display:'block'}}>{choice.description}</small></span></button>)}
        <p>Shared fictional sandbox. Do not enter personal data or secrets.</p><hr/>
      </section>}
      <div className="field"><label htmlFor="account">Demo account</label><select id="account" name="name" disabled={busy}>{Object.entries(accounts).map(([key, account])=><option key={key} value={key}>{key} · {account.label}</option>)}</select></div>
      <div className="field"><label htmlFor="password">Password from your .env file</label><div className="password-field"><input id="password" name="password" type={showPassword?'text':'password'} autoComplete="current-password" required maxLength={512} disabled={busy}/><button className="password-toggle" type="button" onClick={()=>setShowPassword(!showPassword)} aria-label={showPassword?'Hide password':'Show password'}>{showPassword?'Hide':'Show'}</button></div></div>
      <button className="primary-button sign-in" disabled={busy}>{busy?'Signing in…':'Sign in'}<Icon name={busy?'clock':'arrow'} size={18}/></button>
      <div className="login-foot"><Icon name="shield" size={17}/><span>Local simulation. All employees and resources are fictional.</span></div>
    </form>
  </main>
}
function Sidebar({ session, tab, setTab, pending, busy, signOut, open, setOpen }: {session:Session;tab:Tab;setTab:(t:Tab)=>void;pending:number;busy:boolean;signOut:()=>void;open:boolean;setOpen:(v:boolean)=>void}) {
  const account=accounts[session.name] || {name:session.name,description:session.role}
  return <><button className="mobile-menu" type="button" onClick={()=>setOpen(!open)} aria-expanded={open} aria-controls="sidebar" aria-label={open?'Close navigation':'Open navigation'}><Icon name={open?'close':'menu'} size={23}/></button>
    {open && <button type="button" className="sidebar-overlay" aria-label="Close navigation" onClick={()=>setOpen(false)}/>}
    <aside id="sidebar" className={'sidebar'+(open?' sidebar-open':'')}>
      <Brand/>
      <nav aria-label="Main navigation">{roleTabs[session.role].map(item=><button key={item} type="button" aria-current={item===tab?'page':undefined} className={'nav-item'+(item===tab?' nav-active':'')} onClick={()=>{setTab(item);setOpen(false)}}><Icon name={tabIcons[item]} size={20}/><span>{item==='Review'?'Approvals':item}</span>{item==='Review'&&pending>0&&<span className="nav-count">{pending}</span>}</button>)}</nav>
      <div className="sidebar-bottom">
        <div className="environment"><span className="environment-dot"/><span>Simulated IT environment</span></div>
        <div className="profile"><span className="avatar">{account.name.split(' ').map(x=>x[0]).slice(0,2).join('')}</span><div className="profile-info"><strong>{account.name}</strong><small>{account.description}</small></div></div>
        <button className="sign-out" type="button" disabled={busy} onClick={signOut}><Icon name="logout" size={18}/>Sign out</button>
      </div>
    </aside>
  </>
}

function Counters({ data }: {data:Workspace|null}) {
  const counts=[{label:'Total actions',count:data?.requests.length,icon:'list',tone:'primary'},{label:'Pending',count:data?.requests.filter(r=>r.status==='pending').length,icon:'clock',tone:'pending'},{label:'Executed',count:data?.requests.filter(r=>r.status==='executed').length,icon:'check',tone:'success'}] as const
  return <section className="counters" aria-label="Request statistics">{counts.map(item=><article className="counter" key={item.label}><span className={'counter-icon tone-'+item.tone}><Icon name={item.icon} size={21}/></span><div><span className="counter-label">{item.label}</span><strong>{item.count ?? '—'}</strong></div></article>)}</section>
}
function Composer({ message, setMessage, busy, submit }: {message:string;setMessage:(v:string)=>void;busy:string|null;submit:()=>void}) {
  const inputRef=useRef<HTMLTextAreaElement>(null)
  return <form className="panel composer" onSubmit={e=>{e.preventDefault();submit()}}>
    <div className="section-heading"><span className="section-icon"><Icon name="spark" size={22}/></span><div><h2>How can IT help?</h2><p>Describe an issue or tell the agent which software you need.</p></div></div>
    <label className="sr-only" htmlFor="request-message">Your request</label><textarea ref={inputRef} id="request-message" rows={3} placeholder="e.g. Please request VPN access for remote work and raise a ticket for my laptop…" value={message} onChange={e=>setMessage(e.target.value)} minLength={3} maxLength={1500} required disabled={Boolean(busy)}/>
    <div className="composer-footer"><span className="composer-safety"><Icon name="shield" size={16}/>Use fictional details only. Never enter secrets.</span><button className="primary-button run-button" disabled={Boolean(busy) || message.trim().length<3}><Icon name={busy==='request'?'clock':'spark'} size={18}/>{busy==='request'?'Planning actions…':'Run agent'}{busy!=='request'&&<Icon name="arrow" size={17}/>}</button></div>
    <div className="examples"><span>Try an example</span>{examples.map(example=><button key={example.label} type="button" className="chip-button" disabled={Boolean(busy)} onClick={()=>{setMessage(example.message);inputRef.current?.focus()}}>{example.label}</button>)}</div>
  </form>
}

function TicketCards({ tickets, role, busy, runAction }: {tickets:Ticket[];role:Role;busy:string|null;runAction:RunAction}) {
  return <section className="section"><div className="section-title"><h2>{role==='employee'?'My tickets':'Tickets'}</h2><span>{tickets.length} records</span></div>
    {tickets.length===0 ? <Empty icon="ticket" title="No tickets yet" description="Created support tickets will appear here."/> : <div className="records-grid">{tickets.map(ticket=><article className="panel record-card" key={ticket.id}>
      <div className="record-top"><span className="record-icon"><Icon name="ticket"/></span><Badge status={ticket.status}/></div><h3>{ticket.title}</h3><code>{ticket.id}</code><p>{ticket.description}</p><dl className="record-facts"><div><dt>Owner</dt><dd>{employeeName(ticket.owner)} <code>{ticket.owner}</code></dd></div><div><dt>Priority</dt><dd><Badge status={ticket.priority} tone={ticket.priority==='high'?'denied':ticket.priority==='low'?'neutral':'primary'}/></dd></div><div><dt>Created</dt><dd>{displayDate(ticket.created)}</dd></div></dl>
      {role==='admin' && ticket.status!=='resolved' && <button className="secondary-button" disabled={Boolean(busy)} onClick={()=>void runAction('resolve:'+ticket.id,'resolve/'+ticket.id,{})}><Icon name="check" size={17}/>{busy==='resolve:'+ticket.id?'Resolving…':'Resolve ticket'}</button>}
    </article>)}</div>}
  </section>
}
function AccessCards({ access }: {access:Access[]}) {
  return <section className="section"><div className="section-title"><h2>Active permissions</h2><span>{access.length} records</span></div>
    {access.length===0 ? <Empty icon="key" title="No software access assigned" description="Approved and executed access grants will appear here."/> : <div className="records-grid">{access.map(row=><article className="panel record-card" key={[row.employee,row.resource,row.level].join(':')}><div className="record-top"><span className="record-icon"><Icon name="key"/></span><Badge status="granted"/></div><h3>{resourceName(row.resource)}</h3><code>{row.resource}</code><dl className="record-facts"><div><dt>Employee</dt><dd>{employeeName(row.employee)} <code>{row.employee}</code></dd></div><div><dt>Permission</dt><dd>{formatName(row.level)}</dd></div><div><dt>Granted</dt><dd>{displayDate(row.created)}</dd></div></dl></article>)}</div>}
  </section>
}
function AuditScreen({ data }: {data:Workspace}) {
  const value=data.verification
  return <section className="section">
    {value && <article className={'panel verification '+(value.ok?'tone-success':'tone-denied')}><span className="verification-icon"><Icon name={value.ok?'shield':'alert'} size={29}/></span><div><h2>{value.ok?'Chain consistent':'Verification failed'}</h2><p>{value.message}</p><small>{value.records} verified events</small></div></article>}
    <div className="section-title"><h2>Audit events</h2><span>{data.events.length} records</span></div>
    {data.events.length===0 ? <Empty icon="audit" title="No audit events" description="Recorded workflow and policy events will appear here."/> : <div className="panel audit-list">{data.events.map(event=><Details key={event.seq} label={<><span className="audit-label"><strong>{formatName(event.event)}</strong><span className="muted">{event.actor} · {displayDate(event.ts)}</span></span><code>#{event.seq}</code></>}><JsonBlock value={event}/></Details>)}</div>}
  </section>
}
function ToolsScreen({ tools, loading, error, reload }: {tools:Tool[];loading:boolean;error:string;reload:()=>void}) {
  return <section className="section"><div className="section-title"><h2>Discovered MCP tools</h2><button className="secondary-button compact" disabled={loading} onClick={reload}><Icon name="refresh" size={16}/>{loading?'Refreshing…':'Refresh'}</button></div>
    {error && <div role="alert" className="error-banner"><Icon name="alert" size={19}/><span>{error}</span></div>}
    {loading && tools.length===0 ? <div className="loading-panel" role="status"><span className="spinner"/>Discovering tools…</div> : !tools.length && !error ? <Empty icon="tools" title="No tools discovered" description="Check the MCP connection and refresh."/> : <div className="records-grid">{tools.map(tool=><article className="panel record-card" key={tool.name}><div className="record-top"><span className="record-icon"><Icon name="tools"/></span></div><h3>{toolNames[tool.name] || formatName(tool.name)}</h3><code>{tool.name}</code><p>{tool.description}</p><Details label="View schema"><JsonBlock value={tool.parameters}/></Details></article>)}</div>}
  </section>
}

class ApiError extends Error { constructor(message:string, public status:number) { super(message) } }
async function api<T>(path:string, token='', body?:Json):Promise<T> {
  const response=await fetch('/api/'+path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:body===undefined?undefined:JSON.stringify(body)})
  if(!response.ok){
    let detail:unknown
    try{detail=(await response.json()).detail}catch{detail=undefined}
    const message=typeof detail==='string'?detail:Array.isArray(detail)?detail.map(item=>String(item.msg ?? 'Invalid value')).join('; '):'Request failed ('+response.status+').'
    throw new ApiError(message,response.status)
  }
  return response.json() as Promise<T>
}
const errorText=(error:unknown)=>error instanceof Error?error.message:'Something went wrong. Please try again.'
function App() {
  const [dark,setDark]=useState(()=>{try{return localStorage.getItem('agentguard-theme')==='dark'}catch{return false}})
  const [user,setUser]=useState<Session|null>(null)
  const [data,setData]=useState<Workspace|null>(null)
  const [runtime,setRuntime]=useState<Runtime|null>(null)
  const [tab,setTab]=useState<Tab>('Workspace')
  const [error,setError]=useState('')
  const [workspaceError,setWorkspaceError]=useState('')
  const [busy,setBusy]=useState<string|null>(null)
  const [message,setMessage]=useState('')
  const [tools,setTools]=useState<Tool[]>([])
  const [toolsLoading,setToolsLoading]=useState(false)
  const [toolsError,setToolsError]=useState('')
  const [mobileOpen,setMobileOpen]=useState(false)
  const sessionRef=useRef<Session|null>(null)
  const busyRef=useRef(false)
  const loadSequence=useRef(0)
  const mainRef=useRef<HTMLElement>(null)
  const toggle=()=>setDark(value=>!value)
  useEffect(()=>{document.documentElement.dataset.theme=dark?'dark':'light';try{localStorage.setItem('agentguard-theme',dark?'dark':'light')}catch{}},[dark])
  function signOut() {
    sessionRef.current=null;loadSequence.current++;setUser(null);setData(null);setRuntime(null);setMessage('');setTools([]);setToolsError('');setToolsLoading(false);setError('');setWorkspaceError('');setMobileOpen(false)
  }
  function handleError(err:unknown,session:Session) {
    if(sessionRef.current!==session) return
    if(err instanceof ApiError && err.status===401){signOut();setError(err.message);return}
  }
  async function reloadWorkspace(session:Session) {
    const seq=++loadSequence.current
    try {
      const result=await api<Workspace>('workspace',session.token)
      if(sessionRef.current===session && seq===loadSequence.current){setData(result);setWorkspaceError('')}
    } catch(err){
      handleError(err,session)
      if(sessionRef.current===session && seq===loadSequence.current)setWorkspaceError(errorText(err))
    }
  }
  async function reloadRuntime(session:Session) {
    try{const result=await api<Runtime>('health',session.token);if(sessionRef.current===session)setRuntime(result)}
    catch{if(sessionRef.current===session)setRuntime({mode:'unknown',mcp:'unavailable',tools:0})}
  }
  async function reloadTools(session:Session) {
    if(session.role==='manager')return
    setToolsLoading(true);setToolsError('')
    try{const result=await api<Tool[]>('tools',session.token);if(sessionRef.current===session)setTools(result)}
    catch(err){handleError(err,session);if(sessionRef.current===session)setToolsError(errorText(err))}
    finally{if(sessionRef.current===session)setToolsLoading(false)}
  }
  useEffect(()=>{
    if(!user)return
    void reloadWorkspace(user);void reloadRuntime(user);void reloadTools(user)
    const workspaceTimer=window.setInterval(()=>{if(!busyRef.current)void reloadWorkspace(user)},3000)
    const healthTimer=window.setInterval(()=>void reloadRuntime(user),15000)
    return()=>{clearInterval(workspaceTimer);clearInterval(healthTimer)}
  },[user])
  useEffect(()=>{
    if(!mobileOpen)return
    const close=(event:KeyboardEvent)=>{if(event.key==='Escape'){setMobileOpen(false);document.querySelector<HTMLButtonElement>('.mobile-menu')?.focus()}}
    const resize=()=>{if(window.innerWidth>720)setMobileOpen(false)}
    window.addEventListener('keydown',close);window.addEventListener('resize',resize)
    document.querySelector<HTMLButtonElement>('#sidebar .nav-active')?.focus()
    return()=>{window.removeEventListener('keydown',close);window.removeEventListener('resize',resize)}
  },[mobileOpen])
  async function login(body:Json) {
    if(busyRef.current)return
    busyRef.current=true;setBusy('login');setError('')
    try {
      const session=await api<Session>(body.demoRole ? 'demo-login' : 'login','',body.demoRole ? {role:body.demoRole} : body)
      sessionRef.current=session;setData(null);setRuntime(null);setTools([]);setWorkspaceError('');setTab(roleTabs[session.role][0]);setUser(session)
    } catch(err){setError(errorText(err))}
    finally{busyRef.current=false;setBusy(null)}
  }
  const runAction:RunAction=async(key,path,body,onSuccess)=>{
    const session=sessionRef.current
    if(!session||busyRef.current)return
    busyRef.current=true;setBusy(key);setError('')
    try{await api(path,session.token,body);if(sessionRef.current===session){onSuccess?.();await reloadWorkspace(session)}}
    catch(err){handleError(err,session);if(sessionRef.current===session)setError(errorText(err))}
    finally{busyRef.current=false;setBusy(null)}
  }
  if(!user)return <Login busy={busy==='login'} error={error} submit={body=>void login(body)} dark={dark} toggle={toggle}/>
  const rows=data?.requests??[]
  const pending=rows.filter(row=>row.status==='pending')
  const visibleRows=tab==='Review'?pending:rows
  const eventMap=new Map<string,EventRecord[]>()
  for(const event of [...(data?.events??[])].reverse()){const list=eventMap.get(event.request_id)||[];list.push(event);eventMap.set(event.request_id,list)}
  return <div className="app-shell">
    <a className="skip-link" href="#main-content">Skip to main content</a>
    <Sidebar session={user} tab={tab} setTab={t=>{setTab(t);window.scrollTo(0,0);window.requestAnimationFrame(()=>mainRef.current?.focus())}} pending={pending.length} busy={Boolean(busy)} signOut={signOut} open={mobileOpen} setOpen={setMobileOpen}/>
    <main id="main-content" className="main-content" ref={mainRef} tabIndex={-1} inert={mobileOpen || undefined}>
      <header className="page-header"><div className="page-heading"><h1>{tab==='Review'?'Approvals':tab}</h1><p>{pageDescriptions[tab]}</p></div><div className="header-actions"><RuntimeInfo runtime={runtime}/><ThemeButton dark={dark} toggle={toggle}/></div></header>
      {error&&<div className="error-banner" role="alert"><Icon name="alert"/><span>{error}</span><button className="icon-button" aria-label="Dismiss error" onClick={()=>setError('')}><Icon name="close" size={18}/></button></div>}
      {workspaceError&&<div className="error-banner" role="alert"><Icon name="alert"/><span>{workspaceError}{data?' · Showing last loaded data.':''}</span><button className="secondary-button compact" onClick={()=>void reloadWorkspace(user)}>Retry</button></div>}
      <Counters data={data}/>
      {!data && !workspaceError && <div className="loading-panel" role="status"><span className="spinner"/>Loading workspace…</div>}
      {data && <>
        {tab==='Workspace' && user.role==='employee' && <Composer message={message} setMessage={setMessage} busy={busy} submit={()=>void runAction('request','requests',{message},()=>setMessage(''))}/>}
        {(['Workspace','Activity','Review'] as Tab[]).includes(tab) && <section className="section history"><div className="section-title"><h2>{tab==='Review'?'Pending decisions':'Request history'}</h2><span>{visibleRows.length} {tab==='Review'?'pending':'actions'}</span></div>
          {visibleRows.length===0 ? <Empty icon={tab==='Review'?'review':'activity'} title={tab==='Review'?'You’re all caught up':'No requests yet'} description={tab==='Review'?'New access requests requiring review will appear here.':'Submitted requests and their policy decisions will appear here.'}/> : <div className="requests-list">{visibleRows.map(row=><RequestCard key={row.id} row={row} events={eventMap.get(row.id)||[]} role={user.role} busy={busy} runAction={runAction}/>)}</div>}
        </section>}
        {tab==='Tickets'&&<TicketCards tickets={data.tickets} role={user.role} busy={busy} runAction={runAction}/>}
        {tab==='Access'&&<AccessCards access={data.access}/>}
        {tab==='Audit'&&<AuditScreen data={data}/>}
        {tab==='Tools'&&<ToolsScreen tools={tools} loading={toolsLoading} error={toolsError} reload={()=>void reloadTools(user)}/>}
      </>}
    </main>
  </div>
}
createRoot(document.getElementById('root')!).render(<App/>)
