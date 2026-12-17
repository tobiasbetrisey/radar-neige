// Radar neige – widget météo pour iPhone (app Scriptable, gratuite).
// Installation : dans Scriptable, + , coller ce texte, nommer le script « Radar neige ».
// Puis ajouter un widget Scriptable (écran d'accueil ou écran verrouillé), le toucher longuement,
// « Modifier le widget » : Script = Radar neige, Paramètre = une station (Anzère, Ovronnaz, Verbier…)
// ou son sommet (Maimbré…). Sans paramètre : la station la plus proche de ta position.
// Tailles : petit (3 jours), moyen (5 jours), grand (7 jours), écran verrouillé (rectangle : 3 jours,
// rond : demain, ligne : demain). Toucher le widget ouvre la fiche de la station.

const SITE = 'https://tobiasbetrisey.github.io/radar-neige/'
const TZ = 'Europe/Zurich'

// ---------------------------------------------------------------- données (sans Scriptable, testable)
function norm(t) {
  return String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()
}
function km(a, b, c, d) {
  const r = Math.PI / 180, x = (d - b) * r * Math.cos((a + c) / 2 * r), y = (c - a) * r
  return 6371 * Math.sqrt(x * x + y * y)
}
// station : nom, identifiant ou nom d'un de ses points de prévision ; sinon la plus proche
function pick(j, param, loc) {
  const R = j.r || []
  const q = norm(param)
  if (q) {
    const keys = s => [s.n, s.s.replace(/-/g, ' ')].concat(s.pt || []).map(norm)
    const hit = R.find(s => keys(s).some(k => k === q)) ||
      R.find(s => keys(s).some(k => k.startsWith(q))) ||
      R.find(s => keys(s).some(k => k.includes(q)))
    if (hit) return hit
  }
  if (loc) {
    let best = null, bd = 1e9
    R.forEach(s => { if (s.ll) { const d = km(loc.latitude, loc.longitude, s.ll[0], s.ll[1]); if (d < bd) { bd = d; best = s } } })
    if (best) return best
  }
  return null
}
function zDay(t) { return t.toLocaleDateString('en-CA', { timeZone: TZ }) }
function zHour(t) { return Number(t.toLocaleString('en-GB', { timeZone: TZ, hour: '2-digit', hour12: false })) % 24 }
// jours à venir, comme les cartes de favoris de la page : jour 6 h–18 h, nuit 18 h–6 h
function days(j, st, now) {
  const t0 = zDay(now), yd = zDay(new Date(now.getTime() - 864e5)), hr = zHour(now), map = {}, out = []
  ;(j.per || []).forEach((k, i) => {
    const x = st.p[i]
    if (!x) return
    const day = k.slice(0, 10), night = k.charAt(10) === 'N'
    if (day < t0 && !(night && day === yd && hr < 6)) return
    if (day === t0 && !night && hr >= 18) return
    const p = { st: x[0] || 0, lo: x[1] || 0, hi: x[2] || 0, rr: x[3] || 0, tn: x[4], tx: x[5], cl: x[6], g: x[7] || 0, night: night }
    p.k = p.st >= 0.5 ? 'snow' : p.rr >= 0.5 ? 'rain' : 'dry'
    if (!map[day]) { map[day] = { day: day, J: null, N: null }; out.push(map[day]) }
    map[day][night ? 'N' : 'J'] = p
  })
  out.forEach(d => {
    const a = [d.J, d.N].filter(Boolean)
    d.st = a.reduce((s, p) => s + p.st, 0); d.lo = a.reduce((s, p) => s + p.lo, 0); d.hi = a.reduce((s, p) => s + p.hi, 0)
    d.rr = a.reduce((s, p) => s + (p.k === 'rain' ? p.rr : 0), 0)
    d.g = Math.max(0, ...a.map(p => p.g))
    d.tx = d.J && d.J.tx != null ? d.J.tx : null
    d.tn = d.N && d.N.tn != null ? d.N.tn : null
    d.ico = ico(d.J || d.N)
    d.icoN = d.N ? ico(d.N) : null
    d.lab = d.day === t0 ? 'Auj.' : cap(new Date(d.day + 'T12:00:00Z').toLocaleDateString('fr-CH', { timeZone: TZ, weekday: 'short' }).replace('.', ''))
  })
  return out
}
function ico(p) {
  if (p.k === 'snow') return 'snow'
  if (p.k === 'rain') return 'rain'
  const c = p.cl
  if (c == null) return p.night ? 'moon' : 'sun'
  return c >= 75 ? 'cloud' : c >= 35 ? (p.night ? 'cloud' : 'part') : (p.night ? 'moon' : 'sun')
}
function cap(t) { return t.charAt(0).toUpperCase() + t.slice(1) }
function sg(v) { if (v == null) return '–'; const r = Math.round(v); return (r < 0 ? '−' + (-r) : String(r)) + '°' }
function snowTxt(d, range) {
  if (d.st >= 0.5) return Math.max(1, Math.round(d.st)) + ' cm' + (range && d.hi >= d.lo + 2 ? '  ' + Math.round(d.lo) + '–' + Math.round(d.hi) : '')
  if (d.rr >= 0.5) return 'pluie'
  if (d.hi >= 1) return '0–' + Math.round(d.hi)
  return '–'
}
function runTxt(run) { return run && run.length >= 12 ? run.slice(6, 8) + '.' + run.slice(4, 6) + ' ' + run.slice(8, 10) + ' h' : '' }

if (typeof module !== 'undefined' && typeof ListWidget === 'undefined') module.exports = { pick, days, snowTxt, sg, norm }

// ---------------------------------------------------------------- widget (Scriptable)
const SYM = { snow: 'cloud.snow.fill', rain: 'cloud.rain.fill', cloud: 'cloud.fill', part: 'cloud.sun.fill', sun: 'sun.max.fill', moon: 'moon.stars.fill' }

async function load() {
  const fm = FileManager.local(), path = fm.joinPath(fm.cacheDirectory(), 'radar-neige-widget.json')
  try {
    const r = new Request(SITE + 'widget.json')
    r.timeoutInterval = 20
    const j = await r.loadJSON()
    if (j && j.r && j.r.length) { fm.writeString(path, JSON.stringify(j)); return j }
  } catch (e) { }
  try { if (fm.fileExists(path)) return JSON.parse(fm.readString(path)) } catch (e) { }
  return null
}
async function where() {
  try {
    Location.setAccuracyToThreeKilometers()
    return await Promise.race([Location.current(), new Promise(r => Timer.schedule(6000, false, () => r(null)))])
  } catch (e) { return null }
}

async function main() {
  const fam = config.widgetFamily || 'medium'
  const param = (args.widgetParameter || '').trim()
  const j = await load()
  const loc = j && !param ? await where() : null
  const st = j ? pick(j, param, loc) : null
  const D = st ? days(j, st, new Date()) : []
  const w = new ListWidget()
  w.refreshAfterDate = new Date(Date.now() + 45 * 60 * 1000)
  const acc = fam.indexOf('accessory') === 0
  const INK = acc ? Color.white() : Color.dynamic(new Color('#14202b'), new Color('#e7edf2'))
  const MUTED = acc ? new Color('#ffffff', 0.75) : Color.dynamic(new Color('#5b6772'), new Color('#9aa7b2'))
  const SNOW = acc ? Color.white() : Color.dynamic(new Color('#0b6ea3'), new Color('#5ab9e8'))
  const TINT = { snow: SNOW, rain: Color.dynamic(new Color('#1f8a8a'), new Color('#5cc8c8')), cloud: MUTED, part: Color.dynamic(new Color('#d79a00'), new Color('#f2c14e')), sun: Color.dynamic(new Color('#e0a100'), new Color('#f5c842')), moon: MUTED }
  if (!acc) {
    w.backgroundColor = Color.dynamic(new Color('#ffffff'), new Color('#151b22'))
    w.setPadding(14, 14, 14, 14)
  }
  if (st) w.url = SITE + '#st-' + st.s

  const text = (s, t, f, c, lim) => { const x = s.addText(t); x.font = f; x.textColor = c || INK; x.lineLimit = lim || 1; x.minimumScaleFactor = 0.7; return x }
  const sym = (s, k, size, color) => {
    const sf = SFSymbol.named(SYM[k] || 'cloud.fill'); sf.applyFont(Font.systemFont(size))
    const im = s.addImage(sf.image); im.imageSize = new Size(size + 2, size + 2); im.tintColor = color || (acc ? Color.white() : TINT[k]); return im
  }
  const F = (wt, n) => wt === 'b' ? Font.boldRoundedSystemFont(n) : wt === 's' ? Font.semiboldRoundedSystemFont(n) : wt === 'm' ? Font.mediumRoundedSystemFont(n) : Font.regularRoundedSystemFont(n)

  if (!j || !st || !D.length) {
    const msg = !j ? 'Radar neige : données indisponibles' : !st ? (param ? 'Station introuvable : ' + param : 'Indique une station dans le paramètre du widget') : 'Pas de prévision'
    text(w, msg, F('s', acc ? 12 : 14), INK, 3)
    Script.setWidget(w); Script.complete(); return
  }

  if (fam === 'accessoryInline') {
    const d = D.find(x => x.lab !== 'Auj.') || D[0]
    const s = w.addStack(); sym(s, d.ico, 12)
    text(s, ' ' + st.n + ' ' + d.lab.toLowerCase() + ' ' + sg(d.tx != null ? d.tx : d.tn) + (d.st >= 0.5 ? ' · ' + Math.round(d.st) + ' cm' : ''), F('m', 12))
  } else if (fam === 'accessoryCircular') {
    const d = D.find(x => x.lab !== 'Auj.') || D[0]
    w.addAccessoryWidgetBackground = true
    const s = w.addStack(); s.layoutVertically(); s.centerAlignContent()
    const r1 = s.addStack(); r1.addSpacer(); text(r1, d.lab, F('s', 10), MUTED); r1.addSpacer()
    const r2 = s.addStack(); r2.addSpacer(); sym(r2, d.ico, 16); r2.addSpacer()
    const r3 = s.addStack(); r3.addSpacer(); text(r3, d.st >= 0.5 ? Math.round(d.st) + 'cm' : sg(d.tx != null ? d.tx : d.tn), F('b', 12)); r3.addSpacer()
  } else if (fam === 'accessoryRectangular') {
    const h = w.addStack(); text(h, st.n + ' · ' + st.a + ' m', F('b', 12))
    D.slice(0, 3).forEach(d => {
      const r = w.addStack(); r.centerAlignContent(); r.spacing = 4
      const a = r.addStack(); a.size = new Size(30, 0); text(a, d.lab, F('s', 11.5))
      sym(r, d.ico, 11)
      const b = r.addStack(); b.size = new Size(54, 0); text(b, sg(d.tx) + '/' + sg(d.tn), F('m', 11.5))
      text(r, snowTxt(d, false), F('b', 11.5))
    })
  } else {
    // ecran d'accueil : en-tete puis jours en lignes (petit, grand) ou en colonnes (moyen)
    const n = fam === 'small' ? 3 : fam === 'medium' ? 5 : 7
    const L = D.slice(0, n)
    const hd = w.addStack(); hd.centerAlignContent()
    const ht = hd.addStack(); ht.layoutVertically()
    text(ht, st.n, F('b', fam === 'small' ? 15 : 17))
    text(ht, st.a + ' m' + (fam === 'small' ? '' : ' · MétéoSuisse ' + runTxt(j.run)), F('m', 11), MUTED)
    hd.addSpacer()
    if (fam !== 'small') {
      const tot = L.reduce((s, d) => s + d.st, 0)
      const tb = hd.addStack(); tb.layoutVertically()
      const t1 = tb.addStack(); t1.addSpacer(); text(t1, (tot >= 0.5 ? '+' : '') + Math.round(tot) + ' cm', F('b', 17), SNOW)
      const t2 = tb.addStack(); t2.addSpacer(); text(t2, 'en ' + L.length + ' jours', F('m', 11), MUTED)
    }
    w.addSpacer()
    const GM = Math.max(8, ...L.map(d => d.st))
    if (fam === 'medium') {
      const row = w.addStack(); row.spacing = 2
      L.forEach((d, i) => {
        const c = row.addStack(); c.layoutVertically()
        const line = (fn) => { const z = c.addStack(); z.addSpacer(); fn(z); z.addSpacer() }
        line(z => text(z, d.lab, F('s', 12), MUTED))
        c.addSpacer(4)
        line(z => sym(z, d.ico, 20))
        c.addSpacer(4)
        line(z => text(z, sg(d.tx), F('b', 14)))
        line(z => text(z, sg(d.tn), F('m', 12), MUTED))
        c.addSpacer(3)
        line(z => text(z, d.st >= 0.5 ? Math.round(d.st) + ' cm' : snowTxt(d, false), F('b', 12), d.st >= 0.5 ? SNOW : MUTED))
        if (i < L.length - 1) row.addSpacer()
      })
    } else {
      L.forEach((d, i) => {
        const r = w.addStack(); r.centerAlignContent(); r.spacing = 6
        const a = r.addStack(); a.size = new Size(fam === 'small' ? 34 : 44, 0); text(a, d.lab, F('s', 13))
        sym(r, d.ico, 14)
        if (fam !== 'small') sym(r, d.icoN || d.ico, 14, MUTED)
        const b = r.addStack(); b.size = new Size(fam === 'small' ? 58 : 70, 0); text(b, sg(d.tx) + ' / ' + sg(d.tn), F('m', 13))
        if (fam !== 'small') {
          const bar = r.addStack(); bar.size = new Size(70, 6); bar.cornerRadius = 3; bar.backgroundColor = Color.dynamic(new Color('#e3e8ed'), new Color('#232d38'))
          if (d.st >= 0.5) { const f = bar.addStack(); f.size = new Size(Math.max(5, Math.round(70 * Math.min(1, d.st / GM))), 6); f.cornerRadius = 3; f.backgroundColor = SNOW; bar.addSpacer() }
        }
        r.addSpacer()
        text(r, snowTxt(d, fam !== 'small'), F('b', 13), d.st >= 0.5 ? SNOW : MUTED)
        if (i < L.length - 1) w.addSpacer(fam === 'small' ? 4 : 6)
      })
    }
    w.addSpacer()
  }
  if (config.runsInWidget) Script.setWidget(w)
  else if (fam === 'small') await w.presentSmall()
  else if (fam === 'large') await w.presentLarge()
  else await w.presentMedium()
  Script.complete()
}

if (typeof ListWidget !== 'undefined') await main()
