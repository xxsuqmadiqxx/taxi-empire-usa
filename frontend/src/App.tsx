import { useCallback, useEffect, useMemo, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  Activity, ArrowDownRight, ArrowUpRight, Award, Banknote, Building2, Car, Check,
  ChevronDown, ChevronRight, CircleHelp, Clock3, Coins, Gauge, Gift, History,
  LayoutDashboard, MapPin, Menu, Plus, RefreshCw, ShieldCheck, Sparkles, Trophy,
  Users, Wallet, Wrench, X, Zap
} from 'lucide-react';

const API = import.meta.env.VITE_API_URL ?? '';
declare global { interface Window { Telegram?: any } }
type AnyRow = Record<string, any>;
type GameData = { profile: AnyRow; vehicles: AnyRow[]; catalog: AnyRow[]; cities: AnyRow[]; drivers: AnyRow[]; total_orders: number; unlocked_cities: number };
const money = (n: number) => Math.round(n || 0).toLocaleString('en-US');
const nav = [
  { id: 'HOME', label: 'Overview', icon: LayoutDashboard },
  { id: 'GARAGE', label: 'Garage', icon: Car },
  { id: 'DRIVERS', label: 'Drivers', icon: Users },
  { id: 'CITIES', label: 'Markets', icon: MapPin },
  { id: 'PROFILE', label: 'Company', icon: Building2 },
];
const fallbackImage = '/cars/toyota-prius-2012.webp';

export default function App() {
  const tg = window.Telegram?.WebApp;
  const initData = tg?.initData || JSON.stringify({ id: Number(localStorage.getItem('dev_tid') || '10001'), username: 'demo_driver' });
  const referralCode = new URLSearchParams(window.location.search).get('ref') || '';
  const headers = useMemo(() => ({ 'Content-Type': 'application/json', 'X-Telegram-Init-Data': initData, 'X-Referral-Code': referralCode }), [initData, referralCode]);
  const [tab, setTab] = useState('HOME');
  const [data, setData] = useState<GameData | null>(null);
  const [tasks, setTasks] = useState<AnyRow[]>([]);
  const [leaderboard, setLeaderboard] = useState<AnyRow[]>([]);
  const [referrals, setReferrals] = useState<AnyRow>({ invited: 0, qualified: 0, link: '' });
  const [income, setIncome] = useState<AnyRow>({ ready_orders: 0, vehicles: [] });
  const [orders, setOrders] = useState<AnyRow[]>([]);
  const [ledger, setLedger] = useState<AnyRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [category, setCategory] = useState('ALL');
  const [driverName, setDriverName] = useState('');
  const [modal, setModal] = useState<AnyRow | null>(null);
  const [historyType, setHistoryType] = useState<'orders' | 'ledger'>('orders');

  const api = useCallback(async (path: string, body?: any, method?: string) => {
    const response = await fetch(API + path, { method: method || (body ? 'POST' : 'GET'), headers, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
    const json = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(json.detail || `Request failed (${response.status})`);
    return json;
  }, [headers]);

  const refresh = useCallback(async () => {
    const [game, taskData, board, incomeData, referralData] = await Promise.all([
      api('/api/bootstrap'), api('/api/tasks'), api('/api/leaderboard'), api('/api/income/status'), api('/api/referrals')
    ]);
    setData(game); setTasks(taskData.tasks || []); setLeaderboard(board || []); setIncome(incomeData || { ready_orders: 0, vehicles: [] }); setReferrals(referralData || { invited: 0, qualified: 0, link: '' });
  }, [api]);

  useEffect(() => {
    tg?.ready(); tg?.expand();
    refresh().catch(e => setError(e.message)).finally(() => setLoading(false));
  }, [refresh, tg]);

  const act = async (path: string, body?: any, method?: string, success?: string) => {
    setBusy(true); setNotice('');
    try { const result = await api(path, body, method); setNotice(result.notice || success || 'Operation completed'); await refresh(); if (modal) setModal(null); return result; }
    catch (e: any) { setNotice(e.message); return null; }
    finally { setBusy(false); }
  };
  const loadHistory = async (type: 'orders' | 'ledger') => {
    try { const result = await api(type === 'orders' ? '/api/orders?limit=50' : '/api/ledger'); setOrders(type === 'orders' ? result : orders); setLedger(type === 'ledger' ? result : ledger); setHistoryType(type); setModal({ kind: 'history' }); }
    catch (e: any) { setNotice(e.message); }
  };
  const collect = async () => {
    const result = await act('/api/income/collect', {}, 'POST');
    if (result) setNotice(result.completed ? `Collected ${result.completed} rides · +${money(result.profit)} TC` : 'No completed rides yet. Your fleet is still working.');
  };

  if (loading) return <main className="app-shell loading-screen"><div className="loader-mark">TE<span>.</span></div><div className="loader-line"/><p>Preparing your fleet operations</p></main>;
  if (error && !data) return <main className="app-shell error-screen"><div className="brand">TAXI <b>EMPIRE</b></div><section className="surface error-card"><ShieldCheck size={30}/><h2>Connection unavailable</h2><p>{error}</p><button className="button primary" onClick={() => { setLoading(true); refresh().then(()=>setError('')).catch(e=>setError(e.message)).finally(()=>setLoading(false)); }}>Try again</button><small>For local testing, run the backend and open this app through the configured frontend URL.</small></section></main>;
  if (!data) return null;

  const p = data.profile;
  const ready = income.ready_orders || 0;
  const filteredCatalog = data.catalog.filter(c => category === 'ALL' || c.category === category);
  const currentCity = data.cities.find(c => c.name === p.city);

  const vehicleCard = (v: AnyRow) => {
    const c = v.catalog;
    return <motion.article layout className="vehicle-card" key={v.id} onClick={() => setModal({ kind: 'vehicle', vehicle: v })} whileTap={{ scale: .985 }}>
      <div className="vehicle-image"><img src={c.image_url || fallbackImage} loading="lazy" onError={e => { (e.currentTarget as HTMLImageElement).src = fallbackImage; }}/><span className="class-pill">{c.category}</span><span className="vehicle-level">LVL {v.level}</span></div>
      <div className="vehicle-content"><div className="vehicle-heading"><div><h3>{c.model}</h3><p>{v.driver?.name || 'Driver not assigned'} · {v.total_orders} completed rides</p></div><strong>{money(v.estimated_daily_gross)}<small>TC / day*</small></strong></div>
        <div className="condition-head"><span>VEHICLE CONDITION</span><b>{v.condition}%</b></div><div className="progress"><i style={{ width: `${v.condition}%`, background: v.condition < 35 ? '#E05252' : v.condition < 65 ? '#EAB84D' : '#35B879' }}/></div>
        <div className="vehicle-foot"><span><Wrench size={13}/> Service {money(c.maintenance)} TC / ride</span><span><Gauge size={13}/> {c.orders_per_day} rides/day</span></div>
      </div>
    </motion.article>;
  };

  return <main className="app-shell">
    <header className="topbar"><div className="brand-wrap"><div className="brand">TAXI <b>EMPIRE</b><span>USA</span></div><div className="brand-sub">PRIVATE TRANSPORT GROUP</div></div><button className="balance-chip" onClick={() => setTab('PROFILE')}><Coins size={15}/><b>{money(p.coins)}</b><small>TC</small><ChevronRight size={13}/></button></header>
    {notice && <button className="toast" onClick={() => setNotice('')}><Check size={15}/>{notice}<X size={14}/></button>}

    <AnimatePresence mode="wait"><motion.section key={tab} className="page" initial={{ opacity: 0, y: 9 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: .18 }}>
      {tab === 'HOME' && <>
        <section className="hero-panel"><div className="hero-backdrop"/><div className="hero-copy"><div className="eyebrow"><span className="live-dot"/> COMPANY OPERATIONS <span className="eyebrow-sep">/</span> {p.city.toUpperCase()}</div><h1>Own the road.<br/><em>Build an empire.</em></h1><p>Your fleet is moving. Your business is growing.</p><div className="hero-metrics"><div><b>{p.company_level}</b><span>COMPANY LEVEL</span></div><div><b>{data.vehicles.length.toString().padStart(2,'0')}</b><span>ACTIVE VEHICLES</span></div><div><b>{money(p.reputation)}</b><span>REPUTATION</span></div></div></div><div className="hero-image"><img src="/cars/bmw-7-series.webp"/></div><div className="hero-caption">THE ROAD TO THE TOP <ArrowUpRight size={14}/></div></section>
        <div className="section-title"><div><span className="eyebrow">LIVE BUSINESS</span><h2>Operations overview</h2></div><span className="status-tag"><i/> SYSTEM ONLINE</span></div>
        <div className="stats-grid"><div className="stat-card"><div className="stat-icon"><Car size={17}/></div><span>FLEET SIZE</span><b>{data.vehicles.length}</b><small>Registered vehicles</small></div><div className="stat-card"><div className="stat-icon"><MapPin size={17}/></div><span>OPEN MARKETS</span><b>{data.unlocked_cities}</b><small>Of 15 US cities</small></div><div className="stat-card"><div className="stat-icon"><Activity size={17}/></div><span>RIDES COMPLETED</span><b>{money(data.total_orders)}</b><small>All-time operations</small></div><div className="stat-card"><div className="stat-icon"><Zap size={17}/></div><span>READY TO COLLECT</span><b>{ready}</b><small>Completed rides</small></div></div>
        <section className="income-panel"><div className="income-info"><div className="eyebrow gold-text">FLEET REVENUE</div><h3>Your cars are on the road.</h3><p>Orders accumulate while you are away. Collect your fleet's net TAXI COINS when you're ready.</p><div className="income-number"><b>{ready}</b><span>RIDES READY</span></div></div><button className="button primary collect-button" disabled={busy || ready === 0} onClick={collect}><Coins size={17}/>{busy ? 'COLLECTING…' : 'COLLECT INCOME'}<ArrowUpRight size={15}/></button></section>
        <div className="section-title"><div><span className="eyebrow">DAILY OBJECTIVES</span><h2>Today's assignments</h2></div><span className="subtle-count">{tasks.filter(t=>t.claimed).length}/{tasks.length} CLAIMED</span></div>
        <div className="task-list">{tasks.map(t=><div className="task-row" key={t.code}><div className={`task-icon ${t.claimed?'done':''}`}>{t.claimed?<Check size={17}/>:<Award size={17}/>}</div><div className="task-copy"><b>{t.title}</b><span>{t.description}</span><div className="task-progress"><i style={{width:`${Math.min(100,100*t.progress/t.target)}%`}}/></div><small>{t.progress} / {t.target}</small></div><div className="task-reward"><b>+{t.reward}</b><small>TC</small><button disabled={busy || t.claimed || !t.completed} onClick={()=>act(`/api/tasks/${t.code}/claim`,{},'POST','Reward collected')}>{t.claimed?'CLAIMED':t.completed?'CLAIM':'IN PROGRESS'}</button></div></div>)}</div>
        <div className="section-title"><div><span className="eyebrow">FLEET PREVIEW</span><h2>On the road</h2></div><button className="link-button" onClick={()=>setTab('GARAGE')}>VIEW GARAGE <ChevronRight size={14}/></button></div>
        <div className="vehicle-list">{data.vehicles.slice(0,2).map(vehicleCard)}</div>
        <div className="section-title"><div><span className="eyebrow">COMPANY RANKINGS</span><h2>Top operators</h2></div><button className="link-button" onClick={()=>setModal({kind:'leaderboard'})}>FULL BOARD <ChevronRight size={14}/></button></div>
        <div className="leaderboard-preview">{leaderboard.slice(0,3).map((u,i)=><div className="leader-row" key={u.rank}><b className="rank-number">{String(u.rank).padStart(2,'0')}</b><div className="leader-avatar">{i===0?<Trophy size={16}/>:<Building2 size={16}/>}</div><div className="leader-name"><b>{u.username}</b><small>LEVEL {u.level} · {u.fleet} VEHICLES</small></div><strong>{money(u.reputation)} <small>REP</small></strong></div>)}</div>
      </>}

      {tab === 'GARAGE' && <>
        <div className="page-heading"><div><span className="eyebrow">ASSET MANAGEMENT</span><h1>Your garage</h1><p>Maintain, upgrade and expand your fleet.</p></div><div className="heading-counter"><b>{data.vehicles.length}</b><span>VEHICLES</span></div></div>
        <div className="garage-summary"><div><span>EST. DAILY GROSS</span><b>{money(data.vehicles.reduce((n,v)=>n+v.estimated_daily_gross,0))} TC</b></div><div><span>FLEET CONDITION</span><b>{Math.round(data.vehicles.reduce((n,v)=>n+v.condition,0)/Math.max(1,data.vehicles.length))}%</b></div></div>
        <div className="section-title"><div><span className="eyebrow">YOUR VEHICLES</span><h2>Owned fleet</h2></div></div>
        {data.vehicles.length ? <div className="vehicle-list">{data.vehicles.map(vehicleCard)}</div> : <div className="empty-state"><Car size={32}/><h3>Your garage is empty</h3><p>Visit the dealership to purchase your first vehicle.</p></div>}
        <div className="section-title dealership-title"><div><span className="eyebrow">DEALERSHIP</span><h2>Find your next ride</h2></div><span className="subtle-count">{data.catalog.length} MODELS</span></div>
        <div className="filter-row">{['ALL','ECONOMY','COMFORT','BUSINESS','PREMIUM','LUXURY','SUV'].map(x=><button key={x} className={category===x?'selected':''} onClick={()=>setCategory(x)}>{x}</button>)}</div>
        <div className="catalog-grid">{filteredCatalog.map(c=><article className="catalog-card" key={c.id}><div className="catalog-image"><img src={c.image_url || fallbackImage} loading="lazy" onError={e=>{(e.currentTarget as HTMLImageElement).src=fallbackImage}}/><span>{c.category}</span></div><div className="catalog-info"><h3>{c.model}</h3><div className="catalog-specs"><span><Activity size={12}/>{c.orders_per_day} rides/day</span><span><Banknote size={12}/>{money(c.order_value)} avg fare</span></div><div className="catalog-buy"><b>{c.price===0?'STARTER':`${money(c.price)} TC`}</b><button disabled={busy || c.price===0} onClick={()=>act('/api/vehicles/buy',{catalog_id:c.id},'POST','Vehicle purchased')}>{c.price===0?'INCLUDED':'BUY VEHICLE'}</button></div></div></article>)}</div>
      </>}

      {tab === 'DRIVERS' && <>
        <div className="page-heading"><div><span className="eyebrow">HUMAN CAPITAL</span><h1>Driver roster</h1><p>Build a reliable team and assign every car.</p></div><div className="heading-counter"><b>{data.drivers.length}</b><span>HIRED</span></div></div>
        <section className="surface hire-panel"><div className="hire-icon"><Users size={21}/></div><div className="hire-copy"><h3>Recruit a driver</h3><p>Drivers improve dispatch efficiency and unlock an additional order bonus.</p><span>HIRING FEE · 350 TAXI COINS</span></div><div className="hire-form"><input value={driverName} onChange={e=>setDriverName(e.target.value)} placeholder="Driver's name" maxLength={60}/><button className="button primary" disabled={busy || driverName.trim().length<2} onClick={async()=>{const r=await act('/api/drivers/hire',{name:driverName.trim()},'POST','Driver hired');if(r)setDriverName('')}}><Plus size={15}/> HIRE DRIVER</button></div></section>
        {data.drivers.length===0 ? <div className="empty-state"><Users size={32}/><h3>No drivers hired</h3><p>Hire your first driver to improve your fleet's productivity.</p></div> : <div className="driver-list">{data.drivers.map(d=><article className="driver-card" key={d.id}><div className={`driver-avatar ${d.rarity.toLowerCase()}`}><Users size={21}/><i/></div><div className="driver-main"><div className="driver-name-line"><h3>{d.name}</h3><span className={`rarity ${d.rarity.toLowerCase()}`}>{d.rarity}</span></div><p>Rating {d.rating} · Level {d.level} · {money(d.salary)} TC/day</p><div className="driver-skill"><span>DRIVER RATING</span><div className="progress"><i style={{width:`${d.rating}%`}}/></div></div><label className="assign-label">ASSIGNED VEHICLE<select value={d.vehicle_id || ''} onChange={e=>e.target.value && act(`/api/drivers/${d.id}/assign/${e.target.value}`,{},'POST','Driver assigned')}><option value="">Not assigned</option>{data.vehicles.map(v=><option key={v.id} value={v.id}>{v.catalog.model}</option>)}</select></label></div><div className="driver-buttons"><button onClick={()=>act(`/api/drivers/${d.id}/upgrade`,{},'POST','Driver trained')}>TRAIN · {250*d.level} TC</button><button className="danger-button" onClick={()=>{if(confirm(`Dismiss ${d.name}?`))act(`/api/drivers/${d.id}`,undefined,'DELETE','Driver dismissed')}}>DISMISS</button></div></article>)}</div>}
      </>}

      {tab === 'CITIES' && <>
        <div className="page-heading"><div><span className="eyebrow">MARKET EXPANSION</span><h1>United States</h1><p>Open new markets and scale your transport network.</p></div><div className="heading-counter"><b>{data.unlocked_cities}/15</b><span>MARKETS</span></div></div>
        <div className="usa-map"><div className="map-topline"><b>USA</b><span>MARKET NETWORK <i/> LIVE</span></div><div className="map-shape"><svg viewBox="0 0 620 340" role="img" aria-label="Map of United States markets"><path d="M55 65 L105 38 170 48 205 30 265 44 310 40 355 58 405 53 455 72 510 68 550 92 566 132 548 165 565 193 544 222 510 230 492 267 452 258 430 285 392 275 360 300 325 283 286 293 250 267 215 281 178 263 145 240 112 230 90 200 70 175 60 135Z" fill="#202832" stroke="#59616c" strokeWidth="2"/><path d="M75 96 L150 82 215 85 280 77 350 90 420 88 490 112" stroke="#353e49" strokeWidth="1.5" fill="none" strokeDasharray="5 6"/>{data.cities.map((c,i)=>{const coords=[[470,90],[115,150],[475,220],[315,100],[495,170],[100,120],[365,95],[330,75],[210,58],[345,205],[365,240],[410,185],[455,245],[500,235],[260,125]][i];return <g key={c.id} transform={`translate(${coords[0]} ${coords[1]})`}><circle r={c.unlocked?12:8} fill={c.unlocked?'#EAB84D':'#69727f'} opacity=".2"/><circle r={c.unlocked?5:3.5} fill={c.unlocked?'#EAB84D':'#89919d'}/></g>})}</svg></div><div className="map-legend"><span><i className="legend-open"/> OPEN MARKET</span><span><i/> LOCKED MARKET</span></div></div>
        <div className="city-list">{data.cities.map(c=><article className={`city-card ${c.unlocked?'open':''}`} key={c.id}><div className="city-pin"><MapPin size={18}/></div><div className="city-main"><h3>{c.name}</h3><p>Demand {Number(c.demand).toFixed(2)} · Competition {Number(c.competition).toFixed(2)}</p><div className="city-demand"><span>MARKET MULTIPLIER</span><b>×{Number(c.order_multiplier).toFixed(2)}</b></div></div><div className="city-action">{c.unlocked?<button className={p.city===c.name?'active-city':''} disabled={p.city===c.name || busy} onClick={()=>act(`/api/cities/select/${c.id}`,{},'POST','Market selected')}>{p.city===c.name?'ACTIVE':'SELECT'}</button>:<button disabled={busy} onClick={()=>act('/api/cities/unlock',{city_id:c.id},'POST','New market unlocked')}>{money(c.unlock_cost)} TC <small>UNLOCK</small></button>}</div></article>)}</div>
      </>}

      {tab === 'PROFILE' && <>
        <div className="page-heading"><div><span className="eyebrow">CORPORATE ACCOUNT</span><h1>Company profile</h1><p>Business performance, activity and account settings.</p></div></div>
        <section className="profile-card"><div className="profile-mark"><Building2 size={25}/></div><div className="profile-details"><span>TRANSPORT COMPANY</span><h2>{p.username ? `@${p.username}` : `Company ${String(p.telegram_id).slice(-4)}`}</h2><small>Founded in New York · Operator ID {p.telegram_id}</small></div><div className="profile-level"><b>{p.company_level}</b><span>LEVEL</span></div></section>
        <div className="stats-grid profile-stats"><div className="stat-card"><span>TAXI COINS</span><b>{money(p.coins)}</b><small>In-game balance</small></div><div className="stat-card"><span>REPUTATION</span><b>{money(p.reputation)}</b><small>Company reputation</small></div><div className="stat-card"><span>COMPLETED RIDES</span><b>{money(data.total_orders)}</b><small>Lifetime total</small></div><div className="stat-card"><span>MARKETS OPEN</span><b>{data.unlocked_cities}</b><small>US cities</small></div></div>
        <section className="surface wallet-panel"><div className="wallet-heading"><div className="wallet-icon"><Wallet size={20}/></div><div><h3>External payments</h3><p>TON Connect, deposits and withdrawals are excluded from this game-only release.</p></div></div><div className="disabled-note"><ShieldCheck size={15}/> TAXI COINS are the only active balance in this version. No real-money operations are enabled.</div></section>
        <section className="surface referral-panel"><div className="wallet-heading"><div className="wallet-icon"><Users size={20}/></div><div><h3>Invite another operator</h3><p>Earn 250 TAXI COINS when an invited company completes its first 10 rides.</p></div></div><div className="referral-stats"><div><b>{referrals.invited}</b><span>INVITED</span></div><div><b>{referrals.qualified}</b><span>QUALIFIED</span></div></div><button className="button primary referral-copy" onClick={()=>{navigator.clipboard?.writeText(referrals.link).then(()=>setNotice('Referral link copied')).catch(()=>setNotice(referrals.link))}}><Gift size={15}/> COPY INVITE LINK</button><small className="wallet-state">No deposit is required. Rewards are granted only after genuine gameplay activity.</small></section>
        <section className="surface menu-panel"><button onClick={()=>loadHistory('orders')}><History size={17}/><span><b>Ride history</b><small>Review completed passenger orders</small></span><ChevronRight size={17}/></button><button onClick={()=>loadHistory('ledger')}><Coins size={17}/><span><b>Coin transactions</b><small>Credits, purchases and maintenance</small></span><ChevronRight size={17}/></button><button onClick={()=>setModal({kind:'leaderboard'})}><Trophy size={17}/><span><b>Company leaderboard</b><small>Compare your fleet with other operators</small></span><ChevronRight size={17}/></button><button onClick={()=>setModal({kind:'help'})}><CircleHelp size={17}/><span><b>How to play</b><small>Economy, repairs and progression</small></span><ChevronRight size={17}/></button></section>
        <div className="legal-note">TAXI COINS are virtual game currency and have no cash value. Vehicle income is a game mechanic and is not a financial return.</div>
      </>}
    </motion.section></AnimatePresence>

    <nav className="bottom-nav">{nav.map(item=>{const Icon=item.icon;return <button key={item.id} className={tab===item.id?'active':''} onClick={()=>{setTab(item.id);setModal(null)}}><Icon size={19}/><span>{item.label}</span></button>})}</nav>

    <AnimatePresence>{modal && <div className="modal-backdrop" onClick={()=>setModal(null)}><motion.div className="modal-sheet" initial={{y:30,opacity:0}} animate={{y:0,opacity:1}} exit={{y:25,opacity:0}} onClick={e=>e.stopPropagation()}>
      <div className="modal-head"><span>{modal.kind==='vehicle'?'VEHICLE DETAILS':modal.kind==='leaderboard'?'COMPANY RANKINGS':modal.kind==='history'?(historyType==='orders'?'RIDE HISTORY':'COIN TRANSACTIONS'):'GAME GUIDE'}</span><button onClick={()=>setModal(null)}><X size={18}/></button></div>
      {modal.kind==='vehicle' && <><img className="modal-car" src={modal.vehicle.catalog.image_url || fallbackImage}/><h2>{modal.vehicle.catalog.model}</h2><p className="modal-subtitle">{modal.vehicle.catalog.category} · Vehicle ID #{modal.vehicle.id}</p><div className="detail-grid"><div><span>CONDITION</span><b>{modal.vehicle.condition}%</b></div><div><span>LEVEL</span><b>{modal.vehicle.level}</b></div><div><span>DAILY GROSS*</span><b>{money(modal.vehicle.estimated_daily_gross)} TC</b></div><div><span>COMPLETED RIDES</span><b>{modal.vehicle.total_orders}</b></div></div><div className="modal-actions"><button className="button primary" disabled={busy || modal.vehicle.condition===100} onClick={()=>act(`/api/vehicles/repair/${modal.vehicle.id}`,{},'POST','Vehicle repaired')}> <Wrench size={15}/> REPAIR · {money(Math.max(10,(100-modal.vehicle.condition)*modal.vehicle.catalog.maintenance))} TC</button><button className="button secondary" disabled={busy} onClick={()=>act('/api/vehicles/upgrade',{vehicle_id:modal.vehicle.id},'POST','Vehicle upgraded')}>UPGRADE · {money(500*modal.vehicle.level)} TC</button><button className="button ghost danger-button" disabled={busy || modal.vehicle.catalog.price===0 || data.vehicles.length<=1} onClick={()=>{if(confirm('Sell this vehicle? The resale value is 35% of its original price, adjusted for condition.'))act(`/api/vehicles/sell/${modal.vehicle.id}`,{},'POST','Vehicle sold')}}>SELL VEHICLE</button></div><p className="fine-print">*Estimated gross income before operating costs. Actual results depend on city demand, vehicle condition and driver assignment.</p></>}
      {modal.kind==='leaderboard' && <div className="modal-list">{leaderboard.map(u=><div className="leader-row" key={u.rank}><b className="rank-number">{String(u.rank).padStart(2,'0')}</b><div className="leader-avatar"><Trophy size={15}/></div><div className="leader-name"><b>{u.username}</b><small>LEVEL {u.level} · {u.fleet} VEHICLES · {money(u.orders)} RIDES</small></div><strong>{money(u.reputation)} <small>REP</small></strong></div>)}</div>}
      {modal.kind==='history' && <div className="modal-list">{(historyType==='orders'?orders:ledger).length===0?<div className="empty-state"><History size={26}/><p>No records yet.</p></div>:(historyType==='orders'?orders:ledger).map((x:any)=><div className="history-item" key={x.id}><div><b>{x.city || x.reason || x.type}</b><small>{new Date(x.created_at).toLocaleString()}</small></div><strong className={(x.profit ?? x.amount)>=0?'positive':'negative'}>{x.profit!==undefined?`${x.profit>0?'+':''}${money(x.profit)} TC`:`${x.amount>0?'+':''}${money(x.amount)} TC`}</strong></div>)}</div>}
      {modal.kind==='help' && <div className="help-content"><h3>Build your fleet</h3><p>Buy vehicles in the Garage. Each car has its own order volume, fare and maintenance cost.</p><h3>Collect ride income</h3><p>Cars accumulate eligible rides over time, up to a 24-hour offline cap. Collect from the Overview screen.</p><h3>Maintain your vehicles</h3><p>Condition reduces the efficiency of your cars. Repair them before condition gets too low.</p><h3>Grow your company</h3><p>Every 20 completed rides increases your company level. Unlock cities to access different demand and fare multipliers.</p><h3>Hire drivers</h3><p>Drivers can be assigned to vehicles. An assigned driver increases order volume and receives a salary cost per ride.</p><h3>Daily assignments</h3><p>Complete daily objectives and claim TAXI COINS. Rewards reset each UTC day.</p><div className="disabled-note"><ShieldCheck size={15}/> TAXI COINS are virtual game points, not TON or cash.</div></div>}
    </motion.div></div>}</AnimatePresence>
    <footer className="app-footer">TAXI EMPIRE USA <span>·</span> OPERATE WITH PRECISION</footer>
  </main>;
}
