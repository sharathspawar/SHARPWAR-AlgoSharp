import { useEffect, useState } from 'react';
import clsx from 'clsx';
import { X, KeyRound, ShieldAlert } from 'lucide-react';
import { API_BASE } from '../lib/nse';

interface Field { group: string; type: 'str' | 'bool' | 'float'; secret: boolean; label: string; set: boolean; value?: string | number | boolean | null }
interface SettingsView {
  fields: Record<string, Field>;
  status: { angel_configured: boolean; angel_connected: boolean; angel_error: string | null; live_trading_enabled: boolean; env_file: string };
  live_confirmation_phrase: string;
}

const GROUPS: { id: string; title: string; help: React.ReactNode }[] = [
  { id: 'angel', title: 'Angel One SmartAPI: market data (free)',
    help: <>Enables intraday charts, live ticks and automatic paper trading. Get the keys at <a className="underline" href="https://smartapi.angelone.in" target="_blank" rel="noreferrer">smartapi.angelone.in</a>: create an app, then enable TOTP and copy the <b>text</b> secret.</> },
  { id: 'kite', title: 'Zerodha Kite Connect: orders (optional, paid)', help: <>Only needed for real orders. See docs/KITE_ORDERS.md.</> },
  { id: 'trading', title: 'Trading', help: <>Paper trading never places real orders.</> },
];

/** Admin settings: users enter their own credentials. Secrets are write-only (never shown back). */
const SettingsPanel = ({ onClose }: { onClose: () => void }) => {
  const [view, setView] = useState<SettingsView | null>(null);
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [confirm, setConfirm] = useState('');
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  const load = async () => {
    const r = await fetch(`${API_BASE}/api/v1/admin/settings`);
    if (!r.ok) {
      setMsg({ ok: false, text: (await r.json().catch(() => ({}))).detail ?? `HTTP ${r.status}` });
      return;
    }
    setView(await r.json());
  };
  useEffect(() => { void load(); }, []);

  const set = (k: string, v: string) => setDraft(d => ({ ...d, [k]: v }));

  const save = async () => {
    if (Object.keys(draft).length === 0) { onClose(); return; }
    setSaving(true);
    const r = await fetch(`${API_BASE}/api/v1/admin/settings`, {
      method: 'PUT', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ values: draft, confirm_live: confirm || null }),
    });
    setSaving(false);
    const body = await r.json().catch(() => ({}));
    if (!r.ok) { setMsg({ ok: false, text: body.detail ?? `HTTP ${r.status}` }); return; }
    setView(body); setDraft({}); setConfirm('');
    setMsg({ ok: true, text: 'Saved to your apex_terminal/.env and applied.' });
  };

  if (!view) {
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80">
        <div className="bg-surface-bg border border-border-dark rounded p-6 text-xs text-text-muted">{msg?.text ?? 'Loading settings…'}
          <button onClick={onClose} className="ml-4 underline">Close</button></div>
      </div>
    );
  }

  const f = view.fields;
  const liveOnDraft = draft.LIVE_TRADING_ENABLED === 'true';

  const input = (key: string) => {
    const field = f[key];
    const val = draft[key];
    if (field.type === 'bool') {
      const on = val !== undefined ? val === 'true' : Boolean(field.value);
      return (
        <button onClick={() => set(key, on ? 'false' : 'true')} aria-label={field.label}
          className={clsx('px-3 py-1 rounded border text-[11px] font-bold', on ? 'border-gain-green text-gain-green bg-gain-green/10' : 'border-border-dark text-text-muted')}>
          {on ? 'ON' : 'OFF'}
        </button>
      );
    }
    return (
      <input
        type={field.secret ? 'password' : 'text'} autoComplete="off" spellCheck={false}
        value={val ?? (field.secret ? '' : (field.value ?? '').toString())}
        placeholder={field.secret ? (field.set ? '•••••••• set: leave blank to keep' : 'not set') : ''}
        onChange={e => set(key, e.target.value)}
        className="w-72 bg-primary-bg border border-border-dark rounded px-2 py-1 text-xs text-text-primary outline-none focus:border-accent-amber font-number"
      />
    );
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-6 bg-black/80 backdrop-blur-sm">
      <div className="w-full max-w-2xl max-h-full overflow-y-auto bg-surface-bg border border-border-dark rounded shadow-2xl">
        <div className="h-12 bg-elevated-bg border-b border-border-dark flex items-center justify-between px-4 sticky top-0">
          <h2 className="font-bold flex items-center gap-2"><KeyRound size={16} className="text-accent-amber" /> SETTINGS</h2>
          <button onClick={onClose} aria-label="Close settings" className="p-1 hover:bg-white/10 rounded"><X size={18} /></button>
        </div>

        <div className="p-4 space-y-5 text-xs">
          <div className="text-[11px] text-text-muted">
            Your keys stay on this computer, in <span className="font-number">{view.status.env_file}</span>. They are never shown back here and never committed.
            Angel One: <b className={view.status.angel_connected ? 'text-gain-green' : 'text-text-secondary'}>
              {view.status.angel_connected ? 'connected' : view.status.angel_configured ? 'not connected' : 'not set up'}</b>
            {view.status.angel_error && <span className="text-loss-red">: {view.status.angel_error}</span>}
          </div>

          {GROUPS.map(g => (
            <section key={g.id} className="space-y-2">
              <h3 className="font-bold text-text-primary">{g.title}</h3>
              <p className="text-[11px] text-text-muted">{g.help}</p>
              {Object.entries(f).filter(([, v]) => v.group === g.id).map(([k, v]) => (
                <div key={k} className="flex items-center justify-between gap-4">
                  <label className="text-text-secondary">{v.label}</label>{input(k)}
                </div>
              ))}
            </section>
          ))}

          <section className="space-y-2 border border-loss-red/40 rounded p-3">
            <h3 className="font-bold text-loss-red flex items-center gap-2"><ShieldAlert size={14} /> Danger zone: real orders</h3>
            <p className="text-[11px] text-text-muted">
              Off by default. When on, stop-loss exits and the kill switch send <b>real orders</b> through Kite.
              Requires a registered static IP and SEBI's retail-algo rules (docs/KITE_ORDERS.md). You are responsible for every order.
            </p>
            <div className="flex items-center justify-between"><label className="text-text-secondary">{f.LIVE_TRADING_ENABLED.label}</label>{input('LIVE_TRADING_ENABLED')}</div>
            {liveOnDraft && !view.status.live_trading_enabled && (
              <div className="space-y-1">
                <label className="text-[11px] text-text-muted">Type <b className="text-text-primary">{view.live_confirmation_phrase}</b> to confirm</label>
                <input value={confirm} onChange={e => setConfirm(e.target.value)}
                  className="w-full bg-primary-bg border border-loss-red/60 rounded px-2 py-1 text-xs outline-none" />
              </div>
            )}
          </section>

          {msg && <div role="status" className={msg.ok ? 'text-gain-green' : 'text-loss-red'}>{msg.text}</div>}
          <div className="flex justify-end gap-2">
            <button onClick={onClose} className="px-3 py-1.5 rounded border border-border-dark text-text-secondary">Cancel</button>
            <button onClick={save} disabled={saving || (liveOnDraft && confirm !== view.live_confirmation_phrase && !view.status.live_trading_enabled)}
              className="px-3 py-1.5 rounded bg-accent-amber text-black font-bold disabled:opacity-40">Save</button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default SettingsPanel;
