"""Fetch one day of matches from ESPN's public API and build Flair's data file.

Usage: python3 flair_data.py 2026-12-02  ->  prototype/data/2026-12-02.json

For each match: DraftKings odds, form (last 5), standings, season stats, head-to-head,
injuries (NBA/NHL), goalies (NHL), preview line, and two match models:
  mk  = model fitted to the bookmaker's odds (what the market thinks)
  fl  = Flair's model: market model nudged (15 %) toward a team-stats model
foot / nhl: expected goals per team (Poisson); nba: expected home margin and total points.
"""
import json, sys, math, pathlib, urllib.request, concurrent.futures as cf
import numpy as np

API = 'https://site.api.espn.com/apis/site/v2/sports'
SOCCER = {
    'eng.1': 'Premier League', 'eng.2': 'Championship', 'eng.3': 'League One', 'eng.4': 'League Two',
    'eng.fa': 'FA Cup', 'eng.league_cup': 'Coupe de la Ligue anglaise',
    'ger.1': 'Bundesliga', 'ger.2': '2. Bundesliga', 'ger.dfb_pokal': "Coupe d'Allemagne",
    'esp.1': 'LaLiga', 'esp.2': 'LaLiga 2', 'esp.copa_del_rey': 'Coupe du Roi',
    'ita.1': 'Serie A', 'ita.2': 'Serie B', 'ita.coppa_italia': "Coupe d'Italie",
    'fra.1': 'Ligue 1', 'fra.2': 'Ligue 2', 'fra.coupe_de_france': 'Coupe de France',
    'ned.1': 'Eredivisie', 'por.1': 'Liga Portugal', 'sui.1': 'Super League', 'sco.1': 'Premiership écossaise',
    'bel.1': 'Pro League', 'tur.1': 'Süper Lig', 'aut.1': 'Bundesliga autrichienne',
    'uefa.champions': 'Ligue des champions', 'uefa.europa': 'Ligue Europa', 'uefa.europa.conf': 'Ligue Conférence',
}
OTHER = {'basketball/nba': ('nba', 'NBA'), 'hockey/nhl': ('nhl', 'NHL')}
TR_STATUS = {'Out': 'Absent', 'Day-To-Day': 'Incertain', 'Questionable': 'Incertain', 'Doubtful': 'Peu probable',
             'Probable': 'Probable', 'Injured Reserve': 'Absent (liste des blessés)', 'Suspension': 'Suspendu'}


def get(url):
    with urllib.request.urlopen(url, timeout=40) as r:
        return json.load(r)


def dec(am):
    am = float(am)
    return 1 + am / 100 if am > 0 else 1 + 100 / abs(am)


# ---------- match models ----------
G = np.arange(12)
FACT = np.array([math.factorial(int(k)) for k in G], float)


def pois(l):
    return np.exp(-l) * l ** G / FACT


def foot_probs(x, y, line):
    m = np.outer(pois(x), pois(y))
    i, j = np.indices(m.shape)
    return m[i > j].sum(), m[i == j].sum(), m[i < j].sum(), m[(i + j) > line].sum()


def nhl_probs(x, y, line):
    m = np.outer(pois(x), pois(y))
    i, j = np.indices(m.shape)
    tie = m[i == j].sum()
    ph = x / (x + y)
    pH = m[i > j].sum() + tie * ph
    over = m[(i + j) > line].sum() + m[(i == j) & ((i + j + 1) > line) & ((i + j) <= line)].sum()
    return pH, over


def fit_foot(pH, pD, pA, pO, line):
    best = None
    for x in np.arange(.2, 4.01, .05):
        for y in np.arange(.15, 3.51, .05):
            h, d, a, o = foot_probs(x, y, line)
            e = (h - pH) ** 2 + (a - pA) ** 2 + .7 * (o - pO) ** 2
            if best is None or e < best[0]:
                best = (e, x, y)
    _, x0, y0 = best
    for x in np.arange(x0 - .05, x0 + .051, .01):
        for y in np.arange(max(.05, y0 - .05), y0 + .051, .01):
            h, d, a, o = foot_probs(x, y, line)
            e = (h - pH) ** 2 + (a - pA) ** 2 + .7 * (o - pO) ** 2
            if e < best[0]:
                best = (e, x, y)
    return round(best[1], 3), round(best[2], 3)


def fit_nhl(pH, pO, line):
    best = None
    for x in np.arange(1.5, 4.6, .05):
        for y in np.arange(1.5, 4.6, .05):
            h, o = nhl_probs(x, y, line)
            e = (h - pH) ** 2 + (o - pO) ** 2
            if best is None or e < best[0]:
                best = (e, x, y)
    return round(best[1], 3), round(best[2], 3)


def novig(*odds):
    inv = [1 / o for o in odds]
    s = sum(inv)
    return [v / s for v in inv]


# ---------- data extraction ----------
def stat(lst, name):
    for s in lst or []:
        if s.get('name') == name:
            try:
                return float(str(s.get('displayValue', s.get('value'))).replace('+', ''))
            except ValueError:
                return None
    return None


def team_block(c):
    t = c['team']
    return {'id': t['id'], 'n': t.get('shortDisplayName') or t['displayName'], 'full': t['displayName'], 'ab': t.get('abbreviation', '')[:4],
            'c': '#' + (t.get('color') or '5b6b8c'), 'rec': (c.get('records') or [{}])[0].get('summary', ''),
            'recs': {r.get('type'): r.get('summary') for r in c.get('records') or []}, 'form': c.get('form', '')}


def parse_summary(sp, s, home_id, away_id):
    out = {}
    # odds
    pc = (s.get('pickcenter') or s.get('odds') or [None])[0]
    if pc:
        o = {'prov': (pc.get('provider') or {}).get('name', '')}
        ml = pc.get('moneyline') or {}
        def mlv(side):
            try:
                return float(ml[side]['close']['odds'])
            except Exception:
                v = (pc.get(side + 'TeamOdds') or {}).get('moneyLine')
                return float(v) if v is not None else None
        o['mlH'], o['mlA'] = mlv('home'), mlv('away')
        dr = (ml.get('draw') or {}).get('close', {}).get('odds') or (pc.get('drawOdds') or {}).get('moneyLine')
        o['mlD'] = float(dr) if dr is not None else None
        o['tot'] = pc.get('overUnder')
        o['ov'], o['un'] = pc.get('overOdds'), pc.get('underOdds')
        o['spr'] = pc.get('spread')
        o['sprH'] = (pc.get('homeTeamOdds') or {}).get('spreadOdds')
        o['sprA'] = (pc.get('awayTeamOdds') or {}).get('spreadOdds')
        try:
            o['mlH0'] = float(ml['home']['open']['odds']); o['mlA0'] = float(ml['away']['open']['odds'])
        except Exception:
            pass
        out['odds'] = o
    # last five
    lf = {}
    for t in s.get('lastFiveGames') or []:
        side = 'h' if t['team']['id'] == home_id else 'a'
        ev = []
        tid = t['team']['id']
        for e in t.get('events', [])[:5]:
            try:
                hs, as_ = int(e.get('homeTeamScore')), int(e.get('awayTeamScore'))
                gf, ga = (hs, as_) if e.get('homeTeamId') == tid else (as_, hs)
            except (TypeError, ValueError):
                gf = ga = None
            ev.append({'r': {'W': 'V', 'D': 'N', 'L': 'D', 'T': 'N'}.get(e.get('gameResult'), '?'), 's': e.get('score', ''), 'gf': gf, 'ga': ga,
                       'vs': (e.get('opponent') or {}).get('displayName', ''), 'oid': (e.get('opponent') or {}).get('id'), 'at': e.get('atVs', ''),
                       'd': (e.get('gameDate') or '')[:10], 'comp': e.get('competitionName') or ''})
        lf[side] = ev
    out['last5'] = lf
    # standings
    std = {}
    for g in (s.get('standings') or {}).get('groups', []):
        ents = (g.get('standings') or {}).get('entries', [])
        for e in ents:
            if e.get('id') in (home_id, away_id):
                st = {x['name']: x.get('displayValue') for x in e.get('stats', [])}
                std['h' if e['id'] == home_id else 'a'] = {'rank': st.get('rank') or str(ents.index(e) + 1), 'pts': st.get('points'), 'gp': st.get('gamesPlayed'),
                                                          'rec': st.get('overall'), 'diff': st.get('pointDifferential'), 'n': len(ents),
                                                          'grp': g.get('header') or (s.get('standings') or {}).get('header', '')}
    out['std'] = std
    # season stats
    bs = {}
    for t in (s.get('boxscore') or {}).get('teams', []):
        side = 'h' if t['team']['id'] == home_id else 'a'
        bs[side] = {x['name']: x.get('displayValue') for x in t.get('statistics', [])}
    out['stats'] = bs
    # head to head
    h2h = []
    for ser in s.get('seasonseries') or []:
        for e in ser.get('events', []):
            if e.get('status') != 'post' and (e.get('statusType') or {}).get('state') != 'post':
                continue
            cs = e.get('competitors', [])
            if len(cs) < 2:
                continue
            hh = [c for c in cs if c.get('homeAway') == 'home'][0]
            aa = [c for c in cs if c.get('homeAway') == 'away'][0]
            h2h.append({'d': (e.get('date') or '')[:10], 'h': hh['team'].get('displayName'), 'a': aa['team'].get('displayName'), 'hid': hh['team'].get('id'),
                        'sh': hh.get('score'), 'sa': aa.get('score'), 'comp': ser.get('title', '')})
    out['h2h'] = h2h[:8]
    # injuries
    inj = {}
    for t in s.get('injuries') or []:
        side = 'h' if t['team']['id'] == home_id else 'a'
        lst = []
        for i in t.get('injuries', []):
            a = i.get('athlete') or {}
            st = i.get('status', '')
            det = (i.get('details') or {})
            lst.append({'n': a.get('displayName', ''), 'pos': (a.get('position') or {}).get('abbreviation', ''),
                        'st': TR_STATUS.get(st, st), 'why': det.get('type', '') or (i.get('type') or {}).get('description', '')})
        inj[side] = lst
    out['inj'] = inj
    # leaders (top scorers) to know if a key player is out
    lead = {}
    for t in s.get('leaders') or []:
        side = 'h' if (t.get('team') or {}).get('id') == home_id else 'a'
        names = []
        for cat in t.get('leaders', [])[:3]:
            for l in cat.get('leaders', [])[:1]:
                names.append({'n': (l.get('athlete') or {}).get('displayName', ''), 'cat': cat.get('displayName', ''), 'v': l.get('displayValue', '')})
        lead[side] = names
    out['lead'] = lead
    # goalies (NHL)
    gl = {}
    for side, key in (('h', 'homeTeam'), ('a', 'awayTeam')):
        g = (s.get('goalies') or {}).get(key) or {}
        if g.get('athletes'):
            ath = g['athletes'][0]
            gs = {x.get('abbreviation'): x.get('displayValue') for x in ath.get('statistics') or []}
            gl[side] = ath.get('displayName')
            gl[side + 's'] = {'gaa': gs.get('GAA'), 'sv': gs.get('SV%'), 'gp': gs.get('GP'), 'w': gs.get('WINS')}
    out['goalies'] = gl
    # preview, predictor
    art = s.get('article') or {}
    if art.get('type') == 'Preview':
        out['preview'] = {'title': art.get('headline', ''), 'desc': art.get('description', '')}
    pr = s.get('predictor') or {}
    if pr.get('homeTeam'):
        try:
            out['espn'] = {'h': float(pr['homeTeam'].get('gameProjection')), 'a': float(pr['awayTeam'].get('gameProjection'))}
        except Exception:
            pass
    return out


def models(sp, m):
    o = m.get('odds') or {}
    mk = None
    note = []
    try:
        if sp == 'foot' and o.get('mlH') is not None and o.get('mlD') is not None and o.get('mlA') is not None and o.get('tot'):
            pH, pD, pA = novig(dec(o['mlH']), dec(o['mlD']), dec(o['mlA']))
            pO = novig(dec(o['ov']), dec(o['un']))[0] if o.get('ov') and o.get('un') else .5
            mk = list(fit_foot(pH, pD, pA, pO, float(o['tot'])))
        elif sp == 'nhl' and o.get('mlH') is not None and o.get('mlA') is not None and o.get('tot'):
            pH = novig(dec(o['mlH']), dec(o['mlA']))[0]
            pO = novig(dec(o['ov']), dec(o['un']))[0] if o.get('ov') and o.get('un') else .5
            mk = list(fit_nhl(pH, pO, float(o['tot'])))
        elif sp == 'nba' and o.get('spr') is not None and o.get('tot'):
            mk = [round(-float(o['spr']), 2), float(o['tot'])]
    except Exception as e:
        note.append('modèle marché indisponible')
    # team-stats model
    st = m.get('stats') or {}
    sh, sa = st.get('h') or {}, st.get('a') or {}
    std = m.get('std') or {}
    stm = None
    try:
        if sp == 'foot':
            def pg(side, key):
                s = (sh if side == 'h' else sa).get(key)
                gp = (std.get(side) or {}).get('gp')
                return float(s) / float(gp) if s and gp and float(gp) > 0 else None
            gfh, gah, gfa, gaa = pg('h', 'totalGoals'), pg('h', 'goalsConceded'), pg('a', 'totalGoals'), pg('a', 'goalsConceded')
            tb = m.get('tbl') or {}
            if tb.get('h') and tb.get('a') and tb['h']['gp'] and tb['a']['gp']:
                gfh, gah = tb['h']['gf'] / tb['h']['gp'], tb['h']['ga'] / tb['h']['gp']
                gfa, gaa = tb['a']['gf'] / tb['a']['gp'], tb['a']['ga'] / tb['a']['gp']
            if None not in (gfh, gah, gfa, gaa):
                stm = [round(.5 * (gfh + gaa) * 1.1, 3), round(.5 * (gfa + gah) * .9, 3)]
        elif sp == 'nhl':
            gfh, gah, gfa, gaa = (float(x) if x else None for x in (sh.get('avgGoals'), sh.get('avgGoalsAgainst'), sa.get('avgGoals'), sa.get('avgGoalsAgainst')))
            if None not in (gfh, gah, gfa, gaa):
                stm = [round(.5 * (gfh + gaa) * 1.04, 3), round(.5 * (gfa + gah) * .96, 3)]
        elif sp == 'nba':
            ph, oh, pa, oa = (float(x) if x else None for x in (sh.get('avgPoints'), sh.get('avgPointsAgainst'), sa.get('avgPoints'), sa.get('avgPointsAgainst')))
            if None not in (ph, oh, pa, oa):
                stm = [round(((ph - oh) - (pa - oa)) / 2 + 2.5, 2), round((ph + oa + pa + oh) / 2, 1)]
    except Exception:
        pass
    if mk is None and stm is None:
        return None, None, None
    if mk is None:
        return None, stm, stm
    if stm is None:
        return mk, None, mk
    # Flair = market nudged toward team stats, with a cap: on 1 Dec the picks that strayed from the market lost
    cap = {'foot': (.15, .15), 'nhl': (.12, .12), 'nba': (1.5, 3.0)}[sp]
    fl = [round(a + max(-c, min(c, .15 * (b - a))), 3) for a, b, c in zip(mk, stm, cap)]
    return mk, stm, fl


def fetch_day(date):
    d8 = date.replace('-', '')
    jobs = [('soccer/' + lg, 'foot', SOCCER[lg], lg) for lg in SOCCER] + [(k, v[0], v[1], v[0]) for k, v in OTHER.items()]
    def sb(job):
        path, sp, comp, lg = job
        try:
            return job, get(f'{API}/{path}/scoreboard?dates={d8}').get('events', [])
        except Exception:
            return job, []
    # league tables (goals for / against) for every soccer league, to read cup teams too
    tables = {}
    def tb(lg):
        try:
            d = get(f'https://site.api.espn.com/apis/v2/sports/soccer/{lg}/standings')
        except Exception:
            return
        for ch in d.get('children') or [d]:
            ents = (ch.get('standings') or {}).get('entries', [])
            for e in ents:
                st = {x['name']: x.get('displayValue') for x in e.get('stats', [])}
                try:
                    tables['foot:' + e['team']['id']] = {'lg': SOCCER[lg], 'code': lg, 'rank': st.get('rank'), 'gp': int(st.get('gamesPlayed') or 0), 'gf': int(st.get('pointsFor') or 0),
                                               'ga': int(st.get('pointsAgainst') or 0), 'pts': st.get('points'), 'rec': st.get('overall'), 'n': len(ents), 'name': e['team'].get('displayName')}
                except ValueError:
                    pass
    with cf.ThreadPoolExecutor(8) as ex:
        list(ex.map(tb, [lg for lg in SOCCER if not any(k in lg for k in ('pokal', 'copa', 'coppa', 'coupe', '.fa', 'league_cup', 'uefa'))]))
    # NBA / NHL tables
    for path, (sp, nm) in OTHER.items():
        try:
            d = get(f'https://site.api.espn.com/apis/v2/sports/{path}/standings')
        except Exception:
            continue
        ents = [e for ch in d.get('children', []) for e in (ch.get('standings') or {}).get('entries', [])]
        rows = []
        for e in ents:
            st = {x['name']: x.get('displayValue') for x in e.get('stats', [])}
            try:
                if sp == 'nba':
                    gp = int(st['wins']) + int(st['losses']); r = float(st['differential']); key = float(st['winPercent'])
                    gf, ga = float(st['avgPointsFor']), float(st['avgPointsAgainst'])
                else:
                    gp = int(st['gamesPlayed']); r = float(st['pointDifferential']) / max(1, gp); key = float(st['points']) / max(1, gp)
                    gf, ga = float(st['pointsFor']) / max(1, gp), float(st['pointsAgainst']) / max(1, gp)
                rows.append((key, e['team']['id'], {'lg': nm, 'code': sp, 'gp': gp, 'r': round(r, 2), 'gfpg': round(gf, 2), 'gapg': round(ga, 2), 'rec': st.get('overall'),
                                                    'home': st.get('Home'), 'road': st.get('Road'), 'l10': st.get('Last Ten Games'), 'streak': st.get('streak'), 'name': e['team'].get('displayName')}))
            except (KeyError, ValueError):
                pass
        rows.sort(key=lambda x: -x[0])
        for i, (_, tid, row) in enumerate(rows):
            row['rank'] = str(i + 1); row['n'] = len(rows); tables[sp + ':' + tid] = row
    # ratings: goal (or point) difference per match, corrected for the division level
    TIER = {'eng.1': 0, 'esp.1': 0, 'ger.1': 0, 'ita.1': 0, 'fra.1': 0, 'eng.2': 1, 'esp.2': 1, 'ger.2': 1, 'ita.2': 1, 'fra.2': 1, 'eng.3': 2, 'eng.4': 3,
            'ned.1': .5, 'por.1': .5, 'bel.1': .7, 'tur.1': .7, 'sco.1': .9, 'aut.1': .9, 'sui.1': .9}
    for tid, t in tables.items():
        if t['code'] in ('nba', 'nhl'):
            continue
        t['r'] = round((t['gf'] - t['ga']) / t['gp'] - .55 * TIER.get(t['code'], 1), 2) if t['gp'] else None
        t['gfpg'] = round(t['gf'] / t['gp'], 2) if t['gp'] else None
        t['gapg'] = round(t['ga'] / t['gp'], 2) if t['gp'] else None
    lgavg = {}
    for t in tables.values():
        if t.get('gfpg') is not None:
            lgavg.setdefault(t['code'], []).append(t['gfpg'])
    lgavg = {k: round(sum(v) / len(v), 2) for k, v in lgavg.items()}
    HADV = {'foot': .3, 'nhl': .15, 'nba': 2.5}
    events = []
    with cf.ThreadPoolExecutor(8) as ex:
        for job, evs in ex.map(sb, jobs):
            for e in evs:
                events.append((job, e))
    def one(item):
        (path, sp, comp, lg), e = item
        c = e['competitions'][0]
        H = [x for x in c['competitors'] if x['homeAway'] == 'home'][0]
        A = [x for x in c['competitors'] if x['homeAway'] == 'away'][0]
        m = {'id': e['id'], 'sp': sp, 'lg': lg, 'comp': comp, 'ko': e['date'], 'h': team_block(H), 'a': team_block(A),
             'venue': ((c.get('venue') or {}).get('fullName')) or '', 'state': e['status']['type']['state'],
             'res': [H.get('score'), A.get('score')] if e['status']['type']['state'] == 'post' else None,
             'note': ((c.get('notes') or [{}])[0] or {}).get('headline', '') if c.get('notes') else ''}
        try:
            s = get(f'{API}/{path}/summary?event={e["id"]}')
            m.update(parse_summary(sp, s, H['team']['id'], A['team']['id']))
        except Exception as ex:
            m['err'] = str(ex)[:80]
        m['tbl'] = {k: tables[sp + ':' + t['team']['id']] for k, t in (('h', H), ('a', A)) if sp + ':' + t['team']['id'] in tables}
        m['lgavg'] = {k: lgavg.get(v['code']) for k, v in m['tbl'].items()}
        # opponent-adjusted form: expected margin from both ratings vs what happened
        for side, T in (('h', H), ('a', A)):
            me = tables.get(sp + ':' + T['team']['id'])
            for g in (m.get('last5') or {}).get(side, []):
                op = tables.get(sp + ':' + str(g.get('oid')))
                if op:
                    g['orank'], g['olg'], g['or'] = op.get('rank'), op.get('lg'), op.get('r')
                if me and op and me.get('r') is not None and op.get('r') is not None and g.get('gf') is not None:
                    g['exp'] = round(me['r'] - op['r'] + (HADV[sp] if g.get('at') != '@' else -HADV[sp]), 2)
                    g['diff'] = round((g['gf'] - g['ga']) - g['exp'], 2)
        # older meetings for NBA / NHL (two previous seasons)
        if sp != 'foot':
            yr = int(m['ko'][:4]) + (1 if int(m['ko'][5:7]) >= 8 else 0)
            seen = {(x['d'], x.get('hid')) for x in m.get('h2h') or []}
            for season in (yr - 1, yr - 2):
                try:
                    sc = get(f'{API}/{path}/teams/{H["team"]["id"]}/schedule?season={season}')
                except Exception:
                    continue
                for ev in sc.get('events', []):
                    cc = ev['competitions'][0]
                    ids = {x['team']['id'] for x in cc['competitors']}
                    if A['team']['id'] not in ids or (cc.get('status') or {}).get('type', {}).get('state', 'post') != 'post':
                        continue
                    hh = [x for x in cc['competitors'] if x['homeAway'] == 'home'][0]
                    aa = [x for x in cc['competitors'] if x['homeAway'] == 'away'][0]
                    sc_ = lambda x: (x.get('score') or {}).get('displayValue') if isinstance(x.get('score'), dict) else x.get('score')
                    key = (ev['date'][:10], hh['team']['id'])
                    if key in seen or sc_(hh) is None:
                        continue
                    seen.add(key)
                    m.setdefault('h2h', []).append({'d': ev['date'][:10], 'h': hh['team'].get('displayName'), 'a': aa['team'].get('displayName'), 'hid': hh['team']['id'],
                                                    'sh': sc_(hh), 'sa': sc_(aa), 'comp': f'Saison {season - 1}-{str(season)[2:]}'})
            m['h2h'] = sorted(m.get('h2h') or [], key=lambda x: x['d'], reverse=True)[:10]
        m['mk'], m['st'], m['fl'] = models(sp, m)
        return m
    with cf.ThreadPoolExecutor(8) as ex:
        out = list(ex.map(one, events))
    out.sort(key=lambda m: m['ko'])
    return out


if __name__ == '__main__':
    date = sys.argv[1]
    data = fetch_day(date)
    p = pathlib.Path(__file__).with_name('data')
    p.mkdir(exist_ok=True)
    (p / f'{date}.json').write_text(json.dumps({'date': date, 'matches': data}, ensure_ascii=False, separators=(',', ':')))
    ok = sum(1 for m in data if m.get('fl'))
    print(f'{len(data)} matches, {ok} modelled ->', p / f'{date}.json')
